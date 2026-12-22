# CEAT SLR Simulator: deployment and operations

## Architecture (one host)

```
browser ─► Next.js (ui/, port 3000) ──/api/backend/* rewrite──► FastAPI (src/api, 127.0.0.1:8000)
              │  sign-in, sessions, page guard                    │  tier enforcement, model inference
              └─ instrumentation.ts starts FastAPI ───────────────┘  instance/slr_app.sqlite3 (accounts, tiers,
                                                                      audit, active model)
```

The Next.js server starts the API itself: there is no separate model service and no activation step. The API
loads the persisted production model at start, verifies it against `models/model_registry.json`
(`artifactSha256`, feature list, smoke prediction) and refuses to serve anything else if that fails.

## Prerequisites

1. Python environment for the API: `.venv` (or set `SLR_PYTHON`) with the packages
   used in training (fastapi, uvicorn, scikit-learn 1.7.2, shap, pandas, numpy, joblib, xgboost, catboost).
2. Node.js 20+ and `npm ci` in `ui/`.
3. Present on disk (not in git; unpacked from `ceat-assets.zip` by `setup_project.py`): `models/` artifacts and registry, `data/processed/slr_cleaned.csv`,
   `data/processed/slr_feature_engineered.csv`, `data/intermediate/CEAT_Tyre_Data_raw.csv`.
4. Configuration in the server environment or `ui/.env.local` (see `ui/.env.example`):
   - `SLR_SESSION_SECRET`: 48+ random characters, unique per environment, never committed.
   - `SLR_ALLOWED_ORIGINS`: the public HTTPS origin(s), e.g. `https://slr.ceat.example`.
   - `SLR_APP_DB`: a path on **persistent** storage (default `instance/slr_app.sqlite3`).
   - Microsoft SSO: `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `ENTRA_REDIRECT_URI`,
     `ENTRA_POST_LOGOUT_REDIRECT_URI`, and `ENTRA_REQUIRED_APP_ROLE` (recommended) or
     `ENTRA_ASSIGNMENT_REQUIRED_CONFIRMED=true`. SSO stays off until one of the last two is set.
   - First Master Admin when demo logins are off: `SLR_BOOTSTRAP_MASTER_ENTRA_OIDS=<object id>`
     (applies at that account's first sign-in only).
5. HTTPS in front of Next.js (reverse proxy or platform TLS). Session cookies are `Secure` in production.

## Start, stop, verify

```bash
cd ui
npm ci && npm run build      # once per release
npm start                    # starts Next.js on :3000 and the SLR API with the production model
```

- Liveness: `GET /api/health` returns 200 while the web app runs, e.g. `{"app":"ok","api":"ok","model":"loaded","ready":true}`.
- Readiness: `GET /api/health?ready=1` returns 200 only when the API is up **and** the validated model is
  loaded, otherwise 503. Use this for load-balancer health checks.
- API-level probes (localhost only): `GET http://127.0.0.1:8000/api/health` (liveness), `/api/ready` (503 when no model).
- Stopping `npm start` stops the API. If the API crashes it is restarted (backoff, max 5 times per 10 minutes).

Run Next.js under a process supervisor (systemd, NSSM / Windows service, pm2, or a container restart policy).
To run the API under its own supervisor instead, set `SLR_API_AUTOSTART=false` and start
`python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000` from the repository root.

### Supported deployment shape and constraints

- **Single host, single API process.** SQLite with WAL is safe for one host. Several API processes on the
  same host converge on the active model within about 2 s, but multi-host replicas sharing one SQLite file
  over a network share are **not supported**.
- **Not supported: serverless hosting** (e.g. Vercel functions). They cannot run the long-lived Python
  process; deploy on a VM or a container with persistent storage for `SLR_APP_DB`.
- Keep `.next/cache` out of deployment images: Turbopack's build cache can contain environment values.
  The deployable `.next/server` and `.next/static` were checked and contain no secret.

## Backups and recovery

- Back up `SLR_APP_DB` (and keep the `-wal` file with it, or use `sqlite3 slr_app.sqlite3 ".backup out.db"`).
  Restoring an older backup restores the tiers, revocations and active model **as they were then**: re-apply
  any later revocations (Identity Directory) before reopening access.
- Corrupt database: the API refuses to start ("integrity check"). Restore the last backup.
- Last Master Admin unavailable (break-glass, needs shell access; audited as `server-cli`):
  `python -m src.api.admin_cli list` then `python -m src.api.admin_cli set-tier <account_id> master`.
- Registry backups are written as `models/model_registry.backup_*.json` before changes.

## Microsoft Entra ID: setup and acceptance tests (requires a real tenant)

Setup:
1. Entra admin center > App registrations > New: single tenant; platform **Web**; redirect URI
   `https://<host>/api/auth/microsoft/callback` (plus `http://localhost:3000/...` for a test tenant).
2. Certificates & secrets > new client secret > `ENTRA_CLIENT_SECRET`. Overview > IDs > `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`.
3. App roles > create `SLR.Access` (allowed member types: Users/Groups) and set `ENTRA_REQUIRED_APP_ROLE=SLR.Access`.
4. Enterprise applications > the app > Properties > **Assignment required = Yes**; Users and groups > assign
   the engineers (role `SLR.Access`). This, not the app, decides who can sign in at all.
5. Front-channel logout URL optional; set `ENTRA_POST_LOGOUT_REDIRECT_URI=https://<host>/login`.

Acceptance checklist (record pass/fail):
- [ ] Assigned user signs in, lands on `/user/slr-prediction`, Identity Directory shows a new Microsoft account with tier User.
- [ ] Unassigned user: Entra blocks sign-in (AADSTS50105) or the app shows "not assigned"; no account is created.
- [ ] User from another tenant cannot sign in.
- [ ] Cancel on the Microsoft page returns to `/login` with the "cancelled" message.
- [ ] Master Admin promotes the SSO user to Admin; the user's next page load shows Admin navigation without signing in again.
- [ ] Demote back to User: Admin pages redirect immediately; `GET /api/backend/datasets` returns 403.
- [ ] Revoke: the user is signed out on the next request; restore re-enables sign-in.
- [ ] Sign out ends the Entra session (next sign-in asks for the account) and the old cookie is rejected.
- [ ] Entra roles/groups changes do **not** change the app tier (tier stays as assigned in the directory).
- [ ] With demo logins disabled, the bootstrap object ID gets Master Admin on first sign-in only.

## Automated checks

```bash
# from the repository root (Python env with fastapi, httpx, scikit-learn, shap, ...)
python tests/run_all.py
# from ui/
npx tsc --noEmit -p .
npm run build
node --experimental-strip-types tests/oidc.test.mjs      # simulated IdP, not a real tenant
python tests/prod_http_test.py                           # production server; needs ports 3000/8000 free
npm audit
```
