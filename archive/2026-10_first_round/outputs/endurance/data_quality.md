# Endurance: data-quality report

- **rows**: 834
- **columns**: 129
- **duplicate_rows**: 0
- **duplicate_rows_ignoring_row_id**: 3
- **target**: Total Duration (hrs)
- **target_missing**: 0
- **group_column**: Size
- **n_groups**: 275

## Target distribution

| stat | value |
|---|---|
| count | 834.0 |
| mean | 94.2818 |
| std | 34.2678 |
| min | 1.28 |
| 5% | 34.79 |
| 25% | 78.485 |
| 50% | 95.0 |
| 75% | 99.0825 |
| 95% | 150.0 |
| max | 290.0 |

## Rows per group

| stat | value |
|---|---|
| count | 275.0 |
| mean | 3.03 |
| std | 3.96 |
| min | 1.0 |
| 25% | 1.0 |
| 50% | 2.0 |
| 75% | 3.0 |
| max | 34.0 |

## Test level structure

| check | rows | of |
|---|---|---|
| One row per test (no duplicate rows) | 834 | 834 |
| Stage durations sum to Total Duration (within 0.05 h) | 780 | 834 |
| Last filled stage duration = Duration in Last Stage (within 0.05 h) | 787 | 833 |
| Last filled stage load = Final Stage Load (kg) | 833 | 834 |
| Max Speed = highest recorded stage speed | 834 | 834 |
| Stages Recorded = number of filled stage columns | 800 | 834 |
| Tests with more than 10 stages (stage columns truncated at 10) | 34 | 834 |
| Initial Circumference = pi x Tyre OD (within 1 mm) | 832 | 834 |
| Stage 1 Load % = Stage 1 Load / Load 100% x 100 (within 0.1) | 822 | 834 |

## Invalid or suspect values

| check | rows |
|---|---|
| Total Duration <= 0 | 0 |
| Total Duration exactly 95 h | 243 |
| Final Stage Load % = 0 | 1 |
| Final Stage Load % blank | 1 |
| Test Result blank | 2 |

## Test result vs 95h threshold

| Test Result | Total < 95 h | Total >= 95 h |
|---|---|---|
| FAIL | 71 | 19 |
| PASS | 293 | 449 |
| blank | 2 | 0 |

## Stage1 duration and speed by result top8

| stage1 | FAIL | PASS | blank |
|---|---|---|---|
| 7.0 h @ 20 km/h | 36 | 685 | 2 |
| 2.0 h @ 20 km/h | 48 | 21 | 0 |
| 84.0 h @ 20 km/h | 0 | 7 | 0 |
| 150.0 h @ 20 km/h | 0 | 5 | 0 |
| 4.0 h @ 20 km/h | 0 | 4 | 0 |
| 24.0 h @ 20 km/h | 0 | 3 | 0 |
| 129.36 h @ 20 km/h | 0 | 2 | 0 |
| 7.0 h @ 30 km/h | 2 | 0 | 0 |

## Test result counts

| item | value |
|---|---|
| PASS | 742 |
| FAIL | 90 |
| nan | 2 |

## Text in numeric columns

| column | unparsed_values | examples | action |
|---|---|---|---|
| Tyre Weight D&D Spec. (kg) | 24 | ['215,70', 'Proto Spec.', 'Tentative'] | set to NaN + indicator |
| Tyre Weight Plant Spec. (kg) | 6 | ['306..616', 'Pilot Run spec. not available .', 'Taken from SAP'] | set to NaN + indicator |
| Qty of Breakers | 7 | ['1890/2-19EPI', '840/2-B34-14EPI'] | set to NaN + indicator |
| Rubber Off-Shoulder C2 (Layout, mm) | 1 | ['1/2"'] | set to NaN + indicator |
| Rubber Off-Shoulder C4 (Layout, mm) | 1 | ['1/2"'] | set to NaN + indicator |

## Columns with missing values (fraction of rows)

