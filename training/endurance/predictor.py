"""Endurance predictor: Total Duration (hrs) and Final Stage Load (kg) for one or many tyre designs.

Inputs are the design, as-tested and test-condition columns of `Endurance_Model_Clean_Database(Test_Level).csv`
(see FEATURES_* below; blanks are allowed: a parameter that does not apply to a tyre, e.g. breaker fields of a tyre
without breakers, is left empty). The planned test protocol is given by `Protocol Family`.

    python predictor.py input.csv [output.csv]
    from predictor import predict; predict(dataframe)
"""

from __future__ import annotations

import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PASS_HOURS = 95.0

FEATURES_CATEGORICAL = ["Tyre Type", "Belt Type", "VF/IF", "SS 1", "TL/TT", "Breaker Cord Type", "Rim Code", "Protocol Family"]
FEATURES_NUMERIC = [
    "Nominal Section Width (mm)", "Aspect Ratio", "LI 1", "Tyre Weight D&D Spec. (kg)", "Drum Set", "Turn-up Plies (U count)",
    "Turn-down Plies (D count)", "Qty of Plies", "Ply IP Cord Denier (num)", "Ply IP Cord EPI", "Ply IP Angle (deg) (Spec)",
    "Ply IP EPI (Spec)", "Qty of Breakers", "Breaker Cord EPI", "Breaker Angle (deg) (Spec)", "Breaker EPI (Spec)",
    "Bead Wire Strands (W)", "Bead Wire Turns (T)", "Breaker Width #1 (Layout, mm)", "Breaker Width #2 (Layout, mm)",
    "Bead Width BW (Layout, mm)", "Toe to Toe Width (Layout, mm)", "Cured Mat Under Bead (Layout, mm)",
    "Turn-up Height Ply1 Q1 (Layout, mm)", "Turn-up Height Ply2 Q2 (Layout, mm)", "Turn-up Height Ply3 Q3 (Layout, mm)",
    "Flipper Height 1 (Layout, mm)", "Chaffer Height 1 (Layout, mm)", "Under Tread Centre UT (Layout, mm)",
    "Under Tread Shoulder UT1 (Layout, mm)", "Rubber Centre AA (Layout, mm)", "Rubber Shoulder C1 (Layout, mm)",
    "Rubber Off-Shoulder C2 (Layout, mm)", "Rubber Off-Shoulder C3 (Layout, mm)", "Rubber Off-Shoulder C4 (Layout, mm)",
    "Rubber Off-Shoulder C5 (Layout, mm)", "Rubber RCL F1 (Layout, mm)", "Rubber SW F (Layout, mm)", "Carcass Centre M (Layout, mm)",
    "Carcass Shoulder M1 (Layout, mm)", "Carcass Section Width M2 (Layout, mm)", "Hardness Tread", "Hardness SW",
    "Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Rim Width (in)", "Rim Diameter (in)", "Pressure (PSI)", "Load 100% (kgf)",
]
ENGINEERED = {
    "FE Load per Pressure": ("Load 100% / Pressure", "rated load per psi: more load per unit inflation = more deflection and heat"),
    "FE Load per Footprint": ("Load 100% / (Width x OD) x 1e6", "rated load relative to the tyre's side-view size"),
    "FE Load per Spec Weight": ("Load 100% / D&D spec weight", "rated load relative to the designed amount of material"),
    "FE Carcass Strength per Load": ("plies x EPI x denier / Load 100%", "carcass cord strength reserve per kgf of rated load"),
    "FE Bead Wires per Load": ("strands x turns / Load 100% x 1000", "bead anchoring per kgf of rated load"),
    "FE Breaker Reinforcement": ("breakers x breaker EPI", "crown reinforcement density"),
    "FE Section Ratio": ("Sec. Height / Width", "measured aspect ratio of the inflated tyre"),
    "FE Rim Width Ratio": ("Rim Width x 25.4 / Width", "rim-to-section fit"),
}


