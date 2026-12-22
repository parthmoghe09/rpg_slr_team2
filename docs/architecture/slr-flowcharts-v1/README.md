# CEAT SLR Simulator: Archify Flowcharts (v1, 2026-10-05)

These are interactive architecture and flow diagrams of the **current** CEAT SLR Simulator. They cover the Next.js UI, the FastAPI backend, the ML training and data lineage, the model registry, and deployment and security.

- **Source of truth:** the code in this repository, documented here with no changes made to it.
- **Evidence:** see `EVIDENCE_INDEX.md`.
- **Checks performed:** see `VALIDATION_SUMMARY.md`.

## How to open

Open any `*.html` file directly in a modern desktop browser by double-clicking it.
- Each file is self-contained: fonts are embedded and nothing loads from the network.
- Useful keys and controls:
  - `T` (or the switch, top right) toggles light/dark.
  - **Export** saves PNG, JPEG, WebP, SVG or WebM.
  - `/` searches nodes.
  - **PATH** traces a route between two nodes.
  - **LENS** compares node kinds.
  - `?` opens the diagram guide.
- Each `<name>.json` file is the Archify source specification for its `<name>.html`.

To regenerate a diagram after editing its JSON, run this from the repository root:

```bash
ARCHIFY_UPDATE_CHECK_DISABLED=1 node .claude/skills/archify/bin/archify.mjs finalize <type> documentation/archify/slr-flowcharts-v1/<name>.json documentation/archify/slr-flowcharts-v1/<name>.html --quality showcase --json
```

`<type>` is the `diagram_type` value in the JSON file. If the old `<name>.browser-check.json` belongs to a previous HTML, move it aside first; Archify refuses to overwrite foreign evidence.

## Diagrams

| # | File | Archify type | Scope |
|---|---|---|---|
| 1 | `slr-master-architecture.html` | architecture | Whole system in one view: engineer → React UI → Next.js rewrite → FastAPI → feature engineering → **Tuned RF (served)** → TreeSHAP. Also shows the store, client-side login, CSVs, registry, offline training, the **v2 candidate (registered, not served)**, and the Browser / local-host / FastAPI trust boundaries |
| 2a | `slr-ui-navigation.html` | workflow | Root redirect, `/login`, client-side credential check, RoleGuard rank redirects, and sidebar items by role (user / admin / master) |
| 2b | `slr-ui-interactions.html` | workflow | Startup sync; prediction, what-if and model-select flows with their success, empty, failure and rejected states; browser-local placeholder actions (uploads, deletes, feature edits, directory) |
| 3a | `slr-backend-inference.html` | workflow | Request lifecycle for `POST /api/predict` and `POST /api/what-if`: client → rewrite → handler → `compute_instance_shap` → RF + TreeSHAP → response, with the 422, wrapped-500 and client-null branches |
| 3b | `slr-backend-endpoints.html` | architecture | `GET /api/features`, `GET /api/models`, `POST /api/models/select`, `GET /api/datasets` and `GET /api/telemetry`: client function → handler → data source → response, rejection or exposure |
| 4a | `slr-ml-data-lineage.html` | dataflow | Raw workbook → clean/dedup → v1 table → legacy split → served `.pkl`; the v2 path through `load_with_qa` → F3/T2 features → locked holdout → candidate; additional-parameters workbook (audit only) |
| 4b | `slr-ml-training-validation.html` | workflow | Legacy v1 protocol (test reused for selection) against the v2 protocol (QA frozen → locked holdout → fold-safe matrix → pre-set selection → holdout opened once), post-selection steps, and known gaps |
| 5a | `slr-prediction-sequence-load.html` | sequence | Prediction, part 1: page open, metadata sync and seeding, edits, Predict click, `POST /api/predict` |
| 5b | `slr-prediction-sequence-inference.html` | sequence | Prediction, part 2: feature engineering → RF → TreeSHAP → `200 PredictResponse`, plus the 500 → null error branch |
| 5c | `slr-whatif-sequence.html` | sequence | What-if: sliders → Quick Calculate → `POST /api/what-if` → baseline and simulated inferences → delta and top-10 SHAP |
| 6 | `slr-model-lifecycle.html` | lifecycle | Artifact → registered → select request → servable check → served; API startup load; 400 rejection, not-loadable and not-loaded failures; promotion shown as a manual code change that is not implemented |
| 7 | `slr-deployment-security.html` | architecture | Browser, Next.js server, FastAPI process and local files; CORS, client-side credentials, localStorage, raw-data exposure, `.gitignore`; missing controls and missing deployment files |
| 8 | `slr-auth-authorization.html` | architecture | Implemented Authentication and Authorization: Next.js session issuance (HS256 JWT, cookie `slr_session`), Microsoft Entra OIDC/PKCE integration, FastAPI request guards, session verification, server-side RBAC tier authority (`user` < `admin` < `master`), SQLite identity directory & account-tier management, audit logging (`tier_audit`), session revocation (`revoked_sessions`), and last-active-Master protection |

Diagram 5 is split into two parts because a single 24-message sequence can't meet Archify's readability and viewport limits at the same time.

## Status conventions used across the diagrams

- **Served:** only `model-tuned-rf`. Nothing else is drawn as deployed.
- **Registered, not servable:** the v2 ExtraTrees candidate. Selecting it returns 400.
- **Placeholder / browser-local:** actions that never reach the API, shown in exception-styled lanes.
- **Not implemented / not found:** stated explicitly in node labels or cards, never drawn as working.

## Confidentiality

- The diagrams contain no tyre measurements, row-level data, credentials or environment values. Only file names, endpoint paths, identifiers and aggregate counts appear.
- Archify's sidecar receipts (`*.finalize.json`, `*.browser-check.json`, `*.delivery.json`, `*.finalize-summary.json`, `visual-check/*/*.json`) contain absolute local file paths. Review them before committing or sharing; the HTML and spec JSON files don't contain them.
- Nothing in this folder has been committed or published.
