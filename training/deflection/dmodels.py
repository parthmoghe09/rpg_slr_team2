"""Deflection features and model formulations. Every learner sits inside an estimator whose fit() sees only the
training rows, so preprocessing, target transforms and the second stage of two-stage models are fitted in-fold."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin, clone
from sklearn.pipeline import Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

T = "Deflection (mm)"
EXCLUDED = {
    "Row ID": "identifier", "Size": "validation group key (components kept as Nominal Section Width, Aspect Ratio, Rim "
    "Diameter)", "S.L.R. (mm)": "forbidden; = OD/2 - deflection", "Radial Stiffness (kgf/mm)": "= Force / deflection",
    "Deflection %": "= deflection / Sec. Height", "Static Load (kgf)": "not the applied force; encodes the sweep's "
    "maximum force (other load steps)", "Ply IP Cord (Denier)": "text duplicate of the numeric denier",
    "Ply OP Cord (Denier)": "text duplicate of the numeric denier", "Breaker Cord (Denier / Steel construction)":
    "replaced by normalised Breaker Cord Family", "Type (TL/TT)": "duplicate of TL/TT"}
CATEGORICAL = ["Tyre Type", "VF/IF", "CHO/CFO/NRO", "SS 1", "SS 2", "TL/TT", "Belt Type", "Construction Turn-up (U)",
               "Construction Turn-down (D)", "Construction Breaker / Belt (B)", "Breaker Cord Type", "Breaker Cord Family",
               "Tread Compound Code", "Rim Code", "Size Format"]
INCREASING = ["Force (kgf)", "FE log Force", "Load %", "FE Load-to-inflation", "FE Force per Pressure"]
DECREASING = ["Pressure (PSI)", "FE log Pressure"]
NOT_FEATURES = {"source_row", "sweep_id", "tyre_id", "design_id", "partition", "Qty of Breakers from construction code"}


def _div(a, b):
    return (a / b).replace([np.inf, -np.inf], np.nan)


ENGINEERED = {
    "FE log Force": ("ln(Force)", "power-law response: deflection ~ a x Force^b is linear in logs"),
    "FE log Pressure": ("ln(Pressure)", "inflation stiffness enters multiplicatively"),
    "FE Load-to-inflation": ("Force x 9.81 / (Pressure x 6895 x sqrt(Width x OD) x 1e-6)",
                             "Rhyne-type footprint term: load carried relative to air pressure x characteristic area"),
    "FE Force per Pressure": ("Force / Pressure", "load per unit inflation (contact-area proxy)"),
    "FE Load100 per Pressure": ("Load 100% / Pressure", "rated load per psi"),
    "FE Section Ratio (H/W)": ("Sec. Height / Width", "measured aspect ratio; taller sections deflect more"),
    "FE Rim Width Ratio": ("Rim Width x 25.4 / Width", "rim-to-section fit"),
    "FE Geometric Section Height": ("(OD - Rim Diameter x 25.4) / 2", "section height implied by OD and rim"),
    "FE Carcass Strength Index": ("Qty of Plies x mean(IP EPI x IP denier, OP EPI x OP denier) / 1000",
                                  "cord strength in the carcass"),
    "FE Weight per Envelope": ("Tyre Weight D&D Spec / (OD x Width x Sec. Height) x 1e9",
                               "material density of the build"),
}


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    F, P = d["Force (kgf)"], d["Pressure (PSI)"]
    d["FE log Force"] = np.log(F)
    d["FE log Pressure"] = np.log(P)
    d["FE Load-to-inflation"] = _div(F * 9.81, P * 6895 * np.sqrt(d["Width (mm)"] * d["Tyre OD (mm)"]) * 1e-6)
    d["FE Force per Pressure"] = _div(F, P)
    d["FE Load100 per Pressure"] = _div(d["Load 100% (kgf)"], P)
    d["FE Section Ratio (H/W)"] = _div(d["Sec. Height (mm)"], d["Width (mm)"])
    d["FE Rim Width Ratio"] = _div(d["Rim Width (in)"] * 25.4, d["Width (mm)"])
    d["FE Geometric Section Height"] = (d["Tyre OD (mm)"] - d["Rim Diameter (in)"] * 25.4) / 2
    strength = pd.concat([d["Ply IP Cord EPI"] * d["Ply IP Cord Denier (num)"],
                          d["Ply OP Cord EPI"] * d["Ply OP Cord Denier (num)"]], axis=1).mean(axis=1)
    d["FE Carcass Strength Index"] = d["Qty of Plies"] * strength / 1000
    d["FE Weight per Envelope"] = _div(d["Tyre Weight D&D Spec. (kg)"],
                                       d["Tyre OD (mm)"] * d["Width (mm)"] * d["Sec. Height (mm)"] * 1e-9)
    return d


def feature_lists(df: pd.DataFrame, engineered=True):
    cols = [c for c in df.columns if c not in EXCLUDED and c not in NOT_FEATURES and c != T
            and (engineered or not c.startswith("FE "))]
    cat = [c for c in cols if c in CATEGORICAL]
    num = [c for c in cols if c not in cat and pd.api.types.is_numeric_dtype(df[c])]
    return num, cat


SWEEP_LEVEL_EXCLUDE = {"Force (kgf)", "Load %", "FE log Force", "FE Load-to-inflation", "FE Force per Pressure"}


# ------------------------------------------------------------------------------------------ estimators
def tree(name: str, monotone_num=None, n_num=0, n_cat=0, **kw):
    import lightgbm as lgb
    from catboost import CatBoostRegressor
    from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
    from xgboost import XGBRegressor
    s, j = C.SEED, C.N_JOBS
    if name == "LightGBM":
        p = dict(n_estimators=1200, learning_rate=0.03, num_leaves=31, min_child_samples=20, subsample=0.8,
                 subsample_freq=1, colsample_bytree=0.6, reg_lambda=1.0, random_state=s, n_jobs=j, verbose=-1)
        if monotone_num is not None:
            p["monotone_constraints"] = list(monotone_num) + [0] * n_cat
            p["monotone_constraints_method"] = "advanced"
        p.update(kw)
        return "native", lgb.LGBMRegressor(**p)
    if name == "CatBoost":
        p = dict(iterations=1500, learning_rate=0.05, depth=6, random_seed=s, thread_count=j, verbose=0,
                 allow_writing_files=False)
        p.update(kw)
        return "native", CatBoostRegressor(**p)
    if name == "XGBoost":
        p = dict(n_estimators=1200, learning_rate=0.03, max_depth=6, subsample=0.8, colsample_bytree=0.6,
                 min_child_weight=3, random_state=s, n_jobs=j)
        p.update(kw)
        return "native", XGBRegressor(**p)
    if name == "HistGradientBoosting":
        p = dict(max_iter=800, learning_rate=0.05, min_samples_leaf=20, l2_regularization=1.0, random_state=s)
        p.update(kw)
        return "native", HistGradientBoostingRegressor(**p)
    if name == "ExtraTrees":
        return "impute", ExtraTreesRegressor(**{**dict(n_estimators=400, min_samples_leaf=2, max_features=0.5, random_state=s, n_jobs=j), **kw})
    if name == "RandomForest":
        return "impute", RandomForestRegressor(**{**dict(n_estimators=400, min_samples_leaf=2, max_features=0.5, random_state=s, n_jobs=j), **kw})
    if name == "Ridge":
        from sklearn.linear_model import RidgeCV
        return "linear", RidgeCV(alphas=np.logspace(-2, 3, 12))
    if name == "Dummy":
        from sklearn.dummy import DummyRegressor
        return "linear", DummyRegressor(strategy="mean")
    raise ValueError(name)


def pipe(name, num, cat, monotone=False, **kw):
    mono = [1 if c in INCREASING else -1 if c in DECREASING else 0 for c in num] if monotone else None
    kind, est = tree(name, mono, len(num), len(cat), **kw)
    return Pipeline([("pre", C.preprocessor(kind, num, cat)), ("model", est)])


class TargetForm(BaseEstimator, RegressorMixin):
    """Fits `inner` on a transformed target and maps predictions back to mm.
    form: 'mm' | 'log' (ln deflection) | 'ratio' (deflection / section height) | 'logratio'."""

    def __init__(self, inner, form="mm"):
        self.inner, self.form = inner, form

    @staticmethod
    def _scale(X):
        s = X["Sec. Height (mm)"].astype(float)
        return s.fillna(X["FE Geometric Section Height"]).fillna(s.median() if s.notna().any() else 300.0)

    def fit(self, X, y):
        y = np.asarray(y, float)
        s = self._scale(X).to_numpy()
        z = {"mm": y, "log": np.log(y), "ratio": y / s, "logratio": np.log(y / s)}[self.form]
        self.model_ = clone(self.inner).fit(X, z)
        return self

    def predict(self, X):
        z = self.model_.predict(X)
        s = self._scale(X).to_numpy()
        return {"mm": z, "log": np.exp(z), "ratio": z * s, "logratio": np.exp(z) * s}[self.form]


class CurveParameterModel(BaseEstimator, RegressorMixin):
    """Two-stage physics-structured model. Stage 1 (training rows only): fit each training sweep's power law
    ln(deflection) = c + b * ln(Force / F_ref), F_ref = the tyre's rated load (Load 100%) or, when blank, the
    training median. Stage 2: learn c and b from one row per sweep (design, rim, pressure, rated load; no force).
    Prediction: deflection = exp(c_hat + b_hat * ln(Force / F_ref)), a smooth monotone curve for every new design."""

    def __init__(self, learner="LightGBM", num=None, cat=None, b_learner=None):
        self.learner, self.num, self.cat, self.b_learner = learner, num, cat, b_learner

    def _fref(self, X):
        return X["Load 100% (kgf)"].astype(float).fillna(self.fref_default_)

    def fit(self, X, y):
        X = X.copy()
        self.fref_default_ = float(X["Load 100% (kgf)"].median())
        X["_y"] = np.asarray(y, float)
        X["_lx"] = np.log(X["Force (kgf)"] / self._fref(X))
        rows, targets = [], []
        for sid, s in X.groupby("sweep_id"):
            if s["_lx"].nunique() < 2:
                continue
            b, c = np.polyfit(s["_lx"], np.log(s["_y"]), 1)
            rows.append(s.index[0])
            targets.append((c, b))
        sw = X.loc[rows]
        tg = np.array(targets)
        self.snum_ = [c for c in self.num if c not in SWEEP_LEVEL_EXCLUDE]
        self.c_model_ = pipe(self.learner, self.snum_, self.cat).fit(sw, tg[:, 0])
        self.b_model_ = pipe(self.b_learner or self.learner, self.snum_, self.cat).fit(sw, tg[:, 1])
        self.n_sweeps_ = len(rows)
        return self

    def predict(self, X):
        c, b = self.c_model_.predict(X), self.b_model_.predict(X)
        return np.exp(c + b * np.log(X["Force (kgf)"].astype(float) / self._fref(X)).to_numpy())


class ResidualBoost(BaseEstimator, RegressorMixin):
    """Physics log-linear ridge on ln(deflection), then a gradient-boosted model on its residuals (in-fold)."""

    def __init__(self, num=None, cat=None, booster="LightGBM"):
        self.num, self.cat, self.booster = num, cat, booster

    def fit(self, X, y):
        z = np.log(np.asarray(y, float))
        self.base_ = pipe("Ridge", self.num, self.cat).fit(X, z)
        self.res_ = pipe(self.booster, self.num, self.cat, n_estimators=600).fit(X, z - self.base_.predict(X))
        return self

    def predict(self, X):
        return np.exp(self.base_.predict(X) + self.res_.predict(X))


def make(learner, form, num, cat, params=None):
    """Builds a candidate from plain parameters (picklable, reproducible from JSON)."""
    if form == "curve":
        return CurveParameterModel(learner, num, cat)
    return TargetForm(pipe(learner, num, cat, **(params or {})), form)


class ByTyreType(BaseEstimator, RegressorMixin):
    """Separate model per tyre type (Bias / Radial); falls back to a pooled model for a type absent in training."""

    def __init__(self, learner="CatBoost", form="mm", num=None, cat=None, params=None):
        self.learner, self.form, self.num, self.cat, self.params = learner, form, num, cat, params

    def _new(self):
        return make(self.learner, self.form, self.num, self.cat, self.params)

    def fit(self, X, y):
        y = pd.Series(np.asarray(y, float), index=X.index)
        self.pooled_ = self._new().fit(X, y)
        self.models_ = {t: self._new().fit(X[m], y[m]) for t in X["Tyre Type"].dropna().unique()
                        if (m := X["Tyre Type"] == t).sum() >= 200}
        return self

    def predict(self, X):
        out = self.pooled_.predict(X)
        for t, m in self.models_.items():
            mask = (X["Tyre Type"] == t).to_numpy()
            if mask.any():
                out[mask] = m.predict(X[mask])
        return out


class MeanOf(BaseEstimator, RegressorMixin):
    """Average of member predictions (members given as JSON-like specs: learner, form, params)."""

    def __init__(self, members=None, num=None, cat=None):
        self.members, self.num, self.cat = members, num, cat

    def fit(self, X, y):
        self.fitted_ = [make(m["learner"], m["form"], self.num, self.cat, m.get("params")).fit(X, y) for m in self.members]
        return self

    def predict(self, X):
        return np.mean([m.predict(X) for m in self.fitted_], axis=0)


def from_spec(spec, num, cat):
    if spec["type"] == "single":
        return make(spec["learner"], spec["form"], num, cat, spec.get("params"))
    if spec["type"] == "per_type":
        return ByTyreType(spec["learner"], spec["form"], num, cat, spec.get("params"))
    return MeanOf(spec["members"], num, cat)
