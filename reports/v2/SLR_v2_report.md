# CEAT SLR Prediction v2: Model Improvement & Validation Report

Finalist: **S|et|F3|T2**. Deployable training variant: **all_rows**. Status: **registered, not served** (Tuned RF remains the active model).

## Executive summary

- **Target <1.5% MAPE on the untouched group holdout: NOT achieved.** Finalist holdout MAPE **2.149%** (gap 0.65 pp). On the consistent-load subset it is 2.040% (gap 0.54 pp).
- Same split, same rows: the Baseline-v1 configuration refit on the v2 training split scores 4.180%, so the finalist changes it by **-2.03 pp**.
- Repeated group-CV of the finalist on the training split: 2.039% ± 0.385.
- The legacy Tuned RF result (3.2913%) was measured on a different, previously reused test set, so it is historical context only.

## 1. Repository and baseline audit

- Reproduced on the legacy split: Baseline v1 test MAPE 3.3335% (reported 3.3335) and Tuned RF 3.2913% (reported 3.2913). Both are exact.
- Baseline v1 5-fold CV reproduces at 3.327 ± 0.606, against the reported 3.31 ± 0.61. The small difference is a CV-procedure detail.
- The legacy test MAPE is dominated by two tyres smaller than anything in training (OD 626/637 mm vs a training minimum of 748 mm). Without them it is 2.093%. That test set was also reused for model selection, so it is no longer untouched.
- The `TYRE` column is a reference label for a tyre with a similar outer diameter, not the measured tyre. Rated load and section width track `TYRE SIZE` (correlation 0.75 and 0.994) rather than `TYRE` (0.13 and 0.08). The new holdout is therefore cut by connected components of the size–TYRE graph.
- `tyre_size` was one-hot encoded as a feature. For an unseen size that encoding is all zeros. v2 configurations F1–F3 drop it, and it remains the grouping key.
- Project documents (EDA report, SLR_Master_Doc) list Load% and Pressure as excluded inputs, while the shipped models use them. As instructed, the existing policy that allows `load_percent` and `pressure_psi` was kept. This inconsistency needs an explicit decision.
- Governance risks, reported but not fixed:
  - `/api/datasets` returns raw dataset rows and value distributions to the browser.
  - CORS is `*` with credentials.
  - `catboost_info/` was written into the repo root by earlier runs.

## 2. New-data quality, join integrity and usable sample

- The workbook has 20 rows and **14 distinct sizes**. The only key is `TYRE SIZES`, and 6 keys carry stray whitespace. There is **no SLR target**, no missing values, and no exact duplicates (0).
- 6 sizes each have 2 conflicting records. The main data has exactly 1 spec per size, and no column (pattern, hardness) works as a variant identifier. A join on size alone would be 1:many and ambiguous.
- Mapping: {'unique 1:1': 6, 'ambiguous (1:many)': 6, 'unmatched': 2}. Groups touched: 10.2% (6 unique + 6 ambiguous of 118). Rows: 290 unique + 415 ambiguous of 3101.
- Internal redundancy: SHOULDER DROP ≈ 16.00 + 0.0050 × BASE WIDTH (max residual 0.005). It is a design-rule value with no independent information.
- *Exploratory only (n=6 uniquely matched sizes):* BASE WIDTH correlates with section width at r=0.996. TREAD ARC RADIUS ≈ 0.450–0.463 × OD (r=0.9986). Most of the geometry is therefore already carried by existing features.
- Hardness varies within a size about as much as across sizes, so it is variant-specific.
- PATTERN TYPE is constant per size, but only one size is BLOCK, so there is no learnable contrast.
- **Conclusion:** Insufficient to decide / requires a finer specification key. Rows appear to describe design variants (6 sizes carry 2 different geometries while the main data holds one spec per size), there is no variant identifier, no SLR target, and at most 10.2% of groups are touched (5.1% uniquely). Only PATTERN TYPE behaves as class-level, but with a single non-LUG size it carries no usable contrast. All fields stay excluded from the production schema.

