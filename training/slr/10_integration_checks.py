"""
Stage 10: deployment-compatibility checks and candidate registration (NO promotion).
  1. Parity: holdout rows through the batch path (apply_feature_engineering_v2_df) and the per-record path
     (engineer_features_v2_for_input via V2Predictor) -> identical features/order, predictions within 1e-9,
     SHAP additivity per record.
  2. Leakage audit of the serialized candidate (input columns, every fitted ColumnTransformer's
     feature_names_in_) and a scan of v2 code for forbidden predictor names.
  3. Register the candidate in models/model_registry.json (isSelected=false, not servable); a backup of the
     registry is written first. The served model is unchanged.
"""

import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import pandas as pd

from src.slr_v2.cv import load_split
from src.slr_v2.data import CANDIDATES_DIR, PROJECT_ROOT, REPORTS_DIR, assert_no_forbidden
from src.slr_v2.inference import CATEGORICAL_INPUTS, V2Predictor

summary = json.load(open(REPORTS_DIR / "08_final_holdout.json"))
cand_dir = CANDIDATES_DIR.parents[1] / summary["candidate_dir"]
pred = V2Predictor(cand_dir / "slr_v2_candidate.pkl")
cols = pred.input_columns
_, _, hold = load_split(include_holdout=True)
out = {"candidate_dir": summary["candidate_dir"]}

# ---- 1. parity ----
RAW_INPUTS = ["tyre_size", "outer_dia_(mm)", "section_width_(mm)", "nsd_(mm)",
              "std._inflation_pressure_(dim._report)_psi", "tread_width_(mm)", "tread_development",
              "shoulder_dia_(mm)", "ply_material", "ply_epi", "qty_plies", "qty_breakers", "rim_code",
              "rim_width", "rim_height", "load_percent", "pressure_psi"]
batch_X = hold[cols].copy()
batch_pred = pred.estimator.predict(batch_X)
max_feat_diff, max_pred_diff, cat_mismatch = 0.0, 0.0, 0
for i in range(len(hold)):
    rec = {k: (hold[k].iloc[i].item() if hasattr(hold[k].iloc[i], "item") else hold[k].iloc[i]) for k in RAW_INPUTS}
    xr = pred.features_for_record(rec)
    for c in cols:
        a, b = xr[c].iloc[0], batch_X[c].iloc[i]
        if c in CATEGORICAL_INPUTS:
            cat_mismatch += int(str(a) != str(b))
        elif not (pd.isna(a) and pd.isna(b)):
            max_feat_diff = max(max_feat_diff, abs(float(a) - float(b)))
    max_pred_diff = max(max_pred_diff, abs(pred.estimator.predict(xr)[0] - batch_pred[i]))
assert list(pred.features_for_record({k: hold[k].iloc[0] for k in RAW_INPUTS}).columns) == cols
assert cat_mismatch == 0 and max_feat_diff < 1e-9 and max_pred_diff < 1e-9, (cat_mismatch, max_feat_diff, max_pred_diff)
ex = [pred.explain_record({k: hold[k].iloc[i] for k in RAW_INPUTS}) for i in (0, len(hold) // 2, len(hold) - 1)]
out["parity"] = {"rows": int(len(hold)), "max_numeric_feature_diff": max_feat_diff,
                 "categorical_mismatches": cat_mismatch, "max_prediction_diff_mm": float(max_pred_diff),
                 "record_shap_additivity_max_err_mm": max(e["additivity_error_mm"] for e in ex),
                 "column_order_identical": True}

# ---- 2. leakage audit ----
assert_no_forbidden(cols)
fitted_names = set()


def walk(o, depth=0):
    if depth > 8:
        return
    if hasattr(o, "feature_names_in_"):
        fitted_names.update(map(str, o.feature_names_in_))
    for attr in ("estimator_", "estimator", "steps", "named_steps", "transformers_", "bases_", "regressor_"):
        v = getattr(o, attr, None)
        if v is None:
            continue
        if isinstance(v, dict):
            v = list(v.values())
        if isinstance(v, (list, tuple)):
            for x in v:
                walk(x[1] if isinstance(x, tuple) and len(x) > 1 else x, depth + 1)
        else:
            walk(v, depth + 1)


walk(pred.estimator)
assert_no_forbidden(sorted(fitted_names))
code_hits = {}
pat = re.compile(r"build_model\([^)]*(force|deflect|stiff|slr_mm|match|qa_)", re.I)
for p in list((PROJECT_ROOT / "src" / "slr_v2").glob("*.py")) + list((PROJECT_ROOT / "training" / "slr").glob("*.py")):
    hits = [ln for ln in open(p, encoding="utf-8") if pat.search(ln)]
    if hits:
        code_hits[p.name] = hits
out["leakage_audit"] = {"input_columns": cols, "fitted_feature_names_in": sorted(fitted_names),
                        "forbidden_in_inputs": False, "forbidden_in_fitted": False,
                        "code_scan_hits_build_model_with_forbidden": code_hits}

# ---- 3. registry (append, never promote) ----
reg_path = PROJECT_ROOT / "models" / "model_registry.json"
reg = json.load(open(reg_path, encoding="utf-8"))
cid = "model-v2-candidate-" + Path(summary["candidate_dir"]).name.replace("slr_v2_", "")
if not any(m["id"] == cid for m in reg):
    backup = reg_path.with_name(f"model_registry.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    shutil.copy2(reg_path, backup)
    meta = json.load(open(cand_dir / "metadata.json"))
    sel = meta["selection"]
    nh = meta["metrics"]["new_holdout"]["full"]
    cv = meta["metrics"]["cv"]
    algo = sel.get("model") if "model" in sel else "Stack(" + ",".join(b["model"] for b in sel["bases"]) + ")"
    reg.append({
        "id": cid,
        "name": "SLR v2 Candidate (pending approval)",
        "fileName": f"{summary['candidate_dir']}/slr_v2_candidate.pkl".replace("\\", "/"),
        "conditionSet": "Load + Pressure (Force-Excluded)",
        "algorithm": f"{algo} | target {sel.get('target', 'mixed')} | features {sel.get('fs', 'mixed')}",
        "hyperparameters": {k: (v if isinstance(v, (int, float, str)) else str(v))
                            for k, v in (sel.get("params") or {}).items()},
        "metrics": {"mae": round(nh["mae"], 4), "rmse": round(nh["rmse"], 4), "r2": round(nh["r2"], 4),
                    "mape": round(nh["mape"], 4)},
        "metricsBasis": "New locked component-level group holdout (v2), evaluated once",
        "cvMetrics": {"mape_mean": round(cv["mean"], 4), "mape_std": round(cv["std"], 4),
                      "basis": "repeated 5-fold GroupKFold by tyre_size on the v2 training split"},
        "featureIds": [c for c in cols],
        "isSelected": False,
        "servable": False,
        "uploadedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "status": "Candidate - pending approval (not served)",
    })
    # label the legacy metrics of existing entries without changing their values
    for m in reg:
        if m["id"] != cid and "metricsBasis" not in m:
            m["metricsBasis"] = "Legacy GroupShuffleSplit test set (reused during earlier model selection)"
    json.dump(reg, open(reg_path, "w", encoding="utf-8"), indent=2)
    out["registry"] = {"added": cid, "backup": backup.name}
else:
    out["registry"] = {"already_present": cid}
json.dump(out, open(REPORTS_DIR / "10_integration_checks.json", "w"), indent=2, default=str)
print(json.dumps({k: out[k] for k in ("parity", "registry")}, indent=1, default=str))
