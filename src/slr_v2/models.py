"""Model factories. Every model is wrapped as Pipeline(preprocessor -> regressor) inside the
target wrapper, so all learned preprocessing is refitted per training fold."""

import warnings

from catboost import CatBoostRegressor
from lightgbm import LGBMRegressor
from sklearn.compose import TransformedTargetRegressor
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler
from sklearn.svm import SVR
from xgboost import XGBRegressor

from src.slr_v2.features import make_preprocessor
from src.slr_v2.targets import TargetTransformRegressor

warnings.filterwarnings("ignore", message=".*Found unknown categories.*")

SEED = 42

BASELINE_V1_RF = dict(n_estimators=300, max_depth=15, min_samples_split=4, min_samples_leaf=2,
                      max_features=1.0, random_state=SEED, n_jobs=-1)

TREE_MODELS = {"rf", "et", "hgb", "xgb", "cat", "cat_mape", "lgbm"}
SCALED_MODELS = {"ridge_spline", "svr", "knn"}


def make_regressor(name, params=None):
    p = dict(params or {})
    if name == "rf":
        base = dict(n_estimators=400, min_samples_leaf=1, max_features=0.8, random_state=SEED, n_jobs=-1)
        return RandomForestRegressor(**{**base, **p})
    if name == "rf_baseline":
        return RandomForestRegressor(**{**BASELINE_V1_RF, **p})
    if name == "et":
        base = dict(n_estimators=500, min_samples_leaf=1, max_features=0.8, random_state=SEED, n_jobs=-1)
        return ExtraTreesRegressor(**{**base, **p})
    if name == "hgb":
        base = dict(max_iter=600, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=10,
                    l2_regularization=0.0, random_state=SEED)
        return HistGradientBoostingRegressor(**{**base, **p})
    if name == "xgb":
        base = dict(n_estimators=600, max_depth=4, learning_rate=0.03, subsample=0.85,
                    colsample_bytree=0.8, min_child_weight=2, random_state=SEED, n_jobs=8, verbosity=0)
        return XGBRegressor(**{**base, **p})
    if name in ("cat", "cat_mape"):
        base = dict(iterations=800, depth=5, learning_rate=0.05, l2_leaf_reg=5.0, random_seed=SEED,
                    verbose=0, allow_writing_files=False, thread_count=8,
                    loss_function="MAPE" if name == "cat_mape" else "RMSE")
        return CatBoostRegressor(**{**base, **p})
    if name == "lgbm":
        base = dict(n_estimators=800, learning_rate=0.03, num_leaves=31, min_child_samples=10,
                    subsample=0.85, subsample_freq=1, colsample_bytree=0.8, random_state=SEED,
                    n_jobs=8, verbose=-1)
        return LGBMRegressor(**{**base, **p})
    if name == "ridge_spline":
        base = dict(alpha=1.0)
        return Pipeline([("spline", SplineTransformer(n_knots=5, degree=3)), ("ridge", Ridge(**{**base, **p}))])
    if name == "svr":
        base = dict(C=10.0, epsilon=0.01, gamma="scale")
        return SVR(**{**base, **p})
    if name == "knn":
        base = dict(n_neighbors=10, weights="distance")
        return KNeighborsRegressor(**{**base, **p})
    raise ValueError(name)


class GroupOOFStack:
    """
    Stacking with group-safe out-of-fold base predictions. fit(X, y, groups): base models produce
    inner GroupKFold OOF predictions on (X, y) only; a non-negative linear meta-learner is fitted on
    them; bases are then refitted on all of (X, y). Each base is (estimator, input_columns).
    """

    def __init__(self, bases, inner_splits=3, seed=0):
        self.bases = bases
        self.inner_splits = inner_splits
        self.seed = seed

    def fit(self, X, y, groups):
        import numpy as np
        from sklearn.base import clone
        from sklearn.linear_model import LinearRegression
        from sklearn.model_selection import GroupKFold

        y = np.asarray(y, float)
        Z = np.zeros((len(X), len(self.bases)))
        for a, b in GroupKFold(self.inner_splits, shuffle=True, random_state=self.seed).split(X, groups=groups):
            for j, (est, cols) in enumerate(self.bases):
                Z[b, j] = clone(est).fit(X.iloc[a][cols], y[a]).predict(X.iloc[b][cols])
        self.meta_ = LinearRegression(positive=True).fit(Z, y)
        self.bases_ = [(clone(est).fit(X[cols], y), cols) for est, cols in self.bases]
        return self

    def predict(self, X):
        import numpy as np
        return self.meta_.predict(np.column_stack([est.predict(X[cols]) for est, cols in self.bases_]))


def build_from_selection(sel):
    """Returns (estimator, input_columns, needs_groups) for a Stage-6 selection record."""
    from src.slr_v2.features import feature_columns, model_input_columns

    if "bases" in sel:
        bases, cols_all = [], []
        for b in sel["bases"]:
            num, cat = feature_columns(b["fs"])
            cols = model_input_columns(num, cat)
            bases.append((build_model(b["model"], num, cat, target=b["target"], params=b["params"]), cols))
            cols_all += cols
        return GroupOOFStack(bases), list(dict.fromkeys(cols_all)), True
    num, cat = feature_columns(sel["fs"])
    return (build_model(sel["model"], num, cat, target=sel["target"], params=sel.get("params") or {}),
            model_input_columns(num, cat), False)


def build_model(name, num, cat, target="T0", params=None, pca_variance=None, prune_threshold=None):
    scaled = name in SCALED_MODELS
    pre = make_preprocessor(num, cat, kind="scaled" if scaled else "tree",
                            pca_variance=pca_variance, prune_threshold=prune_threshold)
    reg = make_regressor(name, params)
    if scaled:
        # y standardisation for scale-sensitive learners, fitted inside the fold
        reg = TransformedTargetRegressor(regressor=reg, transformer=StandardScaler())
    return TargetTransformRegressor(Pipeline([("preprocessor", pre), ("regressor", reg)]), target=target)
