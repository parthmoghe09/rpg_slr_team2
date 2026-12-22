# Endurance: audit, pre-test availability, targets and EDA

Source: `data/Endurance_Database(Endurance_Data).csv` (read-only). **No `Endurance_Database.xlsx`, no Data_Dictionary sheet and no separate load-stage sheet exist in the project**; the stage information is the Stage 1-10 columns of the CSV and column meanings are inferred. Cleaning reuses the documented rules of `endurance_experiment` (copied): 124 cell changes, 2 tests excluded because Total Duration contradicts their own stage durations by more than 10 h. Hold-out identical to the 2026-11-02 split: True.

## Rows and groups

- 834 tests (one row per test; stages are columns), 275 Sizes; Bias 69, Radial 765 tests.
- Development 671 tests / 220 Sizes; hold-out 161 / 55 Sizes. Grouping by Size keeps repeat tests and design revisions of a size together.

## What is known before the test starts

| field | decision | evidence |
|---|---|---|
| Design, construction, material, geometry, weights, hardness | pre-test (used) | Properties of the tyre as built; do not depend on the test. Measured dimensions/weight/hardness assumed taken on the new tyre (no dictionary to confirm). |
| Rim, Pressure (PSI), Load 100% (kgf) | pre-test (used) | Test set-up; constant per test. |
| Stage 1 Load (kg), Stage 1 Load %, Stage 1 Speed (km/h) | pre-test, verified (used in feature set B) | Every test starts in stage 1, so its set load and speed exist for 834/834 tests whatever the outcome; Stage 1 Load % = Stage 1 Load / Load 100% on 822 rows. This is the only verifiable part of the planned schedule. |
| Stage 1 Duration (hrs) | post-test (excluded) | Cut short when the tyre fails in stage 1 (22 tests stop in stage 1). |
| Stages 2-10 (load, %, speed, duration) | post-test (excluded) | A filled stage reveals that the previous stage was survived; durations add up to Total Duration. The stages a test would have run after it stopped are not recorded, so the planned schedule cannot be reconstructed without inferring it (not allowed). |
| Max Speed (km/h) | post-test (excluded) | Equals the highest recorded stage speed on 834/834 tests; on the same 20-20-20-25-35-45-55-65 ramp (117 tests) it is 55 for tests that stopped in stage 7 and 65 for those that reached stage 8. |
| Stages Recorded, Final Stage Load %/kg, Duration in Last Stage, Total Distance, OD Growth, Test Result | post-test (excluded; some are targets) | Outcomes of the test. |

## The 95-hour rule versus the recorded Test Result

| Test Result | < 95 h | >= 95 h |
|---|---|---|
| FAIL | 71 | 19 |
| PASS | 293 | 449 |
| blank | 2 | 0 |

In the standard 20 km/h protocol (stage 1 at 70-78% load, constant speed):

| Test Result | < 95 h | >= 95 h |
|---|---|---|
| FAIL | 30 | 8 |
| PASS | 130 | 410 |

- 293 tests are recorded PASS but stopped before 95 h. Their stage records show the run ending part-way through a stage without a failure, i.e. the test was terminated, not completed. Under the ground truth (a pass requires 95 h) these are **neither passes nor failures: right-censored**.
- 19 tests failed after 95 h: they met the 95-h criterion.
- Therefore the recorded Test Result is used as what it measures (was a failure observed), and a ground-truth 95-h label is derived only where it is determined: failed before 95 h (1) vs ran at least 95 h (0). Determinable: 539 tests (71 failed before 95 h); 295 are undetermined and excluded from that target, with this reason.

## Censoring structure and survival

![](figures/01_targets_and_survival.png)

Treating a recorded failure as the event and every PASS as censored at its stop time, the Kaplan-Meier estimate (development) of surviving 95 h is 0.89. Total Duration is therefore a mixture of failure times (FAIL) and stop times (PASS: planned end or termination). Only the failure part is a property of the tyre; the stop time depends on the schedule chosen for the test, which is not recorded.

## Target definitions and feasibility

| target | type | rows | note |
|---|---|---|---|
| Total Duration (hrs) | regression (censored mixture) | 834 | 56% of tests end at 95, 150, 87, 75 or 47 h (schedule ends) |
| Time to failure (signed: failure / censored) | survival (XGBoost Cox and AFT) | 834 | 90 observed failures, 742 censored |
| Final Stage Load % | regression | 832 | for PASS tests it is the last stage reached by the schedule; for FAIL tests the failure stage |
| Final Stage Load (kg) | regression | 834 | = Final Stage Load % x rated load: largely tyre scale (see figure) |
| Test Result (recorded) | classification | 832 | 90 FAIL (10.8%); measures 'failure observed', not the 95-h criterion |
| Failed before 95 h (ground-truth label) | classification | 539 | 71 positives; 295 undetermined tests excluded |

![](figures/02_final_stage_load.png)

Strongest |Spearman| between any single pre-test feature (incl. stage-1 settings) and each target (development): Total Duration: 0.297, Final Stage Load %: 0.226, Final Stage Load (kg): 0.965, failed (recorded): 0.299, failed before 95 h: 0.369. Full matrix: `spearman_features_vs_targets.csv`.
