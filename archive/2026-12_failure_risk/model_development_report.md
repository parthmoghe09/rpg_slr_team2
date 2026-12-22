# CEAT Deflection and Endurance model development (2026-12-01)

This is a standalone ML experiment.

- **What it changes:** nothing outside this directory. The finalised SLR model, the application, the API and the UI were not modified, retrained or evaluated.
- **Prior work:** the earlier experiments in `deflection_endurance/` (2026-10-26) and `endurance_experiment/` (2026-11-02) are preserved unchanged.
- **Source data:** read-only.

## Data sources: workbooks unavailable

`Deflection_Database.xlsx` and `Endurance_Database.xlsx` do not exist on this machine, so neither do their Data_Dictionary sheets or the endurance load-stage sheet. With your agreement, the work uses the two CSV exports in `data/`. As a result:

- **Column roles, units and fill rates are inferred**, not taken from a dictionary. See `deflection/outputs/01_audit_eda/data_dictionary_inferred.csv` and the endurance availability table, both marked unverified.
- **The endurance stage information is the Stage 1–10 columns.** These record the stages actually run, not the planned schedule.
  - Only stage 1's set load and speed can be verified as pre-test.
  - No planned schedule was inferred or invented.

## Summary

| Model | Target | Final model | Untouched hold-out | Generalises to unseen Sizes? |
|---|---|---|---|---|
| **Deflection** | Deflection (mm) | Mean of CatBoost + tuned ExtraTrees, on physics features | **MAE 5.06 mm, RMSE 7.18 mm, R² 0.976, MAPE 5.6 %, MedAE 3.55 mm** (2,096 rows, 38 Sizes) | **Yes.** Cross-validation MAE 4.05 ± 0.58 mm. Predicted curves are monotone in force on 100 % of hold-out sweeps. |
| Endurance | Total Duration (hrs) | None (not reliable) | Best model MAE 25.5 h, R² 0.11, against the median at 26.6 h | No. The target mostly measures the unrecorded schedule. |
| Endurance | Final Stage Load % | None (fails the rule) | R² 0.61, MAE 11.5 (baseline 15.9), but CV R² only 0.38 and CV skill 17 % | Unstable. |
| Endurance | Final Stage Load (kg) | None (no skill) | R² 0.71, but worse than rated load × median ratio (MAE 989 vs 941 kg) | No. The R² is tyre size. |
| **Endurance** | **Failure observed (recorded Test Result)** | XGBoost, design + stage-1 settings | **ROC-AUC 0.80 (95 % CI 0.67–0.93)**, PR-AUC 0.37 against 0.075 prevalence. Caught 6 of 12 failures, with 14 false alarms. | **Partly.** Passes the pre-registered rule; wide uncertainty; weaker across test campaigns. |
| **Endurance** | **Failed before 95 h (ground-truth label)** | ExtraTrees (balanced), design + stage-1 settings | **ROC-AUC 0.82 (CI 0.63–0.95)**, PR-AUC 0.47 against 0.085. Caught 4 of 9 failures, with 6 false alarms. | **Partly**, as above. |
| **Endurance** | **Time to failure (censored)** | XGBoost AFT (logistic), design + stage-1 settings | **C-index 0.79 (CI 0.60–0.92)**. Its P(fail before 95 h) gives AUC 0.78 on the 95 h label. | **Partly**, as above. |

## Deflection

Scripts: `deflection/d1_audit_eda.py`, `d2_screen.py`, `d3_tune_final.py`. Reports: `deflection/outputs/*/`.

**What the data showed**
- **Structure:**
  - 10,296 rows are load steps from 1,173 sweeps (one tyre at one pressure).
  - There are 1,089 physical tyres, 372 design specifications and 187 Sizes.
  - A sweep usually runs 40–230 % of rated load in 8 steps. Some sweeps repeat each step (repeated measurements).
  - Most tyres were tested at a single pressure; other pressures use sister tyres of the same Size.
- **Load-step relationship:** within every sweep, deflection = a·Force^b.
  - Median per-sweep R² is 0.9994, and no point lies more than 12 % off its own curve. The data are clean.
  - The exponent b is about 0.83 (Bias 0.78, Radial 0.84). What changes between tyres is mainly the curve level a.
