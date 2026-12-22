"""Endurance learners for regression, classification and survival, plus scorers. All preprocessing is inside the
estimators (fitted in-fold). Survival targets are a signed time: +t = failure observed at t, -t = censored at t."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, RegressorMixin, clone
from sklearn.pipeline import Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common as C  # noqa: E402

S, J = C.SEED, C.N_JOBS


def regressor(name, num, cat, **kw):
    import lightgbm as lgb
    from catboost import CatBoostRegressor
    from sklearn.dummy import DummyRegressor
    from sklearn.ensemble import ExtraTreesRegressor
    from sklearn.linear_model import RidgeCV
    from xgboost import XGBRegressor
    spec = {
        "Dummy (median)": ("linear", lambda: DummyRegressor(strategy="median")),
        "Ridge": ("linear", lambda: RidgeCV(alphas=np.logspace(-1, 4, 12))),
        "ExtraTrees": ("impute", lambda: ExtraTreesRegressor(n_estimators=500, min_samples_leaf=3, max_features=0.5, random_state=S, n_jobs=J)),
        "LightGBM": ("native", lambda: lgb.LGBMRegressor(n_estimators=500, learning_rate=0.03, num_leaves=15, min_child_samples=10,
                                                        subsample=0.8, subsample_freq=1, colsample_bytree=0.7, random_state=S, n_jobs=J, verbose=-1)),
        "CatBoost": ("native", lambda: CatBoostRegressor(iterations=800, learning_rate=0.05, depth=6, random_seed=S, thread_count=J,
                                                         verbose=0, allow_writing_files=False)),
        "XGBoost": ("native", lambda: XGBRegressor(n_estimators=600, learning_rate=0.03, max_depth=4, subsample=0.8,
                                                   colsample_bytree=0.7, min_child_weight=3, random_state=S, n_jobs=J)),
    }[name]
    est = spec[1]().set_params(**kw)
    return Pipeline([("pre", C.preprocessor(spec[0], num, cat)), ("model", est)])


def classifier(name, num, cat, **kw):
    import lightgbm as lgb
    from catboost import CatBoostClassifier
    from sklearn.dummy import DummyClassifier
    from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from xgboost import XGBClassifier
    spec = {
        "Dummy (prior)": ("linear", lambda: DummyClassifier(strategy="prior")),
        "Logistic (balanced)": ("linear", lambda: LogisticRegression(C=0.1, class_weight="balanced", max_iter=5000)),
        "RandomForest (balanced)": ("impute", lambda: RandomForestClassifier(n_estimators=500, min_samples_leaf=3, max_features=0.5,
                                                                             class_weight="balanced_subsample", random_state=S, n_jobs=J)),
        "ExtraTrees (balanced)": ("impute", lambda: ExtraTreesClassifier(n_estimators=500, min_samples_leaf=3, max_features=0.5,
                                                                         class_weight="balanced", random_state=S, n_jobs=J)),
        "LightGBM": ("native", lambda: lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=15, min_child_samples=10,
                                                         subsample=0.8, subsample_freq=1, colsample_bytree=0.7, is_unbalance=True,
                                                         random_state=S, n_jobs=J, verbose=-1)),
        "CatBoost": ("native", lambda: CatBoostClassifier(iterations=600, learning_rate=0.05, depth=5, auto_class_weights="Balanced",
                                                          random_seed=S, thread_count=J, verbose=0, allow_writing_files=False)),
        "XGBoost": ("native", lambda: XGBClassifier(n_estimators=500, learning_rate=0.03, max_depth=4, subsample=0.8,
                                                    colsample_bytree=0.7, min_child_weight=3, scale_pos_weight=6.0,
                                                    random_state=S, n_jobs=J, eval_metric="logloss")),
    }[name]
    est = spec[1]().set_params(**kw)
    return Pipeline([("pre", C.preprocessor(spec[0], num, cat)), ("model", est)])


class XGBSurvival(BaseEstimator, RegressorMixin):
    """XGBoost survival model on a signed time target. objective 'cox' (proportional hazards) or 'aft' (accelerated
    failure time, interval-censored likelihood). predict() returns a RISK score (higher = earlier failure);
    predict_time() returns the AFT median failure time (aft only); prob_fail_before(t) uses the AFT distribution."""

    def __init__(self, num=None, cat=None, objective="cox", distribution="normal", scale=1.0, n_estimators=400,
                 learning_rate=0.03, max_depth=3, min_child_weight=3.0, subsample=0.8, colsample_bytree=0.7, reg_lambda=1.0):
        self.num, self.cat, self.objective, self.distribution, self.scale = num, cat, objective, distribution, scale
        self.n_estimators, self.learning_rate, self.max_depth = n_estimators, learning_rate, max_depth
        self.min_child_weight, self.subsample, self.colsample_bytree, self.reg_lambda = min_child_weight, subsample, colsample_bytree, reg_lambda

    def _params(self):
        p = {"eta": self.learning_rate, "max_depth": self.max_depth, "min_child_weight": self.min_child_weight,
             "subsample": self.subsample, "colsample_bytree": self.colsample_bytree, "lambda": self.reg_lambda,
             "seed": S, "nthread": J, "verbosity": 0}
        if self.objective == "cox":
            p.update(objective="survival:cox", eval_metric="cox-nloglik")
        else:
            p.update(objective="survival:aft", eval_metric="aft-nloglik", aft_loss_distribution=self.distribution,
                     aft_loss_distribution_scale=self.scale)
        return p

    def fit(self, X, y):
        import xgboost as xgb
        y = np.asarray(y, float)
        self.pre_ = C.preprocessor("native", self.num, self.cat).fit(X)
        Xt = np.asarray(self.pre_.transform(X), float)
        if self.objective == "cox":
            dm = xgb.DMatrix(Xt, label=y)
        else:
            t = np.abs(y)
            dm = xgb.DMatrix(Xt)
            dm.set_float_info("label_lower_bound", t)
            dm.set_float_info("label_upper_bound", np.where(y > 0, t, np.inf))
        self.booster_ = xgb.train(self._params(), dm, num_boost_round=self.n_estimators)
        return self

    def _raw(self, X):
        import xgboost as xgb
        return self.booster_.predict(xgb.DMatrix(np.asarray(self.pre_.transform(X), float)))

    def predict(self, X):
        r = self._raw(X)
        return np.log(r) if self.objective == "cox" else -np.log(r)   # risk: log hazard ratio, or -log median time

    def predict_time(self, X):
        assert self.objective == "aft"
        return self._raw(X)

    def prob_fail_before(self, X, t=95.0):
        from scipy.stats import logistic, norm
        assert self.objective == "aft"
        z = (np.log(t) - np.log(self._raw(X))) / self.scale
        return {"normal": norm.cdf, "logistic": logistic.cdf}.get(self.distribution, norm.cdf)(z)


# ---------------------------------------------------------------------------------------------- scorers
def c_index_scorer(est, X, y):
    y = np.asarray(y, float)
    return C.concordance(np.abs(y), (y > 0).astype(int), est.predict(X))


class ScaleBaseline(BaseEstimator, RegressorMixin):
    """Final Stage Load (kg) baseline: rated load x the training median of (final load / rated load)."""

    def fit(self, X, y):
        r = np.asarray(y, float) / X["Load 100% (kgf)"].to_numpy(float)
        self.ratio_ = float(np.nanmedian(r))
        self.fallback_ = float(np.nanmedian(y))
        return self

    def predict(self, X):
        return np.nan_to_num(X["Load 100% (kgf)"].to_numpy(float) * self.ratio_, nan=self.fallback_)


class StepBaseline(BaseEstimator, RegressorMixin):
    """Median target per 5-point stage-1 load step (schedule-start baseline), learned on the training rows."""

    def fit(self, X, y):
        k = (X["Stage 1 Load %"] / 5).round()
        self.med_ = pd.Series(np.asarray(y, float), index=X.index).groupby(k).median().to_dict()
        self.all_ = float(np.median(y))
        return self

    def predict(self, X):
        return (X["Stage 1 Load %"] / 5).round().map(self.med_).fillna(self.all_).to_numpy(float)
