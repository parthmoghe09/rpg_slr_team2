"""
Stage 8: ONE-TIME evaluation on the locked group holdout.

Refits, on exactly the same v2 training split:
  - the Stage-6 finalist (both training variants: all rows / QA-filtered; the deployable variant was
    fixed pre-holdout in Stage 7)
  - the Baseline-v1 configuration (F0 features, T0 target, Baseline-v1 RF hyper-parameters), both variants
and scores all of them on identical holdout rows. The legacy Tuned RF 3.2913% is historical context only.
A marker file prevents a silent second opening.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import joblib
import numpy as np
import pandas as pd

from src.slr_v2.cv import load_split, verify_locks
from src.slr_v2.data import (CANDIDATES_DIR, CLEANED_CSV, GROUP, PRIVATE_DIR, QA_RULE_PATH, REPORTS_DIR, TARGET,
                             assert_no_forbidden, environment_info, git_state, sha256_file)
from src.slr_v2.evaluation import group_summary, metrics
from src.slr_v2.features import F0_CATEGORICAL, F0_NUMERIC, model_input_columns
from src.slr_v2.models import build_from_selection, build_model

MARKER = PRIVATE_DIR / "holdout_opened.json"
if MARKER.exists():
    raise SystemExit("Holdout already opened once. A re-evaluation requires new independent groups or an explicit "
                     "'holdout no longer untouched' disclosure (delete the marker deliberately and record why).")

splits = verify_locks()
sel = json.load(open(REPORTS_DIR / "06_selection.json"))
dec = json.load(open(REPORTS_DIR / "07_error_decomposition.json"))
deploy_variant = dec["qa_training_variant_cv"]["selected_training_variant"]
train, _, hold = load_split(include_holdout=True)
json.dump({"opened_at": datetime.now(timezone.utc).isoformat(), "finalist": sel["finalist"],
           "split_sha256": splits["sha256"]}, open(MARKER, "w"), indent=1)

y_tr = train[TARGET].to_numpy(float)
y_h = hold[TARGET].to_numpy(float)
flag_tr = train.qa_load_inconsistent.to_numpy(bool)
cons_h = ~hold.qa_load_inconsistent.to_numpy(bool)
ood_h = hold.ood.to_numpy(bool)


def fit_finalist(mask):
    est, cols, needs_groups = build_from_selection(sel)
    if needs_groups:
        est.fit(train.loc[mask, cols], y_tr[mask], groups=train.loc[mask, GROUP].to_numpy())
    else:
        est.fit(train.loc[mask, cols], y_tr[mask])
    return est, cols


def fit_baseline(mask):
    cols = model_input_columns(F0_NUMERIC, F0_CATEGORICAL)
    est = build_model("rf_baseline", F0_NUMERIC, F0_CATEGORICAL, target="T0").fit(train.loc[mask, cols], y_tr[mask])
    return est, cols


def evaluate(est, cols):
    p = est.predict(hold[cols])
    r = {"full": metrics(y_h, p), "consistent_load_subset": metrics(y_h[cons_h], p[cons_h]),
         "in_domain": metrics(y_h[~ood_h], p[~ood_h])}
    r["ood"] = metrics(y_h[ood_h], p[ood_h]) if ood_h.any() else None
    gs = group_summary(y_h, p, hold[GROUP].to_numpy())
    r["group"] = {k: v for k, v in gs.items() if k != "worst_groups"}
    return r, p


all_rows = np.ones(len(train), bool)
results, preds, fitted = {}, {}, {}
for name, fitter in (("finalist", fit_finalist), ("baseline_config", fit_baseline)):
    for variant, mask in (("all_rows", all_rows), ("qa_filtered", ~flag_tr)):
        est, cols = fitter(mask)
        assert_no_forbidden(cols)
        r, p = evaluate(est, cols)
        results[f"{name}|{variant}"] = r
        preds[f"{name}|{variant}"] = p
        fitted[f"{name}|{variant}"] = (est, cols)
        print(f"{name:16s} {variant:12s} holdout MAPE {r['full']['mape']:.3f}  consistent {r['consistent_load_subset']['mape']:.3f}"
              f"  MAE {r['full']['mae']:.2f}  R2 {r['full']['r2']:.4f}", flush=True)

primary = f"finalist|{deploy_variant}"
fin = results[primary]
target = 1.5
summary = {
    "finalist": sel["finalist"], "deploy_training_variant": deploy_variant, "primary_result": primary,
    "holdout": {"rows": int(len(hold)), "groups": int(hold[GROUP].nunique()),
                "consistent_rows": int(cons_h.sum()), "consistent_coverage_pct": round(100 * cons_h.mean(), 2),
                "ood_rows": int(ood_h.sum())},
    "results": results,
    "head_to_head_vs_baseline_config": {
        v: {"finalist_mape": results[f"finalist|{v}"]["full"]["mape"],
            "baseline_config_mape": results[f"baseline_config|{v}"]["full"]["mape"],
            "delta_pp": results[f"finalist|{v}"]["full"]["mape"] - results[f"baseline_config|{v}"]["full"]["mape"]}
        for v in ("all_rows", "qa_filtered")},
    "historical_context": {"legacy_tuned_rf_test_mape": 3.2913,
                           "note": "Different (burned) legacy test set; the Tuned RF trained on some new-holdout groups, "
                                   "so it is NOT a head-to-head comparison."},
    "target_mape": target,
    "verdict": {
        "full_holdout_below_target": bool(fin["full"]["mape"] < target),
        "gap_full_pp": fin["full"]["mape"] - target,
        "consistent_subset_below_target": bool(fin["consistent_load_subset"]["mape"] < target),
        "gap_consistent_pp": fin["consistent_load_subset"]["mape"] - target,
    },
    "one_time_disclosure": "Opened once; results did not feed back into features, tuning or selection.",
}
json.dump(summary, open(REPORTS_DIR / "08_final_holdout.json", "w"), indent=2)

# per-group / per-row detail (private)
det = hold[["raw_row", GROUP, "outer_dia_(mm)", "load_percent", "pressure_psi", "qa_load_inconsistent", "ood", TARGET]].copy()
for k, p in preds.items():
    det[f"pred|{k}"] = p
det.to_csv(PRIVATE_DIR / "08_holdout_predictions.csv", index=False)

# ---- save the candidate (deployable variant) separately; nothing existing is overwritten ----
run_id = "slr_v2_" + datetime.now().strftime("%Y%m%d_%H%M%S")
out_dir = CANDIDATES_DIR / run_id
out_dir.mkdir(parents=True, exist_ok=False)
est, cols = fitted[primary]
joblib.dump({"estimator": est, "input_columns": cols, "selection": sel, "training_variant": deploy_variant},
            out_dir / "slr_v2_candidate.pkl")
meta = {
    "run_id": run_id, "status": "Candidate - pending approval (not served)", "selection": sel,
    "training_variant": deploy_variant, "input_columns": cols,
    "feature_engineering": "src/feature_engineering_pipeline.py::apply_feature_engineering_v2_df / engineer_features_v2_for_input",
    "target_transform": {"T0": "SLR", "T1": "SLR/R0, R0=OD/2", "T2": "(R0-SLR)/H, H=(OD-25.4*rim_height)/2"}[
        sel.get("target", "T0") if "target" in sel else "T0"],
    "excluded_from_predictors": ["force_kgf", "deflection_test_pressure_psi", "match", "tyre", "slr_mm", "qa_*",
                                 "radial_stiffness", "deflection", "additional-parameter workbook fields"],
    "metrics": {"cv": dec["finalist_group_cv_fold_mape"], "new_holdout": fin},
    "split_sha256": splits["sha256"], "qa_rule_sha256": json.load(open(QA_RULE_PATH))["rule_sha256"],
    "data_sha256": {"slr_cleaned.csv": sha256_file(CLEANED_CSV)},
    "trained_rows": int(all_rows.sum() if deploy_variant == "all_rows" else (~flag_tr).sum()),
    "random_seed": 42, **git_state(), "environment": environment_info(),
}
json.dump(meta, open(out_dir / "metadata.json", "w"), indent=2, default=str)
summary["candidate_dir"] = str(out_dir.relative_to(CANDIDATES_DIR.parents[1]))
json.dump(summary, open(REPORTS_DIR / "08_final_holdout.json", "w"), indent=2)
print(json.dumps({k: summary[k] for k in ("primary_result", "verdict", "head_to_head_vs_baseline_config", "candidate_dir")}, indent=1))
