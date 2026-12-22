# Deflection: data audit, dictionary interpretation and EDA

Source: `data/Deflection_Database(Deflection_Data).csv` (read-only). **No `Deflection_Database.xlsx` and no Data_Dictionary sheet exist in the project**; the dictionary below is inferred from headers and values and is unverified.

## Rows, tests and groups

- 10296 rows = load steps. 1173 load sweeps (one tyre at one pressure, consecutive rows), 1089 physical tyres, 361 distinct design specifications, 187 Sizes. Tyre types: {'Radial': 8186, 'Bias': 2110} rows; Bias covers 15 Sizes, Radial 172.
- Steps per sweep: median 8 (usual sequence 40-60-80-100-120-150-200-230% of rated load); max 46 (sweeps that repeat every step, i.e. repeated measurements).
- Pressures per physical tyre: mean 1.06; most tyres were tested at one pressure and different pressures use different tyres of the same Size.
- Design specifications never span two Sizes; 78 Sizes contain more than one specification (revisions).
- Exact duplicate rows: 0; repeated force values inside a sweep: 2043 (duplicate readings).

## Load-step relationship (key finding)

Within every sweep, deflection follows a power law in force, deflection = a x Force^b: median per-sweep R2 (log space) 0.9995; 99% of sweeps above 0.99; no point deviates from its own sweep's curve by more than 12%. Exponent b: median 0.834 (Bias 0.783, Radial 0.839), IQR 0.795-0.868. The response to load is therefore smooth, monotone and almost scale-free: what varies between tyres is the curve's level (a) and, less, its shape (b). This motivates log-space and curve-parameter formulations, tested in step 2.

![](figures/02_sweep_power_law.png)

![](figures/03_example_sweeps.png)

![](figures/01_target_and_load_response.png)

## Bias vs Radial

| Tyre Type | rows | sizes | sweeps | deflection_median | pressure_median | deflection/SecH median | exponent b median |
|---|---|---|---|---|---|---|---|
| Bias | 2110 | 15 | 193 | 69.135 | 28.000 | 0.174 | 0.783 |
| Radial | 8186 | 172 | 980 | 74.765 | 39.000 | 0.216 | 0.839 |

Bias tyres run at lower pressure, deflect relatively less per section height and have a lower exponent (stiffer progression). With only 15 Bias Sizes, Bias-specific generalisation is measured on few groups.

## Target distribution

| count | mean | std | min | 1% | 5% | 50% | 95% | 99% | max |
|---|---|---|---|---|---|---|---|---|---|
| 10296.000 | 82.510 | 43.300 | 10.630 | 19.930 | 28.680 | 73.530 | 168.360 | 207.640 | 276.040 |

Skewness 0.93; range spans 10.6-276.0 mm across tyres from 9.5-20 to 1050/50R32, so absolute errors scale with tyre size; relative metrics (MAPE) are meaningful (no zero deflections).

## Leakage audit

| column | identity | rows matching | decision |
|---|---|---|---|
| S.L.R. (mm) | OD/2 - Deflection (within 1 mm) | 10215 | excluded (forbidden, target-derived) |
| Radial Stiffness (kgf/mm) | Force / Deflection (within 1%) | 10290 | excluded (target-derived) |
| Deflection % | Deflection / Sec. Height x 100 (within 0.01) | 10276 | excluded (target-derived) |
| Static Load (kgf) | equals the maximum force of its sweep | 8073 | excluded: not the applied force, varies within a sweep, encodes the other load steps |
| Load % | Force / Load 100% x 100 (within 1 kgf) | 8469 | kept: a test setting, not target-derived |

## Missing values and structural absence

| field | blank | blank where component absent | rule | blank, absence not explained by construction |
|---|---|---|---|---|
| Turn-up Height Ply2 Q2 | 4198 | 2267.000 | fewer than 2 turn-up plies (construction code U) | 1931.000 |
| Turn-up Height Ply3 Q3 | 8042 | 6383.000 | fewer than 3 turn-up plies | 1659.000 |
| Breaker Width #2 | 2869 | 1168.000 | 0 or 1 breaker | 1701.000 |
| Breaker Angle / EPI / cord | 1061 | 176.000 | no breaker | 885.000 |
| VF/IF, CHO/CFO/NRO, Ply Rating | 7866 |  | product-line designations, filled only for some lines | 7866.000 |

Blanks that coincide with an absent component (e.g. no third turn-up ply) are structural. They stay NaN: gradient-boosting models route them to their own branch; models that need complete inputs get median + an explicit missing-indicator fitted inside each training fold. Nothing is imputed as if the component existed.