| parameter        | within_size_variability     | likely_granularity                                                                        | prediction_time_availability                                                                    | current_decision                          | evidence_required_for_inclusion                                                                                                                                                                            |
|:-----------------|:----------------------------|:------------------------------------------------------------------------------------------|:------------------------------------------------------------------------------------------------|:------------------------------------------|:-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| BASE WIDTH       | 5/6 multi-record sizes vary | (b) variant-specific geometry (varies within size; no variant key)                        | Likely design-time (listed as design-database input in problem statement); units not documented | EXCLUDED from training & inference schema | Definition + units; a unique spec/variant identifier present in BOTH datasets; coverage of most of the 118 groups (or new SLR tests carrying these fields); confirmation the value is known before testing |
| SHOULDER DROP    | 5/6 multi-record sizes vary | (b) variant-specific geometry (varies within size; no variant key)                        | Likely design-time (listed as design-database input in problem statement); units not documented | EXCLUDED from training & inference schema | Definition + units; a unique spec/variant identifier present in BOTH datasets; coverage of most of the 118 groups (or new SLR tests carrying these fields); confirmation the value is known before testing |
| TURN_UP HEIGHT   | 6/6 multi-record sizes vary | (b)/(c) variant-specific; meaning/units undocumented (ply turn-up height assumed)         | Plausibly design-time (construction spec); definition unconfirmed                               | EXCLUDED from training & inference schema | Definition + units; a unique spec/variant identifier present in BOTH datasets; coverage of most of the 118 groups (or new SLR tests carrying these fields); confirmation the value is known before testing |
| TREAD ARC RADIUS | 6/6 multi-record sizes vary | (b) variant-specific geometry (varies within size; no variant key)                        | Likely design-time (listed as design-database input in problem statement); units not documented | EXCLUDED from training & inference schema | Definition + units; a unique spec/variant identifier present in BOTH datasets; coverage of most of the 118 groups (or new SLR tests carrying these fields); confirmation the value is known before testing |
| PATTERN TYPE     | 0/6 multi-record sizes vary | (a) constant within every size here (LUG except 560/60R22.5 BLOCK); class-level candidate | Design-time categorical; but 1 of 2 classes has a single size -> no learnable contrast          | EXCLUDED from training & inference schema | Definition + units; a unique spec/variant identifier present in BOTH datasets; coverage of most of the 118 groups (or new SLR tests carrying these fields); confirmation the value is known before testing |
| MAX_HARDNESS     | 3/6 multi-record sizes vary | (b)/(c) compound property; varies within size; measurement basis (Shore A?) undocumented  | Design-time compound spec if confirmed; not deflection-derived                                  | EXCLUDED from training & inference schema | Definition + units; a unique spec/variant identifier present in BOTH datasets; coverage of most of the 118 groups (or new SLR tests carrying these fields); confirmation the value is known before testing |
| MIN_HARDNESS     | 5/6 multi-record sizes vary | (b)/(c) compound property; varies within size; measurement basis (Shore A?) undocumented  | Design-time compound spec if confirmed; not deflection-derived                                  | EXCLUDED from training & inference schema | Definition + units; a unique spec/variant identifier present in BOTH datasets; coverage of most of the 118 groups (or new SLR tests carrying these fields); confirmation the value is known before testing |

### Load-reference QA (offline, frozen before modelling)

- Rule `campaign_aware_load_reference_v1` (sha `cca948eed3b0…`): implied_ref = force_kgf / load_percent * 100. Within each tyre_size, sort unique implied_ref values and cluster consecutive values within relative tolerance 0.02. A cluster is a legitimate campaign regime if it occurs at >= 2 distinct load_percent levels (supported by a load sweep). qa_load_inconsistent = row's implied_ref matches (within tolerance) no legitimate regime of its size.
- Flagged: **115 rows (3.71%) in 49 sizes**. Every flagged row is labelled load%=100, and most have a force of about 30% of the dominant reference: {'0.3': 63, '0.6': 14, '0.33': 5, '0.8': 4, '0.41': 4, '0.9': 4, '0.78': 3, '1.5': 2, '0.4': 2, '0.88': 2}.
- 41 of 118 sizes were tested under more than one legitimate reference load. 442 unflagged rows sit in (size, load%, pressure) cells that mix references. That ambiguity is legitimate and is **not** removed by the flag.
- Force is used only here. `qa_*` columns are blocked from every predictor path by `assert_no_forbidden`.

## 3. Feature dictionary

See `reports/v2/feature_dictionary.csv`, which has 40 entries with definition, unit, formula, rationale and prediction-time availability. v2 features are computed by `apply_feature_engineering_v2_df` / `engineer_features_v2_for_input` in `src/feature_engineering_pipeline.py`. The v1 functions are unchanged.

Target variants are scored in mm, on the recovered SLR:
- T0 = SLR
- T1 = SLR/R0, with R0 = OD/2
- T2 = (R0 − SLR)/H, with H = (OD − 25.4·rim)/2

