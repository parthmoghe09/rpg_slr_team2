# Endurance: candidate comparison and tuning (development set, 15 group-CV splits by Size)

Feature set A = design/geometry/rim/pressure/rated load (+ engineered); B = A + verified stage-1 settings. Baselines: median / prior / constant risk, the stage-1 load-step median, and for Final Stage Load (kg) the rated load x median ratio. Reliability rules (fixed before the hold-out): {"regression": "CV MAE >= 20% below the best baseline's CV MAE, AND hold-out MAE >= 20% below that baseline's hold-out MAE, AND hold-out R2 >= 0.5", "classification": "CV ROC-AUC >= 0.75 AND hold-out ROC-AUC >= 0.75 AND hold-out PR-AUC >= 2 x prevalence", "survival": "CV concordance >= 0.70 AND hold-out concordance >= 0.70"}

## total_duration

| learner | feature_set | MAE | RMSE | R2 | MedAE | MAPE_% | seconds |
|---|---|---|---|---|---|---|---|
| Dummy (median) | A design | 22.400 | 32.758 | -0.009 | 12.573 | 53.537 | 0.900 |
| Ridge | A design | 23.868 | 30.992 | 0.096 | 18.324 | 53.963 | 1.100 |
| ExtraTrees | A design | 21.858 | 29.970 | 0.154 | 14.528 | 52.051 | 6.100 |
| LightGBM | A design | 22.779 | 30.513 | 0.121 | 16.294 | 52.129 | 2.800 |
| CatBoost | A design | 22.170 | 30.148 | 0.144 | 15.580 | 53.109 | 31.200 |
| XGBoost | A design | 22.466 | 30.370 | 0.129 | 15.659 | 52.322 | 5.000 |
| Ridge | B design + stage-1 settings | 23.183 | 30.137 | 0.143 | 17.737 | 44.862 | 1.200 |
| ExtraTrees | B design + stage-1 settings | 21.818 | 30.175 | 0.142 | 14.224 | 52.411 | 7.100 |
| LightGBM | B design + stage-1 settings | 22.964 | 30.981 | 0.092 | 16.173 | 51.524 | 3.200 |
| CatBoost | B design + stage-1 settings | 22.055 | 30.128 | 0.142 | 14.965 | 50.151 | 28.700 |
| XGBoost | B design + stage-1 settings | 22.663 | 30.837 | 0.100 | 15.641 | 51.162 | 4.600 |
| Baseline: median per stage-1 load step | B design + stage-1 settings | 22.494 | 33.348 | -0.049 | 12.758 | 50.912 | 0.000 |

## final_stage_load_pct

| learner | feature_set | MAE | RMSE | R2 | MedAE | MAPE_% | seconds |
|---|---|---|---|---|---|---|---|
| Dummy (median) | A design | 13.350 | 17.086 | -0.085 | 15.657 | 10.078 | 0.300 |
| Ridge | A design | 11.206 | 13.985 | 0.240 | 9.491 | 8.282 | 0.900 |
| ExtraTrees | A design | 10.459 | 13.278 | 0.328 | 8.515 | 8.044 | 6.300 |
| LightGBM | A design | 10.488 | 13.202 | 0.330 | 8.798 | 7.928 | 2.500 |
| CatBoost | A design | 10.454 | 13.350 | 0.314 | 8.986 | 8.028 | 28.200 |
| XGBoost | A design | 10.393 | 13.074 | 0.335 | 8.873 | 7.784 | 4.100 |
| Ridge | B design + stage-1 settings | 11.036 | 14.012 | 0.237 | 9.126 | 8.143 | 1.100 |
| ExtraTrees | B design + stage-1 settings | 10.110 | 12.888 | 0.361 | 8.099 | 7.747 | 6.100 |
| LightGBM | B design + stage-1 settings | 10.329 | 12.991 | 0.351 | 8.874 | 7.814 | 3.100 |
| CatBoost | B design + stage-1 settings | 10.084 | 12.918 | 0.353 | 8.496 | 7.720 | 27.800 |
| XGBoost | B design + stage-1 settings | 10.031 | 12.698 | 0.367 | 8.417 | 7.519 | 4.800 |
| Baseline: median per stage-1 load step | B design + stage-1 settings | 11.918 | 16.658 | -0.035 | 10.957 | 8.999 | 0.000 |

## final_stage_load_kg

