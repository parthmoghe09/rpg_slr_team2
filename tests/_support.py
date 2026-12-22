"""Shared test helpers. Import BEFORE src.api.main: it points the API at an isolated temporary database and a
throwaway session secret, so tests never touch instance/slr_app.sqlite3 or the real ui/.env.local secret."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
import uuid
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

TMP = Path(os.environ.get("SLR_TEST_TMP") or tempfile.mkdtemp(prefix="slr_test_"))
os.environ["SLR_TEST_TMP"] = str(TMP)
os.environ.setdefault("SLR_APP_DB", str(TMP / "app.sqlite3"))
os.environ.setdefault("SLR_SESSION_SECRET", secrets.token_urlsafe(48))
os.environ.setdefault("SLR_BOOTSTRAP_MASTER_ENTRA_OIDS", "boot-oid-0001")
SECRET = os.environ["SLR_SESSION_SECRET"].encode()

_b64 = lambda raw: base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def token(sub, provider="demo", username=None, role="user", secret=SECRET, alg="HS256", **overrides):
    now = int(time.time())
    payload = {"sub": sub, "provider": provider, "username": username or sub.split(":")[-1], "name": username or sub,
               "role": role, "iss": "ceat-slr-ui", "aud": "ceat-slr-api", "iat": now, "exp": now + 900, "jti": str(uuid.uuid4())}
    payload.update(overrides)
    h = _b64(json.dumps({"alg": alg, "typ": "JWT"}).encode())
    p = _b64(json.dumps(payload).encode())
    sig = "" if alg == "none" else _b64(hmac.new(secret, f"{h}.{p}".encode(), hashlib.sha256).digest())
    return f"{h}.{p}.{sig}"


MASTER = token("demo:master.rpg", username="master.rpg", role="master")
ADMIN = token("demo:admin.rpg", username="admin.rpg", role="admin")
USER = token("demo:user.rpg", username="user.rpg")
ALICE = "entra:tenant-1:oid-alice"


def sso(oid="oid-alice", claim="master"):
    # Role claim deliberately set high: the API must ignore it.
    return token(f"entra:tenant-1:{oid}", provider="microsoft", username=f"{oid}@ceat.example", role=claim)


def client():
    from fastapi.testclient import TestClient
    import src.api.main as m
    return m, TestClient(m.app)


def call(c, method, path, tok=None, body=None, headers=None):
    h = {"Content-Type": "application/json"} if body is not None else {}
    h.update(headers or {})
    r = c.request(method, path, content=json.dumps(body) if body is not None else None, headers=h,
                  cookies={"slr_session": tok} if tok else None)
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, r.text