def _div(a, b):
    return (a / b).replace([np.inf, -np.inf], np.nan)


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    for c in FEATURES_NUMERIC:
        d[c] = pd.to_numeric(d.get(c), errors="coerce")
    for c in FEATURES_CATEGORICAL:
        v = d.get(c, pd.Series(np.nan, index=d.index))
        d[c] = v.where(v.isna(), v.astype(str).str.strip())
    L = d["Load 100% (kgf)"]
    d["FE Load per Pressure"] = _div(L, d["Pressure (PSI)"])
    d["FE Load per Footprint"] = _div(L, d["Width (mm)"] * d["Tyre OD (mm)"]) * 1e6
    d["FE Load per Spec Weight"] = _div(L, d["Tyre Weight D&D Spec. (kg)"])
    d["FE Carcass Strength per Load"] = _div(d["Qty of Plies"] * d["Ply IP Cord EPI"] * d["Ply IP Cord Denier (num)"], L)
    d["FE Bead Wires per Load"] = _div(d["Bead Wire Strands (W)"] * d["Bead Wire Turns (T)"], L) * 1000
    d["FE Breaker Reinforcement"] = d["Qty of Breakers"] * d["Breaker EPI (Spec)"]
    d["FE Section Ratio"] = _div(d["Sec. Height (mm)"], d["Width (mm)"])
    d["FE Rim Width Ratio"] = _div(d["Rim Width (in)"] * 25.4, d["Width (mm)"])
    return d


NUMERIC = FEATURES_NUMERIC + list(ENGINEERED)


from sklearn.base import BaseEstimator, RegressorMixin, clone  # noqa: E402


class RatioTarget(BaseEstimator, RegressorMixin):
    """Fits `model` on Final Stage Load / Load 100% (the load step reached, scale-free) and returns kg."""

    def __init__(self, model=None):
        self.model = model

    def fit(self, X, y):
        self.model_ = clone(self.model).fit(X, np.asarray(y, float) / X["Load 100% (kgf)"].to_numpy(float))
        return self

    def predict(self, X):
        return self.model_.predict(X) * X["Load 100% (kgf)"].to_numpy(float)


class ProtocolMedian(BaseEstimator, RegressorMixin):
    """Baseline: median target per planned protocol family (ratio=True: median final/rated ratio x rated load)."""

    def __init__(self, ratio=False):
        self.ratio = ratio

    def fit(self, X, y):
        y = pd.Series(np.asarray(y, float), index=X.index)
        if self.ratio:
            y = y / X["Load 100% (kgf)"]
        self.med_ = y.groupby(X["Protocol Family"]).median().to_dict()
        self.all_ = float(y.median())
        return self

    def predict(self, X):
        v = X["Protocol Family"].map(self.med_).fillna(self.all_).to_numpy(float)
        return v * X["Load 100% (kgf)"].to_numpy(float) if self.ratio else v


class CatBoostNative(BaseEstimator, RegressorMixin):
    """CatBoost with native categorical handling and native missing values."""

    def __init__(self, depth=5, l2_leaf_reg=5.0, iterations=600, learning_rate=0.05):
        self.depth, self.l2_leaf_reg, self.iterations, self.learning_rate = depth, l2_leaf_reg, iterations, learning_rate

    def _X(self, X):
        Z = X[NUMERIC + FEATURES_CATEGORICAL].copy()
        for c in FEATURES_CATEGORICAL:
            Z[c] = Z[c].astype(object).where(Z[c].notna(), "MISSING").astype(str)
        return Z

    def fit(self, X, y):
        from catboost import CatBoostRegressor
        self.model_ = CatBoostRegressor(depth=self.depth, l2_leaf_reg=self.l2_leaf_reg, iterations=self.iterations,
                                        learning_rate=self.learning_rate, random_seed=42, thread_count=6, verbose=0,
                                        allow_writing_files=False)
        self.model_.fit(self._X(X), np.asarray(y, float), cat_features=list(range(len(NUMERIC), len(NUMERIC) + len(FEATURES_CATEGORICAL))))
        return self

    def predict(self, X):
        return self.model_.predict(self._X(X))


def predict(df: pd.DataFrame) -> pd.DataFrame:
    dur = joblib.load(HERE.parents[1] / "models" / "endurance" / "duration_model.joblib")
    kg = joblib.load(HERE.parents[1] / "models" / "endurance" / "final_load_model.joblib")
    X = add_features(df)
    hours = np.clip(dur.predict(X), 0, None)
    load = np.clip(kg.predict(X), 0, None)
    return pd.DataFrame({"predicted_total_duration_h": hours.round(2),
                         "predicted_final_stage_load_kg": load.round(0),
                         "predicted_final_stage_load_pct": (load / X["Load 100% (kgf)"].to_numpy(float) * 100).round(1),
                         "derived_result_95h": np.where(hours >= PASS_HOURS, "PASS", "FAIL")}, index=df.index)


if __name__ == "__main__":
    src = pd.read_csv(sys.argv[1], low_memory=False, encoding_errors="replace")
    out = pd.concat([src[[c for c in ("Test ID", "Size", "Protocol Family") if c in src]], predict(src)], axis=1)
    out.to_csv(sys.argv[2] if len(sys.argv) > 2 else sys.stdout, index=False)
