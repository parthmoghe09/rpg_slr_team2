"""Preprocessing, in-fold feature selectors, candidate models, tuning spaces, group-aware stacking, CV harness and
metrics. Everything that learns from data sits inside a Pipeline that is refit on each training fold."""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
from scipy.stats import loguniform, randint, uniform
from sklearn.base import BaseEstimator, RegressorMixin, TransformerMixin, clone
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import ElasticNet, LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, median_absolute_error, r2_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

import config as K


# ------------------------------------------------------------------------------------------ metrics
def metrics(y, p) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    return {"MAPE_%": float(np.mean(np.abs((y - p) / y)) * 100), "MAE": mean_absolute_error(y, p),
            "RMSE": float(np.sqrt(mean_squared_error(y, p))), "R2": r2_score(y, p), "MedAE": median_absolute_error(y, p)}


METRICS = ("MAPE_%", "MAE", "RMSE", "R2", "MedAE")


# ------------------------------------------------------------------------------------ preprocessing
def _ordinal():
    return OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1, encoded_missing_value=-2)


def preprocessor(kind: str, num: list[str], cat: list[str]) -> ColumnTransformer:
    """native : numeric NaN passed through (models with built-in missing handling see 'not applicable' as its own
                branch, no imputation); categories ordinal-coded with separate missing/unknown codes.
       impute : median + missing-indicator per numeric column (forests that cannot take NaN).
       linear : median + indicator, standardised; one-hot categories (rare levels pooled)."""
    if kind == "native":
        return ColumnTransformer([("num", "passthrough", num), ("cat", _ordinal(), cat)], verbose_feature_names_out=False)
    imp = SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)
    if kind == "impute":
        return ColumnTransformer([("num", imp, num), ("cat", Pipeline([("f", SimpleImputer(strategy="constant", fill_value="MISSING")),
                                                                        ("e", _ordinal())]), cat)], verbose_feature_names_out=False)
    return ColumnTransformer([("num", Pipeline([("i", imp), ("s", StandardScaler())]), num),
                              ("cat", Pipeline([("f", SimpleImputer(strategy="constant", fill_value="MISSING")),
                                                ("o", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=5,
                                                                    sparse_output=False))]), cat)],
                             verbose_feature_names_out=False)


# ------------------------------------------------------------------------------------ in-fold selectors
def _spearman_to_target(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    frame = pd.DataFrame(X)
    return np.nan_to_num(frame.corrwith(pd.Series(y), method="spearman").abs().to_numpy(), nan=0.0)


class _Selector(BaseEstimator, TransformerMixin):
    def transform(self, X):
        return np.asarray(X)[:, self.support_]

    def get_feature_names_out(self, input_features=None):
        return np.asarray(input_features)[self.support_]


class CorrelationTopK(_Selector):
    """Keeps the k columns with the largest |Spearman| to the target, computed on the training fold only."""

    def __init__(self, k: int = 25):
        self.k = k

    def fit(self, X, y):
        score = _spearman_to_target(np.asarray(X, float), np.asarray(y, float))
        self.support_ = np.zeros(score.size, bool)
        self.support_[np.argsort(score)[::-1][: self.k]] = True
        return self


class CollinearityFilter(_Selector):
    """Greedy: walk columns in order of |Spearman| to the target and drop any column whose |Spearman| with an already
    kept column exceeds the threshold. High threshold, so only near-duplicate measurements are removed."""

    def __init__(self, threshold: float = 0.95):
        self.threshold = threshold

    def fit(self, X, y):
        X = np.asarray(X, float)
        order = np.argsort(_spearman_to_target(X, np.asarray(y, float)))[::-1]
        corr = pd.DataFrame(X).corr(method="spearman", min_periods=20).abs().fillna(0).to_numpy()
        keep: list[int] = []
        for j in order:
            if all(corr[j, i] <= self.threshold for i in keep):
                keep.append(j)
        self.support_ = np.zeros(X.shape[1], bool)
        self.support_[keep] = True
        return self


class ImportanceTopK(_Selector):
    """Keeps the k columns with the largest ExtraTrees impurity importance on the training fold."""

    def __init__(self, k: int = 25):
        self.k = k

    def fit(self, X, y):
        X = np.nan_to_num(np.asarray(X, float), nan=-999.0)
        et = ExtraTreesRegressor(n_estimators=300, min_samples_leaf=3, max_features=0.5, random_state=K.SEED,
                                 n_jobs=K.N_JOBS).fit(X, y)
        self.support_ = np.zeros(X.shape[1], bool)
        self.support_[np.argsort(et.feature_importances_)[::-1][: self.k]] = True
        return self


class ShapTopK(_Selector):
    """Keeps the k columns with the largest mean |SHAP| of a LightGBM model fitted on the training fold."""

    def __init__(self, k: int = 25):
        self.k = k

    def fit(self, X, y):
        import lightgbm as lgb
        X = np.asarray(X, float)
        m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.05, num_leaves=15, min_child_samples=10,
                              random_state=K.SEED, n_jobs=K.N_JOBS, verbose=-1).fit(X, y)
        contrib = m.predict(X, pred_contrib=True)[:, :-1]
        self.support_ = np.zeros(X.shape[1], bool)
        self.support_[np.argsort(np.abs(contrib).mean(axis=0))[::-1][: self.k]] = True
        return self


