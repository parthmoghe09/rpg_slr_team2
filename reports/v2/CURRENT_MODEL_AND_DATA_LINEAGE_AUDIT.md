# CEAT SLR: Current Model, Training Pipeline and Data-Lineage Audit

- **Audit date:** 2026-10-05
- **Mode:** read-only. No model was trained, tuned, evaluated, promoted or re-scored for selection. No served artifact, candidate, split, registry, API, UI, feature pipeline or QA rule was modified.
- **Repository state:** HEAD `249165b`, dirty working tree. Most v2 code and all model artifacts are untracked or gitignored.
- **Evidence base:** serialized artifacts in `models/`, the code under `src/` and `experiments/v2/`, `notebooks/`, the aggregate files under `reports/v2/`, the private row-level files under `reports/v2/private/` (read for verification only; nothing row-level is reproduced here), the live API (in-process `TestClient`, reporting keys and status codes only), and the project documents in `Docs/`.
- **Status labels:** **Verified** means reproduced from artifacts or code during this audit. **Reported** means taken from a saved aggregate without recomputation. **Unverified** means the evidence is missing or contradictory.
- **Formal acceptance target:** ≤ 3 % MAPE on unseen tyre data. Sources: `Docs/Statement of Work_SLR.docx` and `Docs/RPG_initializer_SLR (1).docx`. The earlier 1.5 % figure was an experimental stretch target.

---

## 1. Executive summary

- **Served model.** The API serves the **Tuned Random Forest** (`models/tuned_candidates/slr_tuned_rf_pipeline.pkl`), predicting raw SLR from 29 inputs. It is the only servable model.
  - Its only measured result (3.29 % MAPE) comes from a legacy test set. That set was reused to choose the model and shares 6 TYRE-link components with its training data, so it is **not an independent unseen-size estimate**.
  - No valid unseen-size estimate exists for the exact served artifact.
  - The closest proxy is the same approach (F0 features, raw-SLR RF, Baseline-v1 hyper-parameters) refitted on the v2 split. On the new locked holdout it scores **4.18 % MAPE** (95 % group-bootstrap CI 2.80–5.44 %). **The production approach therefore does not reliably meet ≤ 3 % on unseen sizes.** This is a proxy, not a measurement of the served artifact.
- **Best validated candidate.** `model-v2-candidate-20261005_000314` is an ExtraTrees model with feature set F3 and target T2, the normalized deflection (R₀ − SLR)/H. It is registered but **not servable**.
  - Repeated group-CV: **2.039 % ± 0.385**.
  - New locked component-level holdout, opened once: **2.149 % MAPE**, MAE 12.33 mm, RMSE 18.85 mm, R² 0.986. Group-bootstrap 95 % CI 1.48–2.71 %.
  - On the same rows the baseline configuration scores 4.180 %, so the candidate is −2.03 pp better.
  - **It meets the formal ≤ 3 % target on the tested domain.** That domain is standard-flexion sizes with OD 748–2089 mm. 4 of the 23 holdout sizes still exceed 3 % individually.
- **Additional-parameters workbook.** It is **not used** in any model, by training or inference. It has no SLR, 14 sizes, and 6 sizes with conflicting variants. Only 6 of the 118 groups (290 rows) map uniquely.
- **Leakage.** No prohibited predictor enters the served model or the v2 candidate (verified on the serialized `feature_names_in_`). Force *is* a predictor in four **archived, non-served** items:
  - the registry entries `*-cond`
  - `models/slr_stacking_bundle.pkl`
  - `notebooks/03_Modeling.ipynb`
  - the dormant `src/trial_pipeline.py`
- **Policy conflict.** The project documents exclude Load % and Test Pressure as inputs; every shipped model uses them. This needs a formal decision.
- **Main risks:**
  - load-reference ambiguity across test campaigns (no campaign ID in the data);
  - the API returns a real measured record, including SLR, to the browser, and raw dataset previews;
  - CORS `*` with credentials, and no authentication in the API;
  - no input validation (an empty request returns a prediction);
  - inaccurate metric-basis labels on 10 legacy registry entries (introduced during v2 integration);
  - no monitoring, drift detection, retraining or CI;
  - the component-grouped CV robustness check was planned but never run.

---

## 2. Current production model versus best v2 candidate

| | **Best deployed / servable** | **Best measured on the untouched holdout** |
|---|---|---|
| Registry id | `model-tuned-rf` | `model-v2-candidate-20261005_000314` |
| Artifact | `models/tuned_candidates/slr_tuned_rf_pipeline.pkl` | `models/v2_candidates/slr_v2_20261005_000314/slr_v2_candidate.pkl` |
| Estimator | `Pipeline(ColumnTransformer → RandomForestRegressor)`: 400 trees, max_depth 18, max_features 0.8, min_samples_split 3, min_samples_leaf 1, bootstrap, seed 42 | `TargetTransformRegressor(target="T2", Pipeline(ColumnTransformer → ExtraTreesRegressor))`: 500 trees, max_depth None, max_features 0.8, min_samples_leaf 1, no bootstrap, seed 42 |
| Target | raw SLR (mm) | T2 = (R₀ − SLR)/H, inverted to mm |
| Inputs | 29 (26 numeric + 3 categorical) → 128 encoded columns | 39 (35 numeric + 4 categorical) → 48 encoded columns |
| Valid unseen-size estimate | **none** (legacy test reused and component-overlapping) | **2.149 %** on the locked holdout (opened once) |
| Servable by the API | **yes** (only id in `SERVABLE_MODEL_IDS`) | **no**: `/api/models/select` returns 400 (verified) |

---

## 3. Model comparison table

Abbreviations:
- **Legacy split:** `GroupShuffleSplit(test_size=0.2, random_state=42)` on `tyre_size` over 3,101 valid rows. Train has 2,476 rows, 94 sizes and 75 components. Test has 625 rows, 24 sizes and 21 components. **6 components and 6 TYRE labels overlap** between train and test.
- **v2 split:** locked component-level holdout, SHA `afeaba45…`. Train has 2,502 rows, 95 sizes and 72 components. Holdout has 599 rows, 23 sizes and 18 components. There is **zero** overlap in rows, sizes, components or TYRE labels.

