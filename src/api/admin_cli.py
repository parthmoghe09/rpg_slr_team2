"""
Break-glass account administration for the SLR API (requires shell access to the server; audited).

    python -m src.api.admin_cli list
    python -m src.api.admin_cli set-tier <account_id> <user|admin|master>
    python -m src.api.admin_cli set-status <account_id> <active|revoked>

Use when no active Master Admin can sign in (e.g. the last one left the organisation). Changes are written
to the same audit trail with actor "server-cli". The last-active-Master protection still applies.
"""

import sys

from src.api import auth  # noqa: F401  (loads SLR_* settings such as SLR_APP_DB from ui/.env.local)
from src.api import app_store

ACTOR = {"account_id": "server-cli", "username": "server-cli"}


def main(argv):
    app_store.init_db()
    if len(argv) >= 1 and argv[0] == "list":
        for a in app_store.list_accounts():
            print(f"{a['account_id']:<60} {a['tier']:<7} {a['status']:<8} {a['username']}")
        return 0
    if len(argv) == 3 and argv[0] in ("set-tier", "set-status"):
        fn = app_store.set_tier if argv[0] == "set-tier" else app_store.set_status
        try:
            a = fn(ACTOR, argv[1], argv[2])
        except app_store.TierChangeError as e:
            print(f"refused: {e}")
            return 1
        print(f"{a['account_id']}: tier={a['tier']} status={a['status']}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