![](figures/05_missing_heatmap.png)

## Correlations

Row-level correlations are dominated by force (load step). One row per sweep at 100% load isolates what drives the tyre's stiffness level:

![](figures/04_sweep_level_correlations.png)

| index | Spearman with deflection/SecH at 100% load |
|---|---|
| Breaker Angle (deg) (Spec) | -0.342 |
| Ply IP Angle (deg) (Spec) | 0.322 |
| Ply OP Angle (deg) (Spec) | 0.315 |
| Flipper Height 1 (Layout, mm) | 0.308 |
| Load 100% (kgf) | 0.299 |
| Chaffer Height 1 (Layout, mm) | 0.298 |
| Under Tread Shoulder UT1 (Layout, mm) | 0.295 |
| LI 1 | 0.290 |
| Qty of Breakers | 0.285 |
| Pressure (PSI) | -0.285 |
| Rim Diameter (in) | 0.271 |
| Tyre Weight D&D Spec. (kg) | 0.237 |
| Hardness SW | -0.231 |
| Tyre Weight Plant Spec. (kg) | 0.224 |
| Nominal Section Width (mm) | 0.216 |

## Cleaning

| step | column | rows |
|---|---|---|
| parse numbers stored as text | Tyre Weight D&D Spec. (kg) | 382 |
| parse numbers stored as text | Tyre Weight Plant Spec. (kg) | 24 |
| parse numbers stored as text | Qty of Breakers | 397 |
| breaker count from construction code | Qty of Breakers | 951 |
| rim diameter contradicts the Size designation: Size value used | Rim Diameter (in) | 56 |
| pressure < 5 psi is physically impossible under load -> NaN | Pressure (PSI) | 5 |

1815 cell changes, each logged in `cell_change_log.csv`. No row is removed.

## Dictionary interpretation (inferred)

