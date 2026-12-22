# Deflection and Endurance prediction models

These are standalone ML experiments. They are not connected to the app, the API, the model registry or the SLR model, and they change none of them. The source CSVs are only read.

```bash
python deflection_endurance/train_deflection.py   # ~70 s
python deflection_endurance/train_endurance.py    # ~50 s
```

- **Environment:** Python 3.10, scikit-learn 1.7.2, xgboost 3.2, shap 0.49, pandas, matplotlib. The exact versions are recorded in each `metadata.json`.
- **Reproducibility:** the seed is 42 everywhere, so a rerun reproduces every number below.

## Results

| Target | Selected model | Hold-out MAE | RMSE | R² | MAPE | Best baseline (CV MAE) | Status |
|---|---|---|---|---|---|---|---|
| **Deflection (mm)** | Hist gradient boosting | **6.19 mm** | 8.86 mm | **0.964** | 6.7 % | ridge, 15.31 mm | Trained; artifact saved |
| **Total Duration (hrs)** | Extra trees (best of a weak field) | 26.0 h | 36.5 h | 0.07 | 40.7 % | mean, 22.43 h | **Not reliable**; no artifact |
| Final Stage Load % (optional) | XGBoost | 11.1 pts | 14.8 pts | 0.23 | 8.7 % | median per stage-1 load step, 12.82 | Trained; weak, exploratory |
| Pass/Fail at 95 h (optional) | – | – | – | – | – | – | **Not trained**: the label cannot be verified |

Group cross-validation, mean ± std over 5 folds:

- **Deflection:** MAE 5.11 ± 0.60 mm, R² 0.968 ± 0.008.
- **Total Duration:** MAE 21.75 ± 3.74 h. This is only 3 % better than predicting the mean.
- **Final Stage Load %:** MAE 10.56 ± 0.60, R² 0.38. This is 18 % better than the schedule-only baseline in CV. On the hold-out set the gain is small: 11.1 against 11.9.

## Method (both tasks)

- **Groups:** `Size`. Every row of a Size goes to one side of each split. That covers all its tyres, pressures, load steps and repeated tests, so no tyre or design appears in both train and test.
  - **Hold-out:** `GroupShuffleSplit`, 20 % of Sizes, seed 42.
  - **Cross-validation:** `GroupKFold(5, shuffle=True, random_state=42)`, run within the training Sizes only.
  - **Per-run details:** row, group and fold counts are in each `metadata.json` under `split`.
- **Preprocessing:** a scikit-learn `Pipeline` that is refit inside every fold.
  - **Numeric columns:** median imputation plus a missing-indicator for each column, so a blank that depends on construction stays visible to the model.
  - **Categorical columns:** ordinal codes with an explicit MISSING level.
  - **Ridge baseline:** standardised numerics and one-hot categoricals.
  - **Text in numeric columns:** for example `Tentative`, or cord specifications entered in `Qty of Breakers`. These become NaN plus a flag; no value is invented.
- **Candidates:**
  - Baselines: the mean, ridge, and (for endurance) the median per stage-1 load step.
  - Tree models: random forest, extra trees, histogram gradient boosting, XGBoost.
  - Hyperparameters are fixed and conservative, and there is no tuning against the hold-out set.
  - The model with the lowest group-CV MAE is selected, refit on the training Sizes, and scored once on the hold-out set.
- **Reliability rule:** a model is saved only if all three hold:
  1. A non-baseline model wins CV.
  2. Its CV MAE is at least 10 % below the best baseline's.
  3. Its hold-out R² is above 0.
- **Explainability:** mean |SHAP| (TreeSHAP) on hold-out rows. Each value column and its missing-indicator are counted together as one feature.
  - For XGBoost, SHAP values come from xgboost's own `pred_contribs`, which is the same exact algorithm, because shap 0.49 cannot read xgboost 3.x models.
  - Impurity importances are saved as well.

## Deflection: key decisions

- **Data:** 10,296 rows, about 1,089 physical tyres, about 8 load steps each, 187 Sizes. No rows were dropped.
- **Excluded columns** (full table in [features.md](outputs/deflection/features.md)):
  - `S.L.R.`: forbidden, and equal to OD/2 − Deflection on 10,215 of 10,296 rows.
  - `Radial Stiffness`: Force ÷ Deflection.
  - `Deflection %`: Deflection ÷ Section Height.
  - `Static Load`: it is not the applied force and varies within a sweep. It equals the sweep's maximum force on 8,055 rows, so it encodes the sweep's other load steps. Its meaning cannot be verified.
  - `Row ID`, `Size` (the group key), and text duplicates of the cord-denier columns.
- **Included columns:**
  - The test settings Force, Pressure, Load % and Load 100%.
  - All design and specification columns.
  - Measured tyre dimensions and weight, assumed to be measured before the test.
