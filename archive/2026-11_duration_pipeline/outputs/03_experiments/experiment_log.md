# Experiment log: iterations 1-6 (development set only)

671 development tests, 220 Sizes. Every row below is scored on the same 15 splits (GroupKFold by Size, 5 folds x 3 repeats) unless marked otherwise. Metrics are means (and standard deviations) over validation folds.

| iteration | experiment | MAPE_% | MAE | MAE_std | RMSE | R2 | R2_std | MedAE | splits |
|---|---|---|---|---|---|---|---|---|---|
| 1 baseline | I1 Dummy (mean) / raw values, base features | 52.894 | 22.656 | 2.566 | 32.804 | -0.013 | 0.017 | 11.825 | 15 |
| 1 baseline | I1 Dummy (median) / raw values, base features | 53.537 | 22.400 | 2.758 | 32.758 | -0.009 | 0.012 | 12.573 | 15 |
| 1 baseline | I1 Ridge / raw values, base features | 55.593 | 24.794 | 2.611 | 32.179 | 0.019 | 0.159 | 19.470 | 15 |
| 1 baseline | I1 ExtraTrees / raw values, base features | 52.094 | 21.907 | 3.165 | 30.059 | 0.149 | 0.135 | 14.458 | 15 |
| 2 cleaning | I2 Ridge / cleaned, base features | 55.132 | 24.438 | 2.952 | 31.670 | 0.051 | 0.170 | 19.027 | 15 |
| 2 cleaning | I2 ExtraTrees / cleaned, base features | 52.027 | 21.938 | 3.097 | 30.089 | 0.148 | 0.129 | 14.591 | 15 |
| 2 cleaning | I2 LightGBM / cleaned, base features | 52.468 | 23.043 | 2.815 | 30.728 | 0.109 | 0.125 | 16.240 | 15 |
| 2 cleaning | I2 LightGBM / raw values, base features | 52.034 | 22.875 | 2.801 | 30.665 | 0.112 | 0.126 | 16.608 | 15 |
| 3 features | I3 ExtraTrees / base eligible / none | 52.027 | 21.938 | 3.097 | 30.089 | 0.148 | 0.129 | 14.591 | 15 |
| 3 features | I3 LightGBM / base eligible / none | 52.468 | 23.043 | 2.815 | 30.728 | 0.109 | 0.125 | 16.240 | 15 |
| 3 features | I3 ExtraTrees / base + engineered / none | 52.051 | 21.858 | 3.181 | 29.970 | 0.154 | 0.139 | 14.528 | 15 |
| 3 features | I3 LightGBM / base + engineered / none | 52.062 | 22.843 | 2.823 | 30.540 | 0.119 | 0.142 | 16.496 | 15 |
| 3 features | I3 ExtraTrees / base + engineered / correlation top-25 | 52.116 | 22.701 | 2.760 | 30.517 | 0.121 | 0.129 | 15.865 | 15 |
| 3 features | I3 LightGBM / base + engineered / correlation top-25 | 53.845 | 24.192 | 2.870 | 31.829 | 0.043 | 0.127 | 18.053 | 15 |
| 3 features | I3 ExtraTrees / base + engineered / collinearity /rho/>0.95 removed | 52.111 | 21.777 | 3.039 | 29.909 | 0.158 | 0.133 | 14.180 | 15 |
| 3 features | I3 LightGBM / base + engineered / collinearity /rho/>0.95 removed | 53.285 | 23.087 | 2.865 | 31.068 | 0.088 | 0.150 | 16.919 | 15 |
| 3 features | I3 ExtraTrees / base + engineered / importance top-25 | 52.209 | 22.005 | 2.804 | 30.061 | 0.148 | 0.136 | 14.650 | 15 |
| 3 features | I3 LightGBM / base + engineered / importance top-25 | 52.055 | 23.169 | 2.348 | 30.783 | 0.105 | 0.120 | 16.957 | 15 |
| 3 features | I3 ExtraTrees / base + engineered / SHAP top-25 | 52.878 | 22.350 | 2.937 | 30.513 | 0.124 | 0.134 | 15.410 | 15 |
| 3 features | I3 LightGBM / base + engineered / SHAP top-25 | 53.067 | 23.374 | 2.439 | 30.868 | 0.102 | 0.096 | 17.230 | 15 |
| 3 features | I3 ExtraTrees / base + engineered / none / log target | 49.346 | 21.736 | 2.853 | 30.410 | 0.128 | 0.126 | 13.645 | 15 |
| 3 features | I3 LightGBM / base + engineered / none / log target | 49.808 | 23.528 | 2.312 | 31.482 | 0.066 | 0.094 | 16.979 | 15 |
| 4 models | I4 Dummy (mean) | 52.894 | 22.656 | 2.566 | 32.804 | -0.013 | 0.017 | 11.825 | 15 |
| 4 models | I4 Dummy (median) | 53.537 | 22.400 | 2.758 | 32.758 | -0.009 | 0.012 | 12.573 | 15 |
| 4 models | I4 Linear regression | 61.758 | 29.601 | 5.410 | 47.824 | -1.427 | 2.104 | 21.683 | 15 |
| 4 models | I4 Ridge | 55.234 | 24.411 | 2.673 | 31.780 | 0.049 | 0.089 | 19.033 | 15 |
| 4 models | I4 ElasticNet | 53.335 | 23.403 | 2.226 | 31.074 | 0.091 | 0.086 | 16.564 | 15 |
| 4 models | I4 Random forest | 52.602 | 22.472 | 2.958 | 30.619 | 0.118 | 0.120 | 15.030 | 15 |
| 4 models | I4 ExtraTrees | 52.051 | 21.858 | 3.181 | 29.970 | 0.154 | 0.139 | 14.528 | 15 |
| 4 models | I4 XGBoost | 52.322 | 22.466 | 2.628 | 30.370 | 0.129 | 0.132 | 15.659 | 15 |
| 4 models | I4 CatBoost | 53.109 | 22.170 | 2.943 | 30.148 | 0.144 | 0.135 | 15.580 | 15 |
| 4 models | I4 LightGBM | 52.062 | 22.843 | 2.823 | 30.540 | 0.119 | 0.142 | 16.496 | 15 |
| 4 models | I4 HistGradientBoosting | 52.051 | 23.014 | 2.591 | 30.758 | 0.107 | 0.126 | 16.781 | 15 |
| 5 tuning | I5 ExtraTrees tuned (nested) | 54.253 | 21.625 | 4.437 | 29.337 | 0.168 | 0.137 | 14.793 | 5 |
| 5 tuning | I5 CatBoost tuned (nested) | 55.271 | 22.132 | 4.108 | 29.706 | 0.150 | 0.110 | 15.674 | 5 |
| 5 tuning | I5 XGBoost tuned (nested) | 55.143 | 22.092 | 3.918 | 29.723 | 0.146 | 0.143 | 15.482 | 5 |
| 5 tuning | I5 ExtraTrees tuned (15 splits, params from full-dev search) | 52.058 | 21.752 | 3.255 | 30.000 | 0.153 | 0.139 | 14.039 | 15 |
| 5 tuning | I5 CatBoost tuned (15 splits, params from full-dev search) | 51.603 | 21.808 | 2.818 | 29.724 | 0.168 | 0.118 | 14.510 | 15 |
| 5 tuning | I5 XGBoost tuned (15 splits, params from full-dev search) | 52.151 | 22.044 | 2.484 | 29.688 | 0.169 | 0.108 | 15.752 | 15 |
| 6 ensembles | I6 Mean ensemble (top 3 tuned) | 51.688 | 21.645 | 2.855 | 29.552 | 0.178 | 0.119 | 14.566 | 15 |
| 6 ensembles | I6 Group stacking (top 3 tuned, NN-ridge meta) | 49.937 | 21.469 | 2.878 | 29.855 | 0.160 | 0.123 | 13.938 | 15 |