| column | missing |
|---|---|
| Stage 10 Load % | 0.959 |
| Stage 10 Speed (km/h) | 0.959 |
| Stage 10 Duration (hrs) | 0.959 |
| Stage 10 Load (kg) | 0.959 |
| Stage 9 Load % | 0.957 |
| Stage 9 Speed (km/h) | 0.957 |
| Stage 9 Duration (hrs) | 0.957 |
| Stage 9 Load (kg) | 0.957 |
| CHO/CFO/NRO | 0.908 |
| Ply Rating (num) | 0.900 |
| Stage 8 Load (kg) | 0.833 |
| Stage 8 Duration (hrs) | 0.833 |
| Stage 8 Speed (km/h) | 0.833 |
| Stage 8 Load % | 0.833 |
| Stage 7 Duration (hrs) | 0.803 |
| Stage 7 Load (kg) | 0.803 |
| Stage 7 Load % | 0.803 |
| Stage 7 Speed (km/h) | 0.803 |
| Turn-up Height Ply3 Q3 (Layout, mm) | 0.788 |
| Stage 6 Duration (hrs) | 0.765 |
| Stage 6 Speed (km/h) | 0.765 |
| Stage 6 Load % | 0.765 |
| Stage 6 Load (kg) | 0.765 |
| VF/IF | 0.751 |
| Rubber Off-Shoulder C6 (Layout, mm) | 0.541 |
| LI 2 | 0.498 |
| SS 2 | 0.498 |
| Turn-up Height Ply2 Q2 (Layout, mm) | 0.422 |
| OD Growth (%) | 0.379 |
| Rubber Off-Shoulder C5 (Layout, mm) | 0.282 |
| Stage 5 Load (kg) | 0.193 |
| Stage 5 Load % | 0.193 |
| Stage 5 Speed (km/h) | 0.193 |
| Stage 5 Duration (hrs) | 0.193 |
| Breaker Width #2 (Layout, mm) | 0.189 |
| Flipper Height 1 (Layout, mm) | 0.188 |
| Weight (kgf) | 0.177 |
| Cured Mat Under Bead (Layout, mm) | 0.164 |
| Qty of Breakers | 0.100 |
| Stage 4 Speed (km/h) | 0.093 |
| Stage 4 Duration (hrs) | 0.093 |
| Stage 4 Load % | 0.093 |
| Stage 4 Load (kg) | 0.093 |
| Hardness SW | 0.084 |
| Hardness Tread | 0.084 |
| Aspect Ratio | 0.075 |
| Breaker Cord EPI | 0.075 |
| Breaker Angle (deg) (Spec) | 0.072 |
| Breaker EPI (Spec) | 0.072 |
| Breaker Cord Type | 0.071 |
| Breaker Cord (Denier / Steel construction) | 0.071 |
| Rubber RCL F1 (Layout, mm) | 0.070 |
| Breaker Width #1 (Layout, mm) | 0.058 |
| Type (TL/TT) | 0.055 |
| Rubber Off-Shoulder C4 (Layout, mm) | 0.053 |
| Under Tread Shoulder UT1 (Layout, mm) | 0.048 |
| Tyre Weight D&D Spec. (kg) | 0.043 |
| Rubber Shoulder C1 (Layout, mm) | 0.042 |
| Ply OP EPI (Spec) | 0.041 |
| Tyre Weight Plant Spec. (kg) | 0.041 |
| Chaffer Height 1 (Layout, mm) | 0.040 |
| Ply OP Angle (deg) (Spec) | 0.038 |
| Construction Breaker / Belt (B) | 0.038 |
| Turn-up Height Ply1 Q1 (Layout, mm) | 0.037 |
| Ply IP EPI (Spec) | 0.037 |
| Ply IP Angle (deg) (Spec) | 0.037 |
| Rim Code | 0.036 |
| Drum Set | 0.032 |
| Tread Compound Code | 0.032 |
| Stage 3 Speed (km/h) | 0.031 |
| Stage 3 Duration (hrs) | 0.031 |
| Stage 3 Load (kg) | 0.031 |
| Stage 3 Load % | 0.031 |
| Under Tread Centre UT (Layout, mm) | 0.030 |
| Construction Turn-down (D) | 0.029 |
| Ply OP Cord Denier (num) | 0.028 |
| Ply OP Cord EPI | 0.028 |
| Ply OP Cord (Denier) | 0.028 |
| Carcass Section Width M2 (Layout, mm) | 0.026 |
| Total Shoulder (Layout, mm) | 0.026 |
| Rubber SW F (Layout, mm) | 0.026 |
| Carcass Shoulder M1 (Layout, mm) | 0.026 |
| Carcass Centre M (Layout, mm) | 0.026 |
| Bead Width BW (Layout, mm) | 0.026 |
| Rubber Off-Shoulder C3 (Layout, mm) | 0.026 |
| Construction Turn-up (U) | 0.026 |
| Toe to Toe Width (Layout, mm) | 0.026 |
| Rubber Centre AA (Layout, mm) | 0.026 |
| Total Centre (Layout, mm) | 0.026 |
| Total SW (Layout, mm) | 0.026 |
| Rubber Off-Shoulder C2 (Layout, mm) | 0.026 |
| Ply IP Cord EPI | 0.026 |
| Ply IP Cord (Denier) | 0.026 |
| Stage 2 Speed (km/h) | 0.026 |
| Stage 2 Load % | 0.026 |
| Stage 2 Load (kg) | 0.026 |
| Qty of Plies | 0.026 |
| Bead Wire Strands (W) | 0.026 |
| Bead Wire Turns (T) | 0.026 |
| Ply IP Cord Denier (num) | 0.026 |
| Stage 2 Duration (hrs) | 0.026 |
| Belt Type | 0.008 |
| SS 1 | 0.004 |
| LI 1 | 0.004 |
| Test Result | 0.002 |
| Duration in Last Stage (hrs) | 0.001 |
| Final Stage Load % | 0.001 |

## Notes

- The file is already test-level: one row per endurance test, with its stages spread across the Stage 1-10 columns. No reshaping was needed and no test is split across rows.
- The stage columns record the stages that were run, not a planned schedule: their durations add up to Total Duration and the last filled stage is the final stage. Only stage 1's load and speed are set before the test starts, so they are the only stage fields used.
- Right-censoring: a PASS test stops at its planned end, so its Total Duration is the schedule length, not a time to failure. The target therefore mixes schedule length (unknown before the test) with failure time.
- No rows were dropped or edited for the primary target.