| Model (registry id / artifact) | Algorithm | Status | Target | Features | CV (method) | Holdout | Evaluation set reused for selection? | Training data | Servable |
|---|---|---|---|---|---|---|---|---|---|
| `model-tuned-rf` · `models/tuned_candidates/slr_tuned_rf_pipeline.pkl` | RF in a v1 preprocessing pipeline | **Served** | raw SLR | 29-input v1 contract (F0) | 3.203 % (5-fold GroupKFold by size on legacy train; **SD not saved → Unverified**) | Legacy test: MAPE 3.2913 %, MAE 16.04, RMSE 23.41, R² 0.9872 (**Verified**, reproduced exactly) | **Yes.** Tuned CatBoost had the best CV (2.94 %) but RF was selected; the legacy test informed the choice (`tuned_candidates_metadata.json`) | Legacy train: 2,476 rows, 94 sizes (= its 94 OHE categories, verified), 75 components | **Yes** |
| Baseline v1 · `models/baseline_v1/slr_baseline_v1_model_bundle.pkl` | RF (300 trees, depth 15, min leaf 2, max_features 1.0) | Baseline (frozen) | raw SLR | same 29 inputs | reported 3.31 ± 0.61 %; reproduced 3.327 ± 0.606 % | Legacy test 3.3335 % (Verified) | Yes (same legacy test) | Legacy train | No (not in registry) |
| `models/slr_final_model_bundle.pkl` | identical to Baseline v1 | Duplicate | raw SLR | same 29 | n/a | n/a | n/a | n/a | No. **Byte-identical** to the Baseline v1 bundle (same SHA-256) |
| Tuned XGBoost · `models/tuned_candidates/slr_tuned_xgb_pipeline.pkl` | XGB (400, depth 5, lr 0.03) | Candidate (v1) | raw SLR | same 29 | 3.127 % | legacy 3.655 % (Reported) | Yes | Legacy train | No (not in registry) |
| Tuned CatBoost · `…/slr_tuned_cat_pipeline.pkl` | CatBoost (750, depth 5, lr 0.05) | Candidate (v1) | raw SLR | same 29 | 2.939 % | legacy 4.489 % (Reported) | Yes | Legacy train | No |
| Tuned stacking · `…/slr_tuned_stacking_bundle.pkl` | RF+XGB+Cat → Ridge (dict bundle) | Candidate (v1) | raw SLR | same 29 | 2.957 % | legacy 3.878 % (Reported) | Yes | Legacy train | No |
| `model-stacking-cond` · `models/slr_stacking_bundle.pkl` | RF+XGB+Cat → Ridge | Archived | raw SLR | 32 inputs **including `force_kgf`** plus string `ply_epi`/`ply_epi_original` | Unverified | registry 4.448 % | **Unverified** | Unverified | No. **Leaky.** |
| `model-catboost-cond`, `model-rf-cond`, `model-xgb-cond` | per name | Archived | raw SLR | 32 incl. **`force_kgf`** | Unverified | registry 4.47 / 5.60 / 5.84 % | Unverified | Unverified | No. **Artifact files missing** |
| `model-*-load`, `model-*-base` (6 entries) | RF/XGB/Cat | Archived benchmarks | raw SLR | 29–30 (includes `tyre_size`, raw `ply_epi`, `ply_epi_original`) | Unverified | registry 5.3–7.9 % | Unverified | Unverified | No. **Artifact files missing** |
| **`model-v2-candidate-20261005_000314`** | ExtraTrees with T2 wrapper | **Candidate, pending approval (not served)** | **T2** | **F3**, 39 inputs | **2.039 % ± 0.385** (15 = 5 folds × 3 seeds, GroupKFold by size on v2 train; Verified from `05_fold_mapes.csv`) | **v2 holdout**: MAPE 2.1494 %, MAE 12.329, RMSE 18.846, R² 0.9857 (Verified from saved predictions) | **No.** Opened once after selection (§8) | v2 train: 2,502 rows, 95 sizes, 72 components (incl. 91 QA-flagged rows) | **No** |
| Baseline configuration on v2 split (not saved) | RF with Baseline-v1 hyper-parameters, F0/T0 | Comparison only | raw SLR | 29 | 3.225 % ± 0.890 | v2 holdout: 4.180 %, MAE 21.93, RMSE 26.92, R² 0.971 | No | v2 train | n/a |

**Two findings from this table:**
- **Notebook 03 used a different grouping.** It is the evident source of the `*-cond`/`*-load`/`*-base` registry entries, and it grouped its split by **`tyre`, the TYRE reference label** (`GROUP_COLUMN = "tyre"`). It also contains a random 80/20 row split (cell 68). During v2 integration, the registry entries were labelled `metricsBasis: "Legacy GroupShuffleSplit test set …"`. **For these 10 entries that label is inaccurate.** Their evaluation split is **Unverified** and is not the size-grouped legacy split. The label should be corrected; this audit did not edit the registry.
- **Registry entries versus files on disk.** Only 3 of the 12 entries point to existing files. Of those, only `model-tuned-rf` is servable.

Best model under each criterion:
1. **Best measured on the latest valid untouched holdout:** the v2 candidate, at 2.149 % MAPE.
2. **Best currently deployed and servable:** the Tuned RF. It is the only one, and it has no valid unseen-size estimate.

---

## 4. Exact feature dictionaries (recovered from the serialized pipelines)

### 4.1 Contracts

