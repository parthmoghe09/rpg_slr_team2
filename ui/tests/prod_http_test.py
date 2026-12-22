"""HTTP acceptance tests against the PRODUCTION build (`next start`), which auto-starts the API.
Uses a temporary database (SLR_APP_DB) so the real instance/slr_app.sqlite3 is untouched.
Entra settings are fake: only the redirect/callback handling is exercised, never a real tenant.
Usage (from ui/, after `npm run build`, with ports 3000/8000 free):  python tests/prod_http_test.py"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UI = Path(__file__).resolve().parents[1]
APP = "http://localhost:3000"
TMP = Path(tempfile.mkdtemp(prefix="slr_prod_"))
results = []


def check(cond, label):
    results.append(("PASS" if cond else "FAIL", label))
    print(("PASS " if cond else "FAIL ") + label, flush=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


opener = urllib.request.build_opener(NoRedirect)


def http(method, path, body=None, cookie=None, headers=None, raw=None):
    h = {"Origin": APP}
    if body is not None:
        h["Content-Type"] = "application/json"
    if cookie:
        h["Cookie"] = cookie
    h.update(headers or {})
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(APP + path, method=method, data=data, headers=h)
    try:
        r = opener.open(req, timeout=120)
    except urllib.error.HTTPError as e:
        r = e
    text = r.read().decode("utf-8", "replace")
    return r.status, dict(r.headers), r.headers.get_all("Set-Cookie") or [], text


def start(extra_env):
    env = dict(os.environ, NODE_ENV="production", SLR_APP_DB=str(TMP / "app.sqlite3"), **extra_env)
    for k in ("SLR_DEMO_LOGIN_ENABLED", "SLR_DEMO_LOGIN_PRODUCTION_ACK"):
        if k not in extra_env:
            env.pop(k, None)
    proc = subprocess.Popen("npx next start -p 3000", cwd=UI, env=env, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(180):
        try:
            if json.loads(http("GET", "/api/health")[3]).get("ready"):
                return proc
        except Exception:
            pass
        time.sleep(1)
    raise SystemExit("production server did not become ready")


def stop(proc):
    subprocess.run(f"taskkill /PID {proc.pid} /T /F", shell=True, capture_output=True)
    time.sleep(3)


def session_cookie(set_cookies):
    for c in set_cookies:
        m = re.match(r"slr_session=([^;]+)", c)
        if m:
            return m.group(1), c
    return None, None


# ---- 1. production defaults ------------------------------------------------------------------
t0 = time.time()
p = start({})
print(f"(clean start to ready via `next start` only: {time.time() - t0:.0f}s)")
s, _, _, body = http("GET", "/api/health?ready=1")
check(s == 200 and json.loads(body) == {"app": "ok", "api": "ok", "model": "loaded", "ready": True}, "readiness 200, booleans only")
check(json.loads(http("GET", "/api/auth/session")[3])["methods"] == {"demo": False, "microsoft": False}, "production default: demo off, SSO off (unconfigured)")
check(http("POST", "/api/auth/demo", {"username": "master.rpg", "password": "master01"})[0] == 404, "demo login 404 in production by default")
for page in ("/user/slr-prediction", "/user/what-if", "/admin/slr-prediction", "/admin/what-if", "/admin/data-versioning",
             "/admin/model-versioning", "/master/slr-prediction", "/master/what-if", "/master/data-versioning",
             "/master/model-versioning", "/master/dashboard"):
    s, h, _, _ = http("GET", page)
    check(s in (307, 308) and h.get("location", "").startswith("/login"), f"anonymous {page} -> login")
s, h, _, _ = http("GET", "/api/auth/microsoft/login")
check(s in (307, 308) and "sso_not_configured" in h.get("location", ""), "SSO login when unconfigured -> safe error")
stop(p)

# ---- 2. demo flag alone is not enough in production -----------------------------------------
p = start({"SLR_DEMO_LOGIN_ENABLED": "true"})
check(http("POST", "/api/auth/demo", {"username": "master.rpg", "password": "master01"})[0] == 404, "SLR_DEMO_LOGIN_ENABLED=true without acknowledgement still 404")
stop(p)

# ---- 3. demo acknowledged + fake Entra config (callback handling only) -----------------------
fake = {"ENTRA_TENANT_ID": "11111111-2222-3333-4444-555555555555", "ENTRA_CLIENT_ID": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        "ENTRA_CLIENT_SECRET": "fake-secret-value-123", "ENTRA_REDIRECT_URI": f"{APP}/api/auth/microsoft/callback",
        "ENTRA_REQUIRED_APP_ROLE": "SLR.Access"}
p = start({"SLR_DEMO_LOGIN_ENABLED": "true", "SLR_DEMO_LOGIN_PRODUCTION_ACK": "public-demo-passwords", **fake})

s, h, cookies, _ = http("GET", "/api/auth/microsoft/login")
loc = urllib.parse.urlparse(h.get("location", ""))
q = urllib.parse.parse_qs(loc.query)
oidc = next((c for c in cookies if c.startswith("slr_oidc=")), "")
check(loc.netloc == "login.microsoftonline.com" and fake["ENTRA_TENANT_ID"] in loc.path and q.get("code_challenge_method") == ["S256"]
      and q.get("state") and q.get("nonce") and "fake-secret" not in h.get("location", ""), "SSO login -> Entra authorize URL (tenant, PKCE, state, nonce, no secret)")
check("httponly" in oidc.lower() and "path=/api/auth/microsoft" in oidc.lower() and "max-age=600" in oidc.lower(), "OIDC flow cookie: HttpOnly, scoped path, 10 min")
flow = oidc.split(";")[0]
s, h, _, _ = http("GET", "/api/auth/microsoft/callback?error=access_denied&error_description=cancelled")
check("sso_denied" in h.get("location", ""), "user cancels at Microsoft -> sso_denied")
s, h, _, _ = http("GET", "/api/auth/microsoft/callback?code=x&state=" + q["state"][0])
check("sso_failed" in h.get("location", ""), "callback without flow cookie -> sso_failed")
s, h, _, _ = http("GET", "/api/auth/microsoft/callback?code=x&state=WRONG", cookie=flow)
check("sso_failed" in h.get("location", ""), "mismatched/replayed state -> sso_failed")
s, h, _, _ = http("GET", "/api/auth/microsoft/callback?code=x&state=" + q["state"][0], cookie="slr_oidc=tampered.token.value")
check("sso_expired" in h.get("location", ""), "tampered flow cookie -> rejected")
s, h, _, _ = http("GET", "/api/auth/microsoft/callback?code=x&state=" + q["state"][0], cookie=flow)
check("sso_failed" in h.get("location", "") and h.get("location", "").startswith(APP), "fake code rejected by token exchange -> sso_failed, redirect on configured origin")

# demo login, cookie attributes, roles, logout invalidation
s, _, cookies, body = http("POST", "/api/auth/demo", {"username": "admin.rpg", "password": "admin01"})
tok, raw_cookie = session_cookie(cookies)
low = (raw_cookie or "").lower()
check(s == 200 and tok and "httponly" in low and "secure" in low and "samesite=lax" in low and "path=/" in low and "max-age=28800" in low,
      "demo login (acknowledged): session cookie HttpOnly; Secure; SameSite=Lax; Path=/; 8 h")
check("admin01" not in body and "slr_session" not in body, "login response does not echo secrets")
admin = f"slr_session={tok}"
check(http("GET", "/admin/model-versioning", cookie=admin)[0] == 200, "admin page with admin session")
s, h, _, _ = http("GET", "/master/dashboard", cookie=admin)
check(h.get("location", "") == "/admin/slr-prediction", "admin -> master page redirected to own home")
check(http("GET", "/api/backend/datasets", cookie=admin)[0] == 200, "admin API via app proxy")
check(http("POST", "/api/backend/models/select", {"model_id": "model-tuned-rf"}, cookie=admin, headers={"Origin": "https://evil.example"})[0] == 403,
      "cross-origin model switch through the app is rejected (Origin forwarded and checked)")
check(http("PUT", "/api/backend/accounts/demo%3Aadmin.rpg/tier", {"tier": "master"}, cookie=admin)[0] == 403, "admin cannot self-promote")
check(http("POST", "/api/auth/logout", {}, cookie=admin)[0] == 200, "logout")
check(http("GET", "/api/backend/datasets", cookie=admin)[0] == 401, "old session token rejected after logout (server-side invalidation)")
s, h, _, _ = http("GET", "/admin/slr-prediction", cookie=admin)
check("/login" in h.get("location", ""), "old session token cannot open pages after logout")
check(http("GET", "/api/backend/features", cookie="slr_session=not.a.jwt")[0] == 401, "malformed cookie rejected")
codes = [http("POST", "/api/auth/demo", {"username": "user.rpg", "password": "wrong"})[0] for _ in range(11)]
check(codes[:10] == [401] * 10 and codes[10] == 429, f"brute force throttled after 10 failures ({codes[-2:]})")
check(http("POST", "/api/auth/demo", {"username": "user.rpg", "password": "user01"}, headers={"Origin": "https://evil.example"})[0] == 403,
      "cross-origin login POST rejected")
import http.client as httpclient
try:
    # Fresh session: the admin token above is already signed out.
    tok2, _ = session_cookie(http("POST", "/api/auth/demo", {"username": "admin.rpg", "password": "admin01"})[2])
    s = http("POST", "/api/backend/predict", raw=b"x" * 1_200_000, cookie=f"slr_session={tok2}", headers={"Content-Type": "application/json"})[0]
except (httpclient.IncompleteRead, ConnectionError, urllib.error.URLError):
    s = "connection closed by server"
check(s in (413, "connection closed by server"), f"oversized request rejected ({s})")
stop(p)

fails = [r for r in results if r[0] == "FAIL"]
print(f"\n{len(results) - len(fails)}/{len(results)} passed")
sys.exit(1 if fails else 0)
