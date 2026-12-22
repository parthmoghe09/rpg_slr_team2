"""Authentication, server-side tier enforcement, account management, audit and request guards."""

import threading
import unittest
from urllib.parse import quote

from _support import ADMIN, ALICE, MASTER, SECRET, USER, call, client, sso, token

m, c = client()
BASE = None


def setUpModule():
    global BASE
    BASE = call(c, "GET", "/api/features", MASTER)[1]["sample_baseline"]


def tier(account_id, value, actor=MASTER):
    return call(c, "PUT", f"/api/accounts/{quote(account_id, safe='')}/tier", actor, {"tier": value})


def status(account_id, value, actor=MASTER):
    return call(c, "PUT", f"/api/accounts/{quote(account_id, safe='')}/status", actor, {"status": value})


class TokenValidation(unittest.TestCase):
    def test_rejected_tokens(self):
        good = token("demo:user.rpg", username="user.rpg")
        h, p, s = good.split(".")
        forged_payload = token("demo:user.rpg", role="master").split(".")[1]
        cases = {
            "no cookie": None,
            "garbage": "abc.def",
            "wrong key": token("demo:user.rpg", secret=b"x" * 48),
            "alg none": token("demo:user.rpg", alg="none"),
            "expired": token("demo:user.rpg", exp=1),
            "wrong audience": token("demo:user.rpg", aud="other"),
            "wrong issuer": token("demo:user.rpg", iss="evil"),
            "unknown provider": token("demo:user.rpg", provider="google"),
            "payload swapped, old signature": f"{h}.{forged_payload}.{s}",
            "unknown demo account": token("demo:intruder.rpg"),
            "no session id (jti)": token("demo:user.rpg", jti=""),
        }
        for label, t in cases.items():
            with self.subTest(label):
                self.assertEqual(call(c, "GET", "/api/features", t)[0], 401)

    def test_valid_token(self):
        self.assertEqual(call(c, "GET", "/api/features", USER)[0], 200)


