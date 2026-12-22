# Deflection: formulation and algorithm screen (development set, GroupKFold(5) by Size)

| stage | candidate | MAE | MAE_std | RMSE | R2 | MAPE_% | MedAE | MAE_Bias | MAE_Radial | MAPE_Bias_% | seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A formulation | Dummy mean (mm) | 33.536 | 0.602 | 42.155 | -0.010 | 56.494 | 29.683 | 31.491 | 33.944 | 54.498 | 2.300 |
| A formulation | Physics log-linear ridge: ln(defl) ~ ln F, ln P, geometry, design | 8.306 | 2.006 | 13.378 | 0.891 | 10.421 | 4.909 | 15.326 | 6.579 | 19.346 | 1.700 |
| A formulation | LightGBM / direct mm / base features only | 5.837 | 0.525 | 8.232 | 0.961 | 7.950 | 4.088 | 9.501 | 5.176 | 13.797 | 7.500 |
| A formulation | LightGBM / mm | 4.368 | 0.453 | 6.819 | 0.973 | 5.880 | 2.717 | 7.791 | 3.810 | 11.346 | 6.800 |
| A formulation | LightGBM / log | 4.357 | 0.594 | 6.886 | 0.973 | 5.768 | 2.638 | 7.826 | 3.777 | 11.060 | 6.900 |
| A formulation | LightGBM / ratio | 5.214 | 0.376 | 9.005 | 0.951 | 6.917 | 3.252 | 7.959 | 4.663 | 11.661 | 7.200 |
| A formulation | LightGBM / logratio | 5.209 | 0.279 | 9.180 | 0.948 | 6.713 | 3.219 | 7.960 | 4.698 | 11.400 | 7.400 |
| A formulation | ExtraTrees / mm | 4.289 | 0.596 | 6.508 | 0.976 | 5.728 | 2.754 | 6.822 | 3.931 | 10.063 | 10.000 |
| A formulation | ExtraTrees / log | 4.297 | 0.718 | 6.553 | 0.975 | 5.642 | 2.730 | 6.773 | 3.963 | 9.842 | 11.000 |
| A formulation | Curve-parameter (two-stage power law) / LightGBM | 5.529 | 0.691 | 8.006 | 0.963 | 7.536 | 3.810 | 8.321 | 5.141 | 12.362 | 8.100 |
| A formulation | Physics ridge + LightGBM residual boosting (log) | 8.171 | 1.831 | 13.199 | 0.895 | 10.308 | 4.825 | 15.157 | 6.471 | 19.224 | 5.400 |
| B algorithm | CatBoost / log | 4.206 | 0.821 | 6.814 | 0.973 | 5.545 | 2.484 | 7.469 | 3.705 | 10.372 | 18.600 |
| B algorithm | XGBoost / log | 4.319 | 0.535 | 6.614 | 0.975 | 5.760 | 2.705 | 7.971 | 3.761 | 11.246 | 10.200 |
| B algorithm | HistGradientBoosting / log | 4.426 | 0.657 | 6.791 | 0.974 | 5.873 | 2.769 | 8.146 | 3.786 | 11.301 | 16.300 |
| B algorithm | RandomForest / log | 4.467 | 0.525 | 6.767 | 0.974 | 5.874 | 2.880 | 6.980 | 4.112 | 10.084 | 19.900 |
| B algorithm | CatBoost / mm | 4.153 | 0.652 | 6.552 | 0.975 | 5.610 | 2.643 | 6.839 | 3.737 | 9.842 | 17.900 |
| B algorithm | XGBoost / mm | 4.296 | 0.495 | 6.627 | 0.975 | 5.752 | 2.722 | 7.775 | 3.788 | 11.117 | 6.900 |
| B algorithm | HistGradientBoosting / mm | 4.410 | 0.545 | 6.815 | 0.974 | 5.902 | 2.781 | 8.105 | 3.795 | 11.538 | 15.900 |
| B algorithm | RandomForest / mm | 4.433 | 0.426 | 6.712 | 0.974 | 5.870 | 2.834 | 6.868 | 4.096 | 10.010 | 19.800 |
| C refinement | LightGBM / mm / monotone (up in force, down in pressure) | 4.444 | 0.537 | 6.946 | 0.972 | 5.975 | 2.789 | 7.971 | 3.863 | 11.241 | 19.500 |
| C refinement | CatBoost / mm / separate Bias and Radial models | 4.648 | 0.998 | 7.457 | 0.968 | 6.699 | 2.760 | 9.809 | 3.711 | 15.377 | 44.700 |

Grouping diagnostic: {"configuration": "CatBoost | mm", "group_by_physical_tyre": {"MAE": 2.5767, "R2": 0.9879, "MAPE_%": 3.5403}, "group_by_size": {"cv_MAE_mean": 4.1528, "cv_R2_mean": 0.9752}, "note": "Grouping by physical tyre lets sister tyres of the same Size sit in training; the gap measures how much a seen Size helps. Size grouping (strict) is used for all model selection."}
