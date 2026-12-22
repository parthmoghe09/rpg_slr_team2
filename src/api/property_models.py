"""Deflection and Endurance inference for the UI: input schema, typical values per tyre size, prediction and
TreeSHAP contributions. Independent of the SLR model and its registry.

Artifacts live in models/deflection and models/endurance; models/property_models.json records their sha256 and
evaluation metrics. A file whose hash differs is not loaded."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from src.api.auth import require_user

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "models"
MANIFEST = MODELS / "property_models.json"
DEFLECTION_DATA = ROOT / "data" / "Deflection_Database(Deflection_Data).csv"
ENDURANCE_DATA = ROOT / "data" / "Endurance_Model_Clean_Database(Test_Level).csv"
# Modules the pickled models refer to (first existing location wins).
CODE_DIRS = {"deflection": ["model_development/deflection", "model_development", "training/deflection"],
             "endurance": ["endurance_predictor_v2", "training/endurance"]}

# Physical upper limits: a few source records hold impossible values (e.g. 3373 psi), which are not accepted as
# input or shown as part of a data range.
LIMITS = {"Pressure (PSI)": 200.0, "Tyre OD (mm)": 4000.0}

router = APIRouter(prefix="/api/property", dependencies=[Depends(require_user)])
_lock = threading.Lock()
_loaded: Dict[str, Any] = {}
served: Dict[str, int] = {}  # successful predictions per pane since process start


class PredictRequest(BaseModel):
    inputs: Dict[str, Any]


# ------------------------------------------------------------------------------------------- loading
def _add_code_paths(kind: str) -> None:
    for rel in CODE_DIRS[kind]:
        d = ROOT / rel
        if d.is_dir() and str(d) not in sys.path:
            sys.path.insert(0, str(d))


def _load_verified(spec: Dict[str, Any]):
    data = (MODELS / spec["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError(f"{spec['file']}: checksum does not match models/property_models.json")
    return joblib.load(io.BytesIO(data))


def _single_thread(pipe) -> None:
    est = pipe.named_steps["model"]
    if hasattr(est, "n_jobs"):
        est.n_jobs = 1


def _state(kind: str) -> Dict[str, Any]:
    """Loads models and schema on first use. A failure is reported as 503 and retried on the next request."""
    if kind not in CODE_DIRS:
        raise HTTPException(status_code=404, detail="Unknown model.")
    with _lock:
        if kind not in _loaded:
            try:
                manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
                _add_code_paths(kind)
                _loaded[kind] = _load_deflection(manifest) if kind == "deflection" else _load_endurance(manifest)
            except Exception as e:  # the message stays server-side: no paths in responses
                print(f"[property-models] {kind} failed to load: {e!r}", file=sys.stderr)
                raise HTTPException(status_code=503, detail=f"The {kind} model could not be loaded. See the server log.")
        return _loaded[kind]


# --------------------------------------------------------------------------------------------- schema
def _split_unit(col: str):
    name = col.replace("(Layout, mm)", "(mm)").replace("(deg) (Spec)", "(deg)").replace("(Spec)", "").strip()
    for u in ("mm", "in", "kg", "kgf", "PSI", "deg"):
        if name.endswith(f"({u})"):
            return name[: -len(u) - 2].strip(), u.lower() if u == "PSI" else u
    return name.replace("(num)", "").strip(), ""


def _group(col: str) -> str:
    if col in ("Tyre Type", "VF/IF", "CHO/CFO/NRO", "Nominal Section Width (mm)", "Aspect Ratio", "LI 1", "SS 1", "LI 2",
               "SS 2", "Ply Rating (num)", "TL/TT", "Belt Type"):
        return "Tyre specification"
    if col in ("Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Weight (kgf)", "Hardness Tread", "Hardness SW",
               "Tyre Weight D&D Spec. (kg)", "Tyre Weight Plant Spec. (kg)"):
        return "Tyre as tested"
    if col in ("Rim Code", "Rim Width (in)", "Rim Diameter (in)", "Pressure (PSI)", "Load 100% (kgf)", "Force (kgf)",
               "Protocol Family"):
        return "Test conditions"
    if "(Layout" in col:
        return "Cut-section layout"
    return "Construction and materials"


def _fields(df: pd.DataFrame, numeric: List[str], categorical: List[str], required: List[str]) -> List[Dict[str, Any]]:
    out = []
    for col in categorical + numeric:
        label, unit = _split_unit(col)
        f = {"id": col, "label": label, "unit": unit, "group": "Essential inputs" if col in required else _group(col),
             "required": col in required}
        if col in categorical:
            f["type"] = "select"
            f["options"] = sorted(map(str, df[col].dropna().unique()))
        else:
            v = pd.to_numeric(df[col], errors="coerce")
            v = v[v <= LIMITS.get(col, np.inf)]
            f["type"] = "number"
            if v.notna().any():
                f["min"], f["max"] = round(float(v.min()), 2), round(float(v.max()), 2)
        out.append(f)
    out.sort(key=lambda f: (required.index(f["id"]) if f["required"] else len(required)))
    return out


def _typical(rows: pd.DataFrame, fields: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Median (numeric) / most common (categorical) value of each input over one tyre size's records."""
    out = {}
    for f in fields:
        s = rows[f["id"]].dropna()
        if s.empty:
            continue
        if f["type"] == "select":
            out[f["id"]] = str(s.mode().iloc[0])
        else:
            v = pd.to_numeric(s, errors="coerce").dropna()
            if not v.empty:
                out[f["id"]] = round(float(v.median()), 2)
    return out


