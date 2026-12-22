# Endurance: hold-out uncertainty (group bootstrap over Sizes, 95%)

| target | metric | holdout_point | ci95_low | ci95_high | positives_or_events_in_holdout | holdout_rows | holdout_sizes | bootstrap_reps |
|---|---|---|---|---|---|---|---|---|
| fail_before_95h | ROC_AUC | 0.821 | 0.627 | 0.952 | 9 | 106 | 45 | 2000 |
| fail_before_95h | PR_AUC | 0.472 | 0.093 | 0.742 | 9 | 106 | 45 | 2000 |
| test_result_recorded | ROC_AUC | 0.802 | 0.667 | 0.932 | 12 | 160 | 55 | 2000 |
| test_result_recorded | PR_AUC | 0.369 | 0.128 | 0.678 | 12 | 160 | 55 | 2000 |
| time_to_failure | C_index | 0.786 | 0.601 | 0.922 | 12 | 160 | 55 | 1999 |
