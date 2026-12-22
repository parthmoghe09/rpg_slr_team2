"""Assembles reports/v2/SLR_v2_report.md and feature_dictionary.csv from the stage outputs (aggregate only)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd

from src.slr_v2.data import REPORTS_DIR

R = REPORTS_DIR


def j(name):
    return json.load(open(R / name))


def fmt(x, n=3):
    return "n/a" if x is None or (isinstance(x, float) and x != x) else f"{x:.{n}f}"


# ---------------- feature dictionary ----------------
FD = [
    # name, kind, unit, formula, rationale, availability, sets
    ("outer_dia_(mm)", "raw", "mm", "measured OD (dimension report)", "unloaded size; dominant scale of SLR", "design spec", "F0-F3"),
    ("section_width_(mm)", "raw", "mm", "measured section width", "contact width / stiffness", "design spec", "F0-F3"),
    ("nsd_(mm)", "raw", "mm", "non-skid depth", "tread rubber thickness", "design spec", "F0-F3"),
    ("std._inflation_pressure_(dim._report)_psi", "raw", "psi", "standard inflation pressure", "rated pressure reference", "design spec", "F0-F3"),
    ("tread_width_(mm)", "raw", "mm", "tread width", "footprint width", "design spec", "F0-F3"),
    ("tread_development", "raw", "mm", "tread development (arc length)", "crown geometry", "design spec", "F0-F3"),
    ("shoulder_dia_(mm)", "raw", "mm", "shoulder diameter", "crown/shoulder profile", "design spec", "F0-F3"),
    ("qty_plies", "raw", "count", "number of carcass plies", "carcass stiffness", "design spec", "F0-F3"),
    ("qty_breakers", "raw", "count", "number of breakers", "belt stiffness", "design spec", "F0-F3"),
    ("rim_width", "raw", "in", "rim width", "bead seat geometry", "design spec", "F0-F3"),
    ("rim_height", "raw", "in", "rim diameter code (= nominal rim diameter; 270/95R54 lists 52)", "rim geometry", "design spec", "F0-F3"),
    ("ply_epi_numeric", "derived v1", "ends/in", "first token of ply_epi", "cord density", "design spec", "F0-F3"),
    ("unloaded_radius", "derived v1", "mm", "OD/2", "geometric component of SLR", "design spec", "F0-F3"),
    ("od_section_width_ratio", "derived v1", "-", "OD / section width", "profile proportion", "design spec", "F0-F3"),
    ("tread_width_section_width_ratio", "derived v1", "-", "tread width / section width", "relative tread width", "design spec", "F0-F3"),
    ("shoulder_dia_od_ratio", "derived v1", "-", "shoulder dia / OD", "shoulder drop proxy", "design spec", "F0-F3"),
    ("rim_width_section_width_ratio", "derived v1", "in/mm", "rim width / section width (mixed units, as in v1)", "rim fit", "design spec", "F0-F3"),
    ("rim_height_od_ratio", "derived v1", "in/mm", "rim height / OD (mixed units, as in v1)", "relative rim size", "design spec", "F0-F3"),
    ("tread_development_od_ratio", "derived v1", "-", "tread development / OD", "crown curvature proxy", "design spec", "F0-F3"),
    ("nsd_tread_width_ratio", "derived v1", "-", "NSD / tread width", "tread aspect", "design spec", "F0-F3"),
    ("nsd_section_width_ratio", "derived v1", "-", "NSD / section width", "tread depth vs size", "design spec", "F0-F3"),
    ("nsd_od_ratio", "derived v1", "-", "NSD / OD", "tread depth vs size", "design spec", "F0-F3"),
    ("ply_reinforcement_index", "derived v1", "ends/in", "ply_epi_numeric x qty_plies", "carcass reinforcement", "design spec", "F0-F3"),
    ("breaker_to_ply_ratio", "derived v1", "-", "qty_breakers / qty_plies", "belt vs carcass balance", "design spec", "F0-F3"),
    ("load_percent", "test condition (allowed by existing policy)", "%", "load as % of campaign reference load", "applied load (relative); ambiguous across campaigns", "chosen by engineer", "F0-F3"),
    ("pressure_psi", "test condition (allowed by existing policy)", "psi", "test inflation pressure", "inflation stiffness", "chosen by engineer", "F0-F3"),
    ("tyre_size", "categorical", "code", "size designation one-hot", "identity only; all-zero for unseen sizes", "design spec", "F0 only"),
    ("ply_material", "categorical", "code", "cord material code", "cord type", "design spec", "F0-F3"),
    ("rim_code", "categorical", "code", "rim contour code", "rim type", "design spec", "F0-F3"),
    ("nominal_width_mm", "derived v2", "mm", "parsed from size (e.g. 480/80R38 -> 480)", "nominal width (NaN for 28LR26)", "design spec", "F2-F3"),
    ("aspect_series", "derived v2", "%", "parsed from size (-> 80)", "nominal profile series", "design spec", "F2-F3"),
    ("nominal_rim_dia_in", "derived v2", "in", "parsed from size (-> 38)", "nominal rim diameter", "design spec", "F2-F3"),
    ("flexion_class", "derived v2 categorical", "code", "IF / VF prefix else STD", "IF/VF carry more load at same pressure", "design spec", "F2-F3"),
    ("construction", "derived v2 categorical", "code", "R (radial metric) / LR / UNKNOWN", "construction type", "design spec", "F2-F3"),
    ("rim_dia_mm", "derived v2", "mm", "rim_height x 25.4", "rim diameter in mm", "design spec", "F3"),
    ("section_height_mm", "derived v2", "mm", "H = (OD - rim_dia_mm)/2", "deformable sidewall height; scale of deflection", "design spec", "F3"),
    ("measured_aspect_ratio", "derived v2", "-", "H / section width", "actual profile ratio", "design spec", "F3"),
    ("relative_inflation", "derived v2", "-", "pressure_psi / std inflation pressure", "inflation relative to rated", "chosen by engineer + spec", "F3"),
    ("cord_dtex", "derived v2", "dtex", "parsed from ply_material (1260D/2 -> 1260)", "cord linear density", "design spec", "F3"),
    ("carcass_strength_index", "derived v2", "dtex*ends/in", "dtex x cords x epi x plies", "carcass cord strength proxy", "design spec", "F3"),
]
pd.DataFrame(FD, columns=["feature", "kind", "unit", "formula_or_definition", "rationale", "prediction_time_availability",
                          "feature_sets"]).to_csv(R / "feature_dictionary.csv", index=False)

# ---------------- gather ----------------
r0 = j("00_reproduce.json")
r1 = j("01_additional_params_audit.json")
qa = j("qa_rule.json")
h3 = j("03_holdout_summary.json")
m4 = pd.read_csv(R / "04_feature_matrix.csv")
m5 = pd.read_csv(R / "05_model_matrix.csv")
c6 = pd.read_csv(R / "06_candidates.csv")
s6 = j("06_selection.json")
e7 = j("07_error_decomposition.json")
h8 = j("08_final_holdout.json")
x9 = j("09_explain_uncertainty.json")
ab = pd.read_csv(R / "09_ablation.csv")
i10 = j("10_integration_checks.json")
fa = pd.read_csv(R / "additional_params_field_assessment.csv")

L = []
w = L.append
fin = h8["results"][h8["primary_result"]]
w("# CEAT SLR Prediction v2: Model Improvement & Validation Report\n")
w(f"Finalist: **{s6['finalist']}**. Deployable training variant: **{h8['deploy_training_variant']}**. "
  f"Status: **registered, not served** (Tuned RF remains the active model).\n")
w("## Executive summary\n")
v = h8["verdict"]
w(f"- **Target <1.5% MAPE on the untouched group holdout: {'ACHIEVED' if v['full_holdout_below_target'] else 'NOT achieved'}.** "
  f"Finalist holdout MAPE **{fmt(fin['full']['mape'])}%** (gap {fmt(v['gap_full_pp'], 2)} pp). "
  f"On the consistent-load subset it is {fmt(fin['consistent_load_subset']['mape'])}% (gap {fmt(v['gap_consistent_pp'], 2)} pp).")
hh = h8["head_to_head_vs_baseline_config"][h8["deploy_training_variant"]]
w(f"- Same split, same rows: the Baseline-v1 configuration refit on the v2 training split scores "
  f"{fmt(hh['baseline_config_mape'])}%, so the finalist changes it by **{fmt(hh['delta_pp'], 2)} pp**.")
w(f"- Repeated group-CV of the finalist on the training split: {fmt(e7['finalist_group_cv_fold_mape']['mean'])}% "
  f"± {fmt(e7['finalist_group_cv_fold_mape']['std'])}.")
w("- The legacy Tuned RF result (3.2913%) was measured on a different, previously reused test set, so it is historical context only.\n")

w("## 1. Repository and baseline audit\n")
w(f"- Reproduced on the legacy split: Baseline v1 test MAPE {fmt(r0['baseline_v1_test']['mape'], 4)}% (reported 3.3335) and "
  f"Tuned RF {fmt(r0['tuned_rf_test']['mape'], 4)}% (reported 3.2913). Both are exact.")
w(f"- Baseline v1 5-fold CV reproduces at {fmt(r0['baseline_v1_cv_mape']['mean'])} ± {fmt(r0['baseline_v1_cv_mape']['std'])}, "
  "against the reported 3.31 ± 0.61. The small difference is a CV-procedure detail.")
w(f"- The legacy test MAPE is dominated by two tyres smaller than anything in training (OD 626/637 mm vs a training minimum of {r0['legacy_train_min_od']:.0f} mm). "
  f"Without them it is {fmt(r0['tuned_rf_test_mape_excluding_two_small_od_groups'])}%. That test set was also reused for model selection, so it is no longer untouched.")
w("- The `TYRE` column is a reference label for a tyre with a similar outer diameter, not the measured tyre. Rated load and section width track `TYRE SIZE` "
  "(correlation 0.75 and 0.994) rather than `TYRE` (0.13 and 0.08). The new holdout is therefore cut by connected components of the size–TYRE graph.")
w("- `tyre_size` was one-hot encoded as a feature. For an unseen size that encoding is all zeros. v2 configurations F1–F3 drop it, and it remains the grouping key.")
w("- Project documents (EDA report, SLR_Master_Doc) list Load% and Pressure as excluded inputs, while the shipped models use them. "
  "As instructed, the existing policy that allows `load_percent` and `pressure_psi` was kept. This inconsistency needs an explicit decision.")
w("- Governance risks, reported but not fixed:")
w("  - `/api/datasets` returns raw dataset rows and value distributions to the browser.")
w("  - CORS is `*` with credentials.")
w("  - `catboost_info/` was written into the repo root by earlier runs.")
w("")

w("## 2. New-data quality, join integrity and usable sample\n")
cv_ = r1["coverage"]
w(f"- The workbook has {r1['rows']} rows and **{r1['distinct_sizes']} distinct sizes**. The only key is `TYRE SIZES`, and {r1['keys_with_whitespace']} keys carry stray whitespace. "
  f"There is **no SLR target**, no missing values, and no exact duplicates ({r1['exact_duplicate_rows']}).")
w(f"- {r1['sizes_with_conflicting_records']} sizes each have 2 conflicting records. The main data has exactly {r1['main_specs_per_size_max']} spec per size, "
  "and no column (pattern, hardness) works as a variant identifier. A join on size alone would be 1:many and ambiguous.")
w(f"- Mapping: {r1['mapping']}. Groups touched: {cv_['pct_groups_any_match']}% ({cv_['groups_unique_match']} unique + {cv_['groups_ambiguous']} ambiguous of {cv_['main_groups']}). "
  f"Rows: {cv_['rows_unique_match']} unique + {cv_['rows_ambiguous']} ambiguous of {cv_['main_rows']}.")
w(f"- Internal redundancy: SHOULDER DROP ≈ {r1['shoulder_drop_vs_base_width']['linear_fit'][1]:.2f} + "
  f"{r1['shoulder_drop_vs_base_width']['linear_fit'][0]:.4f} × BASE WIDTH (max residual {r1['shoulder_drop_vs_base_width']['max_abs_residual']:.3f}). It is a design-rule value with no independent information.")
ea = r1["exploratory_association"]
w(f"- *Exploratory only (n={ea['n_sizes']} uniquely matched sizes):* BASE WIDTH correlates with section width at r={ea.get('corr_base_width_section_width', float('nan')):.3f}. "
  f"TREAD ARC RADIUS ≈ {ea['tread_arc_radius_over_od']['min']:.3f}–{ea['tread_arc_radius_over_od']['max']:.3f} × OD (r={ea.get('corr_tread_arc_radius_od', float('nan')):.4f}). "
  "Most of the geometry is therefore already carried by existing features.")
w("- Hardness varies within a size about as much as across sizes, so it is variant-specific.")
w("- PATTERN TYPE is constant per size, but only one size is BLOCK, so there is no learnable contrast.")
w(f"- **Conclusion:** {r1['conclusion']}\n")
w(fa[["parameter", "within_size_variability", "likely_granularity", "prediction_time_availability", "current_decision",
      "evidence_required_for_inclusion"]].to_markdown(index=False))
w("")
w("### Load-reference QA (offline, frozen before modelling)\n")
c = qa["counts"]
w(f"- Rule `{qa['name']}` (sha `{qa['rule_sha256'][:12]}…`): {qa['definition']}")
w(f"- Flagged: **{c['flagged_rows']} rows ({c['flagged_pct']}%) in {c['sizes_with_flagged_rows']} sizes**. Every flagged row is labelled load%=100, "
  f"and most have a force of about 30% of the dominant reference: {c['flagged_ratio_to_dominant_ref_top']}.")
w(f"- {c['sizes_multi_regime']} of {c['sizes_total']} sizes were tested under more than one legitimate reference load. "
  f"{c['unflagged_rows_in_cells_with_multiple_regimes']} unflagged rows sit in (size, load%, pressure) cells that mix references. "
  "That ambiguity is legitimate and is **not** removed by the flag.")
w("- Force is used only here. `qa_*` columns are blocked from every predictor path by `assert_no_forbidden`.\n")

w("## 3. Feature dictionary\n")
w("See `reports/v2/feature_dictionary.csv`, which has 40 entries with definition, unit, formula, rationale and prediction-time availability. "
  "v2 features are computed by `apply_feature_engineering_v2_df` / `engineer_features_v2_for_input` in `src/feature_engineering_pipeline.py`. "
  "The v1 functions are unchanged.\n")
w("Target variants are scored in mm, on the recovered SLR:")
w("- T0 = SLR")
w("- T1 = SLR/R0, with R0 = OD/2")
w("- T2 = (R0 − SLR)/H, with H = (OD − 25.4·rim)/2")
w("")
w("The inverses use only input columns.\n")

w("## 4. Holdout and CV design\n")
w(f"- Split sha `{h3['split_sha256'][:12]}…`, accepted seed {h3['accepted_seed']}, constraint checks {h3['constraint_checks']}. "
  f"Relaxed: {h3['relaxed_constraints'] or 'none'}. No draw placed IF/VF sizes on both sides, so the holdout contains only STD-flexion tyres.")
w(f"- Training split: {h3['train']['rows']} rows, {h3['train']['groups']} sizes, {h3['train']['components']} components, OD {h3['train']['od_range']}.")
w(f"- Holdout: **{h3['holdout']['rows']} rows ({100 * h3['holdout']['row_share']:.1f}%), {h3['holdout']['groups']} sizes, {h3['holdout']['components']} components**, "
  f"OD {h3['holdout']['od_range']}. Consistent-load coverage {h3['holdout']['qa_consistent_coverage_pct']}%; {h3['holdout']['ood_rows']} rows are out of domain ({h3['holdout']['ood_by_feature']}).")
w(f"- {h3['applicability_domain_note']}")
w(f"- {h3['disclosure']}")
w("- CV: GroupKFold(5, shuffle) by tyre_size × seeds {0, 1, 2}, with identical fold indices for every candidate, plus a component-grouped fold set kept for robustness.\n")

w("## 5. Experiment matrix and CV results (training split only)\n")
w("Block A is feature set × target × model with fixed default hyper-parameters. Values are mean ± SD over 15 fold evaluations.\n")
a = m4[m4.block == "A"].copy()
piv = a.assign(cell=a.apply(lambda r: f"{r.mape_mean:.2f}±{r.mape_std:.2f}", axis=1)).pivot_table(
    index=["fs", "target"], columns="model", values="cell", aggfunc="first")
w(piv.to_markdown())
w("")
w("Blocks B–D cover PCA, feature selection and QA training variants:\n")
bd = m4[m4.block != "A"][["config", "mape_mean", "mape_std", "mape_consistent_mean", "group_mape_p90",
                          "n_components_mean"]].sort_values("config").rename(columns={"n_components_mean": "PCA components (mean)"})
bd["PCA components (mean)"] = bd["PCA components (mean)"].map(lambda v: "-" if v != v else f"{v:.1f}")
w(bd.to_markdown(index=False, floatfmt=".3f"))
w("")
w("Stage 5 model screening, top 12, with paired Δ against the Baseline-v1 configuration on identical folds:\n")
w(m5[["config", "mape_mean", "mape_std", "mae_mean", "rmse_mean", "r2_mean", "mape_consistent_mean", "group_mape_p90",
      "vs_baseline_delta_mean", "vs_baseline_delta_std", "vs_baseline_n_better"]].head(12).to_markdown(index=False, floatfmt=".3f"))
w("")
w("Stage 6 covers nested tuning (inner GroupKFold inside every outer fold) and OOF stacking:\n")
w(c6[["candidate", "kind", "mape_mean", "mape_std", "mae_mean", "rmse_mean", "r2_mean", "mape_consistent_mean", "vs_baseline",
      "tied_with_best", "selected"]].to_markdown(index=False, floatfmt=".3f"))
w(f"\nSelection rule, fixed in advance: {s6['rule']}\n")

w("## 6. Ablation (CV, finalist hyper-parameters, paired on identical folds)\n")
w(ab.to_markdown(index=False, floatfmt=".3f"))
w("\nThese are associations measured by CV, not physical causal effects.")
w("- **Post-hoc observation, not acted on:** adding the `tyre_size` one-hot back to F3 lowered CV MAPE by about 0.07 pp (better on 14 of 15 folds). "
  "For unseen sizes this column is all zeros, so the gain probably comes from a regularising effect on the training splits rather than from identity information. "
  "It was found after selection and after the holdout was opened. Validating it needs new independent groups.\n")

w("## 7. Error-source decomposition (training split, before the holdout was opened)\n")
w(f"- Measurement repeatability: within same size/load%/pressure/campaign, MAPE vs the cell median is **{fmt(e7['repeatability']['mape_vs_cell_median'])}%** ({e7['repeatability']['rows']} rows).")
w(f"- Legitimate multi-campaign cells: dispersion {fmt(e7['multi_campaign_cells']['mape_vs_cell_median'])}% ({e7['multi_campaign_cells']['rows']} rows). "
  f"Cells that contain flagged rows: {fmt(e7['cells_containing_flagged_rows']['mape_vs_cell_median'])}%.")
w("- Finalist group-CV MAPE by row category, same model and same folds:")
for k_, v_ in e7["finalist_group_cv_by_category"].items():
    w(f"  - {k_}: {fmt(v_['mape'])}% (n={v_['rows']})")
w(f"- Generalisation: group-CV {fmt(e7['finalist_group_cv_by_category']['all']['mape'])}% against a **leaky** row-level KFold diagnostic "
  f"{fmt(e7['leaky_row_kfold_diagnostic']['mape'])}%. The gap of {fmt(e7['generalisation_gap_pp'], 2)} pp is the cost of unseen sizes.")
w(f"- Error against OD distance to the nearest training size: {e7['error_vs_od_distance_mm']}.")
w(f"- CV OD extrapolation: {e7['cv_od_extrapolation']}. Small-OD groups: {e7['small_od_groups_cv']}.")
q_ = e7["qa_training_variant_cv"]
w(f"- QA training variant: training on all rows gives {fmt(q_['all_rows']['mape'])}% and training on QA-filtered rows gives {fmt(q_['qa_filtered']['mape'])}% "
  f"(paired Δ {fmt(q_['paired_delta_filtered_minus_all']['mean'])} ± {fmt(q_['paired_delta_filtered_minus_all']['std'])}). Selected: **{q_['selected_training_variant']}**.")
w(f"- Caveat: {e7['caveat']}")
if s6["kind"] == "single" and not s6.get("params"):
    w("  (The finalist uses fixed default hyper-parameters, not tuned ones, so the optimism note above does not apply.)")
w("")

w("## 8. Final holdout, opened once\n")
rows = []
for k_, r in h8["results"].items():
    rows.append({"model|training": k_, "MAPE": r["full"]["mape"], "MAE": r["full"]["mae"], "RMSE": r["full"]["rmse"],
                 "R2": r["full"]["r2"], "MAPE consistent": r["consistent_load_subset"]["mape"],
                 "MAPE in-domain": r["in_domain"]["mape"], "MAPE OOD": (r["ood"] or {}).get("mape"),
                 "group MAPE median": r["group"]["group_mape_median"], "group MAPE p90": r["group"]["group_mape_p90"],
                 "group MAPE max": r["group"]["group_mape_max"]})
w(pd.DataFrame(rows).to_markdown(index=False, floatfmt=".3f"))
w(f"\nHoldout rows {h8['holdout']}. {h8['one_time_disclosure']}")
w(f"\nHistorical context, not head-to-head: {h8['historical_context']['note']}\n")

w("## 9. Explainability and uncertainty\n")
sh = x9["shap"]
w(f"- {sh['method']}. Maximum additivity error {sh['additivity_max_abs_error_mm']} mm (tolerance {sh['additivity_tolerance_mm']} mm; {sh['tolerance_note']}).")
w(f"- {sh['base_value_note']}.")
w(f"- Top-10 mean |SHAP| (mm): {sh['top10_mean_abs_mm']}")
w(f"- Binned dependence, mean SHAP in mm: {sh['dependence_binned_mean_mm']}")
w("- Figures are in `reports/v2/figures/`. Individual case studies are in the private folder.")
u = x9["uncertainty"]
w(f"- Uncertainty: {u['method']}")
for lvl, d in u["levels"].items():
    w(f"  - {lvl}: ±{100 * d['relative_half_width']:.2f}% (median ±{d['median_half_width_mm']:.1f} mm). "
      f"Holdout coverage {100 * d['holdout_coverage']:.1f}%; by OD band {d['coverage_by_od_band']}; "
      f"{d['groups_below_nominal_minus_10pp']}/{d['n_groups']} groups fall more than 10 pp below nominal.")
w(f"- Status: **{u['status']}**\n")

w("## 10. Deployment compatibility and leakage audit\n")
p_ = i10["parity"]
w(f"- Parity (batch vs per-record, {p_['rows']} holdout rows):")
w(f"  - max feature difference {p_['max_numeric_feature_diff']}")
w(f"  - categorical mismatches {p_['categorical_mismatches']}")
w(f"  - max prediction difference {p_['max_prediction_diff_mm']} mm")
w(f"  - per-record SHAP additivity {p_['record_shap_additivity_max_err_mm']:.2e} mm")
w(f"- Input columns ({len(i10['leakage_audit']['input_columns'])}): no forbidden names. "
  f"The fitted `feature_names_in_` are also clean; code-scan hits: {i10['leakage_audit']['code_scan_hits_build_model_with_forbidden'] or 'none'}.")
w(f"- Registry: {i10['registry']}. The candidate is `isSelected: false` and `servable: false`.")
_reg = json.load(open(R.parents[1] / "models" / "model_registry.json", encoding="utf-8"))
_leaky = [m["id"] for m in _reg if "force_kgf" in m.get("featureIds", [])]
w("- Existing artifacts:")
w("  - The served Tuned RF, the tuned XGB/CatBoost pipelines and Baseline v1 each take exactly the 29 approved inputs. None of them uses force, deflection or the target.")
w(f"  - **Leak in archived entries:** {', '.join(_leaky)} and `models/slr_stacking_bundle.pkl` use `force_kgf`. "
  "They are not served, but the UI's model list still shows their force-based metrics. Relabelling or removing them is the owner's decision.")
_smoke = [p.name for p in R.glob("12_api_smoke_*.json")]
w(f"- API smoke tests ({', '.join(_smoke)}):")
w("  - `/predict` and `/what-if` match the pre-change snapshot exactly, including SHAP sums.")
w("  - Selecting a bogus id or the candidate returns 400; selecting the served model returns 200.")
w("- UI type-check shows 6 errors, all in components untouched by v2 (Select `onValueChange` typing). The edited `ui/lib/store.ts` has none.")
w("- API changes, all with unchanged response schemas:")
w("  - `/api/models/select` now returns 400 for ids it cannot serve.")
w("  - Metrics in `/predict` and `/telemetry` are read from the registry, and telemetry labels them 'legacy holdout'.")
w("  - The UI reverts an optimistic selection when the backend rejects it.")
w("- The served model is unchanged.\n")

w("## 11. Limitations and prioritised next experiments\n")
w("1. **Record the campaign reference load** (rated load / load index at the test pressure) as a design-time input. "
  "Load% is relative to a reference that differs between campaigns, which leaves irreducible ambiguity under the current force-excluded policy.")
w("2. **Fix or confirm the flagged '100%' rows at the source.** Most of them look like 30% load points.")
w("3. **Supply uniquely keyed additional parameters** (spec or variant id present in both datasets) covering most sizes, or new SLR tests that carry them.")
w(f"4. **Add more small-OD (<750 mm) and IF/VF tyres.** The holdout contains neither. In CV the 2 small-OD groups reach "
  f"{fmt(e7['small_od_groups_cv']['mape_mean'], 2)}% with the T2 target, but that rests on only 2 groups. "
  "The largest CV errors fall 15–30 mm of OD away from the nearest training size, so denser coverage of the size range should help.")
w("5. **Physics-informed baselines** using design-time load capacity, if that becomes available, and monotonic constraints (SLR decreasing in load, increasing in pressure).")
w("6. **Decide explicitly** whether load%/pressure are valid inputs; project documents conflict with the shipped models.")
open(R / "SLR_v2_report.md", "w", encoding="utf-8").write("\n".join(L))
print("wrote", R / "SLR_v2_report.md")
