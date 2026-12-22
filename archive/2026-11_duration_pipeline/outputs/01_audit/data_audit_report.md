# Endurance data audit and cleaning report

Source: `data/Endurance_Database(Endurance_Data).csv` (read-only; the only endurance source in the project: no `Endurance_Database.xlsx`, no load-stage sheet and no Data_Dictionary exist, so units and meanings below are inferred from the data and stated as assumptions).

## Before / after

| stage | rows | Sizes |
|---|---|---|
| raw rows (tests) | 834 | 275 |
| after cleaning (no row removed; values corrected or set to NaN) | 834 | 275 |
| excluded from modelling: target contradicts own stage records | 2 | 2 |
| modelling population | 832 | 275 |
|   development (CV, tuning, selection) | 671 | 220 |
|   untouched hold-out (final evaluation only) | 161 | 55 |

| source_row | Size | Stages Recorded | Total Duration (hrs) | Stage sum gap (hrs) | Test Result | Excluded from modelling |
|---|---|---|---|---|---|---|
| 233 | 520/70R38 | 5 | 34.000 | 116.000 | PASS | Total Duration contradicts its own stage durations by > 10 h |
| 302 | 620/75R26 | 4 | 150.000 | 65.900 | PASS | Total Duration contradicts its own stage durations by > 10 h |

## Cleaning steps

| step | rows_affected | detail |
|---|---|---|
| normalise codes: SS 1 | 0 | strip + upper-case |
| normalise codes: SS 2 | 0 | strip + upper-case |
| normalise codes: TL/TT | 0 | strip + upper-case |
| normalise codes: Type (TL/TT) | 0 | strip + upper-case |
| normalise codes: Belt Type | 0 | strip + upper-case |
| normalise codes: Construction Turn-up (U) | 0 | strip + upper-case |
| normalise codes: Construction Turn-down (D) | 0 | strip + upper-case |
| normalise codes: Construction Breaker / Belt (B) | 0 | strip + upper-case |
| normalise codes: Breaker Cord Type | 775 | strip + upper-case |
| normalise codes: Breaker Cord (Denier / Steel construction) | 0 | strip + upper-case |
| normalise codes: Tread Compound Code | 0 | strip + upper-case |
| normalise codes: Rim Code | 0 | strip + upper-case |
| normalise codes: VF/IF | 0 | strip + upper-case |
| normalise codes: CHO/CFO/NRO | 0 | strip + upper-case |
| normalise codes: Tyre Type | 834 | strip + upper-case |
| normalise codes: Size | 0 | strip + upper-case |
| parse numeric: Tyre Weight D&D Spec. (kg) | 24 | 2 format fixes, 22 non-numeric -> NaN: ['Proto Spec.', 'Tentative'] |
| parse numeric: Tyre Weight Plant Spec. (kg) | 6 | 1 format fixes, 5 non-numeric -> NaN: ['Pilot Run spec. not available .', 'Taken from SAP'] |
| parse numeric: Qty of Breakers | 7 | 0 format fixes, 7 non-numeric -> NaN: ['1890/2-19EPI', '840/2-B34-14EPI'] |
| parse numeric: Rubber Off-Shoulder C2 (Layout, mm) | 1 | 0 format fixes, 1 non-numeric -> NaN: ['1/2"'] |
| parse numeric: Rubber Off-Shoulder C4 (Layout, mm) | 1 | 0 format fixes, 1 non-numeric -> NaN: ['1/2"'] |
| Qty of Breakers from construction code | 58 | code and quantity agree on 740/744 rows |
| breaker cord family | 775 | 19 raw spellings -> 9 families |
| rim diameter vs Size | 17 | size unparsed for 0 rows; nominal width disagrees with Size on 0 metric rows; aspect ratio disagrees on 0 |
| implausible: Pressure (PSI) | 1 | pressure > 200 psi |
| implausible: Width (mm) | 5 | measured width outside (0.75, 1.35) x nominal width |
| implausible: Weight (kgf) | 2 | weight <= 0 |
| implausible: Hardness SW | 1 | hardness <= 0 |
| implausible: Hardness Tread | 0 | hardness <= 0 |
| implausible: Weight (kgf) vs spec | 1 | measured weight vs spec weight |
| flag only: Sec. Height vs (OD - rim)/2 | 0 | outside (0.8, 1.2); kept (cannot tell which of OD, rim or height is wrong) |
| exclude: target inconsistent | 2 | rows kept in the cleaned file, flagged, excluded from training and evaluation |

