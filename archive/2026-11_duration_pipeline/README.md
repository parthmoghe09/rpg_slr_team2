# CEAT endurance: Total Duration prediction experiment

This experiment predicts the Total Duration (hrs) of an endurance test before the test starts. It is a standalone ML experiment: it doesn't touch the application, the API, authentication, the SLR model or the deployment configuration, and the source data is only read.

## Result

**The goal of MAPE < 3 % and R² > 0.95 was not reached, and the evidence says it cannot be reached with the information this dataset holds before a test starts.**

The best defensible model is a mean of three tuned tree ensembles (ExtraTrees, CatBoost, XGBoost).

| Evaluation | MAPE | MAE | RMSE | R² | MedAE |
|---|---|---|---|---|---|
| Group CV, development set (15 splits) | 51.7 % | 21.65 h ± 2.86 | 29.6 h | 0.18 | 14.6 h |
| **Untouched hold-out set (161 tests, 55 Sizes)** | **42.1 %** | **26.27 h** | **36.8 h** | **0.058** | **18.4 h** |
| Hold-out reference: predicting the development median | 43.0 % | 26.58 h | 38.2 h | −0.010 | 18.7 h |

On the hold-out set the model is only about 1 % better than predicting the median (MAE 26.27 h against 26.58 h).

Its predictions stay between roughly 65 and 130 h regardless of the true duration. Hold-out tests under 50 h are over-predicted by 58 h on average, and tests of 140 h or more are under-predicted by 49 h.

## Why the target cannot be predicted from pre-test data

1. **Schedule lengths dominate the target.**
   - 56 % of tests end at exactly 95, 150, 87, 75 or 47 h. These are planned schedule end points, which makes the durations right-censored: a passing test stops when its schedule ends.
   - The planned schedule is not recorded anywhere in the data. Its only traces are the recorded stage columns, which are post-test. So most of the variance in the target is invisible before the test.
2. **Identical inputs give different outcomes.**
   - 145 development tests share an identical specification and test conditions with at least one other test, across 63 specifications. Examples: one specification ran 23, 26, 46, 67 and 74 h; another ran 56, 64, 106 and 111 h.
   - Predicting each of these tests from the mean of its identical-spec siblings gives R² 0.30 and MAPE 43 %.
   - That is a practical ceiling for any pre-test model on such tests, already far from the goal.
3. **Weak associations.** No pre-test feature has |Spearman ρ| above 0.30 with duration, and only 4 of 92 reach 0.2.
4. **Even post-test information gives little.** As a diagnostic only (never a candidate), I added post-test schedule information: stage-1 duration, load and speed, Max Speed, and Test Result. CV R² rose only to 0.25. The real planned schedule (the full stage plan and its stop rule) would be needed, and it isn't in the data.

## What would change the outcome

- **Record the planned schedule for each test:** the stage loads, speeds and durations, and the stop rule.
- **Model time-to-failure with censoring:** use a survival model where PASS tests are censored at their planned end, or predict the stage of failure, instead of regressing raw hours.
- **Get the data dictionary.** It would confirm which fields are measured before the test and how pass/fail is defined.

## Pipeline

Run from this directory, using global Python 3.10 with scikit-learn 1.7.2, xgboost 3.2, lightgbm 4.7, catboost 1.2.10, shap 0.49 and seaborn:

```bash
python run_all.py                     # all steps, about 25 minutes
python run_all.py s04_final_holdout   # resume from a step
```

| Step | Script | What it does | Outputs |
|---|---|---|---|
| 1 | `s01_audit_and_clean.py` | Data audit, documented cleaning, cleaned dataset, fixed group hold-out split | `outputs/01_audit/`, `data_clean/` |
| 2 | `s02_eda.py` | EDA and Pearson/Spearman correlations (development rows only) | `outputs/02_eda/` |
| 3 | `s03_experiments.py` | Iterations 1–6, diagnostics, frozen shortlist | `outputs/03_experiments/` |
| 4 | `s04_final_holdout.py` | Iteration 7: one-time hold-out evaluation, final selection, error analysis, saved model | `outputs/04_final/` |
| 5 | `s05_explain.py` | SHAP: global, local, dependence, plausibility | `outputs/05_explain/` |
| 6 | `s06_feature_table.py` | Feature inclusion/exclusion table, feature-engineering documentation | `outputs/06_features/` |