The inverses use only input columns.

## 4. Holdout and CV design

- Split sha `afeaba4561b9…`, accepted seed 3, constraint checks {'a_row_share': True, 'b_all_quintiles': True, 'c_if_vf_both_sides': False, 'd_extremes_in_train': True}. Relaxed: ['c_if_vf_both_sides']. No draw placed IF/VF sizes on both sides, so the holdout contains only STD-flexion tyres.
- Training split: 2502 rows, 95 sizes, 72 components, OD [626.0, 2172.0].
- Holdout: **599 rows (19.3%), 23 sizes, 18 components**, OD [748.0, 2089.0]. Consistent-load coverage 95.99%; 21 rows are out of domain ({'outer_dia_(mm)': 0, 'section_width_(mm)': 0, 'measured_aspect_ratio': 21, 'pressure_psi': 0, 'load_percent': 0, 'relative_inflation': 0}).
- Min-OD (626 mm) and max-OD components are forced into training, so the holdout cannot measure extrapolation beyond the training OD range; small-OD extrapolation evidence comes from CV folds (where those groups are held out) and is reported separately.
- All groups were seen in earlier project iterations; no new-holdout group influences any selection in this round. The legacy GroupShuffleSplit test set is reported only for continuity.
- CV: GroupKFold(5, shuffle) by tyre_size × seeds {0, 1, 2}, with identical fold indices for every candidate, plus a component-grouped fold set kept for robustness.

## 5. Experiment matrix and CV results (training split only)

Block A is feature set × target × model with fixed default hyper-parameters. Values are mean ± SD over 15 fold evaluations.

|              | cat       | hgb       | rf        | xgb       |
|:-------------|:----------|:----------|:----------|:----------|
| ('F0', 'T0') | 3.41±1.32 | 2.91±0.82 | 3.12±0.85 | 3.04±0.76 |
| ('F0', 'T1') | 2.25±0.38 | 2.35±0.37 | 2.20±0.33 | 2.23±0.41 |
| ('F0', 'T2') | 2.21±0.42 | 2.31±0.42 | 2.18±0.37 | 2.20±0.43 |
| ('F1', 'T0') | 3.56±1.23 | 2.90±0.81 | 3.08±0.88 | 3.10±0.79 |
| ('F1', 'T1') | 2.32±0.40 | 2.34±0.36 | 2.22±0.34 | 2.37±0.39 |
| ('F1', 'T2') | 2.31±0.46 | 2.33±0.41 | 2.20±0.36 | 2.35±0.44 |
| ('F2', 'T0') | 3.75±1.41 | 2.91±0.81 | 3.08±0.87 | 3.09±0.76 |
| ('F2', 'T1') | 2.28±0.40 | 2.33±0.38 | 2.22±0.34 | 2.34±0.42 |
| ('F2', 'T2') | 2.30±0.45 | 2.30±0.40 | 2.17±0.37 | 2.32±0.45 |
| ('F3', 'T0') | 3.55±1.17 | 2.92±0.88 | 3.12±1.04 | 3.10±0.82 |
| ('F3', 'T1') | 2.27±0.41 | 2.28±0.35 | 2.20±0.36 | 2.30±0.38 |
| ('F3', 'T2') | 2.21±0.43 | 2.21±0.41 | 2.14±0.40 | 2.26±0.43 |

Blocks B–D cover PCA, feature selection and QA training variants:

