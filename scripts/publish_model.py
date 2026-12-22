"""Makes a freshly retrained model the one the web app serves: copies it into models/, records its checksum and
hold-out metrics, and checks that the service can load it.

    python scripts/publish_model.py deflection|endurance     (run.py train does this automatically)
"""

import datetime
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"
read = lambda p: json.loads(p.read_text(encoding="utf-8"))
write = lambda p, x: p.write_text(json.dumps(x, indent=2) + "\n", encoding="utf-8")


def record(manifest, catalog, key, name, m, rows, sizes, baseline=None):
    entry = manifest[key]
    entry.update(name=name, sha256=hashlib.sha256((MODELS / entry["file"]).read_bytes()).hexdigest(),
                 holdout={"MAE": round(m["MAE"], 3), "R2": round(m["R2"], 3), "MAPE": round(m["MAPE_%"], 2),
                          "RMSE": round(m["RMSE"], 3), "rows": rows, "sizes": sizes})
    short = lambda x: {"mae": round(x["MAE"], 4), "rmse": round(x["RMSE"], 4), "r2": round(x["R2"], 4),
                       "mape": round(x["MAPE_%"], 4), "rows": rows, "sizes": sizes}
    model = catalog["models"][key]
    live = next(v for v in model["versions"] if v["status"] == "live")
    live.update(holdout=short(m), date=datetime.date.today().isoformat())
    if baseline and model.get("baseline"):
        model["baseline"]["holdout"] = short(baseline)


def main(kind):
    manifest_path, catalog_path = MODELS / "property_models.json", MODELS / "project_catalog.json"
    manifest, catalog = read(manifest_path), read(catalog_path)
    if kind == "deflection":
        out = ROOT / "training" / "deflection" / "outputs" / "03_final"
        meta = read(out / "final_model_metadata.json")
        shutil.copy2(out / "final_model.joblib", MODELS / manifest["deflection"]["file"])
        shutil.copy2(out / "final_model_metadata.json", MODELS / "deflection" / "deflection_model_metadata.json")
        spec = meta["spec"]
        members = spec.get("members", [spec])
        name = " + ".join(s["learner"] for s in members) + (" ensemble" if len(members) > 1 else "")
        record(manifest, catalog, "deflection", name, meta["holdout_metrics"], meta["holdout"]["rows"], meta["holdout"]["sizes"])
    else:
        summary = read(ROOT / "training" / "endurance" / "outputs" / "summary.json")
        audit = summary["audit"]
        for key, target in (("endurance_duration", "Total Duration (hrs)"), ("endurance_final_load", "Final Stage Load (kg)")):
            r = summary["report"][target]
            record(manifest, catalog, key, r["selected"], r["holdout"], audit["hold-out tests"], audit["hold-out Sizes"],
                   r["holdout_baseline"])
    write(manifest_path, manifest)
    write(catalog_path, catalog)

    sys.path.insert(0, str(ROOT))
    from src.api import property_models

    property_models._state(kind)  # fails if the service cannot use the new files
    print(f"Published the {kind} model. Restart the app to use it.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("deflection", "endurance"):
        sys.exit(__doc__)
    main(sys.argv[1])