Shared modules:
- `config.py`: column policy, with a reason for every exclusion.
- `cleaning.py`: the cleaning rules.
- `features.py`: the engineered features.
- `modelling.py`: preprocessing, in-fold selectors, models, tuning spaces, group-aware stacking and the CV harness.
- `report.py`: report and plot helpers.

## Data

- **Source:** `data/Endurance_Database(Endurance_Data).csv`: 834 tests, 129 columns, 275 Sizes.
- **Missing workbook:** there is no `Endurance_Database.xlsx`, no separate load-stage sheet and no Data_Dictionary in the project, so the CSV export is the only source. Units and meanings are taken from the column headers and the data, and the unverifiable ones are recorded as assumptions.

## Cleaning

Every changed cell is logged in [cell_change_log.csv](outputs/01_audit/cell_change_log.csv). The full report is [data_audit_report.md](outputs/01_audit/data_audit_report.md).

- **No row was deleted.** 2 tests are excluded from modelling only, because their Total Duration contradicts their own stage durations by more than 10 h (34 h against 150 h, and 150 h against 84 h).
- **Rim diameter:** corrected on 17 rows where it contradicted the record's own Size designation. For example, a 460/85R38 was listed with a 48 in rim; the designation value of 38 in is used.
- **Physically impossible values were set to NaN, never guessed:**
  - one pressure of 3,373 psi;
  - widths of 3,250 and 4,560 mm (5 rows outside 0.75–1.35 × nominal width);
  - zero weights;
  - one zero hardness.
- **Numbers stored as text:**
  - format-only fixes for "215,70" (decimal comma) and "306..616" (doubled point);
  - other text such as "Tentative" or "Taken from SAP" becomes NaN.
- **Qty of Breakers:** 58 values filled from the construction code (for example 2BRK). Where both are present, the code and the quantity agree on 740 of 744 rows.
- **Breaker cord:** 19 spellings mapped to 9 families. Possible leading-zero variants in Tread Compound Code (for example T0676 vs T676) are reported but not merged.
- **Construction-dependent blanks are not imputed as if a value existed.**
  - Gradient-boosting models receive NaN and learn a separate branch for it.
  - Forests and linear models get median imputation plus an explicit missing-indicator column, fitted inside each fold.
- **Duplicates:** 3 pairs of rows are identical apart from Row ID. They are kept and flagged, since a genuine repeat of a standard 95 h pass would look identical, and they share a Size, so they can't cross a split.
- **Extreme durations** (1.28 h at 170 % load, 290 h at 5 km/h) follow distinct protocols and are kept.

## Leakage control

Full table: [feature_table.md](outputs/06_features/feature_table.md).

- **Excluded as post-test:**
  - every Stage 1–10 column;
  - Stages Recorded, Final Stage Load (% and kg), Duration in Last Stage;
  - Total Distance, OD Growth, Test Result.
- **Max Speed is also excluded, even though the brief lists it as an initial condition.** The data show it is the highest speed among the stages actually run. On the same 20-20-20-25-35-45-55-65 km/h ramp, tests that stopped in stage 7 record 55 km/h and tests that reached stage 8 record 65 km/h, so it encodes how far the test got.
- **Excluded as identifiers or duplicates:** Row ID; Size (the group key, represented instead by its parsed width, aspect ratio and rim diameter); text duplicates of numeric columns; Type (TL/TT); the raw breaker-cord spelling.
- **Used:** 75 eligible pre-test fields plus 17 engineered features, 92 in total. Initial Circumference is kept even though it is redundant (π × OD).
- **Inputs never used:** SLR and Deflection predictions.

## Validation

- **Grouping key: Size.** Every test of a Size stays on one side of every split.
  - Rows with identical pre-test features never appear under two different Sizes.
  - 125 Sizes have only one test.
- **Splits:**

| Partition | Tests | Sizes |
|---|---|---|
| Development | 671 | 220 |
| Hold-out | 161 | 55 |
| Excluded | 2 | – |