| config                      |   mape_mean |   mape_std |   mape_consistent_mean |   group_mape_p90 | PCA components (mean)   |
|:----------------------------|------------:|-----------:|-----------------------:|-----------------:|:------------------------|
| B|knn|F3|T0|native          |       7.746 |      1.642 |                  7.712 |           15.250 | -                       |
| B|knn|F3|T0|pca95           |       7.387 |      1.861 |                  7.329 |           14.119 | 9.9                     |
| B|knn|F3|T0|pca98           |       7.719 |      1.728 |                  7.688 |           14.122 | 11.9                    |
| B|knn|F3|T0|pca99           |       7.704 |      1.639 |                  7.670 |           15.227 | 13.2                    |
| B|knn|F3|T1|native          |       3.022 |      0.437 |                  2.920 |            5.314 | -                       |
| B|knn|F3|T1|pca95           |       3.047 |      0.477 |                  2.942 |            5.156 | 9.9                     |
| B|knn|F3|T1|pca98           |       3.030 |      0.459 |                  2.927 |            5.261 | 11.9                    |
| B|knn|F3|T1|pca99           |       3.028 |      0.452 |                  2.929 |            5.237 | 13.2                    |
| B|knn|F3|T2|native          |       2.952 |      0.450 |                  2.852 |            5.144 | -                       |
| B|knn|F3|T2|pca95           |       2.942 |      0.475 |                  2.834 |            5.102 | 9.9                     |
| B|knn|F3|T2|pca98           |       2.948 |      0.467 |                  2.847 |            5.119 | 11.9                    |
| B|knn|F3|T2|pca99           |       2.952 |      0.463 |                  2.855 |            5.133 | 13.2                    |
| B|rf|F3|T0|native           |       3.123 |      1.044 |                  3.005 |            6.035 | -                       |
| B|rf|F3|T0|pca95            |       5.057 |      1.339 |                  5.003 |            8.243 | 9.9                     |
| B|rf|F3|T0|pca98            |       5.294 |      1.330 |                  5.240 |            8.926 | 11.9                    |
| B|rf|F3|T0|pca99            |       5.304 |      1.396 |                  5.252 |            9.322 | 13.2                    |
| B|rf|F3|T1|native           |       2.199 |      0.359 |                  2.073 |            4.572 | -                       |
| B|rf|F3|T1|pca95            |       2.814 |      0.353 |                  2.690 |            5.505 | 9.9                     |
| B|rf|F3|T1|pca98            |       2.841 |      0.354 |                  2.718 |            5.152 | 11.9                    |
| B|rf|F3|T1|pca99            |       2.858 |      0.367 |                  2.735 |            5.209 | 13.2                    |
| B|rf|F3|T2|native           |       2.138 |      0.400 |                  2.008 |            4.466 | -                       |
| B|rf|F3|T2|pca95            |       2.561 |      0.395 |                  2.433 |            5.217 | 9.9                     |
| B|rf|F3|T2|pca98            |       2.600 |      0.398 |                  2.471 |            5.160 | 11.9                    |
| B|rf|F3|T2|pca99            |       2.617 |      0.383 |                  2.490 |            5.115 | 13.2                    |
| B|ridge_spline|F3|T0|native |       4.220 |      1.091 |                  4.126 |            7.475 | -                       |
| B|ridge_spline|F3|T0|pca95  |       3.524 |      0.919 |                  3.433 |            5.997 | 9.9                     |
| B|ridge_spline|F3|T0|pca98  |       3.945 |      0.984 |                  3.851 |            6.592 | 11.9                    |
| B|ridge_spline|F3|T0|pca99  |       4.060 |      1.041 |                  3.961 |            6.426 | 13.2                    |
| B|ridge_spline|F3|T1|native |       3.413 |      0.493 |                  3.304 |            6.570 | -                       |
| B|ridge_spline|F3|T1|pca95  |       2.961 |      0.439 |                  2.852 |            5.592 | 9.9                     |
| B|ridge_spline|F3|T1|pca98  |       3.091 |      0.505 |                  2.982 |            5.866 | 11.9                    |
| B|ridge_spline|F3|T1|pca99  |       3.150 |      0.565 |                  3.044 |            6.122 | 13.2                    |
| B|ridge_spline|F3|T2|native |       3.321 |      0.521 |                  3.218 |            6.319 | -                       |
| B|ridge_spline|F3|T2|pca95  |       2.761 |      0.415 |                  2.645 |            5.534 | 9.9                     |
| B|ridge_spline|F3|T2|pca98  |       2.966 |      0.482 |                  2.853 |            5.699 | 11.9                    |
| B|ridge_spline|F3|T2|pca99  |       2.997 |      0.516 |                  2.886 |            5.775 | 13.2                    |
| B|svr|F3|T0|native          |       5.615 |      1.577 |                  5.582 |           10.258 | -                       |
| B|svr|F3|T0|pca95           |       5.072 |      1.478 |                  5.030 |            9.524 | 9.9                     |
| B|svr|F3|T0|pca98           |       5.429 |      1.520 |                  5.395 |            9.468 | 11.9                    |
| B|svr|F3|T0|pca99           |       5.534 |      1.571 |                  5.501 |            9.456 | 13.2                    |
| B|svr|F3|T1|native          |       3.630 |      0.716 |                  3.531 |            6.676 | -                       |
| B|svr|F3|T1|pca95           |       3.620 |      0.776 |                  3.531 |            6.407 | 9.9                     |
| B|svr|F3|T1|pca98           |       3.603 |      0.781 |                  3.506 |            6.663 | 11.9                    |
| B|svr|F3|T1|pca99           |       3.673 |      0.765 |                  3.578 |            6.785 | 13.2                    |
| B|svr|F3|T2|native          |       3.639 |      0.705 |                  3.541 |            6.316 | -                       |
| B|svr|F3|T2|pca95           |       3.570 |      0.723 |                  3.481 |            5.976 | 9.9                     |
| B|svr|F3|T2|pca98           |       3.594 |      0.755 |                  3.498 |            6.500 | 11.9                    |
| B|svr|F3|T2|pca99           |       3.674 |      0.751 |                  3.580 |            6.596 | 13.2                    |
| C|rf|F4(F3)|T2              |       2.139 |      0.410 |                  2.005 |            4.570 | -                       |
| D|rf|F0|T2|qa_filtered      |       2.289 |      0.387 |                  2.143 |            4.747 | -                       |
| D|rf|F2|T2|qa_filtered      |       2.304 |      0.396 |                  2.148 |            4.716 | -                       |
| D|rf|F3|T2|qa_filtered      |       2.265 |      0.404 |                  2.093 |            4.448 | -                       |