def _load_deflection(manifest):
    import d1_audit_eda as d1
    import dmodels as D

    spec = manifest["deflection"]
    model = _load_verified(spec)
    members = getattr(model, "fitted_", [model])
    for member in members:
        assert member.form == "mm", "contributions assume members that predict in mm"
        _single_thread(member.model_)
    meta = json.loads((MODELS / "deflection" / "deflection_model_metadata.json").read_text(encoding="utf-8"))
    features = meta["features_numeric"] + meta["features_categorical"]

    raw = pd.read_csv(DEFLECTION_DATA, low_memory=False)
    df, _, _ = d1.clean(raw)
    derived = {"Load %", "Size Format"}
    numeric = [c for c in meta["features_numeric"] if not c.startswith("FE ") and c not in derived]
    categorical = [c for c in meta["features_categorical"] if c not in derived]
    required = ["Tyre Type", "Force (kgf)", "Pressure (PSI)", "Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)"]
    fields = _fields(df, numeric, categorical, required)

    import shap
    explainers = [None if m.model_.named_steps["model"].__class__.__name__.startswith("CatBoost")
                  else shap.TreeExplainer(m.model_.named_steps["model"]) for m in members]
    return {"D": D, "d1": d1, "model": model, "members": members, "explainers": explainers, "features": features, "fields": fields,
            "numeric": meta["features_numeric"], "categorical": meta["features_categorical"], "data": df,
            "required": required, "manifest": spec}


def _load_endurance(manifest):
    import predictor as P
    import shap

    duration = _load_verified(manifest["endurance_duration"])
    final_load = _load_verified(manifest["endurance_final_load"])
    _single_thread(duration)
    _single_thread(final_load.model_)
    df = pd.read_csv(ENDURANCE_DATA, low_memory=False, encoding="cp1252")
    required = ["Tyre Type", "Protocol Family", "Load 100% (kgf)", "Pressure (PSI)"]
    fields = _fields(df, P.FEATURES_NUMERIC, P.FEATURES_CATEGORICAL, required)
    return {"P": P, "duration": duration, "final_load": final_load,
            "explain_duration": shap.TreeExplainer(duration.named_steps["model"]),
            "explain_load": shap.TreeExplainer(final_load.model_.named_steps["model"]),
            "fields": fields, "data": df, "required": required,
            "manifest": {"duration": manifest["endurance_duration"], "final_load": manifest["endurance_final_load"]}}


