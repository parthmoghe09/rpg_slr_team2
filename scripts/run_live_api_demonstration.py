"""
SLR Authentication & Authorization Live Executable Demonstration.

Can be run in two modes:
1. In-process (standalone, no running server required):
       python scripts/run_live_api_demonstration.py
2. Against a live server running on http://127.0.0.1:8000:
       python scripts/run_live_api_demonstration.py --live http://127.0.0.1:8000
"""

import argparse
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

# must equal the running server's secret (ui/.env.local)
def _secret():
    if os.environ.get("SLR_SESSION_SECRET"):
        return os.environ["SLR_SESSION_SECRET"]
    for line in (ROOT / "ui" / ".env.local").read_text(encoding="utf-8").splitlines():
        if line.startswith("SLR_SESSION_SECRET="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("SLR_SESSION_SECRET is not set")


SESSION_SECRET = _secret().encode()

def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

def create_token(sub: str, provider: str = "demo", username: str = None, role: str = "user", jti: str = None) -> str:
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
        "jti": jti or str(uuid.uuid4()),
    }
    header = b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    p_b64 = b64url(json.dumps(payload).encode())
    sig = b64url(hmac.new(SESSION_SECRET, f"{header}.{p_b64}".encode(), hashlib.sha256).digest())
    return f"{header}.{p_b64}.{sig}"

USER_TOKEN = create_token("demo:user.rpg", username="user.rpg", role="user")
ADMIN_TOKEN = create_token("demo:admin.rpg", username="admin.rpg", role="admin")
MASTER_TOKEN = create_token("demo:master.rpg", username="master.rpg", role="master")

def print_separator(title=""):
    print("\n" + "=" * 80)
    if title:
        print(f" {title.upper()}")
        print("=" * 80)