Stage 5 model screening, top 12, with paired Δ against the Baseline-v1 configuration on identical folds:

| config           |   mape_mean |   mape_std |   mae_mean |   rmse_mean |   r2_mean |   mape_consistent_mean |   group_mape_p90 |   vs_baseline_delta_mean |   vs_baseline_delta_std |   vs_baseline_n_better |
|:-----------------|------------:|-----------:|-----------:|------------:|----------:|-----------------------:|-----------------:|-------------------------:|------------------------:|-----------------------:|
| S|et|F3|T2       |       2.039 |      0.385 |     12.761 |      18.799 |     0.984 |                  1.909 |            4.338 |                   -1.186 |                   0.904 |                     15 |
| S|et|F0|T2       |       2.064 |      0.403 |     12.975 |      19.111 |     0.983 |                  1.957 |            4.733 |                   -1.162 |                   0.920 |                     15 |
| S|et|F2|T2       |       2.096 |      0.389 |     13.094 |      19.114 |     0.983 |                  1.979 |            4.243 |                   -1.129 |                   0.933 |                     15 |
| S|rf|F3|T2       |       2.138 |      0.400 |     13.481 |      19.354 |     0.983 |                  2.008 |            4.466 |                   -1.087 |                   0.866 |                     15 |
| S|rf|F2|T2       |       2.173 |      0.372 |     13.686 |      19.597 |     0.983 |                  2.056 |            4.509 |                   -1.053 |                   0.912 |                     15 |
| S|rf|F0|T2       |       2.179 |      0.367 |     13.780 |      19.773 |     0.983 |                  2.067 |            4.676 |                   -1.046 |                   0.907 |                     15 |
| S|xgb|F0|T2      |       2.200 |      0.425 |     13.756 |      19.540 |     0.983 |                  2.079 |            4.824 |                   -1.026 |                   0.898 |                     15 |
| S|hgb|F3|T2      |       2.210 |      0.407 |     13.955 |      19.923 |     0.983 |                  2.085 |            4.576 |                   -1.016 |                   0.908 |                     15 |
| S|cat|F0|T2      |       2.210 |      0.423 |     13.932 |      19.465 |     0.983 |                  2.082 |            4.817 |                   -1.015 |                   0.902 |                     15 |
| S|cat|F3|T2      |       2.214 |      0.431 |     13.892 |      19.475 |     0.983 |                  2.085 |            4.601 |                   -1.011 |                   0.879 |                     15 |
| S|lgbm|F3|T2     |       2.223 |      0.439 |     13.997 |      19.807 |     0.983 |                  2.093 |            4.329 |                   -1.003 |                   0.891 |                     15 |
| S|cat_mape|F3|T2 |       2.258 |      0.459 |     14.195 |      20.122 |     0.982 |                  2.132 |            4.704 |                   -0.967 |                   0.849 |                     15 |

Stage 6 covers nested tuning (inner GroupKFold inside every outer fold) and OOF stacking:

| candidate                              | kind   |   mape_mean |   mape_std |   mae_mean |   rmse_mean |   r2_mean |   mape_consistent_mean |   vs_baseline | tied_with_best   | selected   |
|:---------------------------------------|:-------|------------:|-----------:|-----------:|------------:|----------:|-----------------------:|--------------:|:-----------------|:-----------|
| T|et|F3|T2                             | tuned  |       2.021 |      0.390 |     12.626 |      18.514 |     0.984 |                  1.889 |        -1.204 | True             | False      |
| S|et|F3|T2                             | single |       2.039 |      0.385 |     12.761 |      18.799 |     0.984 |                  1.909 |        -1.186 | True             | True       |
| STACK|T|et|F3|T2+T|et|F0|T2+T|et|F2|T2 | stack  |       2.040 |      0.387 |     12.707 |      18.570 |     0.984 |                  1.912 |        -1.185 | True             | False      |
| S|et|F0|T2                             | single |       2.064 |      0.403 |     12.975 |      19.111 |     0.983 |                  1.957 |        -1.162 | True             | False      |
| T|et|F0|T2                             | tuned  |       2.070 |      0.401 |     13.001 |      19.117 |     0.983 |                  1.958 |        -1.156 | True             | False      |
| T|et|F2|T2                             | tuned  |       2.091 |      0.371 |     13.051 |      19.071 |     0.984 |                  1.973 |        -1.134 | True             | False      |
| S|et|F2|T2                             | single |       2.096 |      0.389 |     13.094 |      19.114 |     0.983 |                  1.979 |        -1.129 | True             | False      |

Selection rule, fixed in advance: (fixed before running): lowest repeated-CV MAPE; candidates whose paired fold
difference to the best is within 1 SD of that paired difference are 'tied'; among tied candidates
pick the simplest (single untuned < single tuned < stack), tie-break by lower fold-SD.

## 6. Ablation (CV, finalist hyper-parameters, paired on identical folds)

| variant                                       |   mape_mean |   mape_std |   mape_consistent_mean |   delta_delta_mean |   delta_delta_std |   delta_n_better |   delta_n_folds |
|:----------------------------------------------|------------:|-----------:|-----------------------:|-------------------:|------------------:|-----------------:|----------------:|
| finalist config (reference)                   |       2.039 |      0.385 |                  1.909 |            nan     |           nan     |          nan     |         nan     |
| drop parsed_size                              |       2.124 |      0.372 |                  1.991 |              0.085 |             0.074 |            2.000 |          15.000 |
| drop geometry                                 |       2.033 |      0.384 |                  1.901 |             -0.006 |             0.011 |           10.000 |          15.000 |
| drop relative_inflation                       |       2.103 |      0.393 |                  1.988 |              0.064 |             0.054 |            3.000 |          15.000 |
| drop carcass                                  |       2.050 |      0.392 |                  1.920 |              0.011 |             0.020 |            4.000 |          15.000 |
| drop existing_ratios                          |       2.051 |      0.401 |                  1.920 |              0.011 |             0.042 |            5.000 |          15.000 |
| drop test_conditions(load%,pressure)          |       4.819 |      0.392 |                  4.765 |              2.780 |             0.272 |            0.000 |          15.000 |
| target T0 instead of T2                       |       2.791 |      0.903 |                  2.665 |              0.751 |             0.893 |            0.000 |          15.000 |
| target T1 instead of T2                       |       2.138 |      0.376 |                  2.004 |              0.099 |             0.115 |            4.000 |          15.000 |
| add tyre_size one-hot                         |       1.965 |      0.399 |                  1.844 |             -0.075 |             0.073 |           14.000 |          15.000 |
| QA-filtered training rows (finalist, Stage 7) |       2.141 |    nan     |                  1.957 |              0.102 |             0.059 |          nan     |         nan     |

These are associations measured by CV, not physical causal effects.
- **Post-hoc observation, not acted on:** adding the `tyre_size` one-hot back to F3 lowered CV MAPE by about 0.07 pp (better on 14 of 15 folds). For unseen sizes this column is all zeros, so the gain probably comes from a regularising effect on the training splits rather than from identity information. It was found after selection and after the holdout was opened. Validating it needs new independent groups.

## 7. Error-source decomposition (training split, before the holdout was opened)

- Measurement repeatability: within same size/load%/pressure/campaign, MAPE vs the cell median is **0.538%** (787 rows).
- Legitimate multi-campaign cells: dispersion 1.562% (360 rows). Cells that contain flagged rows: 5.986%.
- Finalist group-CV MAPE by row category, same model and same folds:
  - all: 2.053% (n=2502)
  - flagged_load_inconsistent: 5.426% (n=91)
  - unflagged_in_multi_campaign_cell: 2.410% (n=360)
  - unflagged_single_campaign_cell: 1.841% (n=2051)
  - size_has_multiple_campaigns: 2.347% (n=1354)
  - size_single_campaign: 1.707% (n=1148)
