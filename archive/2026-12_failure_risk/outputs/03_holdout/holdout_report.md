# Endurance: one-time hold-out evaluation per target

Shortlist frozen 2026-12-01 12:12:38; hold-out evaluation count 1. Rules: {"regression": "CV MAE >= 20% below the best baseline's CV MAE, AND hold-out MAE >= 20% below that baseline's hold-out MAE, AND hold-out R2 >= 0.5", "classification": "CV ROC-AUC >= 0.75 AND hold-out ROC-AUC >= 0.75 AND hold-out PR-AUC >= 2 x prevalence", "survival": "CV concordance >= 0.70 AND hold-out concordance >= 0.70"}

| target | kind | model | dev_rows | holdout_rows | holdout_groups | holdout_MAE | holdout_RMSE | holdout_R2 | holdout_MedAE | holdout_MAPE_% | baseline | baseline_holdout_MAE | baseline_holdout_R2 | cv_skill | holdout_skill | cv_MAE | cv_R2 | reliable | top_features | holdout_ROC_AUC | holdout_PR_AUC | holdout_prevalence | holdout_Brier | holdout_balanced_accuracy | holdout_F1_positive | holdout_recall_positive | holdout_precision_positive | holdout_TN | holdout_FP | holdout_FN | holdout_TP | holdout_threshold | cv_ROC_AUC | cv_PR_AUC | holdout_C_index | cv_C_index | AFT P(fail<95h) hold-out ROC_AUC vs 95-h label |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| total_duration | regression | ExtraTrees / B design + stage-1 settings | 671 | 161 | 55 | 25.483 | 35.898 | 0.106 | 17.092 | 37.875 | Dummy (median) | 26.575 | -0.010 | 0.026 | 0.041 | 21.815 | 0.141 | False |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| final_stage_load_pct | regression | XGBoost / B design + stage-1 settings | 670 | 160 | 55 | 11.545 | 15.189 | 0.606 | 8.964 | 10.288 | Baseline: median per stage-1 load step | 15.855 | 0.048 | 0.173 | 0.272 | 9.862 | 0.385 | False |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| final_stage_load_kg | regression | XGBoost / A design | 671 | 161 | 55 | 988.658 | 1861.351 | 0.705 | 454.813 | 18.424 | Baseline: rated load x median ratio | 940.722 | 0.719 | 0.064 | -0.051 | 578.927 | 0.929 | False |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| test_result_recorded | classification | XGBoost / B design + stage-1 settings | 670 | 160 | 55 |  |  |  |  |  |  |  |  |  |  |  |  | True | Stage 1 Load %, FE Load per Envelope, Hardness Tread, FE Shoulder/Centre Gauge, FE Aspect Deviation, FE Width / Nominal | 0.802 | 0.369 | 0.075 | 0.080 | 0.703 | 0.375 | 0.500 | 0.300 | 134.000 | 14.000 | 6.000 | 6.000 | 0.090 | 0.896 | 0.711 |  |  |  |
| fail_before_95h | classification | ExtraTrees (balanced) / B design + stage-1 settings | 432 | 106 | 45 |  |  |  |  |  |  |  |  |  |  |  |  | True | Stage 1 Load %, FE Load per Envelope, Belt Type, Breaker Cord EPI, VF/IF, Rubber Off-Shoulder C5 (Layout, mm) | 0.821 | 0.472 | 0.085 | 0.086 | 0.691 | 0.421 | 0.444 | 0.400 | 91.000 | 6.000 | 5.000 | 4.000 | 0.500 | 0.858 | 0.610 |  |  |  |
| time_to_failure | survival | XGB AFT (logistic) / B design + stage-1 settings | 670 | 160 | 55 |  |  |  |  |  |  |  |  |  |  |  |  | True | Stage 1 Load %, FE Load per Envelope, Hardness Tread, FE Bead Wires per Load, Tyre Weight Plant Spec. (kg), Stage 1 Load (kg) |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 0.786 | 0.860 | 0.775 |

![](fail_before_95h_confusion_matrix.png)

![](final_stage_load_kg_actual_vs_predicted.png)

![](final_stage_load_pct_actual_vs_predicted.png)

![](shap_fail_before_95h.png)

![](shap_test_result_recorded.png)

![](shap_time_to_failure.png)

![](test_result_recorded_confusion_matrix.png)

![](total_duration_actual_vs_predicted.png)
