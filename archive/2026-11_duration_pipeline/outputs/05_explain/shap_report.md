# SHAP explainability report

Model: **I6 Mean ensemble (top 3 tuned)**. Contributions are in hours. Additivity check on the hold-out (sum of SHAP + base vs model output): max deviation 0.0000.

## Global importance

![](shap_global_importance.png)

![](shap_beeswarm.png)

| index | mean_abs_shap_development | mean_abs_shap_holdout | group |
|---|---|---|---|
| FE Load per Envelope | 2.225 | 1.910 | engineered |
| Tread Compound Code | 1.599 | 1.773 | construction |
| Chaffer Height 1 (Layout, mm) | 1.400 | 1.327 | construction |
| VF/IF | 1.304 | 1.316 | tyre specification |
| Weight (kgf) | 1.218 | 0.949 | physical properties |
| LI 2 | 1.174 | 1.198 | tyre specification |
| FE Bead Wires per Load | 1.105 | 1.012 | engineered |
| FE Load per Weight | 0.947 | 0.811 | engineered |
| Cured Mat Under Bead (Layout, mm) | 0.875 | 0.807 | construction |
| Rubber RCL F1 (Layout, mm) | 0.870 | 0.862 | construction |
| Under Tread Shoulder UT1 (Layout, mm) | 0.794 | 0.791 | construction |
| Rubber Off-Shoulder C3 (Layout, mm) | 0.790 | 0.712 | construction |
| FE Carcass Strength per Load | 0.755 | 0.650 | engineered |
| Rubber SW F (Layout, mm) | 0.742 | 0.827 | construction |
| Hardness SW | 0.724 | 0.631 | physical properties |
| FE Breaker Reinforcement | 0.701 | 0.626 | engineered |
| SS 2 | 0.685 | 0.662 | tyre specification |
| FE Weight per Envelope | 0.684 | 0.600 | engineered |
| Rubber Off-Shoulder C4 (Layout, mm) | 0.672 | 0.586 | construction |
| Qty of Breakers | 0.609 | 0.504 | construction |

Share of total attribution by feature group:

| group | mean_abs_shap_development | share |
|---|---|---|
| construction | 17.370 | 0.473 |
| engineered | 9.279 | 0.253 |
| tyre specification | 4.644 | 0.126 |
| physical properties | 3.903 | 0.106 |
| initial test conditions | 1.548 | 0.042 |

Share of attribution carried by missing-value indicator columns: 5.2%.

## Dependence and physical plausibility

![](shap_dependence_top6.png)

| feature | mean |SHAP| | Spearman(value, SHAP) | direction | share of rows blank | expected | verdict |
|---|---|---|---|---|---|---|
| FE Load per Envelope | 2.225 | -0.857 | higher -> shorter | 0.007 |  | no physical prior |
| Tread Compound Code | 1.599 |  |  | 0.028 |  | no physical prior |
| Chaffer Height 1 (Layout, mm) | 1.400 | 0.856 | higher -> longer | 0.036 |  | no physical prior |
| VF/IF | 1.304 |  |  | 0.744 |  | no physical prior |
| Weight (kgf) | 1.219 | 0.562 | higher -> longer | 0.185 |  | no physical prior |
| LI 2 | 1.174 | 0.320 | higher -> longer | 0.487 |  | no physical prior |
| FE Bead Wires per Load | 1.105 | 0.673 | higher -> longer | 0.024 | more bead anchoring per kgf should run longer | consistent |
| FE Load per Weight | 0.947 | -0.822 | higher -> shorter | 0.070 |  | no physical prior |
| Cured Mat Under Bead (Layout, mm) | 0.875 | -0.179 | higher -> shorter | 0.161 |  | no physical prior |
| Rubber RCL F1 (Layout, mm) | 0.870 | 0.095 | higher -> longer | 0.077 |  | no physical prior |
| Under Tread Shoulder UT1 (Layout, mm) | 0.794 | -0.747 | higher -> shorter | 0.046 |  | no physical prior |
| Rubber Off-Shoulder C3 (Layout, mm) | 0.790 | -0.587 | higher -> shorter | 0.024 |  | no physical prior |

## Local explanations (hold-out)

![](shap_local_explanations.png)
