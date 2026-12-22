"""Feature-set definitions (F0..F3) and fold-safe preprocessing builders."""

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.feature_engineering_pipeline import (
    V2_PARSED_SIZE_CATEGORICAL,
    V2_PARSED_SIZE_NUMERIC,
    V2_PHYSICS_FEATURES,
)
from src.slr_v2.data import assert_no_forbidden

# Exactly the 26 numeric + 3 categorical features of Baseline v1 / Tuned RF.
F0_NUMERIC = [
    "outer_dia_(mm)", "section_width_(mm)", "nsd_(mm)", "std._inflation_pressure_(dim._report)_psi",
    "tread_width_(mm)", "tread_development", "shoulder_dia_(mm)", "qty_plies", "qty_breakers",
    "rim_width", "rim_height", "ply_epi_numeric", "unloaded_radius", "od_section_width_ratio",
    "tread_width_section_width_ratio", "shoulder_dia_od_ratio", "rim_width_section_width_ratio",
    "rim_height_od_ratio", "tread_development_od_ratio", "nsd_tread_width_ratio",
    "nsd_section_width_ratio", "nsd_od_ratio", "ply_reinforcement_index", "breaker_to_ply_ratio",
    "load_percent", "pressure_psi",
]
F0_CATEGORICAL = ["tyre_size", "ply_material", "rim_code"]

FEATURE_SETS = {
    "F0": (F0_NUMERIC, F0_CATEGORICAL),
    "F1": (F0_NUMERIC, ["ply_material", "rim_code"]),
    "F2": (F0_NUMERIC + V2_PARSED_SIZE_NUMERIC, ["ply_material", "rim_code"] + V2_PARSED_SIZE_CATEGORICAL),
    "F3": (F0_NUMERIC + V2_PARSED_SIZE_NUMERIC + V2_PHYSICS_FEATURES,
           ["ply_material", "rim_code"] + V2_PARSED_SIZE_CATEGORICAL),
}

# Columns needed by the target wrappers to invert T1/T2 (inputs only, never fitted).
TARGET_AUX = ["outer_dia_(mm)", "rim_height"]

for _name, (_num, _cat) in FEATURE_SETS.items():
    assert_no_forbidden(_num + _cat)


def feature_columns(fs):
    num, cat = FEATURE_SETS[fs]
    return list(num), list(cat)


def model_input_columns(num, cat):
    cols = list(dict.fromkeys(list(num) + list(cat) + TARGET_AUX))
    assert_no_forbidden(cols)
    return cols


class CorrelationPruner(BaseEstimator, TransformerMixin):
    """
    Drops numeric columns whose |Spearman rho| with an already-kept column exceeds `threshold`.
    Fitted on the training fold only; priority = input column order (raw features first).
    """

    def __init__(self, threshold=0.95):
        self.threshold = threshold

    def fit(self, X, y=None):
        X = pd.DataFrame(X)
        corr = X.rank().corr().abs().fillna(0).values
        keep = []
        for j in range(X.shape[1]):
            if all(corr[j, k] <= self.threshold for k in keep):
                keep.append(j)
        self.keep_idx_ = np.array(keep)
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        X = np.asarray(X)
        return X[:, self.keep_idx_]


def make_preprocessor(num, cat, kind="tree", pca_variance=None, prune_threshold=None):
    """
    kind='tree'  : median impute numeric; one-hot categoricals.
    kind='scaled': median impute + standardise numeric (optionally PCA); one-hot categoricals.
    Categoricals never go through PCA.
    """
    num_steps = [("imputer", SimpleImputer(strategy="median"))]
    if prune_threshold is not None:
        num_steps.append(("pruner", CorrelationPruner(prune_threshold)))
    if kind == "scaled" or pca_variance is not None:
        num_steps.append(("scaler", StandardScaler()))
    if pca_variance is not None:
        num_steps.append(("pca", PCA(n_components=pca_variance, svd_solver="full", random_state=0)))
    cat_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    transformers = [("num", Pipeline(num_steps), list(num))]
    if cat:
        transformers.append(("cat", cat_pipe, list(cat)))
    return ColumnTransformer(transformers, remainder="drop")
