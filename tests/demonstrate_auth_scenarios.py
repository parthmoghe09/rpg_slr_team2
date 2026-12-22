"""
Reproducible Demonstration of SLR Authentication and Authorization.
Executes and verifies all 10 required demonstration scenarios against the
FastAPI backend and SQLite application store.
"""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import quote

# Ensure repository root is on sys.path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import tempfile
import shutil

# Set up isolated test environment so we do not mutate production instance data
TMP = Path(tempfile.mkdtemp(prefix="slr_demo_"))
os.environ["SLR_TEST_TMP"] = str(TMP)
os.environ["SLR_APP_DB"] = str(TMP / "demo_app.sqlite3")
os.environ.setdefault("SLR_SESSION_SECRET", __import__("secrets").token_urlsafe(48))
SECRET = os.environ["SLR_SESSION_SECRET"].encode()

from fastapi.testclient import TestClient
import src.api.main as app_main
import src.api.app_store as app_store

client = TestClient(app_main.app)

def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

def create_token(sub: str, provider: str = "demo", username: str = None, role: str = "user", **overrides) -> str:
    now = int(time.time())
    payload = {
        "sub": sub,
        "provider": provider,
        "username": username or sub.split(":")[-1],
        "name": username or sub,
        "role": role,
        "iss": "ceat-slr-ui",
        "aud": "ceat-slr-api",
        "iat": now,
        "exp": now + 28800,
        "jti": str(uuid.uuid4()),
    }
    payload.update(overrides)
    header = b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    p_b64 = b64url(json.dumps(payload).encode())
    sig = b64url(hmac.new(SECRET, f"{header}.{p_b64}".encode(), hashlib.sha256).digest())
    return f"{header}.{p_b64}.{sig}"

USER_TOKEN = create_token("demo:user.rpg", username="user.rpg", role="user")
ADMIN_TOKEN = create_token("demo:admin.rpg", username="admin.rpg", role="admin")
MASTER_TOKEN = create_token("demo:master.rpg", username="master.rpg", role="master")

results = []

def run_step(step_num: int, title: str, method: str, path: str, token: str = None, body: dict = None, headers: dict = None):
    req_headers = {"Content-Type": "application/json"} if body is not None else {}
    req_headers["Origin"] = "http://localhost:3000"
    if headers:
        req_headers.update(headers)
    
    cookies = {"slr_session": token} if token else {}
    
    content = json.dumps(body) if body is not None else None
    
    res = client.request(method, path, content=content, headers=req_headers, cookies=cookies)
    
    try:
        body_json = res.json()
    except Exception:
        body_json = res.text
        
    result_data = {
        "step": step_num,
        "title": title,
        "method": method,
        "path": path,
        "token_user": token.split(".")[1] if token else "None (Unauthenticated)",
        "request_body": body,
        "status_code": res.status_code,
        "response_body": body_json,
    }
    results.append(result_data)
    return res.status_code, body_json

print("=" * 80)
print("EXECUTING SLR AUTHENTICATION & AUTHORIZATION DEMONSTRATION")
print("=" * 80)

# 1. Unauthenticated request -> HTTP 401
s, b = run_step(1, "Unauthenticated request -> HTTP 401", "GET", "/api/features")
assert s == 401, f"Expected 401, got {s}"
print(f"[PASS] Step 1: Unauthenticated request returned {s} {b}")

# 2. Successful User login (identity verification via /api/me)
s, b = run_step(2, "Successful User login (session verification)", "GET", "/api/me", token=USER_TOKEN)
assert s == 200, f"Expected 200, got {s}"
assert b["tier"] == "user" and b["status"] == "active"
print(f"[PASS] Step 2: User identity verified as tier={b['tier']} status={b['status']}")

# 3. Authorized User request
s, b = run_step(3, "Authorized User request (/api/features)", "GET", "/api/features", token=USER_TOKEN)
assert s == 200, f"Expected 200, got {s}"
assert "sample_baseline" in b
print(f"[PASS] Step 3: User authorized request returned {s} with {len(b.get('sample_baseline', {}))} features")

# 4. User attempting Admin-only functionality -> HTTP 403
s, b = run_step(4, "User attempting Admin-only functionality (/api/datasets) -> HTTP 403", "GET", "/api/datasets", token=USER_TOKEN)
assert s == 403, f"Expected 403, got {s}"
print(f"[PASS] Step 4: User blocked from admin endpoint: {s} {b}")

# 5. Admin attempting Master Admin-only functionality -> HTTP 403
s, b = run_step(5, "Admin attempting Master Admin-only functionality (/api/accounts) -> HTTP 403", "GET", "/api/accounts", token=ADMIN_TOKEN)
assert s == 403, f"Expected 403, got {s}"
print(f"[PASS] Step 5: Admin blocked from master endpoint: {s} {b}")

