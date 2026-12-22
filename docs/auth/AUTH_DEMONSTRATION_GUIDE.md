# CEAT SLR Simulator — Authentication & Authorization Demonstration Guide

This guide documents the architecture, source code verification, and functional backend demonstration for the SLR Authentication and Authorization system.

---

## 1. Executive Summary & Deliverables

| Deliverable | Location | Description |
|---|---|---|
| **Archify Architecture Diagram (Interactive HTML)** | [slr-auth-authorization.html](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/documentation/archify/slr-flowcharts-v1/slr-auth-authorization.html) | Interactive SVG diagram with dark/light mode, full node inspection, cards, boundaries, and relationship flows. Passed all Archify showcase gates (`validate`, `deliver`, `check`, `browser-check`). |
| **Archify Specification (JSON)** | [slr-auth-authorization.json](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/documentation/archify/slr-flowcharts-v1/slr-auth-authorization.json) | Authoritative source candidate for Archify regeneration. |
| **Postman Collection (v2.1.0)** | [slr_auth_demonstration.postman_collection.json](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/documentation/slr_auth_demonstration.postman_collection.json) | Complete executable Postman test collection with pre-configured variables, session cookies, requests, and automated assertions for all 10 scenarios. |
| **Executable Demonstration Script** | [run_live_api_demonstration.py](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/scripts/run_live_api_demonstration.py) | Standalone Python CLI runner supporting both in-process TestClient and live server modes (`--live http://127.0.0.1:8000`). |
| **Automated Demonstration Test Results** | [auth_demonstration_results.json](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/reports/auth_demonstration_results.json) | Captured JSON dump of actual execution results for all 10 scenarios. |
| **Source Evidence Index** | [EVIDENCE_INDEX.md](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/documentation/archify/slr-flowcharts-v1/EVIDENCE_INDEX.md) | File:line evidence citations for all architectural elements. |

---

## 2. Part A — Architecture & Source Code Verification

Every component and connection has been verified against the existing codebase:

### 2.1 Authentication Flow
- **Demo Sign-In**:
  - Implemented in [`ui/app/api/auth/demo/route.ts`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/ui/app/api/auth/demo/route.ts) and [`ui/lib/auth/demo-accounts.ts`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/ui/lib/auth/demo-accounts.ts).
  - Brute-force throttling: Capped at 10 failed attempts per IP + username per 5-minute window (`WINDOW_MS = 300000`, `MAX_FAILURES = 10`). Returns `429 Too Many Requests` with `Retry-After: 300`.
  - Constant-time password validation: Uses `crypto.timingSafeEqual` against dummy strings to eliminate timing side-channels.
  - Three built-in demo identities: `user.rpg` (`user`), `admin.rpg` (`admin`), and `master.rpg` (`master`).
