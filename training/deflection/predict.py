"""Predict deflection (mm) with the saved model.

    python training/deflection/predict.py input.csv [output.csv]

The input needs the columns of the deflection database. The same cleaning and engineered features as training are applied.
"""
import sys
from pathlib import Path

import joblib
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dmodels as D  # noqa: E402  (classes needed to load the model)
from d1_audit_eda import clean  # noqa: E402

MODEL = HERE.parents[1] / "models" / "deflection" / "deflection_model.joblib"


def predict(df: pd.DataFrame):
    cleaned, _, _ = clean(df)
    return joblib.load(MODEL).predict(D.add_features(cleaned))


if __name__ == "__main__":
    src = pd.read_csv(sys.argv[1], low_memory=False)
    out = src[[c for c in ("Row ID", "Size", "Pressure (PSI)", "Force (kgf)") if c in src]].copy()
    out["predicted_deflection_mm"] = predict(src).round(2)
    out.to_csv(sys.argv[2] if len(sys.argv) > 2 else sys.stdout, index=False)
