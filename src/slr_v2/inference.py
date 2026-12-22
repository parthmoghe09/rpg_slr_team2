"""
Per-record inference for a saved v2 candidate bundle. Uses exactly the training-time feature code
(engineer_features_v2_for_input mirrors apply_feature_engineering_v2_df), the stored input-column
order, and the stored fitted estimator. Served by src/api/main.py since the 2026-10-05 promotion.
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.feature_engineering_pipeline import engineer_features_v2_for_input
from src.slr_v2.data import assert_no_forbidden

CATEGORICAL_INPUTS = {"tyre_size", "ply_material", "rim_code", "flexion_class", "construction"}


class V2Predictor:
    def __init__(self, bundle_path=None, bundle=None):
        # `bundle` lets the API load from bytes it has already checksum-verified (no second disk read).
        b = bundle if bundle is not None else joblib.load(Path(bundle_path))
        self.estimator = b["estimator"]
        self.input_columns = list(b["input_columns"])
        self.selection = b["selection"]
        assert_no_forbidden(self.input_columns)

    def features_for_record(self, record):
        row = engineer_features_v2_for_input(record)
        df = pd.DataFrame([{c: row.get(c, np.nan) for c in self.input_columns}])
        for c in self.input_columns:
            if c in CATEGORICAL_INPUTS:
                df[c] = df[c].astype(object)
            else:
                df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
        return df

    def predict_record(self, record):
        return float(self.estimator.predict(self.features_for_record(record))[0])

    def explain_record(self, record, tol_mm=5e-3):
        from src.slr_v2.explain import explain_mm

        X = self.features_for_record(record)
        base, contrib, pred, err = explain_mm(self.estimator, X, tol_mm=tol_mm)
        return {"predicted_slr_mm": float(pred[0]), "base_value_mm": float(base[0]),
                "contributions_mm": contrib.iloc[0].to_dict(), "additivity_error_mm": err}