## Chosen feature configuration (iteration 3)

| features | selector | mean CV MAE (ExtraTrees, LightGBM) |
|---|---|---|
| base + engineered | none | 22.350 |
| base + engineered | collinearity /rho/>0.95 removed | 22.432 |
| base eligible | none | 22.491 |
| base + engineered | importance top-25 | 22.587 |
| base + engineered | SHAP top-25 | 22.862 |
| base + engineered | correlation top-25 | 23.446 |

{"features": "base + engineered", "selector": "none", "log_target": false, "rule": "lowest mean CV MAE averaged over ExtraTrees and LightGBM; log target kept only if it lowers that mean"}

## Tuning (iteration 5)

| model | untuned MAE (same 5 folds) | nested tuned MAE | untuned MAPE % | nested tuned MAPE % | best inner-CV MAE (full-dev search) | final params |
|---|---|---|---|---|---|---|
| ExtraTrees | 21.465 | 21.625 | 54.126 | 54.253 | 21.339 | {"max_depth": null, "max_features": 0.5109418317515857, "min_samples_leaf": 2, "n_estimators": 352} |
| CatBoost | 21.709 | 22.132 | 55.110 | 55.271 | 21.265 | {"bagging_temperature": 0.8036720768991145, "depth": 6, "iterations": 489, "l2_leaf_reg": 1.453985370564031, "learning_rate": 0.018538412962655976, "random_strength": 1.281323365878769} |
| XGBoost | 21.976 | 22.092 | 53.734 | 55.143 | 21.745 | {"colsample_bytree": 0.43910097707392065, "learning_rate": 0.010150665434429315, "max_depth": 4, "min_child_weight": 19, "n_estimators": 792, "reg_alpha": 0.7004349545230062, "reg_lambda": 9.06485009136763, "subsample": 0.8029799873905057} |