# 6. Master Admin performing an authorized operation (/api/accounts)
s, b = run_step(6, "Master Admin performing authorized operation (/api/accounts)", "GET", "/api/accounts", token=MASTER_TOKEN)
assert s == 200, f"Expected 200, got {s}"
assert len(b) >= 3
print(f"[PASS] Step 6: Master Admin listed {len(b)} accounts successfully")

# 7. Account promotion and demotion
# 7a: Promote demo:user.rpg to admin
s, b = run_step(7, "Master Admin promotes user to admin", "PUT", f"/api/accounts/{quote('demo:user.rpg', safe='')}/tier", token=MASTER_TOKEN, body={"tier": "admin"})
assert s == 200 and b["tier"] == "admin"
print(f"[PASS] Step 7a: Promoted user to admin: tier={b['tier']}")

# 7b: User now succeeds on Admin-only endpoint
s, b = run_step(7, "User (now admin) accesses /api/datasets", "GET", "/api/datasets", token=USER_TOKEN)
assert s == 200, f"Expected 200, got {s}"
print(f"[PASS] Step 7b: User accessed admin endpoint immediately: {s} OK")

# 7c: Demote demo:user.rpg back to user
s, b = run_step(7, "Master Admin demotes admin back to user", "PUT", f"/api/accounts/{quote('demo:user.rpg', safe='')}/tier", token=MASTER_TOKEN, body={"tier": "user"})
assert s == 200 and b["tier"] == "user"
print(f"[PASS] Step 7c: Demoted back to user: tier={b['tier']}")

# 7d: User blocked again on Admin-only endpoint
s, b = run_step(7, "User (demoted) accesses /api/datasets -> HTTP 403", "GET", "/api/datasets", token=USER_TOKEN)
assert s == 403, f"Expected 403, got {s}"
print(f"[PASS] Step 7d: User blocked again: {s} {b}")

# 8. Audit-log verification
s, b = run_step(8, "Master Admin inspects audit log (/api/accounts/audit)", "GET", "/api/accounts/audit", token=MASTER_TOKEN)
assert s == 200, f"Expected 200, got {s}"
# Find the promotion audit entry
promo = next((e for e in b if e["action"] == "tier_changed" and e["target_id"] == "demo:user.rpg" and e["new_value"] == "admin"), None)
demo = next((e for e in b if e["action"] == "tier_changed" and e["target_id"] == "demo:user.rpg" and e["new_value"] == "user"), None)
assert promo is not None and demo is not None
print(f"[PASS] Step 8: Verified audit trail contains promotion and demotion events (actor={promo['actor_name']})")

# 9. Session revocation followed by reuse of the revoked session
REVOKE_TOKEN = create_token("demo:user.rpg", username="user.rpg", role="user")
s, b = run_step(9, "Pre-logout valid session check", "GET", "/api/me", token=REVOKE_TOKEN)
assert s == 200

s, b = run_step(9, "Session logout (/api/session/logout)", "POST", "/api/session/logout", token=REVOKE_TOKEN, body={})
assert s == 200 and b.get("status") == "signed_out"
print(f"[PASS] Step 9a: Session revoked: {b}")

s, b = run_step(9, "Reuse of revoked session token -> HTTP 401", "GET", "/api/me", token=REVOKE_TOKEN)
assert s == 401, f"Expected 401, got {s}"
print(f"[PASS] Step 9b: Revoked token rejected on reuse: {s} {b}")

# 10. Last active Master Admin protection
# Demotion attempt
s, b = run_step(10, "Attempt to demote sole active Master Admin -> HTTP 409", "PUT", f"/api/accounts/{quote('demo:master.rpg', safe='')}/tier", token=MASTER_TOKEN, body={"tier": "admin"})
assert s == 409, f"Expected 409, got {s}"
print(f"[PASS] Step 10a: Demotion refused with 409: {b}")

# Revocation attempt
s, b = run_step(10, "Attempt to revoke status of sole active Master Admin -> HTTP 409", "PUT", f"/api/accounts/{quote('demo:master.rpg', safe='')}/status", token=MASTER_TOKEN, body={"status": "revoked"})
assert s == 409, f"Expected 409, got {s}"
print(f"[PASS] Step 10b: Revocation refused with 409: {b}")

print("=" * 80)
print("ALL 10 DEMONSTRATION SCENARIOS EXECUTED AND VERIFIED SUCCESSFULLY!")
print("=" * 80)

# Save results JSON
out_path = Path(ROOT) / "reports" / "auth_demonstration_results.json"
out_path.parent.mkdir(parents=True, exist_ok=True)
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

print(f"Recorded results written to: {out_path}")