| learner | feature_set | MAE | RMSE | R2 | MedAE | MAPE_% | seconds |
|---|---|---|---|---|---|---|---|
| Dummy (median) | A design | 2776.669 | 3470.239 | -0.140 | 2374.767 | 59.989 | 0.200 |
| Ridge | A design | 625.321 | 834.983 | 0.929 | 475.133 | 12.440 | 0.900 |
| ExtraTrees | A design | 596.212 | 864.631 | 0.924 | 419.104 | 10.548 | 5.800 |
| LightGBM | A design | 590.476 | 854.551 | 0.925 | 398.315 | 10.205 | 3.500 |
| CatBoost | A design | 580.284 | 819.291 | 0.934 | 392.371 | 10.365 | 27.200 |
| XGBoost | A design | 579.975 | 835.969 | 0.928 | 396.911 | 9.988 | 4.600 |
| Ridge | B design + stage-1 settings | 622.058 | 838.119 | 0.929 | 473.218 | 12.251 | 1.000 |
| ExtraTrees | B design + stage-1 settings | 600.302 | 871.553 | 0.922 | 406.373 | 10.518 | 5.400 |
| LightGBM | B design + stage-1 settings | 615.178 | 901.403 | 0.916 | 412.353 | 10.623 | 3.700 |
| CatBoost | B design + stage-1 settings | 581.080 | 828.510 | 0.933 | 404.088 | 10.419 | 28.500 |
| XGBoost | B design + stage-1 settings | 595.010 | 864.068 | 0.923 | 406.927 | 10.281 | 4.400 |
| Baseline: median per stage-1 load step | B design + stage-1 settings | 2642.275 | 3346.393 | -0.074 | 2241.340 | 55.138 | 0.000 |
| Baseline: rated load x median ratio | A design | 618.284 | 922.922 | 0.915 | 400.083 | 10.265 | 0.000 |

## test_result_recorded

| learner | feature_set | seconds | ROC_AUC | PR_AUC | prevalence | Brier |
|---|---|---|---|---|---|---|
| Dummy (prior) | A design | 0.300 | 0.500 | 0.112 | 0.112 | 0.100 |
| Logistic (balanced) | A design | 0.400 | 0.767 | 0.326 | 0.112 | 0.120 |
| RandomForest (balanced) | A design | 11.400 | 0.789 | 0.417 | 0.112 | 0.086 |
| ExtraTrees (balanced) | A design | 6.200 | 0.774 | 0.370 | 0.112 | 0.089 |
| LightGBM | A design | 3.000 | 0.784 | 0.434 | 0.112 | 0.099 |
| CatBoost | A design | 15.300 | 0.782 | 0.449 | 0.112 | 0.087 |
| XGBoost | A design | 3.400 | 0.791 | 0.474 | 0.112 | 0.085 |
| Logistic (balanced) | B design + stage-1 settings | 0.400 | 0.835 | 0.488 | 0.112 | 0.093 |
| RandomForest (balanced) | B design + stage-1 settings | 11.700 | 0.882 | 0.692 | 0.112 | 0.057 |
| ExtraTrees (balanced) | B design + stage-1 settings | 6.100 | 0.854 | 0.655 | 0.112 | 0.064 |
| LightGBM | B design + stage-1 settings | 2.300 | 0.881 | 0.669 | 0.112 | 0.066 |
| CatBoost | B design + stage-1 settings | 16.000 | 0.888 | 0.677 | 0.112 | 0.056 |
| XGBoost | B design + stage-1 settings | 3.400 | 0.896 | 0.711 | 0.112 | 0.049 |

## fail_before_95h

| learner | feature_set | seconds | ROC_AUC | PR_AUC | prevalence | Brier |
|---|---|---|---|---|---|---|
| Dummy (prior) | A design | 0.200 | 0.500 | 0.140 | 0.140 | 0.123 |
| Logistic (balanced) | A design | 0.300 | 0.741 | 0.363 | 0.140 | 0.130 |
| RandomForest (balanced) | A design | 9.000 | 0.783 | 0.390 | 0.140 | 0.107 |
| ExtraTrees (balanced) | A design | 4.900 | 0.788 | 0.413 | 0.140 | 0.107 |
| LightGBM | A design | 2.200 | 0.780 | 0.413 | 0.140 | 0.127 |
| CatBoost | A design | 14.000 | 0.729 | 0.377 | 0.140 | 0.124 |
| XGBoost | A design | 2.200 | 0.791 | 0.420 | 0.140 | 0.110 |
| Logistic (balanced) | B design + stage-1 settings | 0.300 | 0.815 | 0.492 | 0.140 | 0.104 |
| RandomForest (balanced) | B design + stage-1 settings | 8.000 | 0.841 | 0.497 | 0.140 | 0.091 |
| ExtraTrees (balanced) | B design + stage-1 settings | 4.800 | 0.844 | 0.566 | 0.140 | 0.086 |
| LightGBM | B design + stage-1 settings | 2.300 | 0.827 | 0.452 | 0.140 | 0.118 |
| CatBoost | B design + stage-1 settings | 14.700 | 0.811 | 0.460 | 0.140 | 0.103 |
| XGBoost | B design + stage-1 settings | 2.700 | 0.840 | 0.481 | 0.140 | 0.095 |