## Fold-wise comparison

![](fold_wise_mae.png)

![](fold_wise_mape.png)

## Diagnostics

```json
{
  "random_row_vs_group_cv": {
    "model": "ExtraTrees",
    "random_row_KFold": {
      "cv_MAPE_%_mean": 32.05130206195862,
      "cv_MAPE_%_std": 9.575062010284391,
      "cv_MAE_mean": 19.34317541060693,
      "cv_MAE_std": 1.6603517625997952,
      "cv_RMSE_mean": 27.113503735457336,
      "cv_RMSE_std": 1.7750536347060368,
      "cv_R2_mean": 0.3179278267286797,
      "cv_R2_std": 0.0870987239895078,
      "cv_MedAE_mean": 12.991520028409093,
      "cv_MedAE_std": 2.2743766561431316
    },
    "group_KFold": {
      "cv_MAPE_%_mean": 52.057917802198475,
      "cv_MAPE_%_std": 32.442709976673704,
      "cv_MAE_mean": 21.751888877905262,
      "cv_MAE_std": 3.2547294056988325,
      "cv_RMSE_mean": 30.000342225705648,
      "cv_RMSE_std": 4.220450159003014,
      "cv_R2_mean": 0.15284064866575534,
      "cv_R2_std": 0.13892688684001603,
      "cv_MedAE_mean": 14.039445785984878,
      "cv_MedAE_std": 3.1683357036430726
    },
    "note": "Random-row CV puts tests of the same Size in train and validation; the gap is the optimism from memorising Sizes."
  },
  "noise_ceiling_identical_specification": {
    "definition": "tests whose every pre-test specification and test-condition field is identical (per-tyre measured dimensions/weight/hardness ignored)",
    "tests": 145,
    "specifications": 63,
    "leave_one_out_same_spec_mean": {
      "MAPE_%": 42.6716080168345,
      "MAE": 18.215229885057468,
      "RMSE": 29.104712025185293,
      "R2": 0.3025546117890985,
      "MedAE": 7.75
    },
    "within_spec_share_of_variance": 0.21048194164958448,
    "examples": [
      "23.02, 25.52, 45.66, 66.79, 74.02",
      "56.48, 63.55, 105.58, 111.32",
      "62.07, 63.12, 64.05, 64.08",
      "91.98, 94.33, 95, 95.06",
      "69.92, 76.71, 90.94",
      "77.14, 80.56, 82.27",
      "14.32, 23.31, 35.1",
      "72.52, 78.5, 79.37"
    ],
    "note": "Identical pre-test inputs, different durations: no pre-test model can fit both. The LOO same-spec mean is the best a perfect pre-test model could do on these tests."
  },
  "schedule_oracle_NOT_A_CANDIDATE": {
    "inputs_added": [
      "Stage 1 Duration (hrs)",
      "Stage 1 Load %",
      "Stage 1 Speed (km/h)",
      "Max Speed (km/h)",
      "PASS"
    ],
    "pre_test_plus_schedule_proxy": {
      "cv_MAPE_%_mean": 50.27700327006419,
      "cv_MAPE_%_std": 37.30283915491789,
      "cv_MAE_mean": 20.224046407110468,
      "cv_MAE_std": 2.565181802896289,
      "cv_RMSE_mean": 28.26942994450458,
      "cv_RMSE_std": 3.412331986534219,
      "cv_R2_mean": 0.246512066246599,
      "cv_R2_std": 0.10086047949497132,
      "cv_MedAE_mean": 12.957152287301566,
      "cv_MedAE_std": 2.8931568249151516
    },
    "schedule_proxy_only": {
      "cv_MAPE_%_mean": 49.6813342772524,
      "cv_MAPE_%_std": 37.508932607814806,
      "cv_MAE_mean": 21.017491385045602,
      "cv_MAE_std": 2.332647232465538,
      "cv_RMSE_mean": 30.004871655022143,
      "cv_RMSE_std": 2.960369249917807,
      "cv_R2_mean": 0.1486221380676366,
      "cv_R2_std": 0.10119049308895728,
      "cv_MedAE_mean": 10.356421632137755,
      "cv_MedAE_std": 3.433573664509449
    },
    "note": "Leaky by construction (post-test fields as a stand-in for the planned schedule and censoring status). Shows where the variance lives; never used for selection or the final model."
  }
}
```

## Shortlist for the one-time hold-out evaluation

| experiment | cv MAE | cv MAE std | cv MAPE % | cv R2 |
|---|---|---|---|---|
| I6 Group stacking (top 3 tuned, NN-ridge meta) | 21.469 | 2.878 | 49.937 | 0.160 |
| I6 Mean ensemble (top 3 tuned) | 21.645 | 2.855 | 51.688 | 0.178 |
| I5 ExtraTrees tuned (15 splits, params from full-dev search) | 21.752 | 3.255 | 52.058 | 0.153 |
