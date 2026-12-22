# Deflection: data-quality report

- **rows**: 10296
- **columns**: 86
- **duplicate_rows**: 0
- **duplicate_rows_ignoring_row_id**: 1084
- **target**: Deflection (mm)
- **target_missing**: 0
- **group_column**: Size
- **n_groups**: 187

## Target distribution

| stat | value |
|---|---|
| count | 10296.0 |
| mean | 82.5149 |
| std | 43.3013 |
| min | 10.63 |
| 5% | 28.68 |
| 25% | 49.08 |
| 50% | 73.53 |
| 75% | 106.7225 |
| 95% | 168.36 |
| max | 276.04 |

## Rows per group

| stat | value |
|---|---|
| count | 187.0 |
| mean | 55.06 |
| std | 73.86 |
| min | 2.0 |
| 25% | 24.0 |
| 50% | 24.0 |
| 75% | 48.0 |
| max | 701.0 |

## Repeated measures

| item | value |
|---|---|
| physical_tyres (key: size + spec weight + measured OD/width/height/weight) | 1089 |
| load_steps_per_tyre_median | 8.0 |
| load_steps_per_tyre_max | 46 |
| tyre_pressure_sweeps | 1156 |
| distinct_Load_%_steps_top | {60.0: 1194, 100.0: 1185, 80.0: 1138, 120.0: 1087, 150.0: 1062, 200.0: 1012, 40.0: 935, 230.0: 714} |

## Tyre type rows

| item | value |
|---|---|
| Radial | 8186 |
| Bias | 2110 |

## Invalid or suspect values

| check | rows |
|---|---|
| Deflection <= 0 | 0 |
| Force <= 0 | 0 |
| Deflection > Sec. Height | 2 |
| Deflection % > 60 (implausibly large) | 37 |
| S.L.R. != OD/2 - Deflection (> 1 mm) | 73 |
| Force != Load% x Load 100% / 100 (> 1 kgf) | 82 |
| Load % blank (Load 100% also blank on all of them) | 1615 |
| Identity: Radial Stiffness = Force / Deflection (within 1%) | 10290 |
| Identity: Deflection % = Deflection / Sec. Height x 100 (within 0.01) | 10276 |
| Identity: S.L.R. = OD/2 - Deflection (within 1 mm) | 10215 |
| Static Load equals the applied Force | 2460 |
| Static Load equals the maximum Force of its tyre/pressure sweep | 8055 |
| Tyre/pressure sweeps with more than one Static Load value | 917 |
| Sweeps where deflection is not monotonic in force | 285 |

## Text in numeric columns

| column | unparsed_values | examples | action |
|---|---|---|---|
| Tyre Weight D&D Spec. (kg) | 382 | ['Tentative'] | set to NaN + indicator |
| Tyre Weight Plant Spec. (kg) | 24 | ['306..616'] | set to NaN + indicator |
| Qty of Breakers | 397 | ['1890/2-19EPI', '840/2-B34-14EPI'] | set to NaN + indicator |

## Construction dependent missingness

| column | missing | missing_when_U_is_1U_or_2U | rows_with_U_1U_or_2U |
|---|---|---|---|
| Turn-up Height Ply2 Q2 (Layout, mm) | 4198 | 2816 | 6383 |
| Turn-up Height Ply3 Q3 (Layout, mm) | 8042 |  |  |
| Breaker Width #2 (Layout, mm) | 2869 |  |  |
| Breaker Angle (deg) (Spec) | 1061 |  |  |

## Columns with missing values (fraction of rows)

