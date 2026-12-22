# Exploratory data analysis (development set)

671 tests, 220 Sizes. Hold-out rows are excluded from every figure and statistic here. Tests within a Size are not independent, so p-values below are descriptive, not confirmatory. Correlation is association, not causation.

## Target distribution

![](figures/01_target_distribution.png)

| n | mean | median | std | skewness | excess_kurtosis | share_at_5_most_common_values | below_10h |
|---|---|---|---|---|---|---|---|
| 671 | 93.184 | 95.000 | 33.127 | 0.133 | 0.484 | 0.554 | 4 |

55% of development tests end exactly at one of five values (95, 150, 87, 47, 75 h): planned schedule lengths. The target is a mixture of censored schedule ends and failure times; this, not noise in the predictors, is its dominant structure.

### Numeric distributions: tyre specification

![](figures/02_numeric_distributions_0_tyre_specification.png)

### Numeric distributions: construction

![](figures/02_numeric_distributions_1_construction.png)

### Numeric distributions: physical properties

![](figures/02_numeric_distributions_2_physical_properties.png)

### Numeric distributions: initial test conditions

![](figures/02_numeric_distributions_3_initial_test_conditions.png)

### Numeric distributions: engineered

![](figures/02_numeric_distributions_4_engineered.png)

Most skewed numeric features: Breaker Angle (deg) (Spec) (4.1), Ply OP Angle (deg) (Spec) (-3.0), Ply IP Angle (deg) (Spec) (-2.9), FE Load per Pressure (2.7), FE Carcass Strength per Load (2.7), FE Load per Weight (2.0), FE Bead Wires per Load (1.9), FE Turn-up Ratio (1.7), Rubber SW F (Layout, mm) (1.5), Carcass Shoulder M1 (Layout, mm) (1.3).

## Categorical frequencies

![](figures/03_categorical_frequencies.png)

## Missing-value patterns

![](figures/04_missing_heatmap.png)

Blanks come in blocks (by Size and construction): e.g. VF/IF, CHO/CFO/NRO and Ply Rating are filled only for some product lines, Turn-up Ply2/Ply3 only for multi-turn-up constructions. Strongest co-missing pairs: LI 2 & SS 2 (1.00), Breaker Cord Type & Breaker Cord Family (1.00), Breaker Cord Family & Breaker Cord EPI (1.00), Breaker Cord Type & Breaker Cord EPI (1.00), Hardness Tread & Hardness SW (0.99).

## Correlation with the target

![](figures/06_target_correlations.png)

![](figures/05_correlation_heatmap_pearson.png)

![](figures/05_correlation_heatmap_spearman.png)

| index | pearson | spearman | spearman_p | n |
|---|---|---|---|---|
| Turn-up Height Ply3 Q3 (Layout, mm) | -0.252 | -0.297 | 0.000 | 150 |
| FE Carcass Strength per Load | 0.182 | 0.260 | 0.000 | 655 |
| Rubber Off-Shoulder C5 (Layout, mm) | -0.164 | -0.218 | 0.000 | 485 |
| FE Bead Wires per Load | 0.122 | 0.201 | 0.000 | 655 |
| Rubber Off-Shoulder C6 (Layout, mm) | -0.088 | -0.197 | 0.001 | 308 |
| Rubber Off-Shoulder C4 (Layout, mm) | -0.153 | -0.188 | 0.000 | 637 |
| Qty of Breakers | -0.131 | -0.186 | 0.000 | 645 |
| Load 100% (kgf) | -0.204 | -0.182 | 0.000 | 671 |
| LI 1 | -0.181 | -0.182 | 0.000 | 671 |
| Under Tread Shoulder UT1 (Layout, mm) | -0.154 | -0.182 | 0.000 | 640 |
| FE Breaker Reinforcement | -0.111 | -0.172 | 0.000 | 623 |
| FE Load per Envelope | -0.208 | -0.166 | 0.000 | 666 |
| Rubber SW F (Layout, mm) | -0.202 | -0.151 | 0.000 | 655 |
| Total Centre (Layout, mm) | -0.083 | -0.149 | 0.000 | 655 |
| Rubber Off-Shoulder C3 (Layout, mm) | -0.121 | -0.145 | 0.000 | 655 |
| Carcass Centre M (Layout, mm) | -0.143 | -0.134 | 0.001 | 655 |
| FE Load per Pressure | -0.120 | -0.133 | 0.001 | 671 |
| Turn-up Height Ply2 Q2 (Layout, mm) | -0.126 | -0.132 | 0.008 | 399 |
| Rubber Off-Shoulder C2 (Layout, mm) | -0.103 | -0.132 | 0.001 | 654 |
| Initial Circumference (mm) | -0.086 | -0.130 | 0.001 | 671 |

The strongest monotonic association of any pre-test feature with Total Duration is |rho| = 0.30. 4 features reach |rho| >= 0.2 (descriptive p < 0.01): Turn-up Height Ply3 Q3 (Layout, mm), FE Carcass Strength per Load, Rubber Off-Shoulder C5 (Layout, mm), FE Bead Wires per Load. No single feature explains more than 9% of the rank variance.

## Feature versus target (top 12 by |Spearman|)

![](figures/07_feature_vs_target.png)

Every panel shows the same horizontal bands at 95, 150 and 87 h across the whole range of the feature: the schedule end points do not move with tyre design.

## Pairwise relationships

![](figures/08_pairplot_top5.png)

## Target across tyre types and construction categories

![](figures/09_target_by_category.png)