- **Hold-out:** `GroupShuffleSplit(test_size=0.2, random_state=42)`, fixed in step 1. EDA, feature engineering, selection and tuning never read it.
- **Model comparison:** repeated `GroupKFold`, 5 folds × 3 shuffled repeats, giving 15 identical splits for every candidate. Fold sizes are in `outputs/03_experiments/cv_splits.json`.
- **In-fold fitting:** preprocessing, feature selection, target transforms and the stacking meta-learner are all refit inside each training fold. The stacking model builds its own group-based inner folds.
- **Tuning:** nested `RandomizedSearchCV`: 30 draws, inner `GroupKFold(3)`, scored on 5 outer folds.
- **Shortlist:** the 3 candidates with the lowest CV MAE were frozen in `shortlist.json` before the hold-out was read.
- **Final selection rule:** lowest hold-out MAE. Candidates within 2 % of the best count as tied, and ties go to the lower CV standard deviation, then to the simpler model.
- **Hold-out scoring count: 2.** The second run only added the median reference row; the candidate numbers reproduced exactly.
- **Evidence of memorisation:** random-row KFold gives MAE 19.3 h and R² 0.32 for the same model, against 21.8 h and 0.15 with group KFold. A random split would overstate how well the model works on unseen designs.

## Iterations

All figures are development-set CV. The full log is [experiment_log.md](outputs/03_experiments/experiment_log.md).

| Iteration | Finding |
|---|---|
| 1. Baseline | Median: MAE 22.40 h, R² −0.01. ExtraTrees on raw values: 21.91 h, R² 0.15. Ridge: 24.8 h. |
| 2. Cleaning | No measurable change in accuracy (ExtraTrees 21.94 h, LightGBM 23.04 against 22.88 raw). Cleaning fixes real errors but doesn't create signal. |
| 3. Features | Engineered features gave a small gain (21.86 against 21.94 h). Of the in-fold selectors (correlation top-25, collinearity filter, importance top-25, SHAP top-25), only the collinearity filter helped ExtraTrees (21.78 h), and on average none beat using all features. The log target lowered MAPE to about 49 % and ExtraTrees MAE slightly (21.74 h), but raised LightGBM MAE (23.53 h). On average it didn't lower MAE, so it isn't used. |
| 4. Model families | ExtraTrees 21.86, CatBoost 22.17, Random forest and XGBoost 22.47, LightGBM 22.84, HistGradientBoosting 23.01, ElasticNet 23.40, Ridge 24.41, Linear regression 29.60 h (R² −1.43). |
| 5. Tuning | Nested MAE: ExtraTrees 21.63, CatBoost 22.13, XGBoost 22.09 h. Tuning gave no gain. |
| 6. Ensembles | Mean ensemble 21.65 h (R² 0.18). Group stacking 21.47 h (MAPE 49.9 %). Both are within one standard deviation of the single models. |
| 7. Hold-out | See the Result section. All three shortlisted models are within 0.2 h MAE of each other. |

## Explainability

Full report: [shap_report.md](outputs/05_explain/shap_report.md).

- The SHAP values are exact (additivity error 5e-5 h) and contributions are in hours.
- **Top drivers:**
  - load per envelope (rated load ÷ width × OD);
  - Tread Compound Code;
  - chaffer height;
  - VF/IF;
  - measured weight;
  - load index 2;
  - bead wires per load;
  - load per weight.
- **Physical plausibility:**
  - Higher rated load relative to size or weight gives shorter predicted duration.
  - More bead wire per kgf of load gives longer predicted duration.
  - Both are plausible, but only bead wires per load was stated as an expectation in advance.
- **Product-line proxies:** Tread Compound Code and VF/IF (74 % blank) most likely identify product lines and their usual test protocols rather than physical causes. Missing-value indicators carry 5 % of the attribution.
- **Effect size:** the largest average contribution of any single feature is only about 2 h, against errors of more than 26 h, so these explanations describe a weak model and shouldn't be read as engineering guidance.

## Final model

- **Files:**
  - `outputs/04_final/final_model.joblib`: the mean ensemble, fitted on the development Sizes.
  - `outputs/04_final/final_model_metadata.json`: features, specification, hyperparameters, split counts, metrics, package versions.
- **Using it:**
  - Input is a DataFrame produced by `cleaning.clean()` and `features.add_engineered()`, with the listed features.
  - Prediction cost is under 1 ms per test.
- **Not ready for use as a duration predictor.** It is saved as the experiment's documented outcome.