Every changed cell is in `cell_change_log.csv` (124 cells) with old value, new value and rule.

## Duplicates and repeated tests

- Exact duplicate rows: 0. Rows identical in every field except Row ID: 3 (3 pairs). Each pair shares a Size and all stage records; for standard tests that end at the planned time (e.g. 95.0 h PASS) a genuine repeat would look identical, so they are kept and flagged, not removed. They can never straddle the train/test split because grouping is by Size.
- Tests per Size: median 2, max 34 (710/70R42); 125 Sizes have one test.
- Rows that are identical on every eligible pre-test feature never occur under two different Sizes, so grouping by Size keeps every repeated design on one side of each split.

## Relationship between summary and stage records

| check | matching | of |
|---|---|---|
| stage durations sum to Total Duration (+-0.05 h), tests with <= 10 stages | 780 | 800 |
|   gap 0.05-10 h (kept) | 18 |  |
|   gap > 10 h (excluded: target unreliable) | 2 |  |
| tests with > 10 stages (columns hold only 10; sum not checkable) | 34 | 834 |
| Stages Recorded = filled stage columns | 800 | 834 |

Conclusion: the stage columns are the stages **actually run**; they are post-test and excluded (see feature table).

## Target: Total Duration (hrs)

| count | mean | std | min | 1% | 5% | 25% | 50% | 75% | 95% | 99% | max |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 834.000 | 94.280 | 34.270 | 1.280 | 14.150 | 34.790 | 78.480 | 95.000 | 99.080 | 150.000 | 150.350 | 290.000 |

- Skewness 0.299, excess kurtosis 1.296.
- The distribution is dominated by a few exact values: 95 h x243, 150 h x115, 87 h x67, 47 h x22, 75 h x18, 24 h x4, 56.48 h x2, 46 h x2 (56% of tests). These are schedule end points (tests stopped at the planned time), i.e. **right-censored** durations, not failure times.
- Durations below 10 h (inflate MAPE, kept): 4 tests (1.28, 4, 7, 8 h). No zero durations.

Extreme durations (post-test columns shown for documentation only). They follow distinct test protocols (e.g. 290 h at 5 km/h and 39% load; 1-8 h at 170% load in stage 1) and are genuine tests, so they are kept:

| source_row | Size | Total Duration (hrs) | Test Result | Stage 1 Duration (hrs) | Stage 1 Load % | Stage 1 Speed (km/h) | Stages Recorded |
|---|---|---|---|---|---|---|---|
| 655 | 650/65R38 | 1.28 | PASS | 1.28 | 170.05 | 20 | 1 |
| 91 | 380/85R30 | 4.00 | PASS | 4.00 | 112.10 | 20 | 1 |
| 654 | 650/65R38 | 7.00 | PASS | 2.00 | 170.05 | 20 | 3 |
| 653 | 650/65R38 | 8.00 | PASS | 4.00 | 170.05 | 20 | 3 |
| 129 | 320/90R42 | 184.27 | PASS | 7.00 | 73.93 | 20 | 18 |
| 469 | 520/85R42 | 231.33 | PASS | 150.00 | 56.24 | 20 | 3 |
| 319 | 710/75R42 | 290.00 | PASS | 13.00 | 38.89 | 5 | 5 |

## Missing values

