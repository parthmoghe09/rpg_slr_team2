# Final hold-out evaluation (iteration 7)

Hold-out: 161 tests in 55 Sizes never used in steps 2-3. The shortlist was frozen in step 3 (2026-11-02 09:15:49). Hold-out evaluation count: 2.

| candidate | holdout_MAPE_% | holdout_MAE | holdout_RMSE | holdout_R2 | holdout_MedAE | holdout_MAPE_% (tests >= 10 h) | cv_MAE_mean | cv_MAE_std | cv_MAPE_% | cv_R2 | models_in_candidate | predict_ms_per_test | selected |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| I6 Group stacking (top 3 tuned, NN-ridge meta) | 40.762 | 26.392 | 37.235 | 0.038 | 18.270 | 40.762 | 21.469 | 2.878 | 49.937 | 0.160 | 4.000 | 0.430 | False |
| I6 Mean ensemble (top 3 tuned) | 42.111 | 26.267 | 36.836 | 0.058 | 18.422 | 42.111 | 21.645 | 2.855 | 51.688 | 0.178 | 4.000 | 0.338 | True |
| I5 ExtraTrees tuned (15 splits, params from full-dev search) | 42.287 | 26.206 | 37.157 | 0.042 | 17.740 | 42.287 | 21.752 | 3.255 | 52.058 | 0.153 | 1.000 | 0.192 | False |
| reference: development median (not a candidate) | 43.017 | 26.575 | 38.156 | -0.010 | 18.670 | 43.017 |  |  |  |  |  |  |  |

**Selected: I6 Mean ensemble (top 3 tuned).** Goal (MAPE < 3.0% and R2 > 0.95) met: **False**.

![](actual_vs_predicted.png)

![](residuals.png)

![](error_by_tyre_type_band_and_size.png)

## Systematic over- and under-prediction

| duration band | tests | MAE | mean_residual | MAPE |
|---|---|---|---|---|
| < 50 h | 19 | 58.240 | -58.240 | 218.180 |
| 50-85 h | 27 | 15.700 | -14.530 | 22.190 |
| 85-95 h | 18 | 10.000 | -6.740 | 11.480 |
| = 95 h | 44 | 8.630 | -3.210 | 9.090 |
| 95-140 h | 17 | 22.700 | 21.030 | 19.200 |
| >= 140 h | 36 | 48.690 | 48.690 | 30.620 |

| Tyre Type | tests | MAE | mean_residual | MAPE |
|---|---|---|---|---|
| BIAS | 13 | 41.390 | -41.390 | 98.290 |
| RADIAL | 148 | 24.940 | 5.990 | 37.180 |

By recorded test result (post-test, used for error analysis only):

| Test Result | tests | MAE | mean_residual | MAPE |
|---|---|---|---|---|
| FAIL | 12 | 29.350 | -21.580 | 71.390 |
| PASS | 148 | 26.070 | 4.240 | 39.850 |

MAPE is computed on all 161 hold-out tests; 0 of them last under 10 h. MAPE excluding those: 42.1% (shown for transparency, not used for selection).