| | Served Tuned RF | v2 candidate |
|---|---|---|
| Fitted input columns (`feature_names_in_`) | 29, in the order listed below. Identical to `APPROVED_MODEL_FEATURES` in `src/api/main.py` | 39. Identical to the bundle's `input_columns` (checked equal) |
| Numeric preprocessing | `SimpleImputer(median)`, no scaling | `SimpleImputer(median)`, no scaling |
| Categorical preprocessing | `SimpleImputer(most_frequent)` → `OneHotEncoder(handle_unknown="ignore")` | same |
| Categories learned | `tyre_size` 94, `ply_material` 4, `rim_code` 4 | `ply_material` 4, `rim_code` 4 (AG, DW, TW, W), `flexion_class` 3 (IF, STD, VF), `construction` 2 (LR, R) |
| Encoded width | 128 | 48 |
| Unseen category | ignored, i.e. an all-zero block. For **every unseen tyre size** the 94 `tyre_size` columns are all zero | ignored. A size string the parser cannot handle yields `construction = "UNKNOWN"`, which is all-zero |
| Missing numeric | silently median-imputed (training median) | same. 42 v2 numeric values are missing in the dataset (one non-metric `…LR…` size designation whose width and aspect cannot be parsed), all imputed |
| Feature code | `engineer_features_for_input` (API) / `apply_feature_engineering_df` (training) | `engineer_features_v2_for_input` / `apply_feature_engineering_v2_df`, which call the v1 functions first |

**The two contracts differ.**
- The candidate **drops the `tyre_size` one-hot**. It still needs `tyre_size` as a raw input to the feature pipeline, because size parsing derives width, aspect, rim, flexion and construction from it.
- It **adds 9 numeric and 2 categorical derived features**.
- `outer_dia_(mm)` and `rim_height` are also used by the target wrapper to invert T2.

### 4.2 Feature dictionary

Legend for the Prod and v2 columns: ✔ means it is a model input, "raw" means it is required only as a raw input to feature code, and blank means it is not used.

| Input column | Kind | Type / unit | Source column(s) | Formula | Available at prediction time | Prod | v2 |
|---|---|---|---|---|---|---|---|
| `outer_dia_(mm)` | raw | num, mm | OUTER DIA (mm) | measured | design spec | ✔ | ✔ (also T2 inverse) |
| `section_width_(mm)` | raw | num, mm | SECTION WIDTH | measured | design spec | ✔ | ✔ |
| `nsd_(mm)` | raw | num, mm | NSD | – | design spec | ✔ | ✔ |
| `std._inflation_pressure_(dim._report)_psi` | raw | num, psi | STD. INFLATION PRESSURE (DIM. REPORT) | – | design spec | ✔ | ✔ |
| `tread_width_(mm)` | raw | num, mm | TREAD WIDTH | – | design spec | ✔ | ✔ |
| `tread_development` | raw | num, mm | TREAD DEVELOPMENT | – | design spec | ✔ | ✔ |
| `shoulder_dia_(mm)` | raw | num, mm | SHOULDER DIA | – | design spec | ✔ | ✔ |
| `qty_plies` | raw | num, count | QTY PLIES | – | design spec | ✔ | ✔ |
| `qty_breakers` | raw | num, count | QTY BREAKERS | – | design spec | ✔ | ✔ |
| `rim_width` | raw | num, in | RIM WIDTH | – | design spec | ✔ | ✔ |
| `rim_height` | raw | num, in (rim diameter code) | RIM HEIGHT | – (1 size disagrees with its size designation) | design spec | ✔ | ✔ (also T2: D_rim) |
| `ply_epi` | raw string | str, ends/in | PLY EPI | – | design spec | raw | raw |
| `ply_epi_numeric` | derived v1 | num | `ply_epi` | first comma token → float | yes | ✔ | ✔ |
| `unloaded_radius` | derived v1 | num, mm | OD | OD/2 | yes | ✔ | ✔ |
| `od_section_width_ratio` | derived v1 | ratio | OD, SW | OD/SW | yes | ✔ | ✔ |
| `tread_width_section_width_ratio` | derived v1 | ratio | TW, SW | TW/SW | yes | ✔ | ✔ |
| `shoulder_dia_od_ratio` | derived v1 | ratio | SD, OD | SD/OD | yes | ✔ | ✔ |
| `rim_width_section_width_ratio` | derived v1 | in/mm (mixed units) | rim width, SW | rim_width/SW | yes | ✔ | ✔ |
| `rim_height_od_ratio` | derived v1 | in/mm (mixed units) | rim height, OD | rim_height/OD | yes | ✔ | ✔ |
| `tread_development_od_ratio` | derived v1 | ratio | TD, OD | TD/OD | yes | ✔ | ✔ |
| `nsd_tread_width_ratio` | derived v1 | ratio | NSD, TW | NSD/TW | yes | ✔ | ✔ |
| `nsd_section_width_ratio` | derived v1 | ratio | NSD, SW | NSD/SW | yes | ✔ | ✔ |
| `nsd_od_ratio` | derived v1 | ratio | NSD, OD | NSD/OD | yes | ✔ | ✔ |
| `ply_reinforcement_index` (carcass) | derived v1 | ends/in × count | ply EPI, plies | `ply_epi_numeric × qty_plies` | yes | ✔ | ✔ |
| `breaker_to_ply_ratio` | derived v1 | ratio | breakers, plies | breakers/plies | yes | ✔ | ✔ |
| **`load_percent`** | test condition | num, % of the campaign's reference load | LOAD % | – | chosen by the engineer. **Its reference load varies by campaign (§9)** | ✔ | ✔ |
| **`pressure_psi`** | test condition | num, psi | PRESSURE (PSI) | – | chosen by the engineer | ✔ | ✔ |
| **`tyre_size`** | categorical | str | TYRE SIZE | one-hot (Prod) | design spec | ✔ (OHE, 94 levels) | raw (parsing only) |
| **`ply_material`** | categorical | str | PLY MATERIAL | one-hot | design spec | ✔ | ✔ |
| **`rim_code`** | categorical | str | RIM CODE | one-hot | design spec | ✔ | ✔ |
| `nominal_width_mm` | parsed size | num, mm | `tyre_size` | regex `^(IF\|VF)?W/A R D` → W; NaN for `LR` sizes | yes | | ✔ |
| `aspect_series` | parsed size | num, % | `tyre_size` | → A | yes | | ✔ |
| `nominal_rim_dia_in` | parsed size | num, in | `tyre_size` | → D | yes | | ✔ |
| `flexion_class` | parsed size | cat (IF/STD/VF) | `tyre_size` | prefix, else STD (rows: STD 2910, VF 136, IF 55) | yes | | ✔ (OHE) |
| `construction` | parsed size | cat (R/LR/UNKNOWN) | `tyre_size` | pattern match | yes | | ✔ (OHE) |
| `rim_dia_mm` | geometry | num, mm | `rim_height` | `rim_height × 25.4` | yes | | ✔ |
| **`section_height_mm`** (H, sidewall height) | geometry | num, mm | OD, rim_height | `(OD − 25.4·rim_height)/2` | yes | | ✔ (also T2) |
| `measured_aspect_ratio` (normalized geometry) | geometry | ratio | H, SW | `H/SW` | yes | | ✔ |
| **`relative_inflation`** | inflation | ratio | pressure_psi, std pressure | `pressure_psi / std_inflation_pressure` | yes | | ✔ |
| `cord_dtex` (carcass) | carcass | num, dtex | `ply_material` | regex `^(\d+)D?/(\d+)$` → first group | yes | | ✔ |
| `carcass_strength_index` (carcass) | carcass | dtex·ends/in | ply_material, ply EPI, plies | `dtex × cord_count × ply_epi_numeric × qty_plies` | yes | | ✔ |