## time_to_failure

| learner | feature_set | seconds | C_index |
|---|---|---|---|
| XGB Cox | A design | 2.000 | 0.798 |
| XGB AFT (normal) | A design | 1.900 | 0.774 |
| XGB AFT (logistic) | A design | 1.900 | 0.784 |
| XGB Cox | B design + stage-1 settings | 2.000 | 0.854 |
| XGB AFT (normal) | B design + stage-1 settings | 2.100 | 0.851 |
| XGB AFT (logistic) | B design + stage-1 settings | 2.000 | 0.856 |
| Baseline: constant risk | A design | 0.000 | 0.500 |
| Baseline: constant risk | B design + stage-1 settings | 0.000 | 0.500 |

## Tuning

| target | learner | feature_set | untuned cv_MAE_mean | tuned cv_MAE_mean (15 splits, params from full-dev search: optimistic) | nested (5 outer folds) | params used | decision | untuned cv_ROC_AUC_mean | tuned cv_ROC_AUC_mean (15 splits, params from full-dev search: optimistic) | untuned cv_C_index_mean | tuned cv_C_index_mean (15 splits, params from full-dev search: optimistic) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| total_duration | ExtraTrees | B design + stage-1 settings | 21.8181 | 21.8151 | {"MAE": 21.6837, "RMSE": 30.0786, "R2": 0.1279, "MedAE": 14.4775, "MAPE_%": 57.5135} | {"max_features": 0.6113875507308892, "min_samples_leaf": 3, "n_estimators": 784} | tuned |  |  |  |  |
| final_stage_load_pct | XGBoost | B design + stage-1 settings | 10.0313 | 9.8620 | {"MAE": 10.1331, "RMSE": 12.8941, "R2": 0.3104, "MedAE": 8.5266, "MAPE_%": 7.5496} | {"colsample_bytree": 0.7328702065331612, "learning_rate": 0.02412470387944659, "max_depth": 5, "min_child_weight": 3, "n_estimators": 634, "subsample": 0.8037724259507192} | tuned |  |  |  |  |
| final_stage_load_kg | XGBoost | A design | 579.9755 | 578.9270 | {"MAE": 569.1962, "RMSE": 815.8447, "R2": 0.9336, "MedAE": 386.3253, "MAPE_%": 9.8375} | {"colsample_bytree": 0.7328702065331612, "learning_rate": 0.02412470387944659, "max_depth": 5, "min_child_weight": 3, "n_estimators": 634, "subsample": 0.8037724259507192} | tuned |  |  |  |  |
| test_result_recorded | XGBoost | B design + stage-1 settings |  |  | {"ROC_AUC": 0.8804, "PR_AUC": 0.6483, "prevalence": 0.1044, "Brier": 0.0525} | {} | untuned (tuning did not help) | 0.8957 | 0.8935 |  |  |
| fail_before_95h | ExtraTrees (balanced) | B design + stage-1 settings |  |  | {"ROC_AUC": 0.8448, "PR_AUC": 0.5292, "prevalence": 0.1404, "Brier": 0.1034} | {"max_features": 0.9790044150731674, "min_samples_leaf": 15, "n_estimators": 489} | tuned | 0.8437 | 0.8585 |  |  |
| time_to_failure | XGB AFT (logistic) | B design + stage-1 settings |  |  | {"C_index": 0.5634} | {"colsample_bytree": 0.8708229999183839, "learning_rate": 0.05091635945818555, "max_depth": 4, "min_child_weight": 3, "n_estimators": 388, "subsample": 0.8029799873905057} | tuned |  |  | 0.8559 | 0.8603 |