SELECTORS = {"none": lambda: "passthrough", "correlation top-25": lambda: CorrelationTopK(25),
             "collinearity |rho|>0.95 removed": lambda: CollinearityFilter(0.95),
             "importance top-25": lambda: ImportanceTopK(25), "SHAP top-25": lambda: ShapTopK(25)}


# ----------------------------------------------------------------------------------------- models
def estimators() -> dict:
    """name -> (preprocessor kind, estimator). Defaults are conservative; tuning happens in iteration 5."""
    import lightgbm as lgb
    from catboost import CatBoostRegressor
    from xgboost import XGBRegressor
    s, j = K.SEED, K.N_JOBS
    return {
        "Dummy (mean)": ("linear", DummyRegressor(strategy="mean")),
        "Dummy (median)": ("linear", DummyRegressor(strategy="median")),
        "Linear regression": ("linear", LinearRegression()),
        "Ridge": ("linear", Ridge(alpha=10.0)),
        "ElasticNet": ("linear", ElasticNet(alpha=0.5, l1_ratio=0.5, max_iter=20000)),
        "Random forest": ("impute", RandomForestRegressor(n_estimators=500, min_samples_leaf=3, max_features=0.5,
                                                          random_state=s, n_jobs=j)),
        "ExtraTrees": ("impute", ExtraTreesRegressor(n_estimators=500, min_samples_leaf=3, max_features=0.5,
                                                     random_state=s, n_jobs=j)),
        "XGBoost": ("native", XGBRegressor(n_estimators=600, learning_rate=0.03, max_depth=4, subsample=0.8,
                                           colsample_bytree=0.7, min_child_weight=3, reg_lambda=1.0, random_state=s,
                                           n_jobs=j)),
        "CatBoost": ("native", CatBoostRegressor(iterations=800, learning_rate=0.05, depth=6, loss_function="RMSE",
                                                 random_seed=s, thread_count=j, verbose=0, allow_writing_files=False)),
        "LightGBM": ("native", lgb.LGBMRegressor(n_estimators=600, learning_rate=0.03, num_leaves=15,
                                                 min_child_samples=10, subsample=0.8, subsample_freq=1,
                                                 colsample_bytree=0.7, random_state=s, n_jobs=j, verbose=-1)),
        "HistGradientBoosting": ("native", HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05,
                                                                         min_samples_leaf=10, l2_regularization=1.0,
                                                                         random_state=s)),
    }


TUNING_SPACES = {
    "Random forest": {"n_estimators": randint(300, 900), "min_samples_leaf": randint(1, 15),
                      "max_features": uniform(0.2, 0.8), "max_depth": [None, 6, 10, 16]},
    "ExtraTrees": {"n_estimators": randint(300, 900), "min_samples_leaf": randint(1, 15),
                   "max_features": uniform(0.2, 0.8), "max_depth": [None, 6, 10, 16]},
    "XGBoost": {"n_estimators": randint(200, 1200), "learning_rate": loguniform(0.01, 0.15), "max_depth": randint(2, 8),
                "subsample": uniform(0.5, 0.5), "colsample_bytree": uniform(0.3, 0.7), "min_child_weight": randint(1, 20),
                "reg_lambda": loguniform(0.1, 30), "reg_alpha": loguniform(1e-3, 10)},
    "CatBoost": {"iterations": randint(300, 1500), "learning_rate": loguniform(0.01, 0.15), "depth": randint(3, 9),
                 "l2_leaf_reg": loguniform(1, 30), "random_strength": uniform(0, 3), "bagging_temperature": uniform(0, 1)},
    "LightGBM": {"n_estimators": randint(200, 1200), "learning_rate": loguniform(0.01, 0.15), "num_leaves": randint(4, 48),
                 "min_child_samples": randint(5, 60), "subsample": uniform(0.5, 0.5), "colsample_bytree": uniform(0.3, 0.7),
                 "reg_lambda": loguniform(0.01, 30)},
    "HistGradientBoosting": {"max_iter": randint(150, 900), "learning_rate": loguniform(0.01, 0.15),
                             "max_leaf_nodes": randint(4, 48), "min_samples_leaf": randint(5, 60),
                             "l2_regularization": loguniform(0.01, 30)},
    "Ridge": {"alpha": loguniform(1e-2, 1e3)},
    "ElasticNet": {"alpha": loguniform(1e-3, 10), "l1_ratio": uniform(0, 1)},
}


