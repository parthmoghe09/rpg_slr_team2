"""
API smoke test against the pre-change snapshot (Stage 0). Usage:
  python training/slr/12_api_smoke.py                      # in-process (FastAPI TestClient)
  python training/slr/12_api_smoke.py http://127.0.0.1:8000  # against a running uvicorn
Checks: /api/predict and /api/what-if return the same Tuned RF outputs as before the changes;
/api/models lists the v2 candidate as not selected / not servable; bogus or non-servable ids -> 400.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.slr_v2.data import PRIVATE_DIR, REPORTS_DIR

if len(sys.argv) > 1:
    import requests

    base = sys.argv[1].rstrip("/")

    def post(p, b):
        r = requests.post(base + p, json=b, timeout=60)
        return r.status_code, r.json()

    def get(p):
        r = requests.get(base + p, timeout=60)
        return r.status_code, r.json()
else:
    from fastapi.testclient import TestClient
    from src.api.main import app

    c = TestClient(app)

    def post(p, b):
        r = c.post(p, json=b)
        return r.status_code, r.json()

    def get(p):
        r = c.get(p)
        return r.status_code, r.json()

snap = json.load(open(PRIVATE_DIR / "api_snapshot_before.json"))
res = {"predict": [], "mode": "http" if len(sys.argv) > 1 else "in-process"}
for s in snap:
    code, body = post("/api/predict", {"inputs": s["inputs"]})
    assert code == 200, body
    shap_sum = body["shap"]["base_value_mm"] + sum(x["value"] for x in body["shap"]["contributions"])
    res["predict"].append({"before": s["pred"], "after": body["predicted_slr_mm"],
                           "identical": abs(body["predicted_slr_mm"] - s["pred"]) < 1e-9,
                           "shap_sum_diff_mm": abs(shap_sum - s["shap_sum"]),
                           "metrics": body["metrics"]})
assert all(r["identical"] for r in res["predict"]), res["predict"]
code, body = post("/api/what-if", {"baseline_inputs": snap[0]["inputs"], "simulated_inputs": snap[1]["inputs"]})
assert code == 200 and abs(body["baseline_slr_mm"] - snap[0]["pred"]) < 1e-9 and abs(body["simulated_slr_mm"] - snap[1]["pred"]) < 1e-9
res["what_if"] = "identical to snapshot"
code, models = get("/api/models")
assert code == 200
cand = [m for m in models if m["id"].startswith("model-v2-candidate")]
sel = [m["id"] for m in models if m["isSelected"]]
res["models"] = {"selected": sel, "candidates": [{k: m[k] for k in ("id", "isSelected", "servable", "status")} for m in cand]}
assert sel == ["model-tuned-rf"] and all(not m["isSelected"] and not m["servable"] for m in cand)
res["select_bogus"] = post("/api/models/select", {"model_id": "bogus"})[0]
res["select_candidate"] = post("/api/models/select", {"model_id": cand[0]["id"]})[0] if cand else None
res["select_served"] = post("/api/models/select", {"model_id": "model-tuned-rf"})[0]
assert res["select_bogus"] == 400 and res["select_candidate"] in (400, None) and res["select_served"] == 200
res["telemetry_mape_benchmark"] = get("/api/telemetry")[1]["mape_benchmark"]
json.dump(res, open(REPORTS_DIR / f"12_api_smoke_{res['mode']}.json", "w"), indent=2)
print(json.dumps(res, indent=1))