| column | inferred role | unit (from header) | dtype | fill rate | distinct values | examples |
|---|---|---|---|---|---|---|
| Row ID | identifier |  | int64 | 1.000 | 10296 | 1, 2, 3, 4 |
| Tyre Type | tyre specification |  | object | 1.000 | 2 | Bias, Radial |
| Size | tyre specification |  | object | 1.000 | 187 | 20.8-38, 16.9-28, 12.4-24, 14.9-28 |
| VF/IF | tyre specification |  | object | 0.236 | 2 | IF, VF |
| CHO/CFO/NRO | tyre specification |  | object | 0.071 | 3 | CHO, NRO, CFO |
| Nominal Section Width (mm) | tyre specification | mm | float64 | 1.000 | 45 | 528.3, 429.3, 315.0, 378.5 |
| Aspect Ratio | tyre specification |  | float64 | 0.796 | 13 | 45.0, 85.0, 65.0, 60.0 |
| LI 1 | tyre specification |  | float64 | 0.997 | 87 | 152.0, 159.0, 143.0, 121.0 |
| SS 1 | tyre specification |  | object | 0.997 | 5 | A6, A8, D, B |
| LI 2 | tyre specification |  | float64 | 0.485 | 70 | 148.0, 155.0, 139.0, 130.0 |
| SS 2 | tyre specification |  | object | 0.485 | 4 | A8, A6, B, D |
| Ply Rating (num) | tyre specification |  | float64 | 0.218 | 8 | 10.0, 14.0, 12.0, 8.0 |
| TL/TT | tyre specification |  | object | 0.993 | 2 | TT, TL |
| Belt Type | tyre specification |  | object | 0.992 | 2 | FB, SB |
| Tyre Weight D&D Spec. (kg) | tyre specification | kg | object | 0.978 | 302 | 154.78, 158.28, 184.37, 88.36 |
| Tyre Weight Plant Spec. (kg) | tyre specification | kg | object | 0.969 | 327 | 159.282, 164.177, 182.05, 83.587 |
| Drum Set | tyre specification |  | float64 | 0.986 | 138 | 1150.0, 1145.0, 930.0, 850.0 |
| Construction Turn-up (U) | tyre specification |  | object | 0.990 | 7 | 3U, 4U, 2U, 1U |
| Construction Turn-down (D) | tyre specification |  | object | 0.988 | 3 | 1D, 2D, 4D |
| Construction Breaker / Belt (B) | tyre specification |  | object | 0.929 | 16 | 1BRK, 0B, 2B, 1B |
| Bead Width BW (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 131 | 27.7, 37.7, 25.2, 19.7 |
| Toe to Toe Width (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 222 | 1088.0, 1079.0, 867.0, 637.0 |
| Under Tread Centre UT (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.985 | 28 | 10.0, 6.5, 6.0, 8.0 |
| Under Tread Shoulder UT1 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.960 | 109 | 11.0, 9.0, 7.0, 63.5 |
| Rubber Centre AA (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 138 | 52.3, 48.6, 41.8, 51.0 |
| Rubber Shoulder C1 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.960 | 171 | 73.0, 65.0, 52.1, 62.0 |
| Rubber Off-Shoulder C2 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 197 | 56.0, 46.9, 34.2, 43.7 |
| Rubber Off-Shoulder C3 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 189 | 40.0, 31.0, 19.5, 27.8 |
| Rubber Off-Shoulder C4 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.958 | 173 | 29.0, 18.2, 9.5, 16.5 |
| Rubber Off-Shoulder C5 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.750 | 139 | 19.0, 9.2, 8.4, 21.5 |
| Rubber Off-Shoulder C6 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.507 | 80 | 15.0, 5.1, 8.4, 15.4 |
| Rubber RCL F1 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.914 | 72 | 7.5, 5.0, 7.0, 11.0 |
| Rubber SW F (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 22 | 4.5, 3.5, 5.0, 9.5 |
| Carcass Centre M (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 82 | 5.8, 6.2, 5.6, 5.0 |
| Carcass Shoulder M1 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 59 | 5.8, 6.2, 4.6, 4.1 |
| Carcass Section Width M2 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 58 | 5.8, 6.2, 4.6, 4.2 |
| Total Centre (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 219 | 58.1, 58.5, 54.2, 46.8 |
| Total Shoulder (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 221 | 78.8, 79.2, 69.6, 56.2 |
| Total SW (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.990 | 98 | 10.3, 10.7, 8.1, 7.7 |
| Breaker Width #1 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.910 | 98 | 420.0, 340.0, 223.0, 360.0 |
| Breaker Width #2 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.721 | 89 | 220.0, 300.0, 345.0, 475.0 |
| Cured Mat Under Bead (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.758 | 65 | 6.1, 5.1, 9.7, 9.6 |
| Turn-up Height Ply1 Q1 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.985 | 63 | 150.0, 112.0, 80.0, 102.0 |
| Turn-up Height Ply2 Q2 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.592 | 49 | 130.0, 144.0, 44.0, 154.0 |
| Turn-up Height Ply3 Q3 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.219 | 26 | 110.0, 124.0, 134.0, 133.0 |
| Flipper Height 1 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.883 | 32 | 50.0, 44.0, 39.0, 40.0 |
| Chaffer Height 1 (Layout, mm) | construction layout dimension | Layout, mm | float64 | 0.979 | 26 | 45.0, 31.0, 29.0, 39.0 |
| Ply IP Angle (deg) (Spec) | material / construction specification | deg | float64 | 0.990 | 16 | 42.0, 40.0, 38.0, 46.0 |
| Ply IP EPI (Spec) | material / construction specification |  | float64 | 0.990 | 11 | 22.0, 15.0, 20.0, 21.0 |
| Ply OP Angle (deg) (Spec) | material / construction specification | deg | float64 | 0.986 | 17 | 42.0, 40.0, 38.0, 46.0 |
| Ply OP EPI (Spec) | material / construction specification |  | float64 | 0.979 | 11 | 22.0, 15.0, 20.0, 21.0 |
| Breaker Angle (deg) (Spec) | material / construction specification | deg | float64 | 0.897 | 15 | 38.0, 45.0, 67.0, 42.0 |
| Breaker EPI (Spec) | material / construction specification |  | float64 | 0.897 | 19 | 18.0, 20.0, 21.0, 22.0 |
| Ply IP Cord (Denier) | material / construction specification |  | object | 0.990 | 5 | 1260/2, 1890/2, 1680/2, 2835/2 |
| Ply IP Cord EPI | material / construction specification |  | float64 | 0.990 | 5 | 28.0, 24.0, 25.0, 22.0 |
| Ply OP Cord (Denier) | material / construction specification |  | object | 0.990 | 5 | 1260/2, 1890/2, 1680/2, 2835/2 |
| Ply OP Cord EPI | material / construction specification |  | float64 | 0.990 | 5 | 28.0, 24.0, 25.0, 19.0 |
| Qty of Plies | material / construction specification |  | float64 | 0.990 | 6 | 4.0, 6.0, 5.0, 3.0 |
| Breaker Cord Type | material / construction specification |  | object | 0.881 | 2 | Textile, Steel |
| Breaker Cord (Denier / Steel construction) | material / construction specification |  | object | 0.881 | 16 | 1260/2, 1890/2, 840/2, 5X0.38 HI |
| Breaker Cord EPI | material / construction specification |  | float64 | 0.878 | 5 | 24.0, 14.0, 19.0, 13.0 |
| Qty of Breakers | material / construction specification |  | object | 0.875 | 10 | 1, 0, 2, 840/2-B34-14EPI |
| Bead Wire Strands (W) | material / construction specification |  | float64 | 0.990 | 12 | 8.0, 10.0, 7.0, 9.0 |
| Bead Wire Turns (T) | material / construction specification |  | float64 | 0.990 | 11 | 8.0, 9.0, 10.0, 6.0 |
| Tread Compound Code | material / construction specification |  | object | 0.988 | 16 | T416, T2356, TU49, TU39 |
| Ply IP Cord Denier (num) | material / construction specification |  | float64 | 0.990 | 5 | 1260.0, 1890.0, 1680.0, 2835.0 |
| Ply OP Cord Denier (num) | material / construction specification |  | float64 | 0.990 | 5 | 1260.0, 1890.0, 1680.0, 2835.0 |
| Type (TL/TT) | tyre specification |  | object | 0.910 | 2 | TT, TL |
| Weight (kgf) | measured tyre property (assumed pre-test) | kgf | float64 | 0.828 | 241 | 158.0, 165.9, 186.0, 83.5 |
| Tyre OD (mm) | measured tyre property (assumed pre-test) | mm | float64 | 0.999 | 603 | 1830.0, 1832.0, 1834.0, 1851.0 |
| Width (mm) | measured tyre property (assumed pre-test) | mm | float64 | 0.999 | 468 | 536.0, 538.0, 540.0, 527.0 |
| Sec. Height (mm) | measured tyre property (assumed pre-test) | mm | float64 | 0.998 | 754 | 432.4, 433.4, 434.4, 442.9 |
| Hardness Tread | measured tyre property (assumed pre-test) |  | float64 | 0.989 | 12 | 63.0, 64.0, 65.0, 62.0 |
| Hardness SW | measured tyre property (assumed pre-test) |  | float64 | 0.979 | 14 | 53.0, 54.0, 55.0, 58.0 |
| Rim Code | rim |  | object | 0.970 | 11 | TW, W, DW, AG |
| Rim Width (in) | rim | in | float64 | 1.000 | 24 | 18.0, 15.0, 10.0, 12.0 |
| Rim Diameter (in) | rim | in | float64 | 1.000 | 26 | 38.0, 28.0, 24.0, 30.0 |
| Pressure (PSI) | test condition | PSI | int64 | 1.000 | 66 | 16, 22, 28, 12 |
| Load 100% (kgf) | test condition | kgf | float64 | 0.831 | 83 | 3550.0, 4375.0, 2725.0, 1450.0 |
| Static Load (kgf) | test condition | kgf | float64 | 1.000 | 290 | 2130.0, 7100.0, 5325.0, 8165.0 |
| Load % | test condition | % | float64 | 0.843 | 114 | 40.0, 60.0, 80.0, 100.0 |
| Force (kgf) | test condition | kgf | float64 | 1.000 | 523 | 1420.0, 2130.0, 2840.0, 3550.0 |
| Deflection (mm) | target | mm | float64 | 1.000 | 6715 | 44.3, 59.52, 59.53, 73.09 |
| S.L.R. (mm) | response (forbidden: = OD/2 - deflection) | mm | float64 | 1.000 | 8463 | 870.7, 855.48, 855.47, 841.91 |
| Radial Stiffness (kgf/mm) | response (= Force / deflection) | kgf/mm | float64 | 1.000 | 7977 | 32.0542, 35.7863, 35.7803, 38.8562 |
| Deflection % | response (= deflection / Sec. Height x 100) | % | float64 | 0.998 | 9084 | 10.24514339, 13.76503238, 13.76734505, 16.90333025 |

## Hold-out split

GroupShuffleSplit(test_size=0.2, random_state=42) on Size over all 10296 rows: identical to the split used on 2026-10-26, so results are comparable (that hold-out was scored then; no selection was made on it). Development 8200 rows / 149 Sizes; hold-out 2096 rows / 38 Sizes (3 Bias).
