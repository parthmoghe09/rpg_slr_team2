"""Runs every test module in its own process (each imports the API fresh against its own temporary DB).
Usage (from the repository root):  python tests/run_all.py
Needs the training/serving Python environment (fastapi, httpx for TestClient, scikit-learn, shap, ...)."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
failed = []
for mod in ("test_auth_tiers", "test_model_lifecycle", "test_persistence", "test_property_models"):
    print(f"\n===== {mod}", flush=True)
    r = subprocess.run([sys.executable, "-W", "ignore", str(HERE / f"{mod}.py")], cwd=HERE.parent)
    if r.returncode:
        failed.append(mod)
print("\nFAILED: " + ", ".join(failed) if failed else "\nALL TEST MODULES PASSED")
sys.exit(1 if failed else 0)