- Generalisation: group-CV 2.053% against a **leaky** row-level KFold diagnostic 1.821%. The gap of 0.23 pp is the cost of unseen sizes.
- Error against OD distance to the nearest training size: {'<=5': {'mape': 1.784289633688859, 'n': 4592}, '5-15': {'mape': 2.4121646683225753, 'n': 1801}, '15-30': {'mape': 3.018987908045104, 'n': 825}, '30-60': {'mape': 1.6694021824972387, 'n': 183}, '>60': {'mape': 0.7385352661972505, 'n': 105}}.
- CV OD extrapolation: {'rows_x_folds_ood': 147, 'mape_ood': 0.6100845753676698, 'mape_in_range': 2.082048642404412}. Small-OD groups: {'n_groups': 2, 'mape_mean': 0.7653435097839856, 'note': 'groups below the next-smallest OD; evidence for small-OD extrapolation'}.
- QA training variant: training on all rows gives 2.039% and training on QA-filtered rows gives 2.141% (paired Δ 0.102 ± 0.059). Selected: **all_rows**.
- Caveat: full-vs-filtered differences also reflect a change of evaluated population and difficulty.
Note: the finalist here uses its final hyper-parameters (tuned on the whole training split), so its CV
numbers in this stage are mildly optimistic and are used only for relative decomposition.
  (The finalist uses fixed default hyper-parameters, not tuned ones, so the optimism note above does not apply.)

## 8. Final holdout, opened once

| model|training              |   MAPE |    MAE |   RMSE |    R2 |   MAPE consistent |   MAPE in-domain |   MAPE OOD |   group MAPE median |   group MAPE p90 |   group MAPE max |
|:----------------------------|-------:|-------:|-------:|------:|------------------:|-----------------:|-----------:|--------------------:|-----------------:|-----------------:|
| finalist|all_rows           |  2.149 | 12.329 | 18.846 | 0.986 |             2.040 |            2.183 |      1.228 |               1.965 |            3.879 |            7.045 |
| finalist|qa_filtered        |  2.337 | 13.438 | 20.288 | 0.983 |             2.154 |            2.378 |      1.223 |               1.916 |            3.806 |            6.471 |
| baseline_config|all_rows    |  4.180 | 21.927 | 26.921 | 0.971 |             4.093 |            4.240 |      2.527 |               2.527 |            7.038 |           11.439 |
| baseline_config|qa_filtered |  4.202 | 22.351 | 27.621 | 0.969 |             4.036 |            4.268 |      2.394 |               2.788 |            7.560 |           11.156 |

Holdout rows {'rows': 599, 'groups': 23, 'consistent_rows': 575, 'consistent_coverage_pct': 95.99, 'ood_rows': 21}. Opened once; results did not feed back into features, tuning or selection.

Historical context, not head-to-head: Different (burned) legacy test set; the Tuned RF trained on some new-holdout groups, so it is NOT a head-to-head comparison.

## 9. Explainability and uncertainty

- TreeSHAP on the fitted regressor in transformed-target space, mapped exactly to mm via the per-row affine inverse (T1: x R0; T2: x (-H), sign reversed); one-hot columns summed per source feature. Maximum additivity error {'holdout': 2.8421709430404007e-12, 'train_sample': 4.661160346586257e-12} mm (tolerance 1e-06 mm; 1e-6 mm for float64 tree models; XGBoost computes in single precision, so for it the bound is relaxed to 5e-3 mm and the observed error is reported).
- base_mm is instance-specific for T1/T2 (a + b*E[z]); it is constant only for T0.
- Top-10 mean |SHAP| (mm): {'load_percent': 22.352, 'pressure_psi': 7.354, 'relative_inflation': 5.537, 'rim_code': 1.745, 'ply_material': 1.018, 'flexion_class': 0.991, 'carcass_strength_index': 0.694, 'qty_plies': 0.647, 'ply_reinforcement_index': 0.625, 'rim_width': 0.6}
- Binned dependence, mean SHAP in mm: {'load_percent': {'(39.81, 71.667]': 28.63, '(71.667, 103.333]': 0.44, '(103.333, 135.0]': -5.22, '(135.0, 166.667]': -19.02, '(198.333, 230.0]': -48.54}, 'pressure_psi': {'(5.898, 23.0]': -13.63, '(23.0, 40.0]': 1.12, '(40.0, 57.0]': 5.92, '(57.0, 74.0]': 7.66, '(74.0, 91.0]': 11.19, '(91.0, 108.0]': 11.14}, 'relative_inflation': {'(0.117, 0.432]': -25.79, '(0.432, 0.746]': -7.21, '(0.746, 1.059]': 1.24, '(1.059, 1.373]': 6.3, '(1.373, 1.686]': 6.05, '(1.686, 2.0]': 8.32}}
- Figures are in `reports/v2/figures/`. Individual case studies are in the private folder.
- Uncertainty: split-conformal style relative intervals from group-CV OOF residuals.
  score_i = |y_i - yhat_i| / yhat_i  on the training split (fold set size_seed0, finalist final params)
  q = ceil((n+1)(1-alpha))/n empirical quantile;  interval = yhat * (1 -/+ q)