### 4.3 The T2 target (verified in `src/slr_v2/targets.py`)

The definitions are:
- R₀ = OD/2
- H = (OD − D_rim)/2, where D_rim = 25.4 · `rim_height`

The transform and its inverse are:
- **Forward:** z = (R₀ − SLR)/H.
- **Inverse:** SLR = R₀ − z·H. In `affine()` this is `a = R₀`, `b = −H`, and `predict()` returns `a + b·ẑ`.

Only input columns are used, nothing is fitted on the target, and inversion is exact. `fit()` refuses a non-finite or zero H; the minimum H in the data is 122.5 mm. Observed z: median 0.212, range −0.006 to 0.719. One row has SLR > OD/2, which is a data point to check (§9).

**Why T2 helps, from the experiments (training-split CV, identical folds):**
- **Raw target vs T2.** Raw-SLR targets give 2.79 % ± 0.90 with the finalist settings; T2 gives 2.04 % ± 0.39.
  - That is +0.75 pp worse for raw SLR, and worse on all 15 folds.
  - The fold-to-fold SD halves under T2, so results are far less dependent on which sizes land in a fold.
- **T1 vs T2.** T1 (SLR/R₀) is close behind (+0.10 ± 0.12 pp, better on 4 of 15 folds).
- **Small tyres.** The two smallest-OD sizes reach 0.77 % CV MAPE when held out. On the legacy test the raw-target model had about 20 % APE on these sizes. The reason is that the normalized target transfers across tyre scale instead of extrapolating absolute mm.
- **Same pattern across models.** In block A, T0 → T2 moves RF F0 from 3.12 % to 2.18 %, and the change is similar for XGB, CatBoost and HGB (`04_feature_matrix.csv`).

### 4.4 Inference path: training versus API

- **Served model** (`POST /api/predict`, `src/api/main.py::compute_instance_shap`):
  1. The request is `{"inputs": dict}` with **no schema validation**.
  2. `engineer_features_for_input` derives the 12 v1 features from the raw fields.
  3. A DataFrame is built in `APPROVED_MODEL_FEATURES` order; missing columns become NaN, which is then median-imputed.
  4. `rf_preprocessor.transform` then `rf_regressor.predict` produce raw SLR. There is no target transform.
  5. TreeSHAP is computed on the same transformed row, with one-hot SHAP summed back per source feature.
  6. The response metrics are read from the registry.

  Training and API use the same pipeline object and the same column names and order (verified). The API's SHAP sums reproduce the prediction within 0.004 mm, which is the 2-dp rounding of the prediction.
- **Candidate:**
  - **Not wired into the API.** No `slr_v2` import exists in `src/api` or `ui/`.
  - **Offline parity is verified.** `src/slr_v2/inference.py::V2Predictor` was checked against batch training-time features on 599 holdout rows (`10_integration_checks.json`): the maximum feature difference is 0, there are 0 categorical mismatches, the maximum prediction difference is 1.1 × 10⁻¹³ mm, and SHAP additivity holds to 9 × 10⁻¹³ mm.
  - **Linking saved metrics to the artifact.** The saved holdout predictions and the artifact were produced in the same Stage-8 process, and the artifact's SHA-256 is unchanged. This audit deliberately did **not** re-score the holdout with the artifact.

---

## 5. Training-data lineage

```
data/raw/CEAT_Tyre_Data.xlsx            sheet "Deflection Data(Radial)": "DIMENSION DATA" (cols A–Q)
        |                               and "DEFLECTION DATA" (cols R–V) side by side, same row
        |  src/excel_to_csv.py (header=1)
        v
data/intermediate/CEAT_Tyre_Data_raw.csv          5,186 rows × 22 cols
        |  src/data_cleaning.py: strip/rename -> drop `match` -> drop_duplicates (−364)
        |                        -> dropna (−1,719; 1,683 of them have no dimension block)
        v
data/processed/slr_cleaned.csv                    3,103 rows × 21 cols
        |-- notebooks/02 / apply_feature_engineering_df -> data/processed/slr_feature_engineered.csv
        |       (3,103 × 35; verified equal to the pipeline function) -> filter 0<SLR<1500 (−2) -> 3,101
        |       -> legacy GroupShuffleSplit -> Tuned RF / Baseline v1 / v1 candidates
        |
        |-- src/slr_v2/data.py::load_base(): re-runs the cleaning from the raw CSV keeping `raw_row`,
        |       asserts equality with slr_cleaned.csv, same validity filter -> 3,101 rows, 118 sizes,
        |       90 components (size <-> TYRE graph)
        |       |-- compute_load_qa (force, load%, size only) -> qa_* flags   [offline QA only]
        |       |-- apply_feature_engineering_v2_df -> F3 features
        |       '-- locked component holdout (splits.json) -> v2 train 2,502 | holdout 599 -> v2 candidate
        v
data/additional/ADDITIONAL PARAMETERS.xlsx  -> experiments/v2/01_additional_params_audit.py only
                                               (no join into any training or inference table)
```

