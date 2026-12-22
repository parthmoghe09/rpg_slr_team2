"""
Server-side application state for the SLR API (SQLite, stdlib only).

- accounts:   application access tier per authenticated identity (demo or Microsoft Entra ID).
              Identity comes from the signed session token; the tier stored here decides access.
- tier_audit: who changed which account's tier/status, from what to what, and when.
- settings:   persisted application settings (the active production model id).
- model_audit: production-model activations.

Location: SLR_APP_DB, default <project>/instance/slr_app.sqlite3 (gitignored).
"""

import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[2]
def db_path() -> Path:
    return Path(os.environ.get("SLR_APP_DB", PROJECT_ROOT / "instance" / "slr_app.sqlite3"))


TIERS = ("user", "admin", "master")
DEFAULT_TIER = "user"

# Initial tiers of the three built-in demo accounts (their pre-existing roles). Applied only when the
# account record does not exist yet; afterwards a Master Admin's assignment is authoritative.
DEMO_SEED = {"demo:user.rpg": ("user.rpg", "user"), "demo:admin.rpg": ("admin.rpg", "admin"), "demo:master.rpg": ("master.rpg", "master")}

_write_lock = threading.Lock()


class TierChangeError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


@contextmanager
def _conn():
    con = sqlite3.connect(db_path(), timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        yield con
    finally:
        con.close()


def init_db() -> None:
    db_path().parent.mkdir(parents=True, exist_ok=True)
    with _write_lock, _conn() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                account_id TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                display_name TEXT NOT NULL,
                provider TEXT NOT NULL CHECK (provider IN ('demo','microsoft')),
                tier TEXT NOT NULL CHECK (tier IN ('user','admin','master')),
                status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','revoked')),
                created_at TEXT NOT NULL,
                last_seen TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tier_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                actor_id TEXT NOT NULL,
                actor_name TEXT NOT NULL,
                target_id TEXT NOT NULL,
                target_name TEXT NOT NULL,
                action TEXT NOT NULL,
                previous_value TEXT,
                new_value TEXT
            );
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS revoked_sessions (jti TEXT PRIMARY KEY, expires_at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS model_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL, actor_id TEXT NOT NULL, previous_model TEXT, new_model TEXT NOT NULL
            );
            """
        )
        # Migrations (idempotent). v2: per-account session invalidation timestamp.
        cols = {r["name"] for r in con.execute("PRAGMA table_info(accounts)")}
        if "tokens_valid_after" not in cols:
            con.execute("ALTER TABLE accounts ADD COLUMN tokens_valid_after INTEGER NOT NULL DEFAULT 0")
        con.execute("PRAGMA user_version=3")
        if con.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError(f"Application database failed its integrity check: {db_path().name}")
        now = _now()
        for account_id, (username, tier) in DEMO_SEED.items():
            con.execute(
                "INSERT OR IGNORE INTO accounts (account_id,username,display_name,provider,tier,status,created_at,last_seen) VALUES (?,?,?,?,?,'active',?,?)",
                (account_id, username, username, "demo", tier, now, now),
            )


def _bootstrap_master_oids() -> set:
    return {s.strip().lower() for s in os.environ.get("SLR_BOOTSTRAP_MASTER_ENTRA_OIDS", "").split(",") if s.strip()}


def get_or_provision(session: Dict) -> Dict:
    """Returns the account for a verified session, creating it with the User tier on first sign-in."""
    account_id = session["sub"]
    provider = session["provider"]
    username = str(session.get("username") or account_id)
    name = str(session.get("name") or username)
    now = _now()
    with _write_lock, _conn() as con:
        row = con.execute("SELECT * FROM accounts WHERE account_id=?", (account_id,)).fetchone()
        if row is not None:
            con.execute("UPDATE accounts SET last_seen=?, username=?, display_name=? WHERE account_id=?", (now, username, name, account_id))
            return {**dict(row), "last_seen": now, "username": username, "display_name": name}
        if provider == "demo" and account_id not in DEMO_SEED:
            raise TierChangeError("unknown demo account")
        con.execute("BEGIN IMMEDIATE")
        tier = DEFAULT_TIER
        # Deployment bootstrap: Entra object IDs (immutable, from the verified ID token) listed by the
        # operator get Master on first provisioning only. Never applied to an existing account.
        oid = account_id.rsplit(":", 1)[-1].lower() if provider == "microsoft" else ""
        if oid and oid in _bootstrap_master_oids():
            tier = "master"
        try:
            # OR IGNORE: another API process may have provisioned the same identity a moment earlier.
            cur = con.execute(
                "INSERT OR IGNORE INTO accounts (account_id,username,display_name,provider,tier,status,created_at,last_seen) VALUES (?,?,?,?,?,'active',?,?)",
                (account_id, username, name, provider, tier, now, now),
            )
            if cur.rowcount == 1:
                con.execute(
                    "INSERT INTO tier_audit (ts,actor_id,actor_name,target_id,target_name,action,previous_value,new_value) VALUES (?,?,?,?,?,?,?,?)",
                    (now, "system", "system", account_id, username, "provisioned", None, tier),
                )
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
        return dict(con.execute("SELECT * FROM accounts WHERE account_id=?", (account_id,)).fetchone())


def list_accounts() -> List[Dict]:
    with _conn() as con:
        return [dict(r) for r in con.execute("SELECT * FROM accounts ORDER BY created_at")]


def list_audit(limit: int = 200) -> List[Dict]:
    with _conn() as con:
        return [dict(r) for r in con.execute("SELECT * FROM tier_audit ORDER BY id DESC LIMIT ?", (limit,))]


def _change(actor: Dict, target_id: str, column: str, new_value: str, action: str) -> Dict:
    with _write_lock, _conn() as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            row = con.execute("SELECT * FROM accounts WHERE account_id=?", (target_id,)).fetchone()
            if row is None:
                raise TierChangeError("account not found")
            previous = row[column]
            if previous == new_value:
                con.execute("COMMIT")
                return dict(row)
            losing_master = row["tier"] == "master" and row["status"] == "active" and (
                (column == "tier" and new_value != "master") or (column == "status" and new_value != "active")
            )
            if losing_master:
                masters = con.execute("SELECT COUNT(*) FROM accounts WHERE tier='master' AND status='active'").fetchone()[0]
                if masters <= 1:
                    raise TierChangeError("At least one active Master Admin must remain.")
            con.execute(f"UPDATE accounts SET {column}=? WHERE account_id=?", (new_value, target_id))
            con.execute(
                "INSERT INTO tier_audit (ts,actor_id,actor_name,target_id,target_name,action,previous_value,new_value) VALUES (?,?,?,?,?,?,?,?)",
                (_now(), actor["account_id"], actor["username"], target_id, row["username"], action, previous, new_value),
            )
            con.execute("COMMIT")
            return {**dict(row), column: new_value}
        except Exception:
            con.execute("ROLLBACK")
            raise


def set_tier(actor: Dict, target_id: str, tier: str) -> Dict:
    if tier not in TIERS:
        raise TierChangeError("unknown tier")
    return _change(actor, target_id, "tier", tier, "tier_changed")


def set_status(actor: Dict, target_id: str, status: str) -> Dict:
    if status not in ("active", "revoked"):
        raise TierChangeError("unknown status")
    return _change(actor, target_id, "status", status, "access_revoked" if status == "revoked" else "access_restored")


def get_setting(key: str) -> Optional[str]:
    with _conn() as con:
        row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None


def set_active_model(model_id: str, actor_id: str, previous: Optional[str]) -> None:
    now = _now()
    with _write_lock, _conn() as con:
        con.execute("BEGIN IMMEDIATE")
        try:
            con.execute("INSERT INTO settings VALUES ('active_model_id',?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at", (model_id, now))
            con.execute("INSERT INTO model_audit (ts,actor_id,previous_model,new_model) VALUES (?,?,?,?)", (now, actor_id, previous, model_id))
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise


def invalidate_sessions(account_id: str) -> None:
    """Sign out everywhere: every session token issued for this account before now stops working."""
    import time
    with _write_lock, _conn() as con:
        con.execute("UPDATE accounts SET tokens_valid_after=? WHERE account_id=?", (int(time.time()) + 1, account_id))


def revoke_session(jti: str, expires_at: int) -> None:
    """Sign-out of one session: its token id is refused until the token would have expired anyway."""
    import time
    with _write_lock, _conn() as con:
        con.execute("DELETE FROM revoked_sessions WHERE expires_at < ?", (int(time.time()),))
        con.execute("INSERT OR IGNORE INTO revoked_sessions VALUES (?,?)", (jti, int(expires_at)))


def is_session_revoked(jti: str) -> bool:
    with _conn() as con:
        return con.execute("SELECT 1 FROM revoked_sessions WHERE jti=?", (jti,)).fetchone() is not None


def list_model_audit(limit: int = 100) -> List[Dict]:
    with _conn() as con:
        return [dict(r) for r in con.execute("SELECT * FROM model_audit ORDER BY id DESC LIMIT ?", (limit,))]