| index | missing fraction |
|---|---|
| CHO/CFO/NRO | 0.908 |
| Ply Rating (num) | 0.900 |
| Turn-up Height Ply3 Q3 (Layout, mm) | 0.788 |
| VF/IF | 0.751 |
| Rubber Off-Shoulder C6 (Layout, mm) | 0.541 |
| SS 2 | 0.498 |
| LI 2 | 0.498 |
| Turn-up Height Ply2 Q2 (Layout, mm) | 0.422 |
| Rubber Off-Shoulder C5 (Layout, mm) | 0.282 |
| Breaker Width #2 (Layout, mm) | 0.189 |
| Flipper Height 1 (Layout, mm) | 0.188 |
| Weight (kgf) | 0.181 |
| Cured Mat Under Bead (Layout, mm) | 0.164 |
| Hardness SW | 0.085 |
| Hardness Tread | 0.084 |
| Breaker Cord EPI | 0.076 |
| Aspect Ratio | 0.076 |
| Breaker EPI (Spec) | 0.072 |
| Breaker Angle (deg) (Spec) | 0.072 |
| Breaker Cord Type | 0.071 |
| Breaker Cord Family | 0.071 |
| Tyre Weight D&D Spec. (kg) | 0.070 |
| Rubber RCL F1 (Layout, mm) | 0.070 |
| Breaker Width #1 (Layout, mm) | 0.058 |
| Rubber Off-Shoulder C4 (Layout, mm) | 0.054 |
| Under Tread Shoulder UT1 (Layout, mm) | 0.048 |
| Tyre Weight Plant Spec. (kg) | 0.047 |
| Rubber Shoulder C1 (Layout, mm) | 0.042 |
| Ply OP EPI (Spec) | 0.041 |
| Chaffer Height 1 (Layout, mm) | 0.040 |
| Qty of Breakers | 0.038 |
| Ply OP Angle (deg) (Spec) | 0.038 |
| Construction Breaker / Belt (B) | 0.038 |
| Turn-up Height Ply1 Q1 (Layout, mm) | 0.037 |
| Ply IP EPI (Spec) | 0.037 |
| Ply IP Angle (deg) (Spec) | 0.037 |
| Rim Code | 0.036 |
| Tread Compound Code | 0.032 |
| Drum Set | 0.032 |
| Under Tread Centre UT (Layout, mm) | 0.030 |
| Construction Turn-down (D) | 0.029 |
| Ply OP Cord Denier (num) | 0.028 |
| Ply OP Cord EPI | 0.028 |
| Rubber Off-Shoulder C2 (Layout, mm) | 0.028 |
| Bead Wire Turns (T) | 0.026 |
| Carcass Centre M (Layout, mm) | 0.026 |
| Ply IP Cord EPI | 0.026 |
| Qty of Plies | 0.026 |
| Carcass Section Width M2 (Layout, mm) | 0.026 |
| Total Shoulder (Layout, mm) | 0.026 |
| Rubber SW F (Layout, mm) | 0.026 |
| Rubber Centre AA (Layout, mm) | 0.026 |
| Toe to Toe Width (Layout, mm) | 0.026 |
| Construction Turn-up (U) | 0.026 |
| Bead Width BW (Layout, mm) | 0.026 |
| Rubber Off-Shoulder C3 (Layout, mm) | 0.026 |
| Total Centre (Layout, mm) | 0.026 |
| Total SW (Layout, mm) | 0.026 |
| Carcass Shoulder M1 (Layout, mm) | 0.026 |
| Ply IP Cord Denier (num) | 0.026 |
| Bead Wire Strands (W) | 0.026 |
| Belt Type | 0.008 |
| Width (mm) | 0.006 |
| LI 1 | 0.004 |
| SS 1 | 0.004 |
| Pressure (PSI) | 0.001 |

Construction-dependent blanks: many blanks coincide with the component not existing. They are **not imputed as if a value existed**: gradient-boosting models receive NaN and learn a separate branch for it; models that cannot take NaN get median + an explicit missing-indicator column.

| column | blank | blank where component absent (U<2 / U<3 / breakers<=1) | rows where component absent |
|---|---|---|---|
| Turn-up Height Ply2 Q2 | 352 | 198 | 198 |
| Turn-up Height Ply3 Q3 | 657 | 548 | 549 |
| Breaker Width #2 | 158 | 42 | 43 |

## Categories, sizes and construction variants

| column | levels | blank | top levels |
|---|---|---|---|
| Tyre Type | 2 | 0 | RADIAL (765), BIAS (69) |
| VF/IF | 2 | 626 | nan (626), VF (175), IF (33) |
| CHO/CFO/NRO | 3 | 757 | nan (757), CFO (45), NRO (19), CHO (13) |
| SS 1 | 5 | 3 | D (558), A8 (227), A6 (38), A2 (4), B (4), nan (3) |
| SS 2 | 4 | 415 | nan (415), A8 (204), B (189), D (17), A6 (9) |
| TL/TT | 2 | 0 | TL (801), TT (33) |
| Belt Type | 2 | 7 | FB (510), SB (317), nan (7) |
| Construction Turn-up (U) | 6 | 22 | 2U (351), 3U (246), 1U (198), nan (22), 4U (11), 3U+3U (5) |
| Construction Turn-down (D) | 4 | 24 | 1D (704), 2D (102), nan (24), 4D (3), 0D (1) |
| Construction Breaker / Belt (B) | 16 | 32 | 2SB (252), 4B (244), 6B (119), 5B (39), 3SB (33), 4FB (33) |
| Breaker Cord Type | 2 | 59 | TEXTILE (475), STEEL (300), nan (59) |
| Breaker Cord Family | 9 | 59 | TEXTILE 2000/2 (350), STEEL 3+9+15x0.175 (169), STEEL 3x0.20+6x0.35 (125), TEXTILE 1500/2 (92), nan (59), TEXTILE 1890/2 (28) |
| Tread Compound Code | 20 | 27 | T1116 (204), T676 (137), T416 (109), T026 (85), T0436 (49), T426 (48) |
| Rim Code | 15 | 30 | W (348), DW (243), AG (100), TW (70), nan (30), DWB (21) |