- **CSRF & Origin Protection**:
  - Validated by `sameOrigin(req)` in [`ui/lib/auth/http.ts`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/ui/lib/auth/http.ts) and FastAPI middleware in [`src/api/main.py`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/src/api/main.py#L139-L156).

### 2.2 Session Creation, Validation, Expiry and Revocation
- **Session Issuance**:
  - Next.js server signs an HS256 JWT using `jose.SignJWT` in [`ui/lib/auth/session.ts`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/ui/lib/auth/session.ts).
  - Secret key: Minimum 32-character secret configured in `SLR_SESSION_SECRET` (e.g. from `ui/.env.local`).
  - Claims: `sub` (account ID), `username`, `name`, `role`, `provider` (`"demo"` or `"microsoft"`), `iss: "ceat-slr-ui"`, `aud: "ceat-slr-api"`, `iat`, `exp`, and a unique `jti` (UUIDv4).
  - Cookie: `slr_session`, `HttpOnly`, `SameSite=Lax`, `Secure` in production, path `/`. Default TTL: 8 hours (28,800s).
- **Backend Validation**:
  - Implemented in [`src/api/auth.py`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/src/api/auth.py#L58-L98) (`verify_session_token`, `current_session`).
  - Verifies HMAC-SHA256 signature using `hmac.compare_digest`.
  - Verifies `iss == "ceat-slr-ui"`, `aud == "ceat-slr-api"`, `exp > now`, `nbf <= now + 30`, provider in `("demo", "microsoft")`, and non-empty `jti`.
  - Fail-closed: Returns `503 Service Unavailable` if `SLR_SESSION_SECRET` is unconfigured (<32 bytes).
- **Session Revocation**:
  - **Per-session logout**: `POST /api/session/logout` stores the session `jti` in SQLite table `revoked_sessions` ([`src/api/app_store.py:225`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/src/api/app_store.py#L225)).
  - Subsequent requests with the same token fail with `401 Unauthorized` via `is_session_revoked(jti)`.
  - **Sign out everywhere**: `app_store.invalidate_sessions(account_id)` sets `accounts.tokens_valid_after = time.time() + 1`. Tokens with `iat < tokens_valid_after` are rejected.

### 2.3 User, Admin, and Master Admin Role Hierarchy
- **Hierarchy Ranks**:
  - Defined in [`src/api/auth.py:27`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/src/api/auth.py#L27):
    $$\text{ROLE\_RANK} = \{\text{"user"}: 0,\ \text{"admin"}: 1,\ \text{"master"}: 2\}$$
- **Rank Inheritance**:
  - Role check: `ROLE_RANK[account["tier"]] >= ROLE_RANK[minimum]`.
  - Master Admin ($2$) possesses all Admin ($1$) and User ($0$) capabilities.
  - Admin ($1$) possesses all User ($0$) capabilities.
  - If the account tier is lower than the required tier, the backend raises `HTTP 403 Forbidden` (`detail: "Requires the {minimum} tier."`).

### 2.4 Backend Authorization Enforcement
- **Authoritative Server-Side Tier**:
  - The token proves identity only (`sub`).
  - `current_account` ([`src/api/auth.py:101-112`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/src/api/auth.py#L101-L112)) reads the authoritative tier and status directly from SQLite on **every single request**.
  - Any role claim inside the client token or local state is **ignored**.
  - If `status == "revoked"`, returns `HTTP 403 Forbidden` (`"Account access has been revoked."`).
- **Endpoint Protection Matrix**:
  | Endpoint | HTTP Method | Minimum Required Tier | Evidence in `src/api/main.py` |
  |---|---|---|---|
  | `/api/health` | GET | Public (None) | Line 1028 |
  | `/api/ready` | GET | Public (None) | Line 1035 |
  | `/api/features` | GET | `user` | Line 624 |
  | `/api/predict` | POST | `user` | Line 821 |
  | `/api/what-if` | POST | `user` | Line 853 |
  | `/api/models` | GET | `user` | Line 884 |
  | `/api/telemetry` | GET | `user` | Line 1005 |
  | `/api/me` | GET | `user` (Authenticated) | Line 1063 |
  | `/api/session/logout` | POST | `user` (Authenticated) | Line 1042 |
  | `/api/models/select` | POST | `admin` | Line 898 |
  | `/api/datasets` | GET | `admin` | Line 916 |
  | `/api/accounts` | GET | `master` | Line 1068 |
  | `/api/accounts/audit` | GET | `master` | Line 1073 |
  | `/api/accounts/{account_id}/tier` | PUT | `master` | Line 1078 |
  | `/api/accounts/{account_id}/status` | PUT | `master` | Line 1086 |

### 2.5 Identity Directory & Account-Tier Management
- **Persistence Store**:
  - SQLite database in WAL mode (`PRAGMA journal_mode=WAL`, `schema user_version=3`) at `SLR_APP_DB` (default: `instance/slr_app.sqlite3`).
  - Thread-safe writes managed via `threading.Lock()` and `BEGIN IMMEDIATE` transactions.
- **Account Provisioning**:
  - First sign-in provisions account record via `get_or_provision` ([`src/api/app_store.py:108`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/src/api/app_store.py#L108)).
  - Default tier: `"user"`.
  - Deployment bootstrap: Object IDs specified in `SLR_BOOTSTRAP_MASTER_ENTRA_OIDS` are provisioned as `"master"` on **first provisioning only**. Subsequent sign-ins never alter an existing account tier.
- **Last Active Master Admin Protection**:
  - Implemented in [`src/api/app_store.py:168-174`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/src/api/app_store.py#L168-L174).
  - When an operation would cause an active Master Admin to lose master status (tier change to user/admin, or status change to revoked):
    $$\text{masters\_count} = \text{SELECT COUNT(*) FROM accounts WHERE tier='master' AND status='active'}$$
  - If $\text{masters\_count} \le 1$, the operation raises `TierChangeError("At least one active Master Admin must remain.")` $\rightarrow$ `HTTP 409 Conflict`.
- **Break-Glass Administration**:
  - [`src/api/admin_cli.py`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/src/api/admin_cli.py): CLI tool for server administrators (`python -m src.api.admin_cli list|set-tier|set-status`). Uses actor `server-cli`; last-active-master protection still applies.

### 2.6 Audit Logging
- **Tier & Status Audit Trail**:
  - Implemented in `tier_audit` table ([`src/api/app_store.py:70-80`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/src/api/app_store.py#L70-L80)).
  - Records: `id`, `ts` (ISO 8601 UTC), `actor_id`, `actor_name`, `target_id`, `target_name`, `action` (`"provisioned"`, `"tier_changed"`, `"access_revoked"`, `"access_restored"`), `previous_value`, `new_value`.
  - Queryable only by Master Admins via `GET /api/accounts/audit`.
- **Model Promotion Audit Trail**:
  - Implemented in `model_audit` table ([`src/api/app_store.py:83-86`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/src/api/app_store.py#L83-L86)).

### 2.7 Microsoft Entra OIDC / PKCE Integration
- **Implementation**: [`ui/lib/auth/entra.ts`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/ui/lib/auth/entra.ts), [`ui/app/api/auth/microsoft/login/route.ts`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/ui/app/api/auth/microsoft/login/route.ts), [`ui/app/api/auth/microsoft/callback/route.ts`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/ui/app/api/auth/microsoft/callback/route.ts).
- **Protocol**: OpenID Connect Authorization Code Flow with PKCE (RFC 7636).
- **PKCE Generation**: 32 random bytes for code verifier; SHA-256 hash for code challenge (`code_challenge_method=S256`).
- **State & Nonce Cookie**: `slr_oidc` cookie signed with HS256 (10-minute TTL).
- **Single-Tenant Restriction**: Multi-tenant endpoints (`common`, `organizations`, `consumers`) are explicitly rejected in code.
- **Access Gate**: `hasRequiredAppRole()` verifies that the token contains the role specified in `ENTRA_REQUIRED_APP_ROLE` (or that `ENTRA_ASSIGNMENT_REQUIRED_CONFIRMED=true`).
- **Cryptographic Verification**:
  - Verified in tests via [`ui/tests/oidc.test.mjs`](file:///C:/Users/parth/ty_aiml/ceat_project/simulator/SLR-Prediction-integrated/ui/tests/oidc.test.mjs) against simulated RS256 keys.
  - Verifies signature against Microsoft JWKS (`discovery/v2.0/keys`), strict issuer, audience (`ENTRA_CLIENT_ID`), tenant ID (`tid`), and nonce.
- **Tenant Verification Disclosure**:
  > [!NOTE]
  > As required by security protocol, Microsoft Entra ID integration has been verified through automated simulated-IdP cryptographic test suites (`ui/tests/oidc.test.mjs`). Live Microsoft Entra ID connection requires active tenant credentials (`ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`) and has not been claimed as verified against a production Azure tenant.

---

## 3. Part B — Functional Backend Demonstration

The 10 demonstration scenarios were executed against the FastAPI backend. Below are the exact requests, headers, status codes, and responses.

### Scenario 1: Unauthenticated Request $\rightarrow$ HTTP 401
- **Request**: `GET /api/features`
- **Headers**: No cookie, no Authorization header
- **Expected Status**: `401 Unauthorized`
- **Actual Status**: `401 Unauthorized`
- **Response Body**:
  ```json
  {
    "detail": "Not signed in or session expired."
  }
  ```

### Scenario 2: Successful User Login
- **Request**: `GET /api/me`
- **Headers**: `Cookie: slr_session=<USER_TOKEN>`
- **Expected Status**: `200 OK`
- **Actual Status**: `200 OK`
- **Response Body**:
  ```json
  {
    "account_id": "demo:user.rpg",
    "username": "user.rpg",
    "display_name": "user.rpg",
    "provider": "demo",
    "tier": "user",
    "status": "active",
    "created_at": "2026-10-26T03:34:39.714836Z",
    "last_seen": "2026-11-02T05:36:22.289522Z"
  }
  ```

### Scenario 3: Authorized User Request
- **Request**: `GET /api/features`
- **Headers**: `Cookie: slr_session=<USER_TOKEN>`
- **Expected Status**: `200 OK`
- **Actual Status**: `200 OK`
- **Response Body**: Contains approved 29 features dictionary and baseline record.
  ```json
  {
    "features": [
      {
        "id": "outer_dia_(mm)",
        "name": "Outer Diameter",
        "unit": "mm",
        "kind": "independent",
        "min": 114.0,
        "max": 2172.0,
        "mean": 1489.48
      }
    ],
    "sample_baseline": {
      "outer_dia_(mm)": 1084.0,
      "section_width_(mm)": 312.0
    }
  }
  ```

### Scenario 4: User Attempting Admin-Only Functionality $\rightarrow$ HTTP 403
- **Request**: `GET /api/datasets`
- **Headers**: `Cookie: slr_session=<USER_TOKEN>`
- **Expected Status**: `403 Forbidden`
- **Actual Status**: `403 Forbidden`
- **Response Body**:
  ```json
  {
    "detail": "Requires the admin tier."
  }
  ```

### Scenario 5: Admin Attempting Master Admin-Only Functionality $\rightarrow$ HTTP 403
- **Request**: `GET /api/accounts`
- **Headers**: `Cookie: slr_session=<ADMIN_TOKEN>`
- **Expected Status**: `403 Forbidden`
- **Actual Status**: `403 Forbidden`
- **Response Body**:
  ```json
  {
    "detail": "Requires the master tier."
  }
  ```

### Scenario 6: Master Admin Performing Authorized Operation
- **Request**: `GET /api/accounts`
- **Headers**: `Cookie: slr_session=<MASTER_TOKEN>`
- **Expected Status**: `200 OK`
- **Actual Status**: `200 OK`
- **Response Body**:
  ```json
  [
    {
      "account_id": "demo:user.rpg",
      "username": "user.rpg",
      "display_name": "user.rpg",
      "provider": "demo",
      "tier": "user",
      "status": "active",
      "created_at": "2026-10-26T03:34:39.714836Z",
      "last_seen": "2026-11-02T05:36:22.335712Z"
    },
    {
      "account_id": "demo:admin.rpg",
      "username": "admin.rpg",
      "display_name": "admin.rpg",
      "provider": "demo",
      "tier": "admin",
      "status": "active",
      "created_at": "2026-10-26T03:34:39.714836Z",
      "last_seen": "2026-10-26T04:21:02.915906Z"
    },
    {
      "account_id": "demo:master.rpg",
      "username": "master.rpg",
      "display_name": "master.rpg",
      "provider": "demo",
      "tier": "master",
      "status": "active",
      "created_at": "2026-10-26T03:34:39.714836Z",
      "last_seen": "2026-11-02T05:36:22.402350Z"
    }
  ]
  ```

### Scenario 7: Account Promotion and Demotion
- **Step 7a (Promotion)**:
  - `PUT /api/accounts/demo%3Auser.rpg/tier` by Master Admin
  - Body: `{"tier": "admin"}`
  - Status: `200 OK`
  - Response: `{"account_id": "demo:user.rpg", "tier": "admin", "status": "active", ...}`
- **Step 7b (Immediate Effect Verification)**:
  - `GET /api/datasets` by User token
  - Status: `200 OK` (Admin access immediately granted without token reissuance)
- **Step 7c (Demotion)**:
  - `PUT /api/accounts/demo%3Auser.rpg/tier` by Master Admin
  - Body: `{"tier": "user"}`
  - Status: `200 OK`
  - Response: `{"account_id": "demo:user.rpg", "tier": "user", ...}`
- **Step 7d (Immediate Effect Verification)**:
  - `GET /api/datasets` by User token
  - Status: `403 Forbidden` (`{"detail": "Requires the admin tier."}`)

### Scenario 8: Audit-Log Verification
- **Request**: `GET /api/accounts/audit`
- **Headers**: `Cookie: slr_session=<MASTER_TOKEN>`
- **Expected Status**: `200 OK`
- **Actual Status**: `200 OK`
- **Response Body**:
  ```json
  [
    {
      "id": 7,
      "ts": "2026-11-02T05:36:22.667282Z",
      "actor_id": "demo:master.rpg",
      "actor_name": "master.rpg",
      "target_id": "demo:user.rpg",
      "target_name": "user.rpg",
      "action": "tier_changed",
      "previous_value": "admin",
      "new_value": "user"
    },
    {
      "id": 6,
      "ts": "2026-11-02T05:36:22.389140Z",
      "actor_id": "demo:master.rpg",
      "actor_name": "master.rpg",
      "target_id": "demo:user.rpg",
      "target_name": "user.rpg",
      "action": "tier_changed",
      "previous_value": "user",
      "new_value": "admin"
    }
  ]
  ```

### Scenario 9: Session Revocation Followed by Reuse
- **Step 9a (Valid Session Before Revocation)**:
  - `GET /api/me` with session token $T$
  - Status: `200 OK`
- **Step 9b (Session Logout)**:
  - `POST /api/session/logout` with session token $T$
  - Body: `{}`
  - Status: `200 OK`
  - Response: `{"status": "signed_out"}`
  - Result: `jti` persisted to `revoked_sessions` SQLite table.
- **Step 9c (Reusing Revoked Token)**:
  - `GET /api/me` with same session token $T$
  - Expected Status: `401 Unauthorized`
  - Actual Status: `401 Unauthorized`
  - Response Body: `{"detail": "Not signed in or session expired."}`

### Scenario 10: Last Active Master Admin Protection
- **Step 10a (Demotion Attempt)**:
  - `PUT /api/accounts/demo%3Amaster.rpg/tier` by Master Admin
  - Body: `{"tier": "admin"}`
  - Expected Status: `409 Conflict`
  - Actual Status: `409 Conflict`
  - Response Body: `{"detail": "At least one active Master Admin must remain."}`
- **Step 10b (Status Revocation Attempt)**:
  - `PUT /api/accounts/demo%3Amaster.rpg/status` by Master Admin
  - Body: `{"status": "revoked"}`
  - Expected Status: `409 Conflict`
  - Actual Status: `409 Conflict`
  - Response Body: `{"detail": "At least one active Master Admin must remain."}`

---

## 4. Test Execution Results Summary

### 4.1 Automated Unittest Suite (`tests/run_all.py`)
```text
===== test_auth_tiers
Ran 16 tests in 2.567s
OK

===== test_model_lifecycle
Ran 14 tests in 27.281s
OK

===== test_persistence
Ran 2 tests in 22.915s
OK

ALL TEST MODULES PASSED
```

### 4.2 Cryptographic OIDC Suite (`ui/tests/oidc.test.mjs`)
```text
PASS valid ID token accepted
PASS wrong issuer (other tenant) -> ERR_JWT_CLAIM_VALIDATION_FAILED
PASS wrong tenant claim -> tenant_mismatch
PASS wrong audience -> ERR_JWT_CLAIM_VALIDATION_FAILED
PASS expired -> ERR_JWT_EXPIRED
PASS signed by another key -> ERR_JWS_SIGNATURE_VERIFICATION_FAILED
PASS nonce mismatch / replay -> nonce_mismatch
PASS missing oid -> missing_oid
PASS identity without required app role is denied
PASS multi-tenant authority rejected
PASS no access restriction -> SSO disabled
PASS assignment-required confirmation enables SSO
PASS authorize URL: PKCE S256, state, nonce, no secret
PASS logout URL carries post-logout redirect
```

### 4.3 Functional Demonstration Suite (`tests/demonstrate_auth_scenarios.py`)
```text
[PASS] Step 1: Unauthenticated request returned 401
[PASS] Step 2: User identity verified as tier=user status=active
[PASS] Step 3: User authorized request returned 200 with approved baseline features
[PASS] Step 4: User blocked from admin endpoint (403)
[PASS] Step 5: Admin blocked from master endpoint (403)
[PASS] Step 6: Master Admin listed 3 accounts successfully (200)
[PASS] Step 7a: Promoted user to admin: tier=admin (200)
[PASS] Step 7b: User accessed admin endpoint immediately: 200 OK
[PASS] Step 7c: Demoted back to user: tier=user (200)
[PASS] Step 7d: User blocked again: 403
[PASS] Step 8: Verified audit trail contains promotion and demotion events (200)
[PASS] Step 9a: Session revoked: {'status': 'signed_out'} (200)
[PASS] Step 9b: Revoked token rejected on reuse: 401
[PASS] Step 10a: Demotion refused with 409
[PASS] Step 10b: Revocation refused with 409
ALL 10 DEMONSTRATION SCENARIOS EXECUTED AND VERIFIED SUCCESSFULLY!
```

---

## 5. Exact Local Startup and Demonstration Instructions

### Prerequisites
1. Windows OS with Python 3.10+ (installed in `.venv`) and Node.js v18+.
2. Ensure you are in the project directory:
   ```powershell
   cd c:\Users\parth\ty_aiml\ceat_project\simulator\SLR-Prediction-integrated
   ```

### Step 1: Start the FastAPI Backend Service
Open Terminal 1:
```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Start FastAPI server on port 8000
python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```
- API will initialize, load the production model (`model-v2-candidate-20261005_000314`), read `ui/.env.local` for `SLR_SESSION_SECRET`, and open SQLite `instance/slr_app.sqlite3`.
- Verify readiness:
  ```powershell
  curl http://127.0.0.1:8000/api/ready
  # Expected: {"ready": true}
  ```

### Step 2: Start the Next.js Frontend (Optional, for Browser UI)
Open Terminal 2:
```powershell
cd ui
npm run dev
```
- Server starts on `http://localhost:3000`.
- Visit `http://localhost:3000/login` to sign in as:
  - User: `user.rpg` / `user01`
  - Admin: `admin.rpg` / `admin01`
  - Master Admin: `master.rpg` / `master01`

### Step 3: Run the Demonstration

#### Option A: Run the Live Demonstration CLI Script
Run against the live FastAPI server:
```powershell
.\.venv\Scripts\python.exe scripts/run_live_api_demonstration.py --live http://127.0.0.1:8000
```
Or run in standalone in-process mode (starts instantly without needing a server running):
```powershell
.\.venv\Scripts\python.exe scripts/run_live_api_demonstration.py
```

#### Option B: Run via Postman
1. Open **Postman**.
2. Click **Import** and select:
   `documentation/slr_auth_demonstration.postman_collection.json`
3. The collection includes pre-configured collection variables (`baseUrl`, `userToken`, `adminToken`, `masterToken`, `revokedToken`).
4. Click **Run Collection** to execute all 15 automated requests in sequence.
5. All test assertions will report **PASS**.

#### Option C: View the Archify Architecture Diagram
Double-click to open in any web browser:
`documentation/archify/slr-flowcharts-v1/slr-auth-authorization.html`
- Controls:
  - Press `T` to toggle Dark / Light mode.
  - Press `/` to search components.
  - Click any card at the bottom to inspect details.
  - Click **Export** to save high-resolution SVG or PNG.

