"""Cross-process behaviour on one database: restart persistence and multi-process model consistency.
Each step runs in a fresh Python process, exactly like an API restart or a second API worker."""

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(code, env):
    script = textwrap.dedent("""
        import sys; sys.path.insert(0, r"%s")
        from _support import *
        m, c = client()
    """ % (ROOT / "tests")) + textwrap.dedent(code)
    r = subprocess.run([sys.executable, "-c", script], cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise AssertionError(r.stdout[-2000:] + r.stderr[-3000:])
    return r.stdout


class Persistence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.mkdtemp(prefix="slr_persist_")
        import secrets
        cls.env = dict(os.environ, SLR_TEST_TMP=tmp, SLR_APP_DB=str(Path(tmp) / "app.sqlite3"),
                       SLR_SESSION_SECRET=secrets.token_urlsafe(48), PYTHONWARNINGS="ignore")

    def test_restart_restores_tiers_and_model(self):
        run("""
            assert m.selected_model_id == m.V2_MODEL_ID
            call(c, "GET", "/api/me", sso())
            assert call(c, "PUT", "/api/accounts/entra%3Atenant-1%3Aoid-alice/tier", MASTER, {"tier": "admin"})[0] == 200
            assert call(c, "PUT", "/api/accounts/demo%3Auser.rpg/status", MASTER, {"status": "revoked"})[0] == 200
            assert call(c, "POST", "/api/models/select", ADMIN, {"model_id": "model-tuned-rf"})[0] == 200
        """, self.env)
        out = run("""
            print("active", m.selected_model_id, m.model_error)
            assert m.selected_model_id == "model-tuned-rf" and m.model_error is None
            assert call(c, "GET", "/api/me", sso())[1]["tier"] == "admin"
            assert call(c, "GET", "/api/me", USER)[0] == 403
            assert call(c, "POST", "/api/predict", sso(), {"inputs": call(c, "GET", "/api/features", MASTER)[1]["sample_baseline"]})[1]["model_name"] == "Tuned Random Forest"
            assert len([e for e in call(c, "GET", "/api/accounts/audit", MASTER)[1] if e["action"] in ("tier_changed", "access_revoked")]) == 2
        """, self.env)
        self.assertIn("model-tuned-rf", out)

    def test_two_processes_converge_on_the_persisted_model(self):
        # Process A is long-lived; process B switches the model; A must follow without restart.
        code_a = """
            import time, subprocess, sys, os
            assert call(c, "POST", "/api/models/select", ADMIN, {"model_id": "model-v2-candidate-20261005_000314"})[0] == 200
            base = call(c, "GET", "/api/features", MASTER)[1]["sample_baseline"]
            assert call(c, "POST", "/api/predict", MASTER, {"inputs": base})[1]["model_name"] == "ExtraTrees SLR v2"
            other = %r
            r = subprocess.run([sys.executable, "-c", other], env=os.environ, capture_output=True, text=True, timeout=600)
            assert r.returncode == 0, r.stderr[-2000:]
            time.sleep(2.1)
            assert call(c, "POST", "/api/predict", MASTER, {"inputs": base})[1]["model_name"] == "Tuned Random Forest"
            print("converged")
        """
        other = ("import sys; sys.path.insert(0, r'%s')\nfrom _support import *\nm, c = client()\n"
                 "assert call(c, 'POST', '/api/models/select', ADMIN, {'model_id': 'model-tuned-rf'})[0] == 200\n") % (ROOT / "tests")
        self.assertIn("converged", run(code_a % other, self.env))


if __name__ == "__main__":
    unittest.main(verbosity=2)