# ------------------------------------------------------------------------------------------ inference
def _record(state, inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Validates the submitted values. Blank optional inputs stay missing; unknown keys are ignored."""
    rec, problems = {}, []
    for f in state["fields"]:
        col, v = f["id"], inputs.get(f["id"])
        if v is None or (isinstance(v, str) and not v.strip()):
            if f["required"]:
                problems.append(f"{f['label']}: a value is required")
            rec[col] = np.nan
        elif f["type"] == "select":
            if str(v) not in f["options"]:
                problems.append(f"{f['label']}: not one of the known values")
            rec[col] = str(v)
        elif isinstance(v, bool) or not isinstance(v, (int, float)) or not np.isfinite(v):
            problems.append(f"{f['label']}: a finite number is required")
        elif v < 0 or (f["required"] and v <= 0):
            problems.append(f"{f['label']}: must be greater than zero")
        elif v > LIMITS.get(col, np.inf):
            problems.append(f"{f['label']}: must be {LIMITS[col]:g} or less")
        else:
            rec[col] = float(v)
    if problems:
        raise HTTPException(status_code=422, detail="Invalid inputs: " + "; ".join(problems))
    return rec


def _contributions(names, values, sources: List[str], inputs: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Sums transformed columns (missing indicators, one-hot levels) back onto their source feature."""
    by_length = sorted(sources, key=len, reverse=True)
    total: Dict[str, float] = {}
    for name, v in zip(names, values):
        n = name[len("missingindicator_"):] if name.startswith("missingindicator_") else name
        key = n if n in sources else next((s for s in by_length if n.startswith(s)), n)
        total[key] = total.get(key, 0.0) + float(v)
    out = []
    for key, v in sorted(total.items(), key=lambda kv: -abs(kv[1])):
        x = inputs.get(key)
        missing = x is None or (isinstance(x, float) and np.isnan(x))
        label = key[3:] if key.startswith("FE ") else _split_unit(key)[0]
        out.append({"id": key, "name": label, "value": round(v, 4),
                    "input_value": None if missing else (round(float(x), 3) if not isinstance(x, str) else x)})
    return out


def _tree_shap(pipe, explainer, X):
    Xt = np.asarray(pipe.named_steps["pre"].transform(X), float)
    sv = explainer.shap_values(Xt, check_additivity=False)[0]
    return pipe.named_steps["pre"].get_feature_names_out(), sv, float(np.ravel(explainer.expected_value)[0])


def _predict_deflection(st, rec):
    d1, D = st["d1"], st["D"]
    size = rec.pop("_size", None)
    row = dict(rec)
    load100 = row.get("Load 100% (kgf)")
    row["Load %"] = row["Force (kgf)"] / load100 * 100 if load100 and not np.isnan(load100) else np.nan
    row["Size Format"] = d1.parse_size(size)[0] if size else np.nan
    X = pd.DataFrame([row])
    for c in st["categorical"]:
        X[c] = X[c].astype(object)
    for c in X.columns:
        if c not in st["categorical"]:
            X[c] = X[c].astype(float)
    X = D.add_features(X)

    value = float(st["model"].predict(X)[0])
    parts, base = None, 0.0
    for member, explainer in zip(st["members"], st["explainers"]):
        pipe = member.model_
        if explainer is None:  # CatBoost: its own exact TreeSHAP
            from catboost import Pool
            Xt = np.asarray(pipe.named_steps["pre"].transform(X), float)
            sv = pipe.named_steps["model"].get_feature_importance(Pool(Xt), type="ShapValues")[0]
            names, sv, b = pipe.named_steps["pre"].get_feature_names_out(), sv[:-1], float(sv[-1])
        else:
            names, sv, b = _tree_shap(pipe, explainer, X)
        frame = pd.Series(sv, index=list(names))
        parts = frame if parts is None else parts.add(frame, fill_value=0.0)
        base += b
    n = len(st["members"])
    shown = {c: X.at[0, c] for c in X.columns}
    contributions = _contributions(list(parts.index), (parts / n).to_numpy(), st["features"], shown)
    if not np.isfinite(value) or value <= 0:
        raise HTTPException(status_code=422, detail="Prediction rejected: non-physical deflection for these inputs.")
    pct = value / rec["Sec. Height (mm)"] * 100
    return {"predicted_deflection_mm": round(value, 2), "deflection_pct_of_section_height": round(pct, 1),
            "load_percent": None if np.isnan(row["Load %"]) else round(row["Load %"], 1),
            "shap": {"base_value": round(base / n, 3), "contributions": contributions}}


def _predict_endurance(st, rec):
    P = st["P"]
    X = pd.DataFrame([rec])
    for c in P.FEATURES_CATEGORICAL:
        X[c] = X[c].astype(object)
    X = P.add_features(X)
    load100 = float(rec["Load 100% (kgf)"])
    hours = float(max(st["duration"].predict(X)[0], 0.0))
    kg = float(max(st["final_load"].predict(X)[0], 0.0))
    shown = {c: X.at[0, c] for c in X.columns}
    names, sv, base = _tree_shap(st["duration"], st["explain_duration"], X)
    hours_shap = {"base_value": round(base, 2), "contributions": _contributions(names, sv, P.NUMERIC + P.FEATURES_CATEGORICAL, shown)}
    names, sv, base = _tree_shap(st["final_load"].model_, st["explain_load"], X)
    load_shap = {"base_value": round(base * load100, 1),
                 "contributions": _contributions(names, sv * load100, P.NUMERIC + P.FEATURES_CATEGORICAL, shown)}
    return {"predicted_total_duration_h": round(hours, 2), "predicted_final_stage_load_kg": round(kg, 0),
            "predicted_final_stage_load_pct": round(kg / load100 * 100, 1), "derived_result_95h": "PASS" if hours >= P.PASS_HOURS else "FAIL",
            "pass_hours": P.PASS_HOURS, "shap_duration": hours_shap, "shap_final_load": load_shap}


# --------------------------------------------------------------------------------------------- routes
@router.get("/{kind}/schema")
def schema(kind: str):
    st = _state(kind)
    sizes = sorted(map(str, st["data"]["Size"].dropna().unique()))
    return {"fields": st["fields"], "sizes": sizes, "model": st["manifest"]}


@router.get("/{kind}/typical")
def typical(kind: str, size: str):
    st = _state(kind)
    rows = st["data"][st["data"]["Size"].astype(str) == size]
    if rows.empty:
        raise HTTPException(status_code=404, detail="No records for this tyre size.")
    return {"size": size, "records": int(len(rows)), "inputs": _typical(rows, st["fields"])}


@router.post("/{kind}/predict")
def predict(kind: str, req: PredictRequest):
    st = _state(kind)
    rec = _record(st, req.inputs)
    if kind == "deflection":
        size = req.inputs.get("_size")
        rec["_size"] = size if isinstance(size, str) else None
    try:
        result = _predict_deflection(st, rec) if kind == "deflection" else _predict_endurance(st, rec)
        served[kind] = served.get(kind, 0) + 1
        return result
    except HTTPException:
        raise
    except Exception as e:
        print(f"[property-models] {kind} prediction failed: {e!r}", file=sys.stderr)
        raise HTTPException(status_code=500, detail="Prediction failed. See the server log.")