| Size Format | rows |
|---|---|
| metric radial | 764 |
| inch bias | 54 |
| low-section (L) series | 9 |
| metric bias | 7 |

Breaker cord spellings merged into families (steel constructions with typo variants such as '+015', '+X0.1751' were mapped to their family; ambiguous ones to '(other filament)'):

| Breaker Cord (Denier / Steel construction) | Breaker Cord Family | rows |
|---|---|---|
| 1260/2 | TEXTILE 1260/2 | 4 |
| 1500/2 | TEXTILE 1500/2 | 92 |
| 1890/2 | TEXTILE 1890/2 | 28 |
| 2000/2 | TEXTILE 2000/2 | 350 |
| 3+0.20+6X0.35 HT | STEEL 3x0.20+6x0.35 | 3 |
| 3+9+15+X0.1751 NT | STEEL 3+9+15x0.175 | 1 |
| 3+9+15X0.1 NT | STEEL 3+9+15 (other filament) | 1 |
| 3+9+15X0.15 NT | STEEL 3+9+15 (other filament) | 1 |
| 3+9+15X0.175 | STEEL 3+9+15x0.175 | 3 |
| 3+9+15X0.175 NT | STEEL 3+9+15x0.175 | 21 |
| 3+9+15X0.175+0.15 NT | STEEL 3+9+15x0.175 | 57 |
| 3+9+15X0.175+015 NT | STEEL 3+9+15x0.175 | 1 |
| 3+9+15X0.175+1 | STEEL 3+9+15x0.175 | 7 |
| 3+9+15X0.175+1 NT | STEEL 3+9+15x0.175 | 76 |
| 3X0.20+6X0.35 HT | STEEL 3x0.20+6x0.35 | 121 |
| 3X0.20X6X0.35 | STEEL 3x0.20+6x0.35 | 1 |
| 3X9+15X0.175+0.15 NT | STEEL 3+9+15x0.175 | 3 |
| 840/2 | TEXTILE 840/2 | 1 |
| STEEL SHIELD | STEEL SHIELD | 4 |

Possible leading-zero variants in Tread Compound Code (not merged: no dictionary to confirm they are the same compound): T0446 / T446, T0676 / T676.

## Units and plausibility

- Units as named in the headers: lengths mm, rim width/diameter inches, pressure psi, loads kgf/kg, durations h, speeds km/h. Inch rim values match the size designations after correction; pressure ranges 9-130 psi after removing one impossible 3373 psi entry.
- Rim diameter contradicted the tyre's own size designation on 17 rows (e.g. 48 in on a 460/85R38); the designation value is used.
- Measured width outside 0.75-1.35 x nominal (e.g. 3250 or 4560 mm), weights of 0 kg or outside 0.6-1.5 x spec, and hardness 0 were set to NaN. The original values are in the change log.
- After the rim correction, Sec. Height agrees with (OD - rim diameter)/2 within +-20% on all but 0 rows (blanks included); rows with any plausibility flag: 10.

## Outliers in numeric predictors (robust z = |x - median| / (1.4826 MAD) > 6)

| column | rows | examples |
|---|---|---|
| Rubber SW F (Layout, mm) | 5 | 18, 18, 18, 18 |
| Carcass Shoulder M1 (Layout, mm) | 7 | 18.7, 18.7, 17.8, 17.8 |
| Breaker Angle (deg) (Spec) | 8 | 45, 45, 67, 42 |
| Hardness SW | 6 | 66, 66, 65, 65 |

These are mostly genuine large/small tyres (the file spans 9.5-20 to 900/65R32), so they are kept; only the physically impossible values listed above were removed.

## Hold-out split

- Grouping key: **Size**. All tests of a Size (repeats, design revisions, identical-spec retests) stay on one side of every split, so evaluation measures prediction for unseen tyre sizes/designs.
- GroupShuffleSplit(test_size=0.2, random_state=42) on the 832 modelling rows; Sizes in common between development and hold-out: 0.
- The hold-out rows are not used by EDA, feature engineering choices, selection, tuning or model choice.
