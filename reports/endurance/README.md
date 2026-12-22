# Endurance predictor v2: Total Duration (hrs) and Final Stage Load (kg)

Data: `data/Endurance_Model_Clean_Database(Test_Level).csv` (813 tests, read-only). Final Stage Load (kg) is not in that file; it is joined from `data/Endurance_Database(Endurance_Data).csv` by Row ID (= the clean file's H-#### number; Size 100%, OD 100% and hours 100% identical). The 8 'New product tests' have no final-load value and are used as a demonstration set.

Validation: Size-grouped hold-out (163 tests, 54 Sizes, scored once) and GroupKFold(5) x 3 by Size on the 642 development tests (214 Sizes). Inputs: the design, as-tested and test-condition columns of the clean file, the planned `Protocol Family`, and 8 engineered ratios. Blanks are allowed (boosted trees route them natively; other models impute inside the pipeline).

## Total Duration (hrs)

**Selected: Extra Trees** (lowest CV MAE; within 2% the simpler model wins).

| | MAE | RMSE | R² | MAPE % | MAE on recorded failures |
|---|---|---|---|---|---|
| Hold-out, selected model | 17.07 | 23.48 | 0.384 | 25.0 | 29.57 |
| Hold-out, Baseline: median per protocol family | 19.47 | 30.75 | -0.057 | 25.3 | 44.04 |

Hold-out MAE by protocol family:

| protocol | tests | MAE | mean actual |
|---|---|---|---|
| A: Load step-up at 20 km/h | 114 | 17.74 | 103.34 |
| B: Speed step-up at ~135% load | 31 | 8.79 | 80.83 |
| C: Cyclic 120% load, 10/30 km/h | 13 | 20.59 | 73.91 |
| D: Other / non-standard | 5 | 43.85 | 26.17 |

Derived 95-hour decision on the hold-out (predicted >= 95 h = PASS): {"tests": 163, "observed >=95 & predicted PASS": 71, "observed >=95 & predicted FAIL": 20, "observed <95 & predicted FAIL": 60, "observed <95 & predicted PASS": 12, "recorded failures predicted FAIL": "21/22"}

Cross-validated comparison (development set):

| model | CV MAE | ± | CV R² | ± | MAE on failures | tuning |
|---|---|---|---|---|---|---|
| Extra Trees | 22.40 | 2.94 | 0.178 | 0.118 | 29.28 | fixed |
| Baseline: median per protocol family | 22.56 | 2.76 | -0.041 | 0.157 | 32.18 | fixed |
| Extra Trees [tuned] | 23.12 | 3.28 | 0.136 | 0.137 | 29.89 | nested |
| CatBoost | 23.54 | 2.25 | 0.142 | 0.108 | 32.61 | fixed |
| Random Forest | 23.62 | 2.51 | 0.134 | 0.079 | 31.59 | fixed |
| XGBoost | 23.92 | 2.37 | 0.119 | 0.111 | 32.59 | fixed |
| Random Forest [tuned] | 24.11 | 2.45 | 0.104 | 0.071 | 32.30 | nested |
| LightGBM | 24.17 | 2.43 | 0.123 | 0.090 | 32.69 | fixed |
| Baseline: overall median | 24.57 | 2.42 | -0.012 | 0.012 | 34.30 | fixed |
| Ridge | 25.52 | 2.23 | 0.042 | 0.098 | 31.77 | fixed |

Top drivers (mean |contribution|, final model): Protocol Family (10.3), VF/IF (2.87), Chaffer Height 1 (Layout, mm) (1.08), SS 1 (1.06), FE Load per Footprint (0.946), Breaker Cord Type (0.852), Pressure (PSI) (0.818), FE Load per Pressure (0.755), Rim Code (0.719), Qty of Breakers (0.684)

![](outputs/holdout_duration.png)

## Final Stage Load (kg)

**Selected: Random Forest (ratio to rated load)** (lowest CV MAE; within 2% the simpler model wins).

| | MAE | RMSE | R² | MAPE % | MAE on recorded failures |
|---|---|---|---|---|---|
| Hold-out, selected model | 322.26 | 466.52 | 0.984 | 5.0 | 555.39 |
| Hold-out, Baseline: rated load x median ratio per protocol | 303.64 | 539.22 | 0.979 | 4.8 | 189.68 |

Hold-out MAE by protocol family:

| protocol | tests | MAE | mean actual |
|---|---|---|---|
| A: Load step-up at 20 km/h | 114 | 371.1 | 6280.51 |
| B: Speed step-up at ~135% load | 31 | 38.35 | 5626.77 |
| C: Cyclic 120% load, 10/30 km/h | 13 | 316.87 | 11100.0 |
| D: Other / non-standard | 5 | 982.95 | 11100.0 |

Cross-validated comparison (development set):

| model | CV MAE | ± | CV R² | ± | MAE on failures | tuning |
|---|---|---|---|---|---|---|
| Random Forest (ratio to rated load) | 478.41 | 74.08 | 0.946 | 0.020 | 566.52 | fixed |
| Random Forest (ratio to rated load) [tuned] | 480.00 | 81.33 | 0.944 | 0.024 | 579.54 | nested |
| CatBoost (ratio to rated load) | 481.14 | 84.57 | 0.942 | 0.030 | 566.34 | fixed |
| XGBoost (ratio to rated load) [tuned] | 482.81 | 83.60 | 0.944 | 0.024 | 610.80 | nested |
| XGBoost (ratio to rated load) | 482.91 | 76.28 | 0.945 | 0.021 | 595.51 | fixed |
| LightGBM (ratio to rated load) | 504.90 | 96.23 | 0.937 | 0.033 | 673.42 | fixed |
| Extra Trees (ratio to rated load) | 506.63 | 100.70 | 0.929 | 0.042 | 538.06 | fixed |
| Ridge (ratio to rated load) | 538.58 | 105.64 | 0.921 | 0.070 | 622.65 | fixed |
| Baseline: rated load x median ratio per protocol | 570.60 | 140.27 | 0.862 | 0.091 | 694.59 | fixed |
| CatBoost (direct kg) | 604.64 | 101.39 | 0.912 | 0.039 | 696.49 | fixed |
| Ridge (direct kg) | 630.38 | 105.06 | 0.874 | 0.125 | 671.91 | fixed |
| LightGBM (direct kg) | 634.56 | 133.62 | 0.893 | 0.070 | 753.16 | fixed |
| XGBoost (direct kg) | 652.21 | 138.62 | 0.877 | 0.079 | 747.31 | fixed |
| Extra Trees (direct kg) | 666.53 | 120.25 | 0.888 | 0.062 | 737.80 | fixed |
| Random Forest (direct kg) | 682.02 | 140.00 | 0.872 | 0.087 | 748.04 | fixed |
| Baseline: rated load x median ratio | 683.28 | 148.45 | 0.869 | 0.092 | 588.71 | fixed |

Top drivers (mean |contribution|, final model): Protocol Family (0.0778), Pressure (PSI) (0.0176), FE Load per Pressure (0.00982), Cured Mat Under Bead (Layout, mm) (0.00813), FE Load per Footprint (0.00581), SS 1 (0.00389), Rubber RCL F1 (Layout, mm) (0.00344), Hardness Tread (0.00314), FE Carcass Strength per Load (0.00301), Tyre OD (mm) (0.00296)

![](outputs/holdout_final_load.png)

## New product tests (demonstration)

| Test ID | Size | Protocol | Observed h | Result | Predicted h | Predicted load kg | Predicted load % | Derived |
|---|---|---|---|---|---|---|---|---|
| N-573-652 | 710/50R30.5 | A | 95.0 | PASS | 81.24 | 10246 | 136.6 | FAIL |
| N-574-649 | 480/80R50 | A | 95.0 | PASS | 90.83 | 9963 | 140.3 | FAIL |
| N-575-650 | 620/70R42 | A | 95.0 | PASS | 99.1 | 8839 | 136.0 | PASS |
| N-578-651 | 270/95R54 | A | 95.0 | PASS | 91.62 | 4741 | 141.5 | FAIL |
| N-587-413 | 280/85R24 | A | 95.0 | PASS | 101.68 | 1717 | 141.3 | PASS |
| N-588-408 | 380/80R38 | A | 95.0 | PASS | 86.17 | 7617 | 139.8 | FAIL |
| N-589-654 | 425/75R20 | A | 95.0 | PASS | 89.41 | 6238 | 138.6 | FAIL |
| N-591-412 | 380/85R28 | A | 95.0 | PASS | 101.17 | 3070 | 149.0 | PASS |

## Use

```bash
python predictor.py input.csv predictions.csv
```

Input: rows with the clean file's columns (any subset of design parameters may be blank). Output: predicted total duration (h), final stage load (kg and % of rated load), and PASS/FAIL derived as predicted duration >= 95 h.

## Limitations

- Total Duration mixes failure times with planned stop times. `Protocol Family` is the only planned-schedule input in the clean file; the planned length within a family (e.g. 95 h vs 150 h in family A) is not recorded, so part of the duration variance cannot be explained by any pre-test input.
- PASS tests stopped before their planned end are treated as observed durations (no stop reason is recorded).
- Final Stage Load is mostly the rated load times the schedule step reached; the model's gain over the rated-load baseline is reported above.
- Final models are refitted on all 805 historical tests after the hold-out was scored once.
## How to read the results

**Total Duration (hrs)**
- **Model vs baseline:** the model (Extra Trees) only modestly beats the "median hours for the planned protocol family" baseline.
  - Cross-validation: MAE 22.4 vs 22.6 h; RMSE 31.8 vs 35.7 h; R² 0.18 vs −0.04.
  - Hold-out: MAE 17.1 vs 19.5 h; R² 0.38 vs −0.06; MAE on recorded failures 29.6 vs 44.0 h.
- **Main driver:** Protocol Family. Within family A (load step-up at 20 km/h), the planned length (95 h or 150 h) is not in the data, so much of the duration variance cannot be predicted before the test.
- **Derived PASS/FAIL (predicted ≥ 95 h) on the hold-out:**
  - Recorded failures: 21 of 22 flagged FAIL.
  - Tests that reached 95 h: 71 of 91 predicted PASS; 20 wrongly predicted FAIL.
- **Why some passes are called FAIL:** the regression predicts an average, which for many sound tyres falls a little under 95 h. All 8 new product tests (November 2026) passed 95 h, yet 5 are predicted at 81–91 h (FAIL). Treat a predicted duration between about 80 and 95 h as uncertain, not as a failure.

**Final Stage Load (kg)**
- **How it's modelled:** as a ratio to rated load (Load 100%), then multiplied back to kg. This is clearly better than predicting kg directly (cross-validation MAE 478 vs 605–682 kg).
- **Against the best baseline** (rated load × median ratio for the protocol):
  - Cross-validation: MAE 478 vs 571 kg; R² 0.946 vs 0.862.
  - Hold-out: MAE 322 vs 304 kg; RMSE 467 vs 539 kg; R² 0.984 vs 0.979.
- **What that means:** most of the final load is set by the rated load and the protocol's load steps. The design inputs mainly help to avoid large errors (lower RMSE), rather than improving the typical error.