- **Validated diagram:** `.archify/workflow-ceat-slr-v2-pipeline-20261005-021602/ceat-slr-v2-pipeline.html` shows the v2 validation workflow. It was described rather than generated from the repository, all four Archify gates passed, it is offline and gitignored, and it has not been visually reviewed.
- **Lineage diagram not delivered.** A data-lineage dataflow diagram was attempted (`.archify/dataflow-ceat-slr-lineage-20261005-025957/`). It **failed Archify validation** on one 7 px route micro-segment after the permitted repair rounds, so it is **not delivered**. The measured fix is to align the row-0 heights of stages 1 and 2, for example with a `yOffset`.

**Measurement ownership.** Each SLR measurement belongs to the **`TYRE SIZE` on the same sheet row**. Dimension and deflection values sit side by side in one row, and no code joins them.
- **Evidence:**
  - Rated load correlates with the width of `TYRE SIZE` (r = 0.75) far more than with the width of `TYRE` (0.13).
  - Measured section width tracks the width in `TYRE SIZE` (0.994), not in `TYRE` (0.08).
  - The `TYRE` label is a reference tyre with a similar OD; the Excel `Match` column is `IF(A=Q)`.
- **Enforcement in code:**
  - `GROUP = "tyre_size"`.
  - `tyre` is used only to build components (`src/slr_v2/data.py::_components`) and is blocked as a predictor (`FORBIDDEN_COLUMNS`).
  - A code search found **no join by outer diameter or by TYRE** anywhere in `src/`, `experiments/` or `scratch/`. The only `.merge(` in the notebooks (03, cell 143) is a duplicate-row check.

---

## 6. Additional-parameters workbook audit (verified directly from the file)

- **Structure:** 1 sheet, 20 rows × 8 columns, and **no SLR or target column**. There are no missing values and no exact duplicate rows. 6 keys carry stray whitespace.
- **Sizes:** **14 distinct sizes.** 12 match the main data and 2 do not. 6 sizes have 2 records each, and **all 6 conflict**. The main data has exactly one specification per size, and no column works as a variant identifier.
- **Coverage:** 6 sizes (290 rows) map uniquely and 6 sizes (415 rows) map ambiguously, out of 118 groups and 3,101 rows.
- **Where it is used:** only in `experiments/v2/01_additional_params_audit.py` and the report text. There are **no references** in `src/api`, `ui/`, the feature pipeline or any serialized model.
  - `src/trial_pipeline.py` lists a `SHOULDER DROP` column, but it reads its own `tyre_data.csv`, which is not in the repository. It is dormant and **not** the workbook field.

| Workbook field | Used in production? | Used in v2? | Join coverage | Identifiability issue | Evidence needed before use |
|---|---|---|---|---|---|
| BASE WIDTH | No | No | 6/118 sizes unique, 6 ambiguous | differs within 5 of 6 repeated sizes; no variant key | definition and units, a variant/spec key present in both datasets, coverage of most groups, design-time availability |
| SHOULDER DROP | No | No | same | ≈ 16 + 0.005 × BASE WIDTH (r = 0.99999), so it is **redundant** | same, plus an independent definition |
| TURN_UP HEIGHT | No | No | same | differs within all 6 repeated sizes; meaning undocumented | definition and units, variant key |
| TREAD ARC RADIUS | No | No | same | differs within all 6 repeated sizes; ≈ 0.45–0.46 × OD (exploratory, n = 6) | same |
| PATTERN TYPE | No | No | same | constant per size, but only 1 BLOCK row against 19 LUG, so there is no learnable contrast | more non-LUG sizes |
| MAX_HARDNESS | No | No | same | varies within sizes; measurement basis undocumented | compound spec definition, variant key |
| MIN_HARDNESS | No | No | same | varies within sizes as much as across them | same |

**Conclusion:** the workbook neither improves nor affects any current model. On the present evidence it is unusable: there is no target, the join is ambiguous, and coverage is 5–10 % of groups.

---

## 7. Leakage and target-integrity audit

| Item | Served Tuned RF | v2 candidate | Evidence | Finding |
|---|---|---|---|---|
| `force_kgf` | absent | absent | fitted `feature_names_in_` (29 / 39) | **Clean** |
| Deflection, radial stiffness | absent (not in the dataset) | absent | same | **Clean** |
| `deflection_test_pressure_psi` | absent | absent | same | **Clean** |
| `tyre` (TYRE label) | absent | absent | same; components only (`src/slr_v2/data.py`) | **Clean** |
| `slr_mm` / target-derived | absent | absent; T2 uses OD and `rim_height` only | `src/slr_v2/targets.py::affine` | **Clean**. The target transform builds the training target and inverts predictions only |
| `qa_*` flags | n/a | absent | `assert_no_forbidden` in `features.py`/`cv.py`/`inference.py`; Stage-10 walk of every fitted `feature_names_in_` | **Clean**. Flags are used only for training-row filtering variants and evaluation subsets |
| `match` | dropped in `src/data_cleaning.py` | same | – | **Clean** |
| `load_percent`, `pressure_psi` | used | used | contracts above | **Permitted by the existing policy, but they conflict with the project documents.** `Docs/SLR_EDA_Analysis_Report.docx`: "Load %, Test Pressure and Force must remain excluded from the predictive feature set". `Docs/SLR_Master_Doc.pdf`: "Parameters NOT Used as Predictive Inputs … Load % · Test Pressure (PSI) · Force". **A formal decision is required.** |

**Confirmed leakage, in non-served items only:**
- `models/slr_stacking_bundle.pkl`: `features_order`/`numeric_cols` include `force_kgf`.
- Registry entries `model-stacking-cond`, `model-catboost-cond`, `model-rf-cond`, `model-xgb-cond`: `featureIds` include `force_kgf`. Their reported metrics remain visible in the UI model list.
- `notebooks/03_Modeling.ipynb`: 19 `force_kgf` references, used in the `*-cond` experiments.
- `src/trial_pipeline.py`: `NUMERIC_COLUMNS` includes `"FORCE (KGF)"`. It is dormant; its data file and its `models/slr_model.pkl` output do not exist.