- **Bias vs Radial:** 2,110 Bias rows cover only 15 Sizes. Bias tyres run at lower pressure and deflect less relative to section height.
- **Leakage:**
  - S.L.R. = OD/2 − deflection (10,215 rows), Radial Stiffness = Force ÷ deflection (10,290) and Deflection % = deflection ÷ section height (10,276), so all three are excluded.
  - Static Load is excluded: it equals the sweep's maximum force on 8,073 rows, so it encodes the other load steps.
- **Cleaning:** 5 rows at 1 psi became blank, never guessed; rim diameters contradicting the Size designation were corrected; numbers stored as text were parsed.
  - Construction-dependent blanks (an absent ply or breaker) stay blank. Boosting models learn a separate branch for them; other models get an explicit missing indicator, fitted inside each fold.

**Why this approach** (5-fold CV grouped by Size, development set)

| Formulation / algorithm | CV MAE (mm) | CV R² |
|---|---|---|
| Mean baseline | 33.54 | −0.01 |
| Physics log-linear ridge (ln deflection on ln force, ln pressure, geometry, design) | 8.31 | 0.891 |
| LightGBM, base features only | 5.84 | 0.961 |
| LightGBM + physics features (mm / log target) | 4.37 / 4.36 | 0.973 |
| Deflection ÷ section-height target | 5.21 | 0.951 |
| Two-stage curve-parameter model (predicts each sweep's power law) | 5.53 | 0.963 |
| CatBoost / ExtraTrees / XGBoost / HistGB / RF (mm) | 4.15 / 4.29 / 4.30 / 4.41 / 4.43 | 0.974–0.976 |
| LightGBM with monotone constraints | 4.44 | 0.972 |
| Separate Bias and Radial models (CatBoost) | 4.65 (Bias 9.8) | 0.968 |

- **Physics features gave the gain:** the Rhyne-type load-to-inflation term (force ÷ (pressure × √(width × OD))), force ÷ pressure, log force and section ratio cut error by 25 %.
- **Rejected alternatives:** the curve-parameter model, the ratio target, separate Bias/Radial models and residual boosting on a ridge baseline were all tested and lost.
  - Separate models hurt Bias: with 15 Sizes, Bias benefits from pooling.
- **Tuning:** nested, 12–15 random draws with inner group folds. It improved ExtraTrees (4.29 → 4.24 mm) but not CatBoost, which kept its defaults.
- **Final selection:** the shortlist was frozen before the hold-out was read. The mean ensemble was selected because it is within 2 % of the best hold-out MAE (CatBoost 4.98 mm) and has the lowest CV spread.

**Hold-out errors**
- **By tyre type:** Radial MAE 4.55 mm (MAPE 5.3 %); Bias 6.86 mm (MAPE 6.9 %).
- **By load:** errors grow with load: 3.1 mm at 60 % or below, 8.3 mm above 150 %. Above 150 % load the model under-predicts by 5.4 mm on average.
- **By Size:** the Bias size 23.1-30 is under-predicted by 7.6 mm.
- **Seen vs unseen Size:** for a new tyre of an already-tested Size, expect better accuracy (CV MAE 2.6 mm when grouping by tyre instead of Size).
- **Hold-out reuse:** the same hold-out was used on 2026-10-26 (MAE 6.19 mm then). This run scored it twice; the second scoring reproduced identical numbers after a crash in the post-scoring check.

**Artifacts:** `deflection/outputs/03_final/final_model.joblib` and `final_model_metadata.json`, which records features, specification, parameters, metrics and versions. Prediction takes about 0.04 ms per row.

## Endurance

Scripts: `endurance/e1_audit_eda.py`, `e2_experiments.py`, `e2b_diagnostics.py`, `e3_holdout_final.py`, `e4_uncertainty.py`.

**What the data showed**
- **Structure:** 834 tests in 275 Sizes, one row per test. The cleaning and hold-out split are identical to 2026-11-02: 671 development tests in 220 Sizes, 161 hold-out tests in 55 Sizes, and 2 tests excluded because their total contradicts their own stage durations.
- **Pre-test information:**
  - Available: design, construction, geometry, rim, pressure, rated load, and the stage-1 set load and speed.
  - Post-test: stage 1 duration (cut short by failures), stages 2–10, Max Speed (it is the top recorded stage speed, which depends on how far the test got), and all outcome columns.
- **The 95 h ground truth vs the recorded result:**
  - 293 tests are recorded PASS but stopped before 95 h without failing; they were terminated.
  - 19 tests failed after 95 h, so they met the criterion.
  - The recorded result is therefore treated as "failure observed". A ground-truth label "failed before 95 h" is derived where it is determined: 539 tests, 71 positives. The 293 undetermined tests are excluded from that target, and the survival model treats them as censored.
- **Duration is a schedule artefact:** 56 % of tests end at 95, 150, 87, 75 or 47 h. Durations are a mix of failure times and planned stop times, and the plan isn't recorded.
- **Survival:** Kaplan–Meier estimates that 89 % of tyres survive 95 h.

**Why this approach**
- **Formulations compared:** each target was framed as what it is: regression (duration, final load), classification (recorded failure, failed before 95 h), and censored survival (XGBoost Cox and AFT) for time to failure.
- **Feature sets:** A (design) and B (A plus the verified stage-1 settings).
- **Validation and tuning:** 15 group-CV splits, nested tuning, and decision thresholds chosen on out-of-fold predictions.
- **Rules registered before the hold-out:**
  - Regression: at least 20 % better than the best baseline in CV and on hold-out, and hold-out R² ≥ 0.5.
  - Classification: ROC-AUC ≥ 0.75 in CV and on hold-out, and PR-AUC ≥ 2 × prevalence.
  - Survival: C-index ≥ 0.70 in CV and on hold-out.

**Diagnostics** (development set; they don't change the shortlist)

| Recorded failure, ROC-AUC | Grouped by Size | Holding out a contiguous row block (campaign proxy) |
|---|---|---|
| Stage-1 settings only (protocol) | 0.84 | 0.80 |
| Design only | 0.79 | 0.72 ± 0.26 |
| Both (selected) | 0.90 | 0.80 ± 0.31 |

- **Protocol drives much of the signal.** Tests starting at 80–100 % load fail 46 times out of 67.
- **Failures cluster in parts of the file.** The failure rate is 0–48 % across tenths of the file, which suggests test campaigns. The design signal transfers less reliably to an unseen campaign.

**Top SHAP drivers:** stage-1 load %, load per envelope (rated load ÷ width × OD), hardness, bead wires per load, and breaker and belt parameters. The protocol and load-intensity directions are physically plausible.

**Artifacts:** `endurance/outputs/03_holdout/model_{test_result_recorded, fail_before_95h, time_to_failure}.joblib`, each with metadata and SHAP. No artifact is saved for the three targets that failed their rule.

## Limitations

- **No Data_Dictionary:** roles, units and the pre-test status of measured fields are inferred, and measured dimensions are assumed to be taken before testing.
- **No planned endurance schedule:** this blocks duration and final-load prediction. A recorded plan per test (stage loads, durations, speeds and stop rule) is the single most valuable addition.
- **Few failures:** the endurance hold-out has only 9–12 failures, so its intervals are wide.
- **No campaign or date column:** generalisation across test campaigns can't be checked properly. Row order was the only proxy.
- **Bias deflection:** only 15 Sizes, and 3 in the hold-out, so its accuracy is less certain than Radial's.
- **Reused hold-outs:** both hold-outs were used in earlier experiments for evaluation only, never for selection; this is recorded above.

## Reproduce

Run from `model_development/`. Uses global Python 3.10 (scikit-learn 1.7.2, xgboost 3.2, lightgbm 4.7, catboost 1.2.10, shap 0.49) and 8 threads.

```bash
cd deflection && python d1_audit_eda.py && python d2_screen.py && python d3_tune_final.py
cd ../endurance && python e1_audit_eda.py && python e2_experiments.py && python e2b_diagnostics.py && python e3_holdout_final.py && python e4_uncertainty.py
```

**Run time:** the deflection screen and tuning take about 45 minutes, endurance about 15. `d3_tune_final.py` reuses `outputs/03_final/tuning_summary.csv` if it exists; delete that file to re-run the search.