- **Drivers:** SHAP is dominated by Force and Pressure, followed by Load %, then construction.
- **Residuals** (in the hold-out slices and `holdout_error_by_group.csv`):
  - Errors grow with load: MAE is 10.6 mm above 150 % load, against 4.4 mm at or below 80 %.
  - Errors are larger at low pressure (≤ 25 psi).
  - Hold-out deflection is under-predicted on average by about 2.6 mm overall and 5.4 mm on bias tyres.
- **Suspect rows were kept but flagged** in [data_quality.md](outputs/deflection/data_quality.md):
  - 37 rows with Deflection % above 60.
  - 73 rows where the S.L.R. identity breaks.
  - 285 sweeps (of 1,156) where deflection is not monotonic in force.

## Endurance: key decisions

- **Data:** 834 tests in 275 Sizes, already one row per test. Stages 1–10 are columns, and no test is split across rows.
- **Stage columns:** they record the stages that were actually run, not a planned schedule. On 780 of 834 tests the stage durations add up to Total Duration. The last filled stage is the final stage on 833 of 834 tests.
  - Every column for stages 2–10 is therefore post-test: whether one is filled reveals survival.
  - Stage 1 Duration is also post-test, because it is cut short when a tyre fails in stage 1.
  - Only Stage 1 Load (kg), Stage 1 Load % and Stage 1 Speed are used. They are set before the test starts.
  - Also excluded: Stages Recorded, Max Speed (the maximum of the recorded stage speeds), the final-stage fields, Total Distance, OD Growth and Test Result. Initial Circumference is excluded as a duplicate (π × OD).
- **Why Total Duration cannot be predicted reliably:**
  - The target is right-censored. A PASS test stops at its planned end, and the planned schedule is not in the data.
  - So most of the duration variance is schedule length: 243 tests stop at exactly 95 h, and others run 84 h or 150 h in stage 1 alone. That length cannot be known from pre-test design fields.
  - The best model is only 3 % better than predicting the mean.
  - A suitable approach would be a survival or time-to-failure model with the planned schedule as an input, but that schedule would have to be supplied.
- **Final Stage Load %:** the schedule-only baseline already explains part of it. The design fields add a CV gain, but the hold-out gain is small. Treat this model as exploratory.
  - Two invalid labels were removed for this target only: one blank and one value of 0.
  - It has the same censoring caveat as Total Duration.
- **Pass/Fail at 95 h:**
  - Test Result disagrees with a 95 h threshold on 312 of 832 labelled tests: 293 PASS tests ran under 95 h and 19 FAIL tests ran 95 h or longer. Test Result is therefore not a 95-hour label.
  - A label derived as "duration ≥ 95 h" would mostly encode schedule length.
  - There are only 90 FAIL tests, spread over 40 Sizes.
  - Details are in [pass_fail_95h_assessment.json](outputs/endurance/pass_fail_95h_assessment.json).
- **Data quality** (in [data_quality.md](outputs/endurance/data_quality.md)):
  - 34 tests have more than 10 stages, so their stage columns are truncated.
  - 3 rows are identical apart from Row ID. They share a Size, so they cannot leak across a split.

## Outputs

```
outputs/deflection/                     outputs/endurance/
  data_quality.md|json                    data_quality.md|json, features.md|csv
  features.md|csv                         pass_fail_95h_assessment.json, summary.json
  model_comparison.md|csv, cv_folds.csv   total_duration/          (no model.joblib: not reliable)
  metadata.json                           final_stage_load_pct/    (model.joblib)
  model.joblib                              same files as deflection/
  holdout_predictions.csv, holdout_error_by_group.csv
  feature_importance_shap.csv, feature_importance_model.csv
  plots/actual_vs_predicted.png, residuals.png, shap_importance.png
```

- `model.joblib` is a complete `sklearn.pipeline.Pipeline` (preprocessing plus estimator) fitted on the training Sizes.
- To use it:
  1. Load it with `joblib.load`.
  2. Pass it a DataFrame with the columns listed in `metadata.json` (`features_numeric` + `features_categorical`).
  3. Parse text-typed numerics exactly as the training script does, and create its two derived flags.

## Assumptions and limitations

- **Assumptions:** there is no data dictionary, so these cannot be verified:
  - Measured weight, OD, width, section height and hardness are taken before the test.
  - Force (deflection) and stage-1 load and speed (endurance) are set test conditions.
  - Size identifies a design family.
- **Generalisation:** grouping by Size is strict. The metrics estimate performance on **new Sizes**; performance on new tyres of a Size already seen would likely be better.
- **Endurance sample size:** the endurance hold-out set has 55 Sizes and 153–161 tests, so its metrics have wide uncertainty. The CV standard deviations show the spread.
- **MAPE:**
  - Deflection: valid, since all values are above 0.
  - Total Duration: technically valid, but inflated by very short tests (minimum 1.28 h), so read MAE first.