**False positive.** `ply_reinforcement_index` contains the substring "force" (rein**force**ment). It initially tripped the substring-based guard. The guard now matches tokens (`src/slr_v2/data.py::FORBIDDEN_TOKENS`); the feature is design-derived (EPI × plies) and legitimate.

**Exposure to the UI, not model leakage.** `GET /api/features` returns `sample_baseline` taken from the first row of `slr_cleaned.csv` with only `force_kgf` removed. It therefore contains **`slr_mm`, `tyre` and `deflection_test_pressure_psi`** (verified by key names). If posted back to `/api/predict` these fields are ignored, because only approved columns are selected. They are nonetheless a confidential measured record, including the target, delivered to the browser.

---

## 8. Validation protocol and the meaning of the metrics

**Groups and components**
- Group = `tyre_size`: 118 sizes after filtering.
- A component is a connected component of the bipartite graph linking each `tyre_size` to the `TYRE` label on its rows (union-find in `_components`). There are 90 components, 70 of them single-size; the largest holds 5.4 % of rows.

**New locked holdout**, `experiments/v2/03_lock_holdout.py`, which sees no SLR:
- **Procedure:**
  - The unit is the whole component.
  - Components are stratified by OD quintile.
  - About 20 % of components are drawn per stratum.
  - The first seed satisfying all of the following is accepted:
    - (a) 18–22 % of rows;
    - (b) every quintile represented;
    - (c) IF/VF on both sides;
    - (d) the min- and max-OD components kept in training.
- **Result:** seed 3 was accepted with (c) relaxed, because it was infeasible within 5,000 draws. The holdout is therefore STD-flexion only.
- **Contents:**
  - 599 rows (19.3 %), 23 sizes, 18 components.
  - 575 load-consistent rows (96.0 %).
  - 21 rows are out of domain, all on measured aspect ratio.
  - Holdout OD is 748–2089 mm; training OD is 626–2172 mm.
- **Integrity:** zero overlap with training (verified). The SHA-256 is asserted unchanged before every later stage.

**Cross-validation**
- **Folds:** `GroupKFold(5, shuffle=True)` by `tyre_size`, seeds 0, 1, 2, giving 15 fold evaluations. The fold indices are saved once and reused for every candidate (paired comparisons).
- **Fold integrity (verified):** each fold set covers the training split exactly and the folds are disjoint by size.
- **Limitation, verified:** the size-grouped folds **share TYRE-link components across folds** (14–19 cross-fold component pairs per seed). The CV is therefore slightly less strict than the holdout. A component-grouped fold set (`component_seed0`) was defined but **never evaluated** (no code path references it); the planned robustness check was not run. The holdout, which *is* component-disjoint, landed at 2.149 %, close to CV at 2.039 %.

**Fold safety (verified in code)**
- All imputation and encoding is fitted per fold, inside `Pipeline` / `ColumnTransformer` within `TargetTransformRegressor` (`src/slr_v2/models.py::build_model`).
- F4 pruning and permutation selection run only on the outer-training part, with inner `GroupKFold(3)` (`src/slr_v2/cv.py::make_group_selector`).
- Nested tuning: `GridSearchCV` runs over 30 pre-sampled `ParameterSampler` candidates, with inner `GroupKFold(3)` on each outer-training part (`06_tune_and_stack.py::search`).
- Stacking: the base models' inner out-of-fold predictions are generated within the outer-training part, and a non-negative `LinearRegression` meta-learner is fitted on them.
- QA filtering removes flagged rows from training folds only; validation rows are untouched.

**Selection and holdout chronology** (file timestamps; **Verified**):

| Time (local) | Step |
|---|---|
| 23:30:04 | QA rule frozen |
| 23:31:02 | split locked |
| 23:49 / 23:52 | feature and model matrices |
| 00:02:11 | `06_selection.json` |
| 00:02:37 | `07_error_decomposition.json`, which fixes the training variant `all_rows` |
| 00:03:10 | **holdout opened**: marker file, finalist recorded `S|et|F3|T2` |
| 00:03:19 | `08_final_holdout.json` |

SHAP, the ablation, conformal coverage and the integration checks all came afterwards and fed nothing back.

- **Selection rule.** Under the pre-set rule, all 7 Stage-6 candidates were "tied" within 1 SD of the paired difference, so the simplest (untuned ET F3/T2) was chosen. The best mean was the tuned version, 2.021 % against 2.039 %.
- **Disclosure.** Before the v2 split was drawn, exploratory analysis used SLR across **all** rows to measure within-cell dispersion and to analyse the legacy-test error. It informed hypotheses: target normalization and the QA concept. No holdout rows were used to fit, tune or select any model. All groups had also been used in earlier v1 iterations.

**Reported numbers checked against artifacts (all Verified):**
- Candidate CV: 2.0393 % ± 0.3854 (n = 15).
- Baseline configuration CV: 3.2253 % ± 0.8904.
- Holdout: candidate 2.1494 % and baseline configuration 4.1798 %. With QA-filtered training these become 2.3374 % and 4.2025 %.
- Consistent-load subset: candidate 2.040 % and baseline configuration 4.093 %.
- In-domain: 2.183 % (n = 578). Out-of-domain: 1.228 % (n = 21).
- Holdout group MAPE for the candidate: median 1.97 %, P90 3.88 %, max 7.05 %.

**Against the formal ≤ 3 % target**, with a group bootstrap from the saved predictions (5,000 resamples of the 23 holdout groups, seed 0):

| | Holdout MAPE | 95 % CI | P(MAPE ≤ 3 %) | Groups > 3 % | Rows with APE > 3 % | APE P90 |
|---|---|---|---|---|---|---|
| v2 candidate | 2.149 % | 1.48–2.71 % | 0.998 | 4 / 23 | 21.7 % | 4.89 % |
| Baseline configuration (proxy for production) | 4.180 % | 2.80–5.44 % | 0.05 | 11 / 23 | 50.6 % | 8.70 % |

