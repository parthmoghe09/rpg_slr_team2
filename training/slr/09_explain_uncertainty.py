"""
Stage 9: explainability (exact TreeSHAP in mm), ablation (CV, training split) and conformal uncertainty.

Uncertainty method: split-conformal style relative intervals from group-CV OOF residuals.
  score_i = |y_i - yhat_i| / yhat_i  on the training split (fold set size_seed0, finalist final params)
  q = ceil((n+1)(1-alpha))/n empirical quantile;  interval = yhat * (1 -/+ q)
Validity assumes exchangeability of tyre groups; residuals within a group are correlated, so coverage is
checked empirically on the holdout overall, per OD band and per group. Not exposed by the API.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.feature_engineering_pipeline import V2_PARSED_SIZE_CATEGORICAL, V2_PARSED_SIZE_NUMERIC
from src.slr_v2.cv import SIZE_FOLDS, cv_predict_selection, load_split, run_cv
from src.slr_v2.data import CANDIDATES_DIR, GROUP, PRIVATE_DIR, REPORTS_DIR, TARGET
from src.slr_v2.evaluation import metrics, paired_delta
from src.slr_v2.explain import explain_mm
from src.slr_v2.features import feature_columns
from src.slr_v2.models import build_model

FIG = REPORTS_DIR / "figures"
FIG.mkdir(parents=True, exist_ok=True)
hold_summary = json.load(open(REPORTS_DIR / "08_final_holdout.json"))
cand_dir = CANDIDATES_DIR.parents[1] / hold_summary["candidate_dir"]
bundle = joblib.load(cand_dir / "slr_v2_candidate.pkl")
est, cols, sel = bundle["estimator"], bundle["input_columns"], bundle["selection"]
train, folds, hold = load_split(include_holdout=True)
out = {"candidate_dir": hold_summary["candidate_dir"], "finalist": sel["finalist"]}

# ---------------- SHAP (mm) ----------------
float32_models = {"xgb"}  # XGBoost computes in float32; others verified at ~1e-12 mm
models_used = {b["model"] for b in sel["bases"]} if "bases" in sel else {sel["model"]}
tol = 1e-6 if not (models_used & float32_models) else 5e-3
# Exact TreeSHAP costs ~0.6 s/row for the 500-tree ExtraTrees, so a fixed random sample is explained:
# 250 holdout rows (+ the median- and worst-error rows) and 250 training rows.
pred_h = est.predict(hold[cols])
ape_full = np.abs(pred_h - hold[TARGET].to_numpy()) / hold[TARGET].to_numpy() * 100
case_idx = {"median_error": int(np.argsort(ape_full)[len(ape_full) // 2]), "worst_error": int(np.argmax(ape_full))}
rng = np.random.default_rng(0)
idx_h = sorted(set(rng.choice(len(hold), size=min(250, len(hold)), replace=False).tolist()) | set(case_idx.values()))
base_h, phi_h, pred_hs, err_h = explain_mm(est, hold.iloc[idx_h][cols], tol_mm=tol)
samp = train.sample(n=min(250, len(train)), random_state=0)
base_t, phi_t, pred_t, err_t = explain_mm(est, samp[cols], tol_mm=tol)
out["shap"] = {
    "explained_rows": {"holdout": len(idx_h), "train_sample": len(samp),
                       "note": "fixed random sample (seed 0) for compute reasons; exact TreeSHAP, not approximated"},
    "method": "TreeSHAP on the fitted regressor in transformed-target space, mapped exactly to mm via the "
              "per-row affine inverse (T1: x R0; T2: x (-H), sign reversed); one-hot columns summed per source feature",
    "additivity_max_abs_error_mm": {"holdout": err_h, "train_sample": err_t},
    "additivity_tolerance_mm": tol,
    "tolerance_note": ("1e-6 mm for float64 tree models; XGBoost computes in single precision, so for it "
                       "the bound is relaxed to 5e-3 mm and the observed error is reported"),
    "base_value_note": "base_mm is instance-specific for T1/T2 (a + b*E[z]); it is constant only for T0",
}
imp = pd.concat([phi_h, phi_t]).abs().mean().sort_values(ascending=False)
imp.rename("mean_abs_shap_mm").to_csv(REPORTS_DIR / "09_shap_global_importance.csv")
out["shap"]["top10_mean_abs_mm"] = {k: round(float(v), 3) for k, v in imp.head(10).items()}

fig, ax = plt.subplots(figsize=(7, 6))
top = imp.head(15)[::-1]
ax.barh(top.index, top.values, color="#3a6ea5")
ax.set_xlabel("mean |SHAP| (mm)")
ax.set_title("Global feature contribution (holdout + train sample)")
fig.tight_layout()
fig.savefig(FIG / "09_shap_global.png", dpi=130)
plt.close(fig)

dep = {}
Xall = pd.concat([hold.iloc[idx_h][cols], samp[cols]]).reset_index(drop=True)
phi_all = pd.concat([phi_h, phi_t]).reset_index(drop=True)
fig, axes = plt.subplots(1, 3, figsize=(13, 4))
for ax, f in zip(axes, ["load_percent", "pressure_psi", "relative_inflation"]):
    if f not in phi_all:
        ax.set_visible(False)
        continue
    ax.scatter(Xall[f], phi_all[f], s=6, alpha=0.4, color="#3a6ea5")
    ax.axhline(0, color="#888", lw=0.8)
    ax.set_xlabel(f)
    ax.set_ylabel("SHAP (mm)")
    b = pd.cut(Xall[f], 6)
    dep[f] = {str(k): round(float(v), 2) for k, v in phi_all[f].groupby(b, observed=True).mean().items()}
fig.suptitle("Dependence: contribution to SLR (mm) - association, not causation")
fig.tight_layout()
fig.savefig(FIG / "09_shap_dependence.png", dpi=130)
plt.close(fig)
out["shap"]["dependence_binned_mean_mm"] = dep

# case studies (private: real rows)
cases = {}
for label, i in case_idx.items():
    j = idx_h.index(i)  # position inside the explained sample
    c = phi_h.iloc[j].sort_values(key=np.abs, ascending=False).head(8)
    cases[label] = {"tyre_size": hold[GROUP].iloc[i], "actual_mm": float(hold[TARGET].iloc[i]),
                    "pred_mm": float(pred_h[i]), "base_mm": float(base_h[j]), "ape_pct": float(ape_full[i]),
                    "top_contributions_mm": {k: round(float(v), 2) for k, v in c.items()}}
json.dump(cases, open(PRIVATE_DIR / "09_shap_cases.json", "w"), indent=1)

# ---------------- Ablation (training split CV, finalist hyper-parameters) ----------------
abl_sel = sel if "bases" not in sel else sorted(sel["bases"], key=lambda b: b.get("rank", 0))[0]
fs, target, model, params = abl_sel["fs"], abl_sel["target"], abl_sel["model"], abl_sel.get("params") or {}
num, cat = feature_columns(fs)
train_cv, folds_cv = load_split()
families = {
    "parsed_size": (V2_PARSED_SIZE_NUMERIC, V2_PARSED_SIZE_CATEGORICAL),
    "geometry": (["rim_dia_mm", "section_height_mm", "measured_aspect_ratio"], []),
    "relative_inflation": (["relative_inflation"], []),
    "carcass": (["cord_dtex", "carcass_strength_index"], []),
    "existing_ratios": (["unloaded_radius", "od_section_width_ratio", "tread_width_section_width_ratio",
                         "shoulder_dia_od_ratio", "rim_width_section_width_ratio", "rim_height_od_ratio",
                         "tread_development_od_ratio", "nsd_tread_width_ratio", "nsd_section_width_ratio",
                         "nsd_od_ratio", "ply_reinforcement_index", "breaker_to_ply_ratio"], []),
    "test_conditions(load%,pressure)": (["load_percent", "pressure_psi", "relative_inflation"], []),
}


def cv_mapes(n_, c_, t_, extra_cat=None):
    c2 = list(c_) + (extra_cat or [])
    r = run_cv(lambda a, b: build_model(model, a, b, target=t_, params=params), train_cv, folds_cv, n_, c2)
    df = pd.DataFrame(r["records"]).sort_values(["fold_set", "fold"])
    return df.mape.values, df.mape_consistent.values


ref, ref_c = cv_mapes(num, cat, target)
rows = [{"variant": "finalist config (reference)", "mape_mean": ref.mean(), "mape_std": ref.std(ddof=1),
         "mape_consistent_mean": ref_c.mean()}]
for fam, (fn, fc) in families.items():
    if not (set(fn) & set(num) or set(fc) & set(cat)):
        continue
    v, vc = cv_mapes([c for c in num if c not in fn], [c for c in cat if c not in fc], target)
    rows.append({"variant": f"drop {fam}", "mape_mean": v.mean(), "mape_std": v.std(ddof=1),
                 "mape_consistent_mean": vc.mean(), **{f"delta_{k}": x for k, x in paired_delta(v, ref).items()}})
for t_ in ("T0", "T1", "T2"):
    if t_ != target:
        v, vc = cv_mapes(num, cat, t_)
        rows.append({"variant": f"target {t_} instead of {target}", "mape_mean": v.mean(), "mape_std": v.std(ddof=1),
                     "mape_consistent_mean": vc.mean(), **{f"delta_{k}": x for k, x in paired_delta(v, ref).items()}})
if "tyre_size" not in cat:
    v, vc = cv_mapes(num, cat, target, extra_cat=["tyre_size"])
    rows.append({"variant": "add tyre_size one-hot", "mape_mean": v.mean(), "mape_std": v.std(ddof=1),
                 "mape_consistent_mean": vc.mean(), **{f"delta_{k}": x for k, x in paired_delta(v, ref).items()}})
dec = json.load(open(REPORTS_DIR / "07_error_decomposition.json"))
q = dec["qa_training_variant_cv"]
rows.append({"variant": "QA-filtered training rows (finalist, Stage 7)", "mape_mean": q["qa_filtered"]["mape"],
             "mape_consistent_mean": q["qa_filtered"]["mape_consistent"],
             "delta_delta_mean": q["paired_delta_filtered_minus_all"]["mean"],
             "delta_delta_std": q["paired_delta_filtered_minus_all"]["std"]})
abl = pd.DataFrame(rows)
abl.to_csv(REPORTS_DIR / "09_ablation.csv", index=False)
out["ablation_config"] = {"model": model, "fs": fs, "target": target}
print(abl.to_string(index=False))

# ---------------- Conformal intervals ----------------
oof, _ = cv_predict_selection(sel, train_cv, folds_cv, fold_names=("size_seed0",))
yt = train_cv[TARGET].to_numpy(float)
scores = np.abs(yt - oof["size_seed0"]) / oof["size_seed0"]
yh = hold[TARGET].to_numpy(float)
unc = {"method": __doc__.split("Uncertainty method:")[1].strip(), "levels": {}}
od = hold["outer_dia_(mm)"].to_numpy()
bands = pd.cut(od, [0, 1100, 1400, 1700, 3000], labels=["<1100", "1100-1400", "1400-1700", ">1700"])
for alpha in (0.1, 0.2):
    n = len(scores)
    qv = float(np.quantile(scores, min(1.0, np.ceil((n + 1) * (1 - alpha)) / n), method="higher"))
    lo, hi = pred_h * (1 - qv), pred_h * (1 + qv)
    cov = (yh >= lo) & (yh <= hi)
    per_group = pd.Series(cov).groupby(hold[GROUP].to_numpy()).mean()
    unc["levels"][f"{int((1 - alpha) * 100)}%"] = {
        "relative_half_width": qv, "median_half_width_mm": float(np.median(pred_h * qv)),
        "holdout_coverage": float(cov.mean()),
        "coverage_by_od_band": {str(k): round(float(v), 3) for k, v in pd.Series(cov).groupby(bands, observed=True).mean().items()},
        "groups_below_nominal_minus_10pp": int((per_group < (1 - alpha) - 0.10).sum()),
        "n_groups": int(len(per_group)),
    }
lv = unc["levels"]["90%"]
unc["validated"] = bool(abs(lv["holdout_coverage"] - 0.9) <= 0.05)
unc["status"] = ("Empirical coverage within +/-5 pp of nominal 90% on the holdout" if unc["validated"] else
                 "NOT validated: holdout coverage deviates from nominal by >5 pp") + \
                "; per-group coverage varies (within-group residual correlation). API keeps confidence=None."
out["uncertainty"] = unc
json.dump(out, open(REPORTS_DIR / "09_explain_uncertainty.json", "w"), indent=2, default=str)
print(json.dumps({"shap": {k: out["shap"][k] for k in ("additivity_max_abs_error_mm", "top10_mean_abs_mm")},
                  "uncertainty": unc}, indent=1, default=str))