| category | levels (n>=5) | Kruskal-Wallis H | p (descriptive) | epsilon-squared |
|---|---|---|---|---|
| Construction Breaker / Belt (B) | 10 | 45.544 | 0.000 | 0.057 |
| Tread Compound Code | 10 | 39.177 | 0.000 | 0.050 |
| Breaker Cord Family | 6 | 21.318 | 0.001 | 0.025 |
| Size Format | 3 | 17.950 | 0.000 | 0.024 |
| Tyre Type | 2 | 16.211 | 0.000 | 0.023 |
| Rim Code | 7 | 16.731 | 0.010 | 0.016 |
| SS 1 | 3 | 12.015 | 0.003 | 0.015 |
| TL/TT | 2 | 8.867 | 0.003 | 0.012 |
| Construction Turn-down (D) | 3 | 8.301 | 0.016 | 0.009 |
| Construction Turn-up (U) | 5 | 7.472 | 0.113 | 0.005 |
| Breaker Cord Type | 3 | 4.280 | 0.118 | 0.003 |
| Belt Type | 2 | 0.056 | 0.813 | -0.001 |

## Target across sizes and load indices

![](figures/10_target_by_size_and_load_index.png)

Within-Size spread is large: across the 119 Sizes with 2+ tests, the median within-Size standard deviation is 26.0 h (overall SD 33.1 h). The same size tested twice often ends at different schedule points (e.g. 87 h vs 150 h).

## Outlier analysis

![](figures/11_target_outliers.png)

196 development tests fall outside 1.5 IQR ([51.8, 121.2] h): 122 long (mostly the 150 h schedule) and 74 short (early failures or short high-load protocols). They are real test outcomes and are kept; models are compared on MAE and MedAE as well as RMSE so a few extremes cannot decide the ranking.

## Multicollinearity

59 of 78 numeric features have VIF > 10 and 25 exceed 100; 83 feature pairs have |Spearman| > 0.9. Largest VIFs:

| index | VIF |
|---|---|
| Tyre OD (mm) | 97137859.000 |
| Rim Diameter (in) | 39001906.100 |
| Sec. Height (mm) | 27074637.800 |
| Initial Circumference (mm) | 1839478.000 |
| Ply IP Cord Denier (num) | 8488.700 |
| Ply OP Cord Denier (num) | 8373.400 |
| Nominal Section Width (mm) | 573.500 |
| Rim Width (in) | 452.100 |
| Rubber Off-Shoulder C2 (Layout, mm) | 441.400 |
| Total Centre (Layout, mm) | 360.900 |
| Total Shoulder (Layout, mm) | 357.100 |
| Rubber Off-Shoulder C3 (Layout, mm) | 342.500 |
| Width (mm) | 301.800 |
| FE Carcass Strength Index | 288.000 |
| FE Bead Wires | 274.300 |

Most redundant pairs (|Spearman| > 0.9):

| feature A | feature B | spearman |
|---|---|---|
| Ply IP Cord Denier (num) | Ply OP Cord Denier (num) | 1.000 |
| Tyre OD (mm) | Initial Circumference (mm) | 1.000 |
| Turn-up Height Ply2 Q2 (Layout, mm) | Turn-up Height Ply3 Q3 (Layout, mm) | 1.000 |
| LI 1 | Load 100% (kgf) | 0.999 |
| Turn-up Height Ply1 Q1 (Layout, mm) | Turn-up Height Ply3 Q3 (Layout, mm) | 0.999 |
| Turn-up Height Ply1 Q1 (Layout, mm) | Turn-up Height Ply2 Q2 (Layout, mm) | 0.999 |
| Ply IP Angle (deg) (Spec) | Ply OP Angle (deg) (Spec) | 0.998 |
| Breaker Width #1 (Layout, mm) | Breaker Width #2 (Layout, mm) | 0.997 |
| Tyre Weight Plant Spec. (kg) | Weight (kgf) | 0.997 |
| Rubber Shoulder C1 (Layout, mm) | Total Shoulder (Layout, mm) | 0.996 |
| Tyre Weight D&D Spec. (kg) | Tyre Weight Plant Spec. (kg) | 0.996 |
| Tyre Weight D&D Spec. (kg) | Weight (kgf) | 0.994 |
| Ply IP EPI (Spec) | Ply OP EPI (Spec) | 0.994 |
| Rubber Off-Shoulder C2 (Layout, mm) | Rubber Off-Shoulder C3 (Layout, mm) | 0.993 |
| Nominal Section Width (mm) | Width (mm) | 0.991 |
| Rubber Off-Shoulder C3 (Layout, mm) | Rubber Off-Shoulder C4 (Layout, mm) | 0.989 |
| Rubber Off-Shoulder C2 (Layout, mm) | Total Shoulder (Layout, mm) | 0.989 |
| Rubber Centre AA (Layout, mm) | Total Centre (Layout, mm) | 0.989 |
| Rubber Shoulder C1 (Layout, mm) | Rubber Off-Shoulder C2 (Layout, mm) | 0.989 |
| LI 1 | LI 2 | 0.984 |
| Nominal Section Width (mm) | Breaker Width #2 (Layout, mm) | 0.984 |
| Breaker Width #2 (Layout, mm) | Width (mm) | 0.984 |
| LI 2 | Load 100% (kgf) | 0.983 |
| Width (mm) | Rim Width (in) | 0.983 |
| Drum Set | Toe to Toe Width (Layout, mm) | 0.982 |

Redundant groups are physically expected: OD / Initial Circumference (= pi x OD), spec weight D&D / Plant, OD / rim diameter / section height, Load 100% / load index, the IP/OP ply pairs. Highly correlated features are not removed by default (they can carry different information, e.g. measured vs specified weight); the multicollinearity-reduced feature set is evaluated as one option in step 3, with the filter fitted inside each training fold.