- **Candidate verdict:** the evidence supports **meeting ≤ 3 % MAPE on unseen sizes within the tested domain**: standard flexion, OD 748–2089 mm, 23 sizes.
- **Not established for that verdict:**
  - IF/VF tyres;
  - OD below 748 mm (CV-only evidence from 2 sizes);
  - per-size guarantees, since 4 sizes exceed 3 %.
- **The legacy 3.29 % is not independent evidence** for the served model.

---

## 9. Data-quality findings and limitations

| Observation | Evidence | Status |
|---|---|---|
| Multiple reference loads per size | Implied reference = force/load% × 100. 41 of 118 sizes show more than one sweep-supported reference (`qa_rule.json`); 442 unflagged rows sit in (size, load %, pressure) cells mixing references | **Confirmed in the data.** The interpretation (separate campaigns or ratings) is **plausible, unconfirmed**: there is no campaign ID |
| 115 rows labelled 100 % look like about 30 % load | All 115 flagged rows have load% = 100. For 63 of them, force ≈ 0.30 × the size's dominant reference; others sit at 0.6, 0.33, 0.8 and similar. All lie inside their size's sweep block | **Plausible data error, hypothesis.** Needs the source test sheets |
| Frozen QA rule | `campaign_aware_load_reference_v1`, SHA `cca948ee…`. Inputs are size, force and load% only; `uses_slr: false`; the Stage-2 script drops `slr_mm`. Frozen before the split. Flags drive only training variants and evaluation subsets | **Verified** |
| QA rule designed without the holdout | The rule uses no SLR. Its parameters (2 % tolerance, ≥ 2 load levels) were prototyped on force/load of all rows before the split, with no outcomes | **Verified** (outcome-free) |
| Error by row category (finalist, training CV, same folds) | single-campaign cells 1.84 % (n = 2,051); mixed-campaign cells 2.41 % (n = 360); flagged rows 5.43 % (n = 91); single-campaign sizes 1.71 %; multi-campaign sizes 2.35 % | **Verified** (`07_error_decomposition.json`) |
| Repeatability | MAPE versus the cell median among rows sharing size, load %, pressure and campaign: 0.54 % (787 rows). Mixed-campaign cells: 1.56 %. Cells containing flagged rows: 5.99 % | **Reported.** This is a dispersion statistic, **not a formal noise floor** |
| Generalization versus label noise | Leaky row-level KFold (sizes seen) 1.82 % against group CV 2.05 %, a gap of 0.23 pp. Most of the error is present even for seen sizes | **Reported**, diagnostic only |
| QA-filtered training | Paired Δ = +0.10 ± 0.06 pp (worse), also worse on the consistent subset | **Verified.** Filtering does not remove the ambiguity, and the filtered population differs |
| One row with SLR > OD/2 | z < 0 under T2 | data point to check |
| `rim_height` inconsistent with the size designation for one size | parsed rim diameter ≠ `rim_height` | affects H and T2 for that size |
| Workbook | §6 | unusable without a variant key |
| Missing campaign ID / variant key | prevents separating campaigns, so load% stays ambiguous for the model; prevents joining the workbook | **Main structural limitation** |

---

## 10. Explainability and uncertainty

**SHAP (candidate)**
- **Method** (`src/slr_v2/explain.py`):
  - Exact TreeSHAP on the fitted ExtraTrees in T2 space, mapped to mm per row: φ_mm = −H · φ_z, with the sign reversed under T2, and base_mm = R₀ − H · E[z].
  - The base value therefore varies by row.
  - One-hot SHAP is summed per source feature.
- **Additivity:**
  - Holdout and training samples: maximum error 2.8 × 10⁻¹² and 4.7 × 10⁻¹² mm, against a 10⁻⁶ mm tolerance.
  - Rows explained: 251 holdout + 250 training (fixed random sample, because exact SHAP costs about 0.6 s per row).
- **Global mean |SHAP| (mm):**

  | Feature | Mean \|SHAP\| (mm) |
  |---|---|
  | `load_percent` | 22.35 |
  | `pressure_psi` | 7.35 |
  | `relative_inflation` | 5.54 |
  | `rim_code` | 1.74 |
  | `ply_material` | 1.02 |
  | `flexion_class` | 0.99 |
  | `carcass_strength_index` | 0.69 |
  | `qty_plies` | 0.65 |

- **Interpretation:**
  - Under T2, **geometry (OD, H) acts mostly through the per-row base value and the inversion**, not through feature attributions. Low SHAP for OD therefore does not mean OD is unimportant.
  - Binned dependence is monotone: higher load% lowers SLR (+28.6 mm at 40–72 % down to −48.5 mm at 198–230 %), and higher pressure raises it.
  - These are model associations, not causal effects.
- **Ablation** (CV, paired, post-selection):

  | Change | ΔMAPE |
  |---|---|
  | Drop load%, pressure and relative inflation | +2.78 pp |
  | Raw-SLR target instead of T2 | +0.75 pp |
  | Drop parsed-size fields | +0.085 pp |
  | Drop relative inflation | +0.064 pp |
  | Drop geometry, carcass or existing ratios | ≈ 0 |

  - These numbers establish **marginal predictive contribution under this data**. They do **not** establish physical causation.
  - **Post-hoc and not acted on:** adding the `tyre_size` one-hot back gave −0.075 pp (better on 14 of 15 folds). This needs new independent groups to confirm.
- **Served model SHAP:** RF TreeSHAP in mm, constant base value. For unseen sizes the `tyre_size` attribution reflects "not any training size" splits, not identity information.

**Conformal intervals (candidate only; not exposed by the API)**
- **Method:** relative split-conformal. Scores are |y − ŷ|/ŷ from size-grouped CV out-of-fold predictions on the training split (fold set `size_seed0`). q is the ⌈(n+1)(1−α)⌉/n empirical quantile, and the interval is ŷ(1 ± q). Validity assumes exchangeable groups; residuals are correlated within groups.
- **Results** (**Verified**, recomputed from the saved predictions and q):

  | Level | Half-width | Holdout coverage | Coverage by OD band (<1100 / 1100–1400 / 1400–1700 / >1700 mm) | Groups more than 10 pp below nominal |
  |---|---|---|---|---|
  | 90 % | ±4.62 % | **88.8 %** | 97.0 / **80.9** (n = 288) / 96.3 / 95.0 % | 5 / 23 |
  | 80 % | ±2.93 % | 77.3 % | 89.6 / 64.6 / 86.6 / 93.8 % | 10 / 23 |

