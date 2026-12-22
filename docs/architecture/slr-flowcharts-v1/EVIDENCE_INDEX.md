# Source-Evidence Index: CEAT SLR flowcharts v1

All paths are repository-relative from `SLR-Prediction-integrated/`, with `file:line` or a symbol name. Line numbers refer to the working tree on 2026-10-05.

**Why the evidence is in this file rather than inside the diagrams.** The tree is dirty (HEAD `249165b`), and most of the code below is uncommitted (`src/api`, `src/slr_v2`, `experiments/v2`, `ui` changes). Archify's repository-evidence mode only verifies committed bytes, and it would embed the GitHub origin URL. The diagrams are therefore description-based, and this index carries the evidence.

## Diagram 1: `slr-master-architecture`

| Element | Evidence |
|---|---|
| Next.js rewrite `/api/backend/*` → `127.0.0.1:8000/api/*` | `ui/next.config.mjs:12-13` |
| Browser API base URL | `ui/lib/slr-model.ts:49` (`BACKEND_URL`) |
| FastAPI app, CORS `*` with credentials | `src/api/main.py:113-118` |
| Feature engineering (29 approved inputs) | `src/feature_engineering_pipeline.py:112` (`engineer_features_for_input`); `src/api/main.py:233-240` |
| Tuned RF is the only servable model | `src/api/main.py:28` (`TUNED_RF_PATH`), `:132-133` (`SERVED_MODEL_ID`, `SERVABLE_MODEL_IDS`), `:151` (`load_active_model`) |
| TreeSHAP per request | `src/api/main.py:164`, `:247` |
| Registry with 12 entries | `models/model_registry.json`; `src/api/main.py:136` (`load_registry`) |
| v2 candidate registered, not servable | `experiments/v2/10_integration_checks.py:108-123`; `models/v2_candidates/slr_v2_20261005_000314/` |
| Zustand store persisted in localStorage | `ui/lib/store.ts:140-141` (`persist`), `:440` (`name: "ceat-slr-simulator-store"`) |
| Client-side login against a hard-coded list | `ui/lib/store.ts:147-160`; `ui/lib/sample-data.ts:81` (`CREDENTIALS`, values not reproduced) |
| Vercel Analytics in production only | `ui/app/layout.tsx:1, 53` |

## Diagrams 2a / 2b: `slr-ui-navigation`, `slr-ui-interactions`

| Element | Evidence |
|---|---|
| Root page waits for hydration, then redirects | `ui/app/page.tsx:19-22` |
| Login form and inline error | `ui/app/login/page.tsx:36-49, 94` |
| RoleGuard rank redirect | `ui/components/role-guard.tsx:45-57` |
| Role-filtered sidebar items; sign out | `ui/components/app-sidebar.tsx:27-42, 105-116` |
| Role index pages redirect to slr-prediction | `ui/app/{user,admin,master}/page.tsx` |
| Theme toggle in the header | `ui/components/site-header.tsx:19`; `ui/components/theme-toggle.tsx:31`; `ui/app/layout.tsx:47` |
| Startup sync (4 GETs) and form seeding | `ui/lib/store.ts:348-387, 441-444` |
| Predict enabled only when all fields are filled | `ui/components/views/slr-prediction-view.tsx:34-36, 116` |
| Confidence shown as N/A | `ui/components/views/slr-prediction-view.tsx:204` |
| SHAP empty state | `ui/components/views/slr-prediction-view.tsx:267` |
| `runPrediction`: null on failure, no message | `ui/lib/store.ts:288-310`; `ui/lib/slr-model.ts:179-202` |
| What-if: needs a baseline; TOP_N 10; ±15 % sliders; Quick Calculate | `ui/components/views/what-if-view.tsx:15, 26, 102, 137, 155` |
| Simulated value = base × (1 + pct/100) | `ui/lib/store.ts:320-345` |
| Detailed report seeds the form | `ui/components/views/what-if-view.tsx:90-93` |
| Select: toast before the API answers; button disabled when selected | `ui/components/views/model-versioning-view.tsx:51-57, 124` |
| `selectModel`: optimistic update, revert on non-2xx | `ui/lib/store.ts:254-282` |
| Model upload with random metrics | `ui/components/upload-model-dialog.tsx:28-35, 59` |
| Dataset upload parsed in the browser | `ui/components/upload-dataset-dialog.tsx:36`; `ui/lib/store.ts:189-209` |
| Manage features is local only | `ui/components/manage-features-sheet.tsx:32-33, 65` |
| Directory actions are local only | `ui/lib/store.ts:396-433`; `ui/components/views/master-dashboard-view.tsx:60-75` |
| Telemetry fallback of 3103 | `ui/components/views/master-dashboard-view.tsx:46` |

