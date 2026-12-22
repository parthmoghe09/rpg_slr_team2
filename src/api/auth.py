"""
Session verification for the SLR API.

The Next.js server issues an HS256 session token (cookie `slr_session`, see ui/lib/auth/session.ts) after a
demo or Microsoft Entra ID sign-in. The token proves identity only. Every protected endpoint verifies it
here with the shared SLR_SESSION_SECRET and then reads the account's application tier from the server-side
store (src/api/app_store.py), so a tier change applies to the next request and a role claim in the token or
any client state is never trusted. Fails closed: without a configured secret, protected endpoints return 503.
"""

import base64
import hashlib
import hmac
import json
import os
import time
from pathlib import Path
from typing import Dict, Optional

from fastapi import Depends, HTTPException, Request

from src.api import app_store

SESSION_COOKIE = "slr_session"
ISSUER = "ceat-slr-ui"
AUDIENCE = "ceat-slr-api"
ROLE_RANK = {"user": 0, "admin": 1, "master": 2}
_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_env_file_fallback() -> None:
    """Dev convenience: read SLR_* keys from ui/.env.local (the file Next.js uses) if not already set."""
    path = _PROJECT_ROOT / "ui" / ".env.local"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key.startswith("SLR_") and key not in os.environ:
            os.environ[key] = value


_load_env_file_fallback()


def _secret() -> Optional[bytes]:
    s = os.environ.get("SLR_SESSION_SECRET", "")
    return s.encode() if len(s) >= 32 else None


def _b64decode(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def verify_session_token(token: Optional[str]) -> Optional[Dict]:
    secret = _secret()
    if not token or not secret:
        return None
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
        header = json.loads(_b64decode(header_b64))
        if header.get("alg") != "HS256":
            return None
        expected = hmac.new(secret, f"{header_b64}.{payload_b64}".encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64decode(sig_b64)):
            return None
        payload = json.loads(_b64decode(payload_b64))
    except (ValueError, json.JSONDecodeError):
        return None
    now = time.time()
    aud = payload.get("aud")
    if payload.get("iss") != ISSUER or (aud != AUDIENCE and AUDIENCE not in (aud if isinstance(aud, list) else [])):
        return None
    if not isinstance(payload.get("exp"), (int, float)) or payload["exp"] <= now:
        return None
    if isinstance(payload.get("nbf"), (int, float)) and payload["nbf"] > now + 30:
        return None
    if not isinstance(payload.get("sub"), str) or payload.get("provider") not in ("demo", "microsoft"):
        return None
    if not isinstance(payload.get("jti"), str) or not payload["jti"]:
        return None
    return payload


def current_session(request: Request) -> Dict:
    if _secret() is None:
        raise HTTPException(status_code=503, detail="Authentication is not configured (SLR_SESSION_SECRET).")
    token = request.cookies.get(SESSION_COOKIE)
    auth = request.headers.get("authorization", "")
    if not token and auth.lower().startswith("bearer "):
        token = auth[7:].strip()
    session = verify_session_token(token)
    if session is None:
        raise HTTPException(status_code=401, detail="Not signed in or session expired.")
    return session


def current_account(session: Dict = Depends(current_session)) -> Dict:
    """The application account for this identity (provisioned with the User tier on first sight)."""
    try:
        account = app_store.get_or_provision(session)
    except app_store.TierChangeError:
        raise HTTPException(status_code=401, detail="Unknown account.")
    if account["status"] != "active":
        raise HTTPException(status_code=403, detail="Account access has been revoked.")
    # Server-side logout: a signed-out session id, or any token older than a "sign out everywhere", is refused.
    if app_store.is_session_revoked(session["jti"]) or int(session.get("iat", 0)) < int(account.get("tokens_valid_after") or 0):
        raise HTTPException(status_code=401, detail="Not signed in or session expired.")
    return account


def require_role(minimum: str):
    def dependency(account: Dict = Depends(current_account)) -> Dict:
        if ROLE_RANK[account["tier"]] < ROLE_RANK[minimum]:
            raise HTTPException(status_code=403, detail=f"Requires the {minimum} tier.")
        return account

    return dependency


require_user = require_role("user")
require_admin = require_role("admin")
require_master = require_role("master")
