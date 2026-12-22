"""
Stage 0: reproduce Baseline v1 and Tuned RF on the legacy split, and snapshot API outputs
before any integration change. Writes reports/v2/00_reproduce.json (+ private API snapshot).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import GroupKFold, GroupShuffleSplit

from src.slr_v2.data import (FE_CSV, PRIVATE_DIR, PROJECT_ROOT, REPORTS_DIR, sha256_file,
                             environment_info, git_state)
from src.slr_v2.evaluation import metrics

REPORTS_DIR.mkdir(parents=True, exist_ok=True)
PRIVATE_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(FE_CSV)
df = df[(df.slr_mm > 0) & (df.slr_mm < 1500) & (df["outer_dia_(mm)"] > 0)].reset_index(drop=True)
meta = json.load(open(PROJECT_ROOT / "models/tuned_candidates/tuned_candidates_metadata.json"))
F = meta["features"]
tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42).split(df, groups=df.tyre_size))

out = {"rows": len(df), "groups": int(df.tyre_size.nunique()), "legacy_train_rows": len(tr),
       "legacy_test_rows": len(te), "legacy_test_groups": int(df.iloc[te].tyre_size.nunique())}

# Baseline v1 bundle
bundle = joblib.load(PROJECT_ROOT / "models/baseline_v1/slr_baseline_v1_model_bundle.pkl")
bp = bundle["pipeline"]
Xte = df.iloc[te]
out["baseline_v1_test"] = metrics(Xte.slr_mm, bp.predict(Xte[bundle["feature_columns"]]))
out["baseline_v1_reported_test_mape"] = 3.3335

# Baseline v1 CV (5-fold GroupKFold on legacy train, as in notebook 05)
Xtr = df.iloc[tr].reset_index(drop=True)
cv = []
for a, b in GroupKFold(n_splits=5).split(Xtr, groups=Xtr.tyre_size):
    m = clone(bp).fit(Xtr.iloc[a][bundle["feature_columns"]], Xtr.slr_mm.iloc[a])
    cv.append(metrics(Xtr.slr_mm.iloc[b], m.predict(Xtr.iloc[b][bundle["feature_columns"]]))["mape"])
out["baseline_v1_cv_mape"] = {"mean": float(np.mean(cv)), "std": float(np.std(cv)), "reported": "3.31% +/- 0.61%"}

# Tuned RF (active model)
p = joblib.load(PROJECT_ROOT / "models/tuned_candidates/slr_tuned_rf_pipeline.pkl")
pred = p.predict(Xte[F])
out["tuned_rf_test"] = metrics(Xte.slr_mm, pred)
out["tuned_rf_reported_test_mape"] = 3.2913
ape = np.abs(pred - Xte.slr_mm.values) / Xte.slr_mm.values * 100
small = Xte.tyre_size.isin(["200/60R15", "215/65R14"]).values
out["tuned_rf_test_mape_excluding_two_small_od_groups"] = float(ape[~small].mean())
out["legacy_train_min_od"] = float(df.iloc[tr]["outer_dia_(mm)"].min())

out["reproduced"] = {
    "baseline_v1": abs(out["baseline_v1_test"]["mape"] - 3.3335) < 1e-3,
    "tuned_rf": abs(out["tuned_rf_test"]["mape"] - 3.2913) < 1e-3,
}
out["data_sha256"] = {"slr_feature_engineered.csv": sha256_file(FE_CSV)}
out.update(git_state())
out["environment"] = environment_info()

# API snapshot (before any integration change) - private, contains real inputs.
from src.api import main as api  # noqa: E402

cl = pd.read_csv(PROJECT_ROOT / "data/processed/slr_cleaned.csv")
idx = [0, 500, 1200, 2000, 2900]
snap = []
for i in idx:
    rec = {k: (v.item() if hasattr(v, "item") else v) for k, v in cl.iloc[i].to_dict().items()
           if k not in ("force_kgf", "slr_mm", "deflection_test_pressure_psi", "tyre")}
    pred_api, _, shap_exp = api.compute_instance_shap(rec)
    snap.append({"inputs": rec, "pred": pred_api,
                 "shap_sum": float(shap_exp.base_value_mm + sum(c.value for c in shap_exp.contributions))})
json.dump(snap, open(PRIVATE_DIR / "api_snapshot_before.json", "w"), indent=1, default=str)
out["api_snapshot_rows"] = len(snap)

json.dump(out, open(REPORTS_DIR / "00_reproduce.json", "w"), indent=2)
print(json.dumps({k: out[k] for k in ("baseline_v1_test", "baseline_v1_cv_mape", "tuned_rf_test",
                                      "tuned_rf_test_mape_excluding_two_small_od_groups", "reproduced")}, indent=1))