## Diagrams 3a / 3b: `slr-backend-inference`, `slr-backend-endpoints`

| Element | Evidence |
|---|---|
| `POST /api/predict`; counter; any exception becomes 500 | `src/api/main.py:501-514` |
| `confidence=None` | `src/api/main.py:518` |
| `POST /api/what-if`: 2× compute, delta, top 10 | `src/api/main.py:528-541` |
| `compute_instance_shap`; 503 when not loaded (wrapped into 500 by callers) | `src/api/main.py:223-230` |
| Missing columns become NaN | `src/api/main.py:239` |
| Request models: `inputs` is `Dict[str, Any]` | `src/api/main.py:195-215` (`PredictRequest`, `WhatIfRequest`) |
| `GET /api/features`: 404, `sample_baseline` without `force_kgf` only | `src/api/main.py:304-311, 489` |
| `GET /api/models`: adds `servable` | `src/api/main.py:552-563` |
| `POST /api/models/select`: 400 for missing or unservable ids | `src/api/main.py:566-575` |
| `GET /api/datasets`: 10 preview rows + stats | `src/api/main.py:581-` |
| `GET /api/telemetry` | `src/api/main.py:670-688` |
| `run_inference_for_record` has no call sites | `src/api/main.py:297` (search finds no callers) |
| Client fetchers | `ui/lib/slr-model.ts:84, 100, 156, 168, 179, 204` |

## Diagrams 4a / 4b: `slr-ml-data-lineage`, `slr-ml-training-validation`

| Element | Evidence |
|---|---|
| xlsx → raw CSV (`header=1`) | `src/excel_to_csv.py:5, 28` |
| Drop `match`, dedup, dropna → `slr_cleaned.csv` | `src/data_cleaning.py:131, 144, 158, 187` |
| v1 features | `src/feature_engineering_pipeline.py:90` (`apply_feature_engineering_df`) |
| v2 base, QA flags and features | `src/slr_v2/data.py:123` (`load_base`), `:141` (`compute_load_qa`), `:185` (`load_with_qa`); `src/feature_engineering_pipeline.py:197-236` |
| Forbidden predictors | `src/slr_v2/data.py:34-52` |
| Components (size ↔ TYRE) | `src/slr_v2/data.py:105` (`_components`) |
| T2 target and inverse | `src/slr_v2/targets.py:15-55` |
| Locked holdout procedure | `experiments/v2/03_lock_holdout.py:35-47, 85-87`; hash at `src/slr_v2/cv.py:16-24` |
| Fold-safe selection | `src/slr_v2/cv.py:132` (`make_group_selector`) |
| Nested tuning and OOF stacking | `experiments/v2/06_tune_and_stack.py:72-80, 151`; `src/slr_v2/models.py:71` (`GroupOOFStack`) |
| Component folds defined, never evaluated | `experiments/v2/03_lock_holdout.py:87`; `SIZE_FOLDS` default `src/slr_v2/cv.py:18` |
| One-time holdout marker; candidate saved | `experiments/v2/08_final_holdout.py:30-32, 127` |
| Metrics | `reports/v2/05_fold_mapes.csv`, `reports/v2/08_final_holdout.json` (aggregates) |
| Legacy v1 split / tuning / selection | `notebooks/05_refining_modeling.ipynb`; `models/tuned_candidates/tuned_candidates_metadata.json` |
| Additional workbook audit only | `experiments/v2/01_additional_params_audit.py`; no references in `src/api`, `ui/` or the pipelines |

## Diagram 5: sequences

The sequences reuse the evidence from Diagrams 2b and 3a:
- `ui/lib/store.ts:288-345`
- `ui/lib/slr-model.ts:179-230`
- `src/api/main.py:223-547`

## Diagram 6: `slr-model-lifecycle`