Validity assumes exchangeability of tyre groups; residuals within a group are correlated, so coverage is
checked empirically on the holdout overall, per OD band and per group. Not exposed by the API.
  - 90%: ±4.62% (median ±25.9 mm). Holdout coverage 88.8%; by OD band {'<1100': 0.97, '1100-1400': 0.809, '1400-1700': 0.963, '>1700': 0.95}; 5/23 groups fall more than 10 pp below nominal.
  - 80%: ±2.93% (median ±16.4 mm). Holdout coverage 77.3%; by OD band {'<1100': 0.896, '1100-1400': 0.646, '1400-1700': 0.866, '>1700': 0.938}; 10/23 groups fall more than 10 pp below nominal.
- Status: **Empirical coverage within +/-5 pp of nominal 90% on the holdout; per-group coverage varies (within-group residual correlation). API keeps confidence=None.**

## 10. Deployment compatibility and leakage audit

- Parity (batch vs per-record, 599 holdout rows):
  - max feature difference 0.0
  - categorical mismatches 0
  - max prediction difference 1.1368683772161603e-13 mm
  - per-record SHAP additivity 9.09e-13 mm
- Input columns (39): no forbidden names. The fitted `feature_names_in_` are also clean; code-scan hits: none.
- Registry: {'added': 'model-v2-candidate-20261005_000314', 'backup': 'model_registry.backup_20261005_001604.json'}. The candidate is `isSelected: false` and `servable: false`.
- Existing artifacts:
  - The served Tuned RF, the tuned XGB/CatBoost pipelines and Baseline v1 each take exactly the 29 approved inputs. None of them uses force, deflection or the target.
  - **Leak in archived entries:** model-stacking-cond, model-catboost-cond, model-rf-cond, model-xgb-cond and `models/slr_stacking_bundle.pkl` use `force_kgf`. They are not served, but the UI's model list still shows their force-based metrics. Relabelling or removing them is the owner's decision.
- API smoke tests (12_api_smoke_http.json, 12_api_smoke_in-process.json):
  - `/predict` and `/what-if` match the pre-change snapshot exactly, including SHAP sums.
  - Selecting a bogus id or the candidate returns 400; selecting the served model returns 200.
- UI type-check shows 6 errors, all in components untouched by v2 (Select `onValueChange` typing). The edited `ui/lib/store.ts` has none.
- API changes, all with unchanged response schemas:
  - `/api/models/select` now returns 400 for ids it cannot serve.
  - Metrics in `/predict` and `/telemetry` are read from the registry, and telemetry labels them 'legacy holdout'.
  - The UI reverts an optimistic selection when the backend rejects it.
- The served model is unchanged.

## 11. Limitations and prioritised next experiments

1. **Record the campaign reference load** (rated load / load index at the test pressure) as a design-time input. Load% is relative to a reference that differs between campaigns, which leaves irreducible ambiguity under the current force-excluded policy.
2. **Fix or confirm the flagged '100%' rows at the source.** Most of them look like 30% load points.
3. **Supply uniquely keyed additional parameters** (spec or variant id present in both datasets) covering most sizes, or new SLR tests that carry them.
4. **Add more small-OD (<750 mm) and IF/VF tyres.** The holdout contains neither. In CV the 2 small-OD groups reach 0.77% with the T2 target, but that rests on only 2 groups. The largest CV errors fall 15–30 mm of OD away from the nearest training size, so denser coverage of the size range should help.
5. **Physics-informed baselines** using design-time load capacity, if that becomes available, and monotonic constraints (SLR decreasing in load, increasing in pressure).
6. **Decide explicitly** whether load%/pressure are valid inputs; project documents conflict with the shipped models.