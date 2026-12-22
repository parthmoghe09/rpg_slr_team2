"""
FastAPI backend service for CEAT SLR Simulator.
Serves the selected registry model (default: the promoted v2 ExtraTrees model; the Tuned Random
Forest remains selectable), exact feature engineering, and repository datasets with zero mock/fake data.
Force/Deflection leakage features are strictly excluded.
Real-time TreeSHAP local instance-level explainability for each exact prediction.
"""

import os
import io
import json
import time
import hashlib
import threading
import joblib
import pandas as pd
import numpy as np
import shap
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional

from src.feature_engineering_pipeline import (
    engineer_features_for_input,
    engineer_features_v2_for_input,
    DERIVED_FEATURE_NAMES,
)
from src.slr_v2.inference import V2Predictor
from src.api import app_store
from src.api.auth import require_admin, require_master, require_user, current_account, current_session
from src.api import project_catalog, property_models

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MODELS_DIR = os.path.join(PROJECT_ROOT, "models")
TUNED_CANDIDATES_DIR = os.path.join(MODELS_DIR, "tuned_candidates")
TUNED_RF_PATH = os.path.join(TUNED_CANDIDATES_DIR, "slr_tuned_rf_pipeline.pkl")
V2_BUNDLE_PATH = os.path.join(MODELS_DIR, "v2_candidates", "slr_v2_20261005_000314", "slr_v2_candidate.pkl")
REGISTRY_PATH = os.path.join(MODELS_DIR, "model_registry.json")
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
CLEANED_CSV_PATH = os.path.join(DATA_DIR, "processed", "slr_cleaned.csv")
RAW_CSV_PATH = os.path.join(DATA_DIR, "intermediate", "CEAT_Tyre_Data_raw.csv")
FE_CSV_PATH = os.path.join(DATA_DIR, "processed", "slr_feature_engineered.csv")

# Exact 29 approved model features: 26 numerical + 3 categorical
APPROVED_NUMERIC_FEATURES = [
    "outer_dia_(mm)",
    "section_width_(mm)",
    "nsd_(mm)",
    "std._inflation_pressure_(dim._report)_psi",
    "tread_width_(mm)",
    "tread_development",
    "shoulder_dia_(mm)",
    "qty_plies",
    "qty_breakers",
    "rim_width",
    "rim_height",
    "ply_epi_numeric",
    "unloaded_radius",
    "od_section_width_ratio",
    "tread_width_section_width_ratio",
    "shoulder_dia_od_ratio",
    "rim_width_section_width_ratio",
    "rim_height_od_ratio",
    "tread_development_od_ratio",
    "nsd_tread_width_ratio",
    "nsd_section_width_ratio",
    "nsd_od_ratio",
    "ply_reinforcement_index",
    "breaker_to_ply_ratio",
    "load_percent",
    "pressure_psi",
]

APPROVED_CATEGORICAL_FEATURES = [
    "tyre_size",
    "ply_material",
    "rim_code",
]

APPROVED_MODEL_FEATURES = APPROVED_NUMERIC_FEATURES + APPROVED_CATEGORICAL_FEATURES

# Feature display metadata dictionary
FEATURE_NAME_MAP = {
    "outer_dia_(mm)": {"name": "Outer Diameter", "unit": "mm"},
    "section_width_(mm)": {"name": "Section Width", "unit": "mm"},
    "nsd_(mm)": {"name": "Non-Skid Depth (NSD)", "unit": "mm"},
    "tread_width_(mm)": {"name": "Tread Width", "unit": "mm"},
    "tread_development": {"name": "Tread Development", "unit": "mm"},
    "shoulder_dia_(mm)": {"name": "Shoulder Diameter", "unit": "mm"},
    "rim_width": {"name": "Rim Width", "unit": "in"},
    "rim_height": {"name": "Rim Height", "unit": "in"},
    "std._inflation_pressure_(dim._report)_psi": {"name": "Std Inflation Pressure", "unit": "psi"},
    "qty_plies": {"name": "Quantity Plies", "unit": "count"},
    "qty_breakers": {"name": "Quantity Breakers", "unit": "count"},
    "load_percent": {"name": "Load Percentage", "unit": "%"},
    "pressure_psi": {"name": "Inflation Pressure", "unit": "psi"},
    "ply_material": {"name": "Ply Material", "unit": "code"},
    "ply_epi": {"name": "Ply EPI", "unit": "epi"},
    "rim_code": {"name": "Rim Code", "unit": "code"},
    "tyre_size": {"name": "Tyre Size", "unit": "spec"},
    "unloaded_radius": {"name": "Unloaded Radius", "unit": "mm"},
    "od_section_width_ratio": {"name": "OD / Section Width Ratio", "unit": "ratio"},
    "tread_width_section_width_ratio": {"name": "Tread / Section Width Ratio", "unit": "ratio"},
    "shoulder_dia_od_ratio": {"name": "Shoulder Dia / OD Ratio", "unit": "ratio"},
    "rim_width_section_width_ratio": {"name": "Rim / Section Width Ratio", "unit": "ratio"},
    "rim_height_od_ratio": {"name": "Rim Height / OD Ratio", "unit": "ratio"},
    "tread_development_od_ratio": {"name": "Tread Dev / OD Ratio", "unit": "ratio"},
    "nsd_tread_width_ratio": {"name": "NSD / Tread Width Ratio", "unit": "ratio"},
    "nsd_section_width_ratio": {"name": "NSD / Section Width Ratio", "unit": "ratio"},
    "nsd_od_ratio": {"name": "NSD / OD Ratio", "unit": "ratio"},
    "ply_reinforcement_index": {"name": "Ply Reinforcement Index", "unit": "index"},
    "breaker_to_ply_ratio": {"name": "Breaker to Ply Ratio", "unit": "ratio"},
    "ply_epi_numeric": {"name": "Ply EPI (Numeric)", "unit": "epi"},
    # v2 (F3) features, definitions in reports/v2/feature_dictionary.csv
    "nominal_width_mm": {"name": "Nominal Width", "unit": "mm"},
    "aspect_series": {"name": "Aspect Series", "unit": "%"},
    "nominal_rim_dia_in": {"name": "Nominal Rim Diameter", "unit": "in"},
    "rim_dia_mm": {"name": "Rim Diameter", "unit": "mm"},
    "section_height_mm": {"name": "Section Height", "unit": "mm"},
    "measured_aspect_ratio": {"name": "Measured Aspect Ratio", "unit": "ratio"},
    "relative_inflation": {"name": "Relative Inflation", "unit": "ratio"},
    "cord_dtex": {"name": "Cord Linear Density", "unit": "dtex"},
    "carcass_strength_index": {"name": "Carcass Strength Index", "unit": "index"},
    "flexion_class": {"name": "Flexion Class", "unit": "code"},
    "construction": {"name": "Construction", "unit": "code"},
}