| Element | Evidence |
|---|---|
| Registry entries and missing artifact files | `models/model_registry.json` (9 `fileName` targets do not exist under `models/`) |
| Servable set and select rejection | `src/api/main.py:132-133, 566-575` |
| Startup load / not loaded | `src/api/main.py:151-176`; 503 at `:230`, wrapped at `:514` |
| Candidate `servable: false` | `experiments/v2/10_integration_checks.py:122-123` |
| Registry backup only (no rollback mechanism) | `models/model_registry.backup_20261005_001604.json` |
| Force-based archived entries | `featureIds` of `model-stacking-cond`, `model-catboost-cond`, `model-rf-cond`, `model-xgb-cond` |

## Diagram 7: `slr-deployment-security`

| Element | Evidence |
|---|---|
| No deployment, env, CI or test files | repository search (excluding `node_modules`, `.next`, `.venv`, `data`): no Dockerfile, compose, Procfile, `vercel.json`, `.env*`, requirements, `.github/`, or test files |
| `ignoreBuildErrors` | `ui/next.config.mjs:4` |
| Hard-coded model and data paths | `src/api/main.py:25-33` |
| `.gitignore` excludes `data/`, `*.pkl`, `.venv/` | `.gitignore` |

## Diagram 8: `slr-auth-authorization`

| Element | Evidence |
|---|---|
| Next.js demo login & brute-force throttling | `ui/app/api/auth/demo/route.ts:9-48`; `ui/lib/auth/demo-accounts.ts:20-32` (`timingSafeEqual`) |
| Microsoft Entra ID OIDC + PKCE S256 | `ui/lib/auth/entra.ts:46-72` (`newPkce`, `authorizeUrl`); `ui/app/api/auth/microsoft/login/route.ts:15-30` (`slr_oidc` cookie) |
| Entra code exchange & RS256 JWKS validation | `ui/lib/auth/entra.ts:77-111` (`redeemCode`); `ui/app/api/auth/microsoft/callback/route.ts:37-75` |
| Entra single-tenant & app-role assignment gates | `ui/lib/auth/entra.ts:23-32` (multi-tenant reject), `:114-117` (`hasRequiredAppRole`) |
| Session token issuance (HS256 JWT, cookie `slr_session`, 8h TTL, jti) | `ui/lib/auth/session.ts:39-51` (`createSessionToken`), `:74-79` (`sessionCookieOptions`) |
| Next.js server routing & RoleGuard tier proxy | `ui/proxy.ts:8-45` (reads live tier from `/api/me`, redirects by rank); `ui/components/role-guard.tsx:45-57` |
| Request guards: CORS, CSRF Origin, 1MB limit, JSON requirement | `src/api/main.py:135-156` (`request_guards`), `:158-164` (`ALLOWED_ORIGINS`) |
| Session token verification (HS256 HMAC-SHA256, iss, aud, exp, nbf, provider, jti) | `src/api/auth.py:58-85` (`verify_session_token`), `:88-98` (`current_session`) |
| Session revocation check (`is_session_revoked`, `tokens_valid_after`) | `src/api/auth.py:110-111`; `src/api/app_store.py:225-236` (`revoke_session`, `is_session_revoked`) |
| Role hierarchy & server-side authorization enforcement (`user: 0, admin: 1, master: 2`) | `src/api/auth.py:27` (`ROLE_RANK`), `:115-126` (`require_role`, `require_user`, `require_admin`, `require_master`) |
| Endpoint access tier dependencies | `src/api/main.py:624, 821, 853, 884, 1005` (`require_user`), `:899, 916` (`require_admin`), `:1069, 1074, 1079, 1087` (`require_master`) |
| Identity Directory, provisioning & bootstrap Master OIDs | `src/api/app_store.py:60-69` (`accounts` table), `:104-145` (`get_or_provision`, `_bootstrap_master_oids`) |
| Account tier & status mutations with last-active-Master protection | `src/api/app_store.py:157-185` (`_change`, `losing_master` check), `:187-197` (`set_tier`, `set_status`) |
| Security audit logging (`tier_audit`, `model_audit`) | `src/api/app_store.py:70-80, 136-140, 176-179` (`tier_audit`); `src/api/main.py:1074` (`accounts_audit`) |
| Per-session logout endpoint | `src/api/main.py:1042-1046` (`session_logout`); `ui/app/api/auth/logout/route.ts:9-27` |
| Break-glass CLI administration (`server-cli` actor) | `src/api/admin_cli.py:1-40` |

