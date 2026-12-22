# Endurance diagnostics: protocol vs design, and transfer across test campaigns (development set)

Row order is used as a proxy for test campaign because no campaign/date column exists. Holding out a whole contiguous block tests whether the failure signal transfers to a campaign the model has not seen.

| block | tests | failure_rate | sizes | median_stage1_load_pct |
|---|---|---|---|---|
| 0 | 68 | 0.029 | 20 | 73.630 |
| 1 | 67 | 0.000 | 31 | 73.260 |
| 2 | 67 | 0.000 | 30 | 74.600 |
| 3 | 67 | 0.478 | 17 | 74.600 |
| 4 | 67 | 0.030 | 33 | 74.000 |
| 5 | 67 | 0.134 | 45 | 74.020 |
| 6 | 66 | 0.000 | 50 | 74.000 |
| 7 | 68 | 0.118 | 49 | 73.830 |
| 8 | 67 | 0.328 | 48 | 74.520 |
| 9 | 67 | 0.045 | 26 | 73.300 |

| target | validation | inputs | learner | ROC_AUC mean | ROC_AUC std | C_index mean | C_index std |
|---|---|---|---|---|---|---|---|
| test_result_recorded | GroupKFold by Size (5x3) | protocol only (stage-1 settings) | XGBoost | 0.843 | 0.105 |  |  |
| test_result_recorded | GroupKFold by Size (5x3) | design only (A) | XGBoost | 0.791 | 0.078 |  |  |
| test_result_recorded | GroupKFold by Size (5x3) | design + protocol (B, shortlisted) | XGBoost | 0.896 | 0.069 |  |  |
| test_result_recorded | 10 contiguous row blocks held out (campaign proxy) | protocol only (stage-1 settings) | XGBoost | 0.803 | 0.152 |  |  |
| test_result_recorded | 10 contiguous row blocks held out (campaign proxy) | design only (A) | XGBoost | 0.722 | 0.255 |  |  |
| test_result_recorded | 10 contiguous row blocks held out (campaign proxy) | design + protocol (B, shortlisted) | XGBoost | 0.796 | 0.313 |  |  |
| fail_before_95h | GroupKFold by Size (5x3) | protocol only (stage-1 settings) | ExtraTrees (balanced) | 0.791 | 0.104 |  |  |
| fail_before_95h | GroupKFold by Size (5x3) | design only (A) | ExtraTrees (balanced) | 0.788 | 0.080 |  |  |
| fail_before_95h | GroupKFold by Size (5x3) | design + protocol (B, shortlisted) | ExtraTrees (balanced) | 0.858 | 0.064 |  |  |
| fail_before_95h | 10 contiguous row blocks held out (campaign proxy) | protocol only (stage-1 settings) | ExtraTrees (balanced) | 0.713 | 0.174 |  |  |
| fail_before_95h | 10 contiguous row blocks held out (campaign proxy) | design only (A) | ExtraTrees (balanced) | 0.660 | 0.315 |  |  |
| fail_before_95h | 10 contiguous row blocks held out (campaign proxy) | design + protocol (B, shortlisted) | ExtraTrees (balanced) | 0.723 | 0.316 |  |  |
| time_to_failure | GroupKFold by Size (5x3) | protocol only (stage-1 settings) | XGB AFT (logistic) |  |  | 0.817 | 0.100 |
| time_to_failure | GroupKFold by Size (5x3) | design only (A) | XGB AFT (logistic) |  |  | 0.784 | 0.093 |
| time_to_failure | GroupKFold by Size (5x3) | design + protocol (B, shortlisted) | XGB AFT (logistic) |  |  | 0.860 | 0.069 |
| time_to_failure | 10 contiguous row blocks held out (campaign proxy) | protocol only (stage-1 settings) | XGB AFT (logistic) |  |  | 0.783 | 0.138 |
| time_to_failure | 10 contiguous row blocks held out (campaign proxy) | design only (A) | XGB AFT (logistic) |  |  | 0.707 | 0.209 |
| time_to_failure | 10 contiguous row blocks held out (campaign proxy) | design + protocol (B, shortlisted) | XGB AFT (logistic) |  |  | 0.760 | 0.261 |