def build(model: str, num: list[str], cat: list[str], selector: str = "none", log_target: bool = False, params=None):
    kind, est = estimators()[model]
    est = clone(est).set_params(**(params or {}))
    pipe = Pipeline([("pre", preprocessor(kind, num, cat)), ("select", SELECTORS[selector]()), ("model", est)])
    if log_target:
        return TransformedTargetRegressor(regressor=pipe, func=np.log1p, inverse_func=np.expm1)
    return pipe


class GroupStackingRegressor(BaseEstimator, RegressorMixin):
    """Stacking whose out-of-fold base predictions come from GroupKFold on the training fold's own groups (so the
    meta-learner never sees predictions for a Size the base model was trained on). Meta-learner: non-negative ridge."""

    accepts_groups = True

    def __init__(self, members, inner_folds: int = 5, alpha: float = 1.0):
        self.members, self.inner_folds, self.alpha = members, inner_folds, alpha

    def fit(self, X, y, groups=None):
        y = np.asarray(y, float)
        groups = np.arange(len(y)) if groups is None else np.asarray(groups)
        oof = np.zeros((len(y), len(self.members)))
        for tr, va in GroupKFold(self.inner_folds, shuffle=True, random_state=K.SEED).split(X, y, groups):
            for j, (_, m) in enumerate(self.members):
                oof[va, j] = clone(m).fit(X.iloc[tr], y[tr]).predict(X.iloc[va])
        self.meta_ = Ridge(alpha=self.alpha, positive=True).fit(oof, y)
        self.fitted_ = [clone(m).fit(X, y) for _, m in self.members]
        return self

    def predict(self, X):
        return self.meta_.predict(np.column_stack([m.predict(X) for m in self.fitted_]))


class MeanEnsemble(BaseEstimator, RegressorMixin):
    def __init__(self, members):
        self.members = members

    def fit(self, X, y):
        self.fitted_ = [clone(m).fit(X, y) for _, m in self.members]
        return self

    def predict(self, X):
        return np.mean([m.predict(X) for m in self.fitted_], axis=0)


# ------------------------------------------------------------------------------------------- CV harness
def repeated_group_splits(groups: pd.Series, folds=K.CV_FOLDS, repeats=K.CV_REPEATS):
    out = []
    for r in range(repeats):
        for f, (tr, va) in enumerate(GroupKFold(folds, shuffle=True, random_state=K.SEED + r).split(groups, groups=groups)):
            out.append((r, f, tr, va))
    return out


def _selected_names(model):
    pipe = model.regressor_ if isinstance(model, TransformedTargetRegressor) else model
    if not isinstance(pipe, Pipeline) or pipe.named_steps["select"] == "passthrough":
        return None
    names = pipe.named_steps["pre"].get_feature_names_out()
    return list(names[pipe.named_steps["select"].support_])


def cross_validate(factory, X: pd.DataFrame, y: pd.Series, groups: pd.Series, splits) -> dict:
    """Fits a fresh model on every split's training rows. Returns per-split metrics, mean OOF predictions over the
    repeats, and (for selector pipelines) how often each feature was selected."""
    t0 = time.time()
    rows, oof_sum, oof_n, picks = [], np.zeros(len(y)), np.zeros(len(y)), {}
    for r, f, tr, va in splits:
        m = factory()
        if getattr(m, "accepts_groups", False):
            m.fit(X.iloc[tr], y.iloc[tr], groups=groups.iloc[tr].to_numpy())
        else:
            m.fit(X.iloc[tr], y.iloc[tr])
        p = m.predict(X.iloc[va])
        oof_sum[va] += p
        oof_n[va] += 1
        rows.append({"repeat": r, "fold": f, **metrics(y.iloc[va], p)})
        for name in _selected_names(m) or []:
            picks[name] = picks.get(name, 0) + 1
    per = pd.DataFrame(rows)
    summary = {}
    for k in METRICS:
        summary[f"cv_{k}_mean"], summary[f"cv_{k}_std"] = float(per[k].mean()), float(per[k].std())
    return {"summary": summary, "per_split": per, "oof": oof_sum / np.maximum(oof_n, 1),
            "selection_frequency": {k: v / len(splits) for k, v in sorted(picks.items(), key=lambda kv: -kv[1])},
            "seconds": round(time.time() - t0, 1)}


# ------------------------------------------------------------------------------------- reproducible specs
def from_spec(spec: dict, num: list[str], cat: list[str]):
    """Rebuilds a candidate from its JSON spec (used by step 3 and, unchanged, by the final hold-out step)."""
    if spec["kind"] == "single":
        return build(spec["model"], num, cat, spec.get("selector", "none"), spec.get("log_target", False),
                     spec.get("params"))
    members = [(m["name"], from_spec(m, num, cat)) for m in spec["members"]]
    return GroupStackingRegressor(members) if spec["kind"] == "stack" else MeanEnsemble(members)


def param_prefix(log_target: bool) -> str:
    return "regressor__model__" if log_target else "model__"