| column | missing |
|---|---|
| CHO/CFO/NRO | 0.929 |
| Ply Rating (num) | 0.782 |
| Turn-up Height Ply3 Q3 (Layout, mm) | 0.781 |
| VF/IF | 0.764 |
| LI 2 | 0.515 |
| SS 2 | 0.515 |
| Rubber Off-Shoulder C6 (Layout, mm) | 0.493 |
| Turn-up Height Ply2 Q2 (Layout, mm) | 0.408 |
| Breaker Width #2 (Layout, mm) | 0.279 |
| Rubber Off-Shoulder C5 (Layout, mm) | 0.250 |
| Cured Mat Under Bead (Layout, mm) | 0.242 |
| Aspect Ratio | 0.204 |
| Weight (kgf) | 0.172 |
| Load 100% (kgf) | 0.170 |
| Load % | 0.157 |
| Qty of Breakers | 0.125 |
| Breaker Cord EPI | 0.122 |
| Breaker Cord Type | 0.119 |
| Breaker Cord (Denier / Steel construction) | 0.119 |
| Flipper Height 1 (Layout, mm) | 0.117 |
| Breaker EPI (Spec) | 0.103 |
| Breaker Angle (deg) (Spec) | 0.103 |
| Breaker Width #1 (Layout, mm) | 0.090 |
| Type (TL/TT) | 0.090 |
| Rubber RCL F1 (Layout, mm) | 0.086 |
| Construction Breaker / Belt (B) | 0.071 |
| Rubber Off-Shoulder C4 (Layout, mm) | 0.042 |
| Rubber Shoulder C1 (Layout, mm) | 0.040 |
| Under Tread Shoulder UT1 (Layout, mm) | 0.040 |
| Tyre Weight Plant Spec. (kg) | 0.031 |
| Rim Code | 0.030 |
| Tyre Weight D&D Spec. (kg) | 0.022 |
| Hardness SW | 0.021 |
| Ply OP EPI (Spec) | 0.021 |
| Chaffer Height 1 (Layout, mm) | 0.021 |
| Turn-up Height Ply1 Q1 (Layout, mm) | 0.015 |
| Under Tread Centre UT (Layout, mm) | 0.015 |
| Ply OP Angle (deg) (Spec) | 0.014 |
| Drum Set | 0.014 |
| Construction Turn-down (D) | 0.012 |
| Tread Compound Code | 0.012 |
| Hardness Tread | 0.011 |
| Carcass Section Width M2 (Layout, mm) | 0.009 |
| Bead Wire Strands (W) | 0.009 |
| Ply OP Cord (Denier) | 0.009 |
| Ply OP Cord EPI | 0.009 |
| Qty of Plies | 0.009 |
| Total Shoulder (Layout, mm) | 0.009 |
| Rubber SW F (Layout, mm) | 0.009 |
| Carcass Centre M (Layout, mm) | 0.009 |
| Carcass Shoulder M1 (Layout, mm) | 0.009 |
| Toe to Toe Width (Layout, mm) | 0.009 |
| Rubber Centre AA (Layout, mm) | 0.009 |
| Construction Turn-up (U) | 0.009 |
| Bead Width BW (Layout, mm) | 0.009 |
| Rubber Off-Shoulder C2 (Layout, mm) | 0.009 |
| Total Centre (Layout, mm) | 0.009 |
| Total SW (Layout, mm) | 0.009 |
| Rubber Off-Shoulder C3 (Layout, mm) | 0.009 |
| Bead Wire Turns (T) | 0.009 |
| Ply OP Cord Denier (num) | 0.009 |
| Ply IP Cord Denier (num) | 0.009 |
| Ply IP Cord EPI | 0.009 |
| Ply IP Angle (deg) (Spec) | 0.009 |
| Ply IP EPI (Spec) | 0.009 |
| Ply IP Cord (Denier) | 0.009 |
| Belt Type | 0.008 |
| TL/TT | 0.007 |
| SS 1 | 0.004 |
| LI 1 | 0.003 |
| Sec. Height (mm) | 0.002 |
| Deflection % | 0.002 |
| Tyre OD (mm) | 0.001 |
| Width (mm) | 0.001 |
| Radial Stiffness (kgf/mm) | 0.000 |

## Notes

- No rows were dropped or edited. Suspect rows are listed above and kept: without a data dictionary or test sheets it cannot be shown that they are errors rather than unusual tests.
- Blanks in layout columns follow construction (e.g. no Ply3 turn-up on 1U-3U tyres). They are kept as missing, with a missing-indicator per column, instead of being imputed as if they had a value.
- Each tyre is measured at ~8 load steps, often at several pressures. All rows of a Size (all its tyres, pressures and load steps) stay on one side of every split.