- **Status:** overall 90 % coverage is within ±5 pp of nominal, but it is uneven by band and by group. It is suitable for **aggregate** use only and is not validated per size.
- **Why the API returns `confidence = null`:**
  - The served RF has no validated interval. Baseline v1 carries an `uncertainty_metadata` margin (±44.97 mm from residual quantiles) that was never coverage-tested and is unused.
  - The candidate's intervals are not wired in and are uneven by OD band.

---

## 11. Production, API and MLOps readiness

| Area | Finding |
|---|---|
| Serving path | Covered in §4.4. One model is loaded at import (`load_active_model`); there is no hot-swap |
| Registry semantics | 12 entries; 3 files exist on disk; **only `model-tuned-rf` is servable**. `/api/models` adds `servable`; `/api/models/select` returns 400 for others (verified: bogus → 400, candidate → 400, served → 200). The UI store reverts an optimistic selection on 400 (`ui/lib/store.ts`) |
| Reported metrics | `/predict` and `/telemetry` read the served entry from the registry (`served_model_metrics`). The values equal `tuned_candidates_metadata.json` and reproduce exactly (legacy-test basis, labelled "legacy holdout") |
| Registry labelling defect | 10 legacy entries carry `metricsBasis: "Legacy GroupShuffleSplit test set…"`, which is inaccurate (§3). They came from notebook 03, which grouped by the `tyre` label and also used a random split. A backup exists (`models/model_registry.backup_20261005_001604.json`) |
| Candidate / UI compatibility | The candidate entry has numeric `metrics{mae,rmse,r2,mape}` and `featureIds` (39), compatible with `ModelRecord`. Extra fields (`servable`, `cvMetrics`, `metricsBasis`) are tolerated |
| What-if | Both scenarios go through `engineer_features_for_input`, so **dependent features are recomputed** from raw inputs and supplied derived values are overwritten. Verified in code; outputs match the pre-integration snapshot |
| v2 integration impact on the served model | None. Predict, what-if and SHAP sums are identical to the snapshot taken before the changes (`12_api_smoke_*.json`); the Tuned RF artifact SHA is unchanged |
| Input validation | **None.** `{"inputs": {}}` → 200 with an all-median prediction; a non-numeric OD → 500. Unseen sizes and categories pass silently |
| Confidentiality | `/api/datasets` returns 10 raw preview rows of each of 3 datasets, including force and SLR, plus value distributions. `/api/features` returns one real record including `slr_mm`. CORS `allow_origins=["*"]` with `allow_credentials=True`. No authentication in the API; `ui/components/role-guard.tsx` is client-side only. Whether deployment sits behind authentication is **Unverified** |
| Reproducibility | v2: deterministic seeds, locked split and QA hashes, data SHA-256 and environment recorded in `metadata.json`. **But** the code is uncommitted (dirty tree), `.pkl`/`data/` are gitignored, so artifacts exist only locally, and there is no environment lock file |
| Versioning | Run-id folders for v2; v1 artifacts have no version IDs beyond file names. `slr_final_model_bundle.pkl` duplicates the baseline |
| Monitoring / drift / retraining | **Absent.** There are no prediction logs (only an in-memory counter), no drift detection, no retraining pipeline and no CI or tests. Project documents list these as deliverables |
| Rollback | The served artifact is untouched; a registry backup exists. There is no automated promotion or rollback mechanism |
| Hygiene | `catboost_info/` was written in the repo root by earlier runs. `src/trial_pipeline.py` is a dormant leaky script |

---

## 12. Prioritized recommendations

1. **Decide the load%/pressure policy formally**, and obtain the **campaign reference load** (rated load or load index at the test pressure, or a campaign ID) as an input. This is the largest documented error source: 2.41–5.43 % in ambiguous rows against 1.84 % in clean ones.
2. **Verify the 115 flagged rows against the source test sheets.** Correct or annotate them upstream; do not filter silently.
3. **Before promoting the candidate:**
   - run the planned component-grouped CV (`component_seed0`) as the missing robustness check;
   - add IF/VF and small-OD tyres to a future independent holdout, since the current holdout cannot test them;
   - promote only through an approved, versioned switch with the parity test (`experiments/v2/10_integration_checks.py`) and the API smoke test (`12_api_smoke.py`).
4. **Close the API exposure:**
   - drop `slr_mm`, `tyre` and `deflection_test_pressure_psi` from `sample_baseline`;
   - remove or authorize `/api/datasets`;
   - restrict CORS and add authentication;
   - add an input schema (required fields, types, ranges, known categories) and reject instead of median-imputing everything.
5. **Correct the 10 legacy `metricsBasis` labels** (notebook 03: grouped by the `tyre` label, plus a random split). Archive or remove the force-based `*-cond` entries from the UI list.
6. **Make results reproducible from version control:** commit the v2 code and the registry, store artifacts with hashes in an artifact store, add an environment lock, and add CI that runs the leakage guard and the parity and smoke tests.
7. **Add monitoring:** prediction logging, input-drift checks against training ranges (the OOD rules already exist in `splits.json`), and a periodic re-validation and retraining procedure.
8. **Workbook:** request a spec or variant key present in both datasets and broad size coverage. Until then, keep the workbook excluded.
9. **Uncertainty:** if intervals are wanted, use group-aware conformal calibration (for example Mondrian by OD band) and re-validate coverage per band before exposing it.
10. **Post-hoc lead:** the `tyre_size` one-hot regularization effect (−0.075 pp in CV). Test it only on new independent groups.

---

*Aggregate-only report. No row-level data, model pickles, credentials or environment values are reproduced here. Row-level verification files remain in the gitignored `reports/v2/private/`.*
