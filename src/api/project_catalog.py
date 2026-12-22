"""Project-wide view for the versioning panes and the Master Dashboard: deflection and endurance model history
(from models/project_catalog.json) with the live state of each production artifact, and their datasets."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List

from fastapi import APIRouter, Depends

from src.api import property_models as pm
from src.api.auth import require_admin

CATALOG = pm.MODELS / "project_catalog.json"
router = APIRouter(prefix="/api/project", dependencies=[Depends(require_admin)])
_hashes: Dict[tuple, str] = {}


def load_catalog() -> Dict[str, Any]:
    if not CATALOG.exists():
        return {"models": {}, "datasets": [], "slrDatasets": {}}
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def _artifact_status(spec: Dict[str, Any]) -> str:
    """verified | missing | mismatch. Hashes are cached until the file changes."""
    path = pm.MODELS / spec["file"]
    if not path.exists():
        return "missing"
    st = path.stat()
    key = (str(path), st.st_mtime_ns, st.st_size)
    if key not in _hashes:
        _hashes[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    return "verified" if _hashes[key] == spec["sha256"] else "mismatch"


@router.get("/models")
def project_models():
    manifest = json.loads(pm.MANIFEST.read_text(encoding="utf-8")) if pm.MANIFEST.exists() else {}
    out: List[Dict[str, Any]] = []
    for key, m in load_catalog()["models"].items():
        spec = manifest.get(m["live"])
        pane = "deflection" if key == "deflection" else "endurance"
        out.append({
            "key": key, "pane": pane, **{k: m[k] for k in ("title", "unit", "trainedOn", "caveat", "baseline", "versions")},
            "artifact": _artifact_status(spec) if spec else "missing",
            "loaded": pane in pm._loaded,
            # one endurance prediction produces both endurance outputs
            "predictionsServed": pm.served.get(pane, 0),
        })
    return {"models": out}