def main():
    parser = argparse.ArgumentParser(description="SLR Auth & Authorization Live Demonstration")
    parser.add_argument("--live", type=str, default=None, help="Base URL of running FastAPI server (e.g. http://127.0.0.1:8000)")
    args = parser.parse_args()

    if args.live:
        import httpx
        base_url = args.live.rstrip("/")
        client_request = lambda method, path, content=None, headers=None, cookies=None: httpx.request(
            method, f"{base_url}{path}", content=content, headers=headers, cookies=cookies, timeout=10.0
        )
        mode_desc = f"LIVE SERVER ({base_url})"
    else:
        from fastapi.testclient import TestClient
        import src.api.main as app_main
        test_client = TestClient(app_main.app)
        client_request = lambda method, path, content=None, headers=None, cookies=None: test_client.request(
            method, path, content=content, headers=headers, cookies=cookies
        )
        mode_desc = "IN-PROCESS TESTCLIENT (Standalone)"

    print_separator(f"CEAT SLR Authentication & Authorization Demonstration [{mode_desc}]")

    def execute_test(step_num, title, method, path, token=None, body=None, expected_status=200):
        print(f"\n--- Scenario {step_num}: {title} ---")
        headers = {"Content-Type": "application/json", "Origin": "http://localhost:3000"} if body is not None else {"Origin": "http://localhost:3000"}
        cookies = {"slr_session": token} if token else {}
        content = json.dumps(body) if body is not None else None

        print(f"REQUEST  : {method} {path}")
        if token:
            print(f"IDENTITY : {token.split('.')[1][:30]}... (Cookie: slr_session)")
        else:
            print("IDENTITY : Unauthenticated (No cookie/header)")
        if body is not None:
            print(f"PAYLOAD  : {json.dumps(body)}")

        res = client_request(method, path, content=content, headers=headers, cookies=cookies)
        try:
            res_json = res.json()
            display_res = json.dumps(res_json, indent=2)
            if len(display_res) > 300:
                display_res = display_res[:300] + "\n    ... [truncated]"
        except Exception:
            display_res = res.text[:200]

        print(f"RESPONSE : HTTP {res.status_code}")
        print(f"BODY     :\n{display_res}")

        if res.status_code == expected_status:
            print(f"STATUS   : [PASS] Expected {expected_status}, received {res.status_code}")
        else:
            print(f"STATUS   : [FAIL] Expected {expected_status}, received {res.status_code}")
            sys.exit(1)
        return res

    # 1. Unauthenticated request -> HTTP 401
    execute_test(1, "Unauthenticated request rejected with HTTP 401", "GET", "/api/features", token=None, expected_status=401)

    # 2. Successful User login
    execute_test(2, "Successful User login (Identity verified via /api/me)", "GET", "/api/me", token=USER_TOKEN, expected_status=200)

    # 3. Authorized User request
    execute_test(3, "Authorized User accessing features (/api/features)", "GET", "/api/features", token=USER_TOKEN, expected_status=200)

    # 4. User attempting Admin-only functionality -> HTTP 403
    execute_test(4, "User attempting Admin-only endpoint (/api/datasets) -> HTTP 403", "GET", "/api/datasets", token=USER_TOKEN, expected_status=403)

    # 5. Admin attempting Master Admin-only functionality -> HTTP 403
    execute_test(5, "Admin attempting Master Admin-only endpoint (/api/accounts) -> HTTP 403", "GET", "/api/accounts", token=ADMIN_TOKEN, expected_status=403)

    # 6. Master Admin performing authorized operation
    execute_test(6, "Master Admin accessing Identity Directory (/api/accounts)", "GET", "/api/accounts", token=MASTER_TOKEN, expected_status=200)

    # 7. Account promotion and demotion
    execute_test("7a", "Master Admin promotes user to admin tier", "PUT", f"/api/accounts/{quote('demo:user.rpg', safe='')}/tier", token=MASTER_TOKEN, body={"tier": "admin"}, expected_status=200)
    execute_test("7b", "Promoted user immediately accesses /api/datasets", "GET", "/api/datasets", token=USER_TOKEN, expected_status=200)
    execute_test("7c", "Master Admin demotes user back to user tier", "PUT", f"/api/accounts/{quote('demo:user.rpg', safe='')}/tier", token=MASTER_TOKEN, body={"tier": "user"}, expected_status=200)
    execute_test("7d", "Demoted user immediately blocked from /api/datasets", "GET", "/api/datasets", token=USER_TOKEN, expected_status=403)

    # 8. Audit-log verification
    execute_test(8, "Master Admin inspects security audit trail (/api/accounts/audit)", "GET", "/api/accounts/audit", token=MASTER_TOKEN, expected_status=200)

    # 9. Session revocation followed by reuse of the revoked session
    REVOCATION_TOKEN = create_token("demo:user.rpg", username="user.rpg", role="user")
    execute_test("9a", "Valid session prior to logout", "GET", "/api/me", token=REVOCATION_TOKEN, expected_status=200)
    execute_test("9b", "User revokes session via POST /api/session/logout", "POST", "/api/session/logout", token=REVOCATION_TOKEN, body={}, expected_status=200)
    execute_test("9c", "Reusing revoked session token -> HTTP 401", "GET", "/api/me", token=REVOCATION_TOKEN, expected_status=401)

    # 10. Last active Master Admin protection
    execute_test("10a", "Attempting to demote the sole active Master Admin -> HTTP 409", "PUT", f"/api/accounts/{quote('demo:master.rpg', safe='')}/tier", token=MASTER_TOKEN, body={"tier": "admin"}, expected_status=409)
    execute_test("10b", "Attempting to revoke status of sole active Master Admin -> HTTP 409", "PUT", f"/api/accounts/{quote('demo:master.rpg', safe='')}/status", token=MASTER_TOKEN, body={"status": "revoked"}, expected_status=409)

    print_separator("All 10 Demonstration Scenarios Completed Successfully")

if __name__ == "__main__":
    main()