class TierAuthority(unittest.TestCase):
    def test_first_sso_sign_in_is_user_and_claim_ignored(self):
        s, me = call(c, "GET", "/api/me", sso("oid-new", claim="master"))
        self.assertEqual((s, me["tier"], me["provider"]), (200, "user", "microsoft"))
        self.assertEqual(call(c, "GET", "/api/datasets", sso("oid-new"))[0], 403)
        self.assertEqual(call(c, "POST", "/api/predict", sso("oid-new"), {"inputs": BASE})[0], 200)

    def test_bootstrap_oid_first_provisioning_only(self):
        self.assertEqual(call(c, "GET", "/api/me", sso("boot-oid-0001"))[1]["tier"], "master")
        self.assertEqual(tier("entra:tenant-1:boot-oid-0001", "user")[0], 200)
        # existing account: bootstrap list never re-applies
        self.assertEqual(call(c, "GET", "/api/me", sso("boot-oid-0001"))[1]["tier"], "user")

    def test_promotion_and_demotion_apply_to_next_request(self):
        alice = sso()
        call(c, "GET", "/api/me", alice)
        self.assertEqual(tier(ALICE, "admin")[0], 200)
        self.assertEqual(call(c, "GET", "/api/datasets", alice)[0], 200)
        self.assertEqual(tier(ALICE, "user")[0], 200)
        self.assertEqual(call(c, "GET", "/api/datasets", alice)[0], 403)

    def test_unauthorised_changes(self):
        call(c, "GET", "/api/me", sso())
        self.assertEqual(tier(ALICE, "admin", actor=ADMIN)[0], 403)
        self.assertEqual(tier(ALICE, "master", actor=sso())[0], 403)
        self.assertEqual(tier("demo:user.rpg", "master", actor=USER)[0], 403)
        self.assertEqual(status("demo:master.rpg", "revoked", actor=ADMIN)[0], 403)
        self.assertEqual(call(c, "GET", "/api/accounts", ADMIN)[0], 403)
        self.assertEqual(call(c, "GET", "/api/accounts/audit", USER)[0], 403)
        self.assertEqual(call(c, "POST", "/api/models/select", USER, {"model_id": "model-tuned-rf"})[0], 403)

    def test_input_validation(self):
        self.assertEqual(tier("demo:user.rpg", "superuser")[0], 409)
        self.assertEqual(tier("nobody", "admin")[0], 404)
        s, _ = call(c, "PUT", f"/api/accounts/{quote('demo:user.rpg', safe='')}/tier", MASTER, {"tier": "admin", "status": "revoked", "account_id": "demo:master.rpg"})
        self.assertEqual(s, 200)  # extra fields ignored (no mass assignment)
        self.assertEqual(call(c, "GET", "/api/me", MASTER)[1]["tier"], "master")
        self.assertEqual(call(c, "GET", "/api/me", USER)[1]["status"], "active")
        tier("demo:user.rpg", "user")

    def test_last_master_protection(self):
        masters = [a for a in call(c, "GET", "/api/accounts", MASTER)[1] if a["tier"] == "master" and a["status"] == "active"]
        for a in masters:
            if a["account_id"] != "demo:master.rpg":
                tier(a["account_id"], "user")
        self.assertEqual(tier("demo:master.rpg", "admin")[0], 409)
        self.assertEqual(status("demo:master.rpg", "revoked")[0], 409)

    def test_concurrent_demotions_keep_one_master(self):
        m2 = sso("oid-m2")
        call(c, "GET", "/api/me", m2)
        tier("entra:tenant-1:oid-m2", "master")
        others = [a for a in call(c, "GET", "/api/accounts", MASTER)[1] if a["tier"] == "master" and a["account_id"] not in ("demo:master.rpg", "entra:tenant-1:oid-m2")]
        for a in others:
            tier(a["account_id"], "user")
        results = []
        jobs = [("entra:tenant-1:oid-m2", MASTER), ("demo:master.rpg", m2)]  # each Master demotes the other at once
        ths = [threading.Thread(target=lambda t=t, a=a: results.append(tier(t, "user", actor=a)[0])) for t, a in jobs]
        [t.start() for t in ths]
        [t.join() for t in ths]
        self.assertEqual(results.count(200), 1, results)
        self.assertTrue(set(results) - {200} <= {403, 409}, results)
        survivor = MASTER if call(c, "GET", "/api/me", MASTER)[1]["tier"] == "master" else m2
        masters = [a for a in call(c, "GET", "/api/accounts", survivor)[1] if a["tier"] == "master" and a["status"] == "active"]
        self.assertEqual(len(masters), 1)
        tier("demo:master.rpg", "master", actor=survivor)
        tier("entra:tenant-1:oid-m2", "user")

    def test_revoke_restore_and_audit(self):
        alice = sso()
        call(c, "GET", "/api/me", alice)
        self.assertEqual(status(ALICE, "revoked")[0], 200)
        self.assertEqual(call(c, "POST", "/api/predict", alice, {"inputs": BASE})[0], 403)
        self.assertEqual(status(ALICE, "active")[0], 200)
        self.assertEqual(call(c, "POST", "/api/predict", alice, {"inputs": BASE})[0], 200)
        audit = call(c, "GET", "/api/accounts/audit", MASTER)[1]
        rev = next(e for e in audit if e["action"] == "access_revoked" and e["target_id"] == ALICE)
        self.assertEqual((rev["actor_name"], rev["previous_value"], rev["new_value"]), ("master.rpg", "active", "revoked"))
        self.assertTrue(rev["ts"])
        self.assertTrue(any(e["action"] == "provisioned" and e["target_id"] == ALICE for e in audit))

    def test_server_side_logout_invalidates_old_tokens(self):
        t = sso("oid-logout")
        self.assertEqual(call(c, "GET", "/api/me", t)[0], 200)
        # no sleep: sign-out right after sign-in must still revoke the token (same-second issue)
        self.assertEqual(call(c, "POST", "/api/session/logout", t, {})[0], 200)
        self.assertEqual(call(c, "GET", "/api/me", t)[0], 401)
        self.assertEqual(call(c, "GET", "/api/me", sso("oid-logout"))[0], 200)  # a fresh sign-in works


class RequestGuards(unittest.TestCase):
    def test_csrf_and_content_type(self):
        self.assertEqual(call(c, "POST", "/api/models/select", MASTER, {"model_id": m.V2_MODEL_ID}, {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(call(c, "POST", "/api/models/select", MASTER, {"model_id": m.V2_MODEL_ID}, {"Sec-Fetch-Site": "cross-site"})[0], 403)
        r = c.post("/api/models/select", content='{"model_id":"x"}', headers={"Content-Type": "text/plain"}, cookies={"slr_session": MASTER})
        self.assertEqual(r.status_code, 415)
        self.assertEqual(call(c, "POST", "/api/models/select", MASTER, {"model_id": m.V2_MODEL_ID}, {"Origin": "http://localhost:3000"})[0], 200)

    def test_body_limit(self):
        r = c.post("/api/predict", content="x" * 1_100_000, headers={"Content-Type": "application/json"}, cookies={"slr_session": USER})
        self.assertEqual(r.status_code, 413)

    def test_cors(self):
        r = c.options("/api/telemetry", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
        self.assertNotEqual(r.headers.get("access-control-allow-origin"), "https://evil.example")

    def test_public_endpoints_leak_nothing(self):
        for path in ("/api/health", "/api/ready"):
            body = c.get(path).json()
            self.assertLessEqual(set(body), {"status", "model_loaded", "ready"})

    def test_route_inventory_requires_auth(self):
        public = {"/api/health", "/api/ready"}
        for r in m.app.routes:
            path = getattr(r, "path", "")
            if not path.startswith("/api/") or path in public:
                continue
            for method in getattr(r, "methods", []):
                p = path.replace("{account_id:path}", "demo%3Auser.rpg")
                with self.subTest(f"{method} {path}"):
                    self.assertEqual(call(c, method, p, None, {} if method in ("POST", "PUT") else None)[0], 401)


if __name__ == "__main__":
    unittest.main(verbosity=2)
