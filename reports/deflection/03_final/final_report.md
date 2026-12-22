# Deflection: tuning, hold-out evaluation and explainability

## Nested tuning

| configuration | untuned CV MAE | nested tuned CV MAE | nested tuned CV MAE std | nested MAPE % | nested R2 | best params (full-dev search) | decision |
|---|---|---|---|---|---|---|---|
| CatBoost / mm | 4.1528 | 4.1971 | 0.6495 | 5.6224 | 0.9751 | {"depth": 4, "iterations": 2385, "l2_leaf_reg": 7.277150634170934, "learning_rate": 0.03747971533796248, "random_strength": 1.0401360423556216} | keep defaults (tuning did not lower nested MAE) |
| ExtraTrees / mm | 4.2892 | 4.2381 | 0.6148 | 5.6594 | 0.9760 | {"max_features": 0.7322370567394015, "min_samples_leaf": 2, "n_estimators": 321} | use tuned params |

## Shortlist (frozen before the hold-out) and hold-out results

| candidate | holdout_MAE | holdout_RMSE | holdout_R2 | holdout_MedAE | holdout_MAPE_% | cv_MAE_mean | cv_MAE_std | models | fit_s | predict_ms_per_row | selected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CatBoost | 4.9825 | 7.1042 | 0.9766 | 3.4796 | 5.4945 | 4.1528 | 0.6516 | 1 | 4.1000 | 0.0050 | False |
| ExtraTrees | 5.4219 | 7.5897 | 0.9732 | 3.9134 | 6.1283 | 4.2365 | 0.6051 | 1 | 3.2000 | 0.0300 | False |
| Mean ensemble | 5.0639 | 7.1782 | 0.9761 | 3.5469 | 5.6344 | 4.0466 | 0.5749 | 2 | 7.4000 | 0.0300 | True |

**Selected: Mean ensemble.** Selection rule: lowest hold-out MAE; within 2% the lower CV MAE std, then fewer models.

![](actual_vs_predicted.png)

![](residuals.png)

![](error_by_slice.png)

## Errors by slice

By tyre type:

| Tyre Type | rows | MAE | MAPE_% | mean_residual |
|---|---|---|---|---|
| Bias | 468.000 | 6.860 | 6.938 | 4.862 |
| Radial | 1628.000 | 4.548 | 5.260 | 1.103 |

By load step:

| Load % | rows | MAE | MAPE_% | mean_residual |
|---|---|---|---|---|
| <=60% | 434.000 | 3.094 | 6.332 | 0.430 |
| 60-100% | 505.000 | 4.423 | 5.535 | 1.604 |
| 100-150% | 489.000 | 6.037 | 5.462 | 2.688 |
| >150% | 370.000 | 8.268 | 5.232 | 5.361 |

By pressure:

| Pressure (PSI) | rows | MAE | MAPE_% | mean_residual |
|---|---|---|---|---|
| <=20 psi | 337.000 | 5.078 | 5.242 | -0.393 |
| 20-30 | 539.000 | 6.621 | 6.838 | 2.916 |
| 30-45 | 495.000 | 5.333 | 5.752 | 3.782 |
| >45 | 725.000 | 3.716 | 4.841 | 1.048 |

Worst Sizes:

| Size | rows | MAE | MAPE_% | mean_residual |
|---|---|---|---|---|
| 650/85R42 | 18.000 | 10.956 | 9.763 | -10.956 |
| 420/70R30 | 22.000 | 9.600 | 17.200 | -9.600 |
| 23.1-30 | 312.000 | 8.369 | 8.226 | 7.643 |
| 710/55R34 | 24.000 | 7.865 | 7.413 | -7.865 |
| 520/85R46 | 12.000 | 7.209 | 10.449 | -7.069 |
| 650/85R38 | 48.000 | 7.147 | 6.821 | 7.147 |
| 800/60R32 | 66.000 | 6.748 | 8.577 | -5.925 |
| 320/70R28 | 22.000 | 6.455 | 10.892 | -5.988 |
| 600/50R22.5 | 350.000 | 6.192 | 5.870 | 5.177 |
| 460/85R26 | 24.000 | 6.117 | 8.417 | -6.117 |

Largest single errors:

| Size | Tyre Type | Pressure (PSI) | Load % | Force (kgf) | actual | predicted | residual |
|---|---|---|---|---|---|---|---|
| 23.1-30 | Bias | 25.00 | 230.00 | 7935.00 | 195.94 | 152.52 | 43.42 |
| 23.1-30 | Bias | 25.00 | 230.00 | 7935.00 | 195.94 | 152.52 | 43.42 |
| 23.1-30 | Bias | 25.00 | 230.00 | 7935.00 | 195.94 | 152.52 | 43.42 |
| 23.1-30 | Bias | 25.00 | 200.00 | 6900.00 | 172.40 | 134.78 | 37.62 |
| 23.1-30 | Bias | 25.00 | 200.00 | 6900.00 | 172.40 | 134.78 | 37.62 |
| 23.1-30 | Bias | 25.00 | 200.00 | 6900.00 | 172.40 | 134.78 | 37.62 |
| 23.1-30 | Bias | 25.00 | 230.00 | 7935.00 | 184.88 | 152.52 | 32.36 |
| 23.1-30 | Bias | 25.00 | 230.00 | 7935.00 | 184.88 | 152.52 | 32.36 |
| 23.1-30 | Bias | 25.00 | 230.00 | 7935.00 | 184.88 | 152.52 | 32.36 |
| 23.1-30 | Bias | 25.00 | 150.00 | 5175.00 | 134.08 | 104.29 | 29.79 |
| 23.1-30 | Bias | 25.00 | 150.00 | 5175.00 | 134.08 | 104.29 | 29.79 |
| 23.1-30 | Bias | 25.00 | 150.00 | 5175.00 | 134.08 | 104.29 | 29.79 |

## Physical consistency

Predicted deflection rises with force in 100.0% of hold-out sweeps (observed load steps) and in 100.0% of sweeps on a dense 40-230% load grid (no drop larger than 0.5 mm).

## SHAP

![](shap_importance.png)

| index | member 1 (mm) | member 2 (mm) |
|---|---|---|
| FE Load-to-inflation | 18.242 | 13.726 |
| FE Force per Pressure | 7.578 | 11.472 |
| Force (kgf) | 6.612 | 4.800 |
| FE log Force | 4.847 | 5.196 |
| Load % | 2.311 | 3.940 |
| FE Weight per Envelope | 1.434 | 0.090 |
| Belt Type | 0.469 | 0.659 |
| FE Rim Width Ratio | 0.985 | 0.129 |
| Pressure (PSI) | 0.507 | 0.452 |
| FE log Pressure | 0.406 | 0.504 |
| FE Load100 per Pressure | 0.365 | 0.369 |
| Breaker Cord Type | 0.395 | 0.252 |
| Width (mm) | 0.436 | 0.155 |
| Ply OP Cord Denier (num) | 0.257 | 0.265 |
| Ply IP Cord Denier (num) | 0.250 | 0.242 |
| Breaker Cord Family | 0.279 | 0.204 |
| Cured Mat Under Bead (Layout, mm) | 0.407 | 0.073 |
| Breaker Angle (deg) (Spec) | 0.336 | 0.117 |
| Ply Rating (num) | 0.048 | 0.351 |
| FE Section Ratio (H/W) | 0.373 | 0.025 |