app = FastAPI(
    title="CEAT SLR Prediction API",
    description="Backend service providing real SLR model inference, TreeSHAP explainability, and dataset telemetry.",
    version="1.2.0",
)

app.include_router(property_models.router)  # deflection and endurance panes
app.include_router(project_catalog.router)  # versioning panes and dashboard

MAX_BODY_BYTES = 1_000_000
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def request_guards(request: Request, call_next):
    if request.method in UNSAFE_METHODS:
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return JSONResponse({"detail": "Request body too large."}, status_code=413)
        # CSRF defence in depth: state-changing requests must come from an allowed UI origin when the
        # browser says where they come from, and must be JSON (HTML forms cannot send application/json).
        origin = request.headers.get("origin")
        if origin and origin not in ALLOWED_ORIGINS:
            return JSONResponse({"detail": "Cross-origin request rejected."}, status_code=403)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Cross-site request rejected."}, status_code=403)
        ctype = request.headers.get("content-type", "")
        if request.method != "DELETE" and not ctype.lower().startswith("application/json"):
            return JSONResponse({"detail": "Content-Type must be application/json."}, status_code=415)
    return await call_next(request)


ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("SLR_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    # Credentialed requests only from the configured UI origins (a "*" origin with credentials would
    # let any site call the API with a signed-in user's cookie).
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global model state
rf_pipeline = None
rf_preprocessor = None
rf_regressor = None
rf_tree_explainer = None
all_transformed_feature_names: List[str] = []
v2_predictor: Optional[V2Predictor] = None
prediction_counter = 0

TUNED_RF_MODEL_ID = "model-tuned-rf"
V2_MODEL_ID = "model-v2-candidate-20261005_000314"

# Only models that this service can actually run. Registry entries outside this set (archived
# benchmarks without artifacts) are listed for reference but cannot be selected for inference.
# The v2 ExtraTrees model was promoted on 2026-10-05 (user-approved) and serves by default;
# the Tuned RF stays selectable through POST /api/models/select.
SERVED_MODEL_ID = V2_MODEL_ID
SERVABLE_MODEL_IDS = {V2_MODEL_ID, TUNED_RF_MODEL_ID}
selected_model_id = SERVED_MODEL_ID

# Short label for the evaluation basis of each servable model's registry metrics.
METRICS_BASIS_LABEL = {
    V2_MODEL_ID: "v2 locked holdout",
    TUNED_RF_MODEL_ID: "legacy holdout",
}


def load_registry() -> List[Dict[str, Any]]:
    if not os.path.exists(REGISTRY_PATH):
        return []
    with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def registry_entry(model_id: str) -> Dict[str, Any]:
    for m in load_registry():
        if m.get("id") == model_id:
            return m
    return {}


def model_metrics(model_id: str) -> Dict[str, float]:
    """Metrics of a model as recorded in the registry (basis given by METRICS_BASIS_LABEL)."""
    m = registry_entry(model_id)
    if "metrics" in m:
        return {k: float(m["metrics"][k]) for k in ("mae", "rmse", "r2", "mape")}
    return {}


def model_display_name(model_id: str) -> str:
    return registry_entry(model_id).get("name", model_id)


def model_condition_set(model_id: str) -> str:
    return registry_entry(model_id).get("conditionSet", "Load + Pressure (Force-Excluded)")


def model_is_loaded(model_id: str) -> bool:
    if model_id == V2_MODEL_ID:
        return v2_predictor is not None
    return rf_pipeline is not None


# --- Production model lifecycle ---
# The active model id is persisted (app_store settings) and loaded automatically when the API process
# starts. A model only becomes active after validation: artifact present, checksum equal to the registry's
# artifactSha256, input schema equal to the registry featureIds, and a finite smoke prediction. If the
# persisted model fails validation the API reports why (telemetry/health, 503 on predict) and does not
# fall back to another model.

ARTIFACT_PATHS = {TUNED_RF_MODEL_ID: TUNED_RF_PATH, V2_MODEL_ID: V2_BUNDLE_PATH}
_activation_lock = threading.Lock()
model_error: Optional[str] = None


class ModelValidationError(RuntimeError):
    pass


def _read_verified(model_id: str, path: str, expected: str) -> bytes:
    """Reads the artifact once and verifies that exact byte string; the model is unpickled from these
    bytes, so the file cannot change between the checksum and the load (no TOCTOU window)."""
    with open(path, "rb") as f:
        data = f.read()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ModelValidationError(f"Artifact checksum for '{model_id}' does not match the registry (file changed or corrupt).")
    return data


def _sample_record() -> Dict[str, Any]:
    row = pd.read_csv(CLEANED_CSV_PATH, nrows=1).iloc[0].to_dict()
    row.pop("force_kgf", None)
    return row


def _check_artifact(model_id: str):
    """Returns (registry entry, verified artifact bytes). Error messages never include server paths."""
    entry = registry_entry(model_id)
    if not entry:
        raise ModelValidationError(f"'{model_id}' is not in the model registry.")
    if model_id not in ARTIFACT_PATHS:
        raise ModelValidationError(f"'{model_id}' has no loader in this API.")
    path = ARTIFACT_PATHS[model_id]
    if not os.path.exists(path):
        print(f"Model artifact missing: {path}")
        raise ModelValidationError(f"Artifact file for '{model_id}' was not found.")
    expected = entry.get("artifactSha256")
    if not expected:
        raise ModelValidationError(f"Registry entry '{model_id}' has no artifactSha256 to verify against.")
    return entry, _read_verified(model_id, path, expected)


def _load_rf(entry: Dict[str, Any], data: bytes) -> Dict[str, Any]:
    try:
        pipeline = joblib.load(io.BytesIO(data))
        pre = pipeline.named_steps["preprocessor"]
        reg = pipeline.named_steps["regressor"]
        cat_encoder = pre.named_transformers_["cat"].named_steps["encoder"]
        names = APPROVED_NUMERIC_FEATURES + list(cat_encoder.get_feature_names_out(APPROVED_CATEGORICAL_FEATURES))
    except Exception as e:
        print(f"Tuned RF load error: {e!r}")
        raise ModelValidationError("Tuned RF artifact could not be loaded (incompatible or corrupt).")
    if list(getattr(pre, "feature_names_in_", [])) != APPROVED_MODEL_FEATURES or set(entry.get("featureIds", [])) != set(APPROVED_MODEL_FEATURES):
        raise ModelValidationError("Tuned RF input schema does not match the registry featureIds.")
    return {"pipeline": pipeline, "pre": pre, "reg": reg, "explainer": shap.TreeExplainer(reg), "names": names}


def _load_v2(entry: Dict[str, Any], data: bytes) -> V2Predictor:
    try:
        predictor = V2Predictor(bundle=joblib.load(io.BytesIO(data)))
    except Exception as e:
        print(f"v2 load error: {e!r}")
        raise ModelValidationError("v2 ExtraTrees bundle could not be loaded (incompatible or corrupt).")
    if predictor.input_columns != list(entry.get("featureIds", [])):
        raise ModelValidationError("v2 bundle input columns do not match the registry featureIds.")
    return predictor


def _restore_rf(prev) -> None:
    global rf_pipeline, rf_preprocessor, rf_regressor, rf_tree_explainer, all_transformed_feature_names
    rf_pipeline, rf_preprocessor, rf_regressor, rf_tree_explainer, all_transformed_feature_names = prev


def _install_rf(objs: Dict[str, Any]) -> None:
    global rf_pipeline, rf_preprocessor, rf_regressor, rf_tree_explainer, all_transformed_feature_names
    rf_preprocessor, rf_regressor, rf_tree_explainer = objs["pre"], objs["reg"], objs["explainer"]
    all_transformed_feature_names = objs["names"]
    rf_pipeline = objs["pipeline"]


def activate_model(model_id: str, actor_id: str = "system", persist: bool = True) -> None:
    """Validates and loads `model_id`, then makes it the active model. Raises ModelValidationError and
    leaves the current model untouched if anything fails."""
    global selected_model_id, model_error, v2_predictor
    if model_id not in SERVABLE_MODEL_IDS:
        raise ModelValidationError(f"Model '{model_id}' is not servable by this API.")
    with _activation_lock:
        entry, data = _check_artifact(model_id)
        if model_id == V2_MODEL_ID:
            predictor = v2_predictor if v2_predictor is not None else _load_v2(entry, data)
            try:
                pred = predictor.explain_record(_sample_record())["predicted_slr_mm"]  # also warms TreeSHAP
            except Exception as e:
                print(f"v2 smoke prediction error: {e!r}")
                raise ModelValidationError("v2 smoke prediction failed.")
            if not np.isfinite(pred) or pred <= 0:
                raise ModelValidationError(f"Smoke prediction for '{model_id}' was not a valid radius.")
            v2_predictor = predictor
        else:
            if rf_pipeline is None:
                objs = _load_rf(entry, data)
                previous_rf = (rf_pipeline, rf_preprocessor, rf_regressor, rf_tree_explainer, list(all_transformed_feature_names))
                _install_rf(objs)
            else:
                previous_rf = None
            try:
                pred = compute_instance_shap(_sample_record())[0]
                if not np.isfinite(pred) or pred <= 0:
                    raise ValueError("not a valid radius")
            except Exception as e:
                if previous_rf is not None:
                    _restore_rf(previous_rf)
                print(f"Tuned RF smoke prediction error: {e!r}")
                raise ModelValidationError("Tuned RF smoke prediction failed.")
        previous = selected_model_id
        if persist and previous != model_id:
            app_store.set_active_model(model_id, actor_id, previous)
        selected_model_id = model_id
        model_error = None
        global _synced_at
        _synced_at = time.time()
        print(f"Active model: {model_id} (smoke prediction {pred:.2f} mm)")


_synced_at = 0.0


def _sync_with_persisted_model() -> None:
    """Keeps several API processes sharing one database on the same production model: at most every
    2 s, a request re-reads the persisted selection and validates/loads it if another process changed it."""
    global model_error, _synced_at
    if time.time() - _synced_at < 2 or _activation_lock.locked():
        return
    _synced_at = time.time()
    persisted = app_store.get_setting("active_model_id")
    if persisted and persisted != selected_model_id:
        try:
            activate_model(persisted, persist=False)
        except Exception as e:
            model_error = f"Active model '{persisted}' failed to load: {e}"


def startup_load_model() -> None:
    """Loads the persisted production model (default SERVED_MODEL_ID) when the API process starts."""
    global selected_model_id, model_error
    app_store.init_db()
    persisted = app_store.get_setting("active_model_id")
    target = persisted or SERVED_MODEL_ID
    try:
        activate_model(target, persist=persisted is None)
    except Exception as e:
        selected_model_id = target
        model_error = f"Active model '{target}' failed to load: {e}"
        print(f"ERROR: {model_error}")


# --- Request / Response Models ---

class ShapContribution(BaseModel):
    id: str
    name: str
    value: float
    input_value: Optional[Any] = None
    direction: str  # "higher" or "lower"


class ShapExplanation(BaseModel):
    base_value_mm: float
    contributions: List[ShapContribution]
    status: str = "available"


class PredictRequest(BaseModel):
    inputs: Dict[str, Any]


class PredictResponse(BaseModel):
    predicted_slr_mm: float
    confidence: Optional[float] = None
    confidence_status: str = "Unavailable - No Bayesian/conformal uncertainty model implemented in repository"
    derived_features: Dict[str, Any]
    model_name: str
    condition_set: str
    metrics: Dict[str, float]
    shap: Optional[ShapExplanation] = None


class WhatIfRequest(BaseModel):
    baseline_inputs: Dict[str, Any]
    simulated_inputs: Dict[str, Any]


class WhatIfResponse(BaseModel):
    baseline_slr_mm: float
    simulated_slr_mm: float
    delta_slr_mm: float
    model_name: str
    top_10_contributions: Optional[List[ShapContribution]] = None


def compute_instance_shap(raw_inputs: Dict[str, Any]):
    """
    Computes genuine TreeSHAP instance-level explanations for the exact input record.
    Aggregates one-hot categorical features back to their original user-facing feature IDs.
    Returns: (predicted_slr, derived_subset, ShapExplanation)
    """
    if rf_pipeline is None or rf_preprocessor is None or rf_regressor is None or rf_tree_explainer is None:
        raise HTTPException(status_code=503, detail="Tuned Random Forest model pipeline or TreeSHAP explainer not loaded.")

    # 1. Exact feature engineering
    engineered = engineer_features_for_input(raw_inputs)

    # 2. DataFrame formatting in exact approved column schema
    row_df = pd.DataFrame([engineered])
    for col in APPROVED_MODEL_FEATURES:
        if col not in row_df.columns:
            row_df[col] = np.nan
    row_df = row_df[APPROVED_MODEL_FEATURES]

    # 3. Preprocess and predict
    X_proc = rf_preprocessor.transform(row_df)
    pred = float(rf_regressor.predict(X_proc)[0])

    # 4. TreeSHAP computation
    shap_vals = rf_tree_explainer.shap_values(X_proc)[0]
    expected_val = rf_tree_explainer.expected_value
    base_val = float(expected_val[0] if isinstance(expected_val, (list, np.ndarray)) else expected_val)

    # 5. Aggregate encoded columns back to original 29 features
    feature_contributions: Dict[str, float] = {}
    for name, val in zip(all_transformed_feature_names, shap_vals):
        orig_feat = name
        for cat_f in APPROVED_CATEGORICAL_FEATURES:
            if name.startswith(f"{cat_f}_"):
                orig_feat = cat_f
                break
        feature_contributions[orig_feat] = feature_contributions.get(orig_feat, 0.0) + float(val)

    # 6. Build structured contributions list sorted by absolute magnitude descending
    contributions_list = []
    for feat_id, val in feature_contributions.items():
        meta = FEATURE_NAME_MAP.get(feat_id, {"name": feat_id, "unit": ""})
        inp_val = engineered.get(feat_id, raw_inputs.get(feat_id))
        contributions_list.append(
            ShapContribution(
                id=feat_id,
                name=meta["name"],
                value=round(val, 4),
                input_value=round(inp_val, 3) if isinstance(inp_val, (int, float, np.number)) else str(inp_val) if inp_val is not None else None,
                direction="higher" if val >= 0 else "lower",
            )
        )

    contributions_list.sort(key=lambda x: abs(x.value), reverse=True)

    # Derived subset for response
    derived_subset = {}
    for k in DERIVED_FEATURE_NAMES:
        if k in engineered and pd.notna(engineered[k]):
            val = engineered[k]
            if isinstance(val, (int, float, np.number)):
                derived_subset[k] = round(float(val), 4)
            else:
                derived_subset[k] = str(val)

    shap_exp = ShapExplanation(
        base_value_mm=round(base_val, 4),
        contributions=contributions_list,
        status="available",
    )

    return round(pred, 2), derived_subset, shap_exp


def _json_safe(val: Any) -> Any:
    if isinstance(val, (int, float, np.number)):
        return None if pd.isna(val) else round(float(val), 3)
    return str(val) if val is not None else None


def compute_instance_shap_v2(raw_inputs: Dict[str, Any]):
    """
    Same contract as compute_instance_shap, for the promoted v2 ExtraTrees bundle. Prediction and exact
    TreeSHAP (in mm, one-hot columns aggregated to source features) come from V2Predictor, i.e. the
    training-time v2 feature engineering and stored estimator; additivity is asserted there.
    """
    if v2_predictor is None:
        raise HTTPException(status_code=503, detail="v2 ExtraTrees model bundle not loaded.")

    explained = v2_predictor.explain_record(raw_inputs)
    features_row = v2_predictor.features_for_record(raw_inputs).iloc[0].to_dict()
    engineered = engineer_features_v2_for_input(raw_inputs)

    contributions_list = []
    for feat_id, val in explained["contributions_mm"].items():
        meta = FEATURE_NAME_MAP.get(feat_id, {"name": feat_id, "unit": ""})
        contributions_list.append(
            ShapContribution(
                id=feat_id,
                name=meta["name"],
                value=round(float(val), 4),
                input_value=_json_safe(features_row.get(feat_id)),
                direction="higher" if val >= 0 else "lower",
            )
        )
    contributions_list.sort(key=lambda x: abs(x.value), reverse=True)

    derived_subset = {}
    for k in DERIVED_FEATURE_NAMES:
        if k in engineered and pd.notna(engineered[k]):
            val = engineered[k]
            derived_subset[k] = round(float(val), 4) if isinstance(val, (int, float, np.number)) else str(val)

    shap_exp = ShapExplanation(
        base_value_mm=round(explained["base_value_mm"], 4),
        contributions=contributions_list,
        status="available",
    )
    return round(explained["predicted_slr_mm"], 2), derived_subset, shap_exp


# Raw design inputs every prediction needs (the form's independent features). Extra keys are ignored by
# both models (their input schemas are fixed), so they cannot inject predictors.
NUMERIC_INPUTS = {
    "outer_dia_(mm)": 0, "section_width_(mm)": 0, "nsd_(mm)": 0, "std._inflation_pressure_(dim._report)_psi": 0,
    "tread_width_(mm)": 0, "tread_development": 0, "shoulder_dia_(mm)": 0, "qty_plies": 0, "rim_width": 0,
    "rim_height": 0, "load_percent": 0, "pressure_psi": 0,
}
NON_NEGATIVE_INPUTS = {"qty_breakers"}
CATEGORICAL_INPUTS_API = ("tyre_size", "ply_material", "ply_epi", "rim_code")


def validate_inputs(raw: Dict[str, Any], label: str = "inputs") -> None:
    """Rejects (422) inputs that cannot describe a real tyre, instead of returning a fabricated SLR.
    Values outside the training range are still allowed (extrapolation is flagged in the UI)."""
    problems = []
    for key in list(NUMERIC_INPUTS) + sorted(NON_NEGATIVE_INPUTS):
        v = raw.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not np.isfinite(v):
            problems.append(f"{key}: a finite number is required")
        elif key in NON_NEGATIVE_INPUTS and v < 0:
            problems.append(f"{key}: must be zero or more")
        elif key in NUMERIC_INPUTS and v <= 0:
            problems.append(f"{key}: must be greater than zero")
    for key in CATEGORICAL_INPUTS_API:
        v = raw.get(key)
        if v is None or str(v).strip() == "":
            problems.append(f"{key}: a value is required")
    if problems:
        raise HTTPException(status_code=422, detail=f"Invalid {label}: " + "; ".join(problems))


def check_prediction(value: float) -> float:
    if not np.isfinite(value) or value <= 0:
        raise HTTPException(status_code=422, detail="Prediction rejected: the model returned a non-physical radius for these inputs.")
    return value


def _require_active_model() -> str:
    _sync_with_persisted_model()
    model_id = selected_model_id
    if model_error is not None or not model_is_loaded(model_id):
        raise HTTPException(status_code=503, detail=model_error or f"Active model '{model_id}' is not loaded.")
    return model_id


def compute_selected_model(raw_inputs: Dict[str, Any]):
    """Prediction + SHAP with the currently selected servable model."""
    if _require_active_model() == V2_MODEL_ID:
        return compute_instance_shap_v2(raw_inputs)
    return compute_instance_shap(raw_inputs)


def run_inference_for_record(raw_inputs: Dict[str, Any], model_id: str) -> float:
    if model_id == V2_MODEL_ID:
        if v2_predictor is None:
            raise HTTPException(status_code=503, detail="v2 ExtraTrees model bundle not loaded.")
        return round(v2_predictor.predict_record(raw_inputs), 2)
    pred, _, _ = compute_instance_shap(raw_inputs)
    return pred


# --- API Routes ---

@app.get("/api/features", dependencies=[Depends(require_user)])
def get_features():
    """
    Returns the real repository features with exact dataset distribution ranges from slr_cleaned.csv.
    Force, Deflection, Radial Stiffness, and Match are strictly excluded.
    """
    if not os.path.exists(CLEANED_CSV_PATH):
        raise HTTPException(status_code=404, detail="Cleaned dataset not found.")

    df = pd.read_csv(CLEANED_CSV_PATH)
    features_list = []

    # Map features with units and metadata - Force strictly excluded
    feature_meta = {
        "outer_dia_(mm)": {"name": "Outer Diameter", "unit": "mm", "kind": "independent"},
        "section_width_(mm)": {"name": "Section Width", "unit": "mm", "kind": "independent"},
        "nsd_(mm)": {"name": "Non-Skid Depth (NSD)", "unit": "mm", "kind": "independent"},
        "tread_width_(mm)": {"name": "Tread Width", "unit": "mm", "kind": "independent"},
        "tread_development": {"name": "Tread Development", "unit": "mm", "kind": "independent"},
        "shoulder_dia_(mm)": {"name": "Shoulder Diameter", "unit": "mm", "kind": "independent"},
        "rim_width": {"name": "Rim Width", "unit": "in", "kind": "independent"},
        "rim_height": {"name": "Rim Height", "unit": "in", "kind": "independent"},
        "std._inflation_pressure_(dim._report)_psi": {"name": "Std Inflation Pressure", "unit": "psi", "kind": "independent"},
        "qty_plies": {"name": "Quantity Plies", "unit": "count", "kind": "independent"},
        "qty_breakers": {"name": "Quantity Breakers", "unit": "count", "kind": "independent"},
        "load_percent": {"name": "Load Percentage", "unit": "%", "kind": "independent"},
        "pressure_psi": {"name": "Inflation Pressure", "unit": "psi", "kind": "independent"},
        "ply_material": {"name": "Ply Material", "unit": "code", "kind": "categorical"},
        "ply_epi": {"name": "Ply EPI", "unit": "epi", "kind": "categorical"},
        "rim_code": {"name": "Rim Code", "unit": "code", "kind": "categorical"},
        "tyre_size": {"name": "Tyre Size", "unit": "spec", "kind": "categorical"},
    }

    derived_meta = {
        "unloaded_radius": {
            "name": "Unloaded Radius",
            "unit": "mm",
            "formula": [
                {"type": "feature", "featureId": "outer_dia_(mm)", "label": "Outer Diameter"},
                {"type": "constant", "value": 2.0},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "outer_dia_(mm) / 2",
        },
        "od_section_width_ratio": {
            "name": "OD / Section Width Ratio",
            "unit": "ratio",
            "formula": [
                {"type": "feature", "featureId": "outer_dia_(mm)", "label": "Outer Diameter"},
                {"type": "feature", "featureId": "section_width_(mm)", "label": "Section Width"},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "outer_dia_(mm) / section_width_(mm)",
        },
        "tread_width_section_width_ratio": {
            "name": "Tread / Section Width Ratio",
            "unit": "ratio",
            "formula": [
                {"type": "feature", "featureId": "tread_width_(mm)", "label": "Tread Width"},
                {"type": "feature", "featureId": "section_width_(mm)", "label": "Section Width"},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "tread_width_(mm) / section_width_(mm)",
        },
        "shoulder_dia_od_ratio": {
            "name": "Shoulder Dia / OD Ratio",
            "unit": "ratio",
            "formula": [
                {"type": "feature", "featureId": "shoulder_dia_(mm)", "label": "Shoulder Diameter"},
                {"type": "feature", "featureId": "outer_dia_(mm)", "label": "Outer Diameter"},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "shoulder_dia_(mm) / outer_dia_(mm)",
        },
        "rim_width_section_width_ratio": {
            "name": "Rim / Section Width Ratio",
            "unit": "ratio",
            "formula": [
                {"type": "feature", "featureId": "rim_width", "label": "Rim Width"},
                {"type": "feature", "featureId": "section_width_(mm)", "label": "Section Width"},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "rim_width / section_width_(mm)",
        },
        "rim_height_od_ratio": {
            "name": "Rim Height / OD Ratio",
            "unit": "ratio",
            "formula": [
                {"type": "feature", "featureId": "rim_height", "label": "Rim Height"},
                {"type": "feature", "featureId": "outer_dia_(mm)", "label": "Outer Diameter"},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "rim_height / outer_dia_(mm)",
        },
        "tread_development_od_ratio": {
            "name": "Tread Dev / OD Ratio",
            "unit": "ratio",
            "formula": [
                {"type": "feature", "featureId": "tread_development", "label": "Tread Development"},
                {"type": "feature", "featureId": "outer_dia_(mm)", "label": "Outer Diameter"},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "tread_development / outer_dia_(mm)",
        },
        "nsd_tread_width_ratio": {
            "name": "NSD / Tread Width Ratio",
            "unit": "ratio",
            "formula": [
                {"type": "feature", "featureId": "nsd_(mm)", "label": "Non-Skid Depth (NSD)"},
                {"type": "feature", "featureId": "tread_width_(mm)", "label": "Tread Width"},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "nsd_(mm) / tread_width_(mm)",
        },
        "nsd_section_width_ratio": {
            "name": "NSD / Section Width Ratio",
            "unit": "ratio",
            "formula": [
                {"type": "feature", "featureId": "nsd_(mm)", "label": "Non-Skid Depth (NSD)"},
                {"type": "feature", "featureId": "section_width_(mm)", "label": "Section Width"},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "nsd_(mm) / section_width_(mm)",
        },
        "nsd_od_ratio": {
            "name": "NSD / OD Ratio",
            "unit": "ratio",
            "formula": [
                {"type": "feature", "featureId": "nsd_(mm)", "label": "Non-Skid Depth (NSD)"},
                {"type": "feature", "featureId": "outer_dia_(mm)", "label": "Outer Diameter"},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "nsd_(mm) / outer_dia_(mm)",
        },
        "ply_reinforcement_index": {
            "name": "Ply Reinforcement Index",
            "unit": "index",
            "formula": [
                {"type": "feature", "featureId": "ply_epi", "label": "Ply EPI"},
                {"type": "feature", "featureId": "qty_plies", "label": "Quantity Plies"},
                {"type": "operator", "op": "×"},
            ],
            "formula_expr": "ply_epi_numeric * qty_plies",
        },
        "breaker_to_ply_ratio": {
            "name": "Breaker to Ply Ratio",
            "unit": "ratio",
            "formula": [
                {"type": "feature", "featureId": "qty_breakers", "label": "Quantity Breakers"},
                {"type": "feature", "featureId": "qty_plies", "label": "Quantity Plies"},
                {"type": "operator", "op": "÷"},
            ],
            "formula_expr": "qty_breakers / qty_plies",
        },
    }

    for col, meta in feature_meta.items():
        item = {
            "id": col,
            "name": meta["name"],
            "unit": meta["unit"],
            "kind": meta["kind"],
        }
        if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
            s = df[col].dropna()
            item["min"] = float(round(s.min(), 2))
            item["max"] = float(round(s.max(), 2))
            item["mean"] = float(round(s.mean(), 2))
        elif col in df.columns:
            item["categories"] = [str(x) for x in df[col].dropna().unique().tolist()]
        features_list.append(item)

    for col, meta in derived_meta.items():
        features_list.append({
            "id": col,
            "name": meta["name"],
            "unit": meta["unit"],
            "kind": "derived",
            "formula": meta["formula"],
            "formula_expr": meta["formula_expr"],
        })

    # Default sample input values from the actual first record of slr_cleaned.csv (excluding force)
    sample_first = df.iloc[0].to_dict()
    if "force_kgf" in sample_first:
        del sample_first["force_kgf"]
    sample_clean = {
        k: (float(v) if isinstance(v, (int, float, np.number)) and not np.isnan(v) else str(v))
        for k, v in sample_first.items()
    }

    return {
        "features": features_list,
        "sample_baseline": sample_clean,
    }


@app.post("/api/predict", response_model=PredictResponse, dependencies=[Depends(require_user)])
def predict_slr(req: PredictRequest):
    """
    Executes actual SLR prediction using the selected servable model (default: promoted v2 ExtraTrees)
    and returns genuine real-time TreeSHAP contributions for the exact submitted input.
    """
    global prediction_counter
    prediction_counter += 1

    inputs = req.inputs
    validate_inputs(inputs)
    model_id = _require_active_model()
    try:
        predicted_slr, derived_subset, shap_exp = compute_selected_model(inputs)
        check_prediction(predicted_slr)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction & SHAP calculation failed: {str(e)}")

    return PredictResponse(
        predicted_slr_mm=predicted_slr,
        confidence=None,
        confidence_status="Unavailable - No Bayesian/conformal uncertainty model implemented in repository",
        derived_features=derived_subset,
        model_name=model_display_name(model_id),
        condition_set=model_condition_set(model_id),
        metrics=model_metrics(model_id),
        shap=shap_exp,
    )


@app.post("/api/what-if", response_model=WhatIfResponse, dependencies=[Depends(require_user)])
def what_if_analysis(req: WhatIfRequest):
    """
    Executes genuine model inference for baseline vs simulated variations using the selected servable model
    and calculates exact local TreeSHAP explanations for the modified scenario, returning Top 10 contributors.
    """
    validate_inputs(req.baseline_inputs, "baseline inputs")
    validate_inputs(req.simulated_inputs, "simulated inputs")
    model_id = _require_active_model()
    try:
        baseline_pred = run_inference_for_record(req.baseline_inputs, model_id)
        simulated_pred, _, sim_shap = compute_selected_model(req.simulated_inputs)
        check_prediction(baseline_pred)
        check_prediction(simulated_pred)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"What-If execution failed: {str(e)}")

    delta = round(simulated_pred - baseline_pred, 2)
    top_10 = sim_shap.contributions[:10] if sim_shap and sim_shap.contributions else []

    return WhatIfResponse(
        baseline_slr_mm=baseline_pred,
        simulated_slr_mm=simulated_pred,
        delta_slr_mm=delta,
        model_name=model_display_name(model_id),
        top_10_contributions=top_10,
    )


@app.get("/api/models", dependencies=[Depends(require_user)])
def get_models():
    """
    Returns actual repository models and authoritative training benchmarks.
    """
    if os.path.exists(REGISTRY_PATH):
        registry = load_registry()
        for m in registry:
            m["isSelected"] = (m["id"] == selected_model_id)
            m["servable"] = m["id"] in SERVABLE_MODEL_IDS
        return registry
    raise HTTPException(status_code=404, detail="Model registry not found.")


@app.post("/api/models/select")
def select_model(body: Dict[str, str], account: Dict = Depends(require_admin)):
    """Validates the requested model, then makes it the persisted production model for all later requests."""
    model_id = body.get("model_id")
    if not model_id:
        raise HTTPException(status_code=400, detail="Missing model_id")
    if model_id not in SERVABLE_MODEL_IDS:
        raise HTTPException(
            status_code=400,
            detail=f"Model '{model_id}' is not servable by this API; inference stays on '{selected_model_id}'.",
        )
    try:
        activate_model(model_id, actor_id=account["account_id"])
    except ModelValidationError as e:
        raise HTTPException(status_code=409, detail=f"{e} Inference stays on '{selected_model_id}'.")
    return {"status": "success", "selected_model_id": selected_model_id}


_dataset_cache: Dict[tuple, Dict[str, Any]] = {}


def _summarise_dataset(path: str, encoding: str = "utf-8") -> Dict[str, Any]:
    """Columns, column statistics and 10 preview rows of one CSV, cached until the file changes."""
    st = os.stat(path)
    key = (path, st.st_mtime_ns, st.st_size)
    if key in _dataset_cache:
        return _dataset_cache[key]
    df = pd.read_csv(path, encoding=encoding, low_memory=False)
    stats = {}
    for c in df.columns:
        s = df[c]
        valid = s.dropna()
        vc = valid.value_counts()
        distinct_list = [
            {"value": str(round(val, 2)) if isinstance(val, float) else str(val), "count": int(cnt)}
            for val, cnt in vc.head(25).items()
        ]

        if pd.api.types.is_numeric_dtype(s):
            if len(valid) > 0:
                stats[c] = {
                    "count": int(valid.count()),
                    "numericCount": int(valid.count()),
                    "min": float(round(valid.min(), 2)),
                    "max": float(round(valid.max(), 2)),
                    "mean": float(round(valid.mean(), 2)),
                    "stddev": float(round(valid.std(), 2)),
                    "variance": float(round(valid.var(), 2)),
                    "q1": float(round(valid.quantile(0.25), 2)),
                    "q2": float(round(valid.quantile(0.50), 2)),
                    "q3": float(round(valid.quantile(0.75), 2)),
                    "mode": str(round(valid.mode()[0], 2)) if not valid.mode().empty else None,
                    "distinct": distinct_list,
                }
            else:
                stats[c] = {
                    "count": 0,
                    "numericCount": 0,
                    "min": None,
                    "max": None,
                    "mean": None,
                    "stddev": None,
                    "variance": None,
                    "q1": None,
                    "q2": None,
                    "q3": None,
                    "mode": None,
                    "distinct": [],
                }
        else:
            stats[c] = {
                "count": int(valid.count()),
                "numericCount": 0,
                "min": None,
                "max": None,
                "mean": None,
                "stddev": None,
                "variance": None,
                "q1": None,
                "q2": None,
                "q3": None,
                "mode": str(valid.mode()[0]) if not valid.mode().empty else None,
                "distinct": distinct_list,
            }

    preview_rows = df.head(10).astype(str).values.tolist()
    _dataset_cache[key] = {"columns": df.columns.tolist(), "rows": preview_rows, "stats": stats}
    return _dataset_cache[key]


@app.get("/api/datasets", dependencies=[Depends(require_admin)])
def get_datasets():
    """
    Returns real metadata and summary statistics for actual repository datasets (SLR, deflection, endurance).
    Zero fake or synthetic data.
    """
    catalog = project_catalog.load_catalog()
    slr_files = [
        ("ds-1", "slr_cleaned.csv", "Cleaned Tyre Dataset", CLEANED_CSV_PATH, "2026-09-18T14:30:00.000Z"),
        ("ds-2", "slr_feature_engineered.csv", "Feature Engineered Dataset", FE_CSV_PATH, "2026-09-19T10:15:00.000Z"),
        ("ds-3", "CEAT_Tyre_Data_raw.csv", "Raw Tyre Dataset", RAW_CSV_PATH, "2026-09-15T09:00:00.000Z"),
    ]
    entries = []
    for ds_id, filename, label, path, upload_date in slr_files:
        status, note = catalog["slrDatasets"].get(ds_id, [None, None])
        entries.append((path, "utf-8", {"id": ds_id, "fileName": filename, "modelFileName": label, "uploadedAt": upload_date,
                                        "task": "SLR", "status": status, "note": note}))
    for d in catalog["datasets"]:
        used_by = [{"name": catalog["models"][k]["title"], "live": True} for k in d["trains"]]
        entries.append((os.path.join(DATA_DIR, d["file"]), d["encoding"], {
            "id": d["id"], "fileName": d["file"], "modelFileName": d["label"], "uploadedAt": f"{d['date']}T00:00:00.000Z",
            "task": d["task"], "status": d["status"], "note": d["note"], "usedBy": used_by}))

    return [{**meta, **_summarise_dataset(path, encoding)} for path, encoding, meta in entries if os.path.exists(path)]


@app.get("/api/telemetry", dependencies=[Depends(require_user)])
def get_telemetry():
    """
    Returns actual system telemetry without synthetic jitter.
    """
    total_rows = 0
    if os.path.exists(CLEANED_CSV_PATH):
        df = pd.read_csv(CLEANED_CSV_PATH)
        total_rows = len(df)

    model_id = selected_model_id
    condition = model_condition_set(model_id).replace(" (", ", ").rstrip(")")
    return {
        "status": "online",
        "active_model": f"{model_display_name(model_id)} ({condition})",
        "model_loaded": model_is_loaded(model_id),
        "total_training_samples": total_rows,
        "total_predictions_served": prediction_counter,
        "mape_benchmark": f"{model_metrics(model_id).get('mape', float('nan')):.4f}% ({METRICS_BASIS_LABEL.get(model_id, 'registry')})",
        "model_error": model_error,
    }


@app.get("/api/health")
def health():
    """Unauthenticated liveness probe: the API process is up (200). `model_loaded` reports readiness."""
    ready = model_error is None and model_is_loaded(selected_model_id)
    return {"status": "ok" if ready else "degraded", "model_loaded": ready}


@app.get("/api/ready")
def ready():
    """Unauthenticated readiness probe: 200 only when the validated production model can serve predictions."""
    ok = model_error is None and model_is_loaded(selected_model_id)
    return JSONResponse({"ready": ok}, status_code=200 if ok else 503)


@app.post("/api/session/logout")
def session_logout(session: Dict = Depends(current_session), account: Dict = Depends(current_account)):
    """Revokes this session's token id (used by the UI sign-out); copies of the cookie stop working too."""
    app_store.revoke_session(session["jti"], int(session["exp"]))
    return {"status": "signed_out"}


# --- Accounts and application tiers (identity from the session, tier from the server-side store) ---

class TierUpdate(BaseModel):
    tier: str


class StatusUpdate(BaseModel):
    status: str


def _public_account(a: Dict) -> Dict:
    return {k: a[k] for k in ("account_id", "username", "display_name", "provider", "tier", "status", "created_at", "last_seen")}


@app.get("/api/me")
def me(account: Dict = Depends(current_account)):
    return _public_account(account)


@app.get("/api/accounts")
def accounts(_: Dict = Depends(require_master)):
    return [_public_account(a) for a in app_store.list_accounts()]


@app.get("/api/accounts/audit")
def accounts_audit(_: Dict = Depends(require_master)):
    return app_store.list_audit()


@app.put("/api/accounts/{account_id:path}/tier")
def update_tier(account_id: str, body: TierUpdate, actor: Dict = Depends(require_master)):
    try:
        return _public_account(app_store.set_tier(actor, account_id, body.tier))
    except app_store.TierChangeError as e:
        raise HTTPException(status_code=404 if "not found" in str(e) else 409, detail=str(e))


@app.put("/api/accounts/{account_id:path}/status")
def update_status(account_id: str, body: StatusUpdate, actor: Dict = Depends(require_master)):
    try:
        return _public_account(app_store.set_status(actor, account_id, body.status))
    except app_store.TierChangeError as e:
        raise HTTPException(status_code=404 if "not found" in str(e) else 409, detail=str(e))


# Load the persisted production model when the API process starts (module import happens once per
# process for uvicorn and for in-process test clients).
startup_load_model()
