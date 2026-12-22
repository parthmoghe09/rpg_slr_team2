"""
Exact feature engineering pipeline extracted from notebooks/02_Feature_Engineering.ipynb.
Authoritative source of truth for all derived features and model transformations.
"""

import re

import pandas as pd
import numpy as np
from typing import Dict, Any, Union


RAW_ENGINEERING_FEATURES = [
    "outer_dia_(mm)",
    "section_width_(mm)",
    "nsd_(mm)",
    "tread_width_(mm)",
    "tread_development",
    "shoulder_dia_(mm)",
    "rim_width",
    "rim_height",
    "std._inflation_pressure_(dim._report)_psi",
    "ply_material",
    "ply_epi",
    "qty_plies",
    "qty_breakers",
    "rim_code",
    "tyre_size",
]

CONDITION_FEATURES = [
    "load_percent",
    "pressure_psi",
    "force_kgf",
]

DERIVED_FEATURE_NAMES = [
    "ply_epi_original",
    "ply_epi_numeric",
    "ply_reinforcement_index",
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
    "breaker_to_ply_ratio",
]

MODEL_FEATURES_WITH_CONDITIONS = [
    "tyre_size",
    "outer_dia_(mm)",
    "section_width_(mm)",
    "nsd_(mm)",
    "std._inflation_pressure_(dim._report)_psi",
    "tread_width_(mm)",
    "tread_development",
    "shoulder_dia_(mm)",
    "ply_material",
    "ply_epi",
    "qty_plies",
    "qty_breakers",
    "rim_code",
    "rim_width",
    "rim_height",
    "ply_epi_original",
    "ply_epi_numeric",
    "ply_reinforcement_index",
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
    "breaker_to_ply_ratio",
    "load_percent",
    "pressure_psi",
    "force_kgf",
]


def apply_feature_engineering_df(df: pd.DataFrame) -> pd.DataFrame:
    fe = df.copy()
    fe["ply_epi_original"] = fe["ply_epi"].astype(str)
    fe["ply_epi_numeric"] = pd.to_numeric(
        fe["ply_epi"].astype(str).str.split(",").str[0].str.strip(),
        errors="coerce"
    )
    fe["unloaded_radius"] = fe["outer_dia_(mm)"] / 2.0
    fe["od_section_width_ratio"] = fe["outer_dia_(mm)"] / fe["section_width_(mm)"]
    fe["tread_width_section_width_ratio"] = fe["tread_width_(mm)"] / fe["section_width_(mm)"]
    fe["shoulder_dia_od_ratio"] = fe["shoulder_dia_(mm)"] / fe["outer_dia_(mm)"]
    fe["rim_width_section_width_ratio"] = fe["rim_width"] / fe["section_width_(mm)"]
    fe["rim_height_od_ratio"] = fe["rim_height"] / fe["outer_dia_(mm)"]
    fe["tread_development_od_ratio"] = fe["tread_development"] / fe["outer_dia_(mm)"]
    fe["nsd_tread_width_ratio"] = fe["nsd_(mm)"] / fe["tread_width_(mm)"]
    fe["nsd_section_width_ratio"] = fe["nsd_(mm)"] / fe["section_width_(mm)"]
    fe["nsd_od_ratio"] = fe["nsd_(mm)"] / fe["outer_dia_(mm)"]
    fe["ply_reinforcement_index"] = fe["ply_epi_numeric"] * fe["qty_plies"]
    fe["breaker_to_ply_ratio"] = fe["qty_breakers"] / fe["qty_plies"]
    return fe


def engineer_features_for_input(record: Dict[str, Any]) -> Dict[str, Any]:
    row = dict(record)
    numeric_keys = [
        "outer_dia_(mm)",
        "section_width_(mm)",
        "nsd_(mm)",
        "tread_width_(mm)",
        "tread_development",
        "shoulder_dia_(mm)",
        "rim_width",
        "rim_height",
        "std._inflation_pressure_(dim._report)_psi",
        "qty_plies",
        "qty_breakers",
        "load_percent",
        "pressure_psi",
        "force_kgf",
    ]

    for k in numeric_keys:
        if k in row and row[k] is not None:
            try:
                row[k] = float(row[k])
            except (ValueError, TypeError):
                pass

    ply_epi_str = str(row.get("ply_epi", ""))
    row["ply_epi_original"] = ply_epi_str
    try:
        first_token = ply_epi_str.split(",")[0].strip()
        row["ply_epi_numeric"] = float(first_token)
    except (ValueError, IndexError):
        row["ply_epi_numeric"] = np.nan

    od = row.get("outer_dia_(mm)", np.nan)
    sw = row.get("section_width_(mm)", np.nan)
    tw = row.get("tread_width_(mm)", np.nan)
    td = row.get("tread_development", np.nan)
    sd = row.get("shoulder_dia_(mm)", np.nan)
    rw = row.get("rim_width", np.nan)
    rh = row.get("rim_height", np.nan)
    nsd = row.get("nsd_(mm)", np.nan)
    plies = row.get("qty_plies", np.nan)
    breakers = row.get("qty_breakers", np.nan)
    pri = row["ply_epi_numeric"] * plies if pd.notna(row["ply_epi_numeric"]) and pd.notna(plies) else np.nan

    row["unloaded_radius"] = od / 2.0 if pd.notna(od) else np.nan
    row["od_section_width_ratio"] = od / sw if pd.notna(od) and pd.notna(sw) and sw != 0 else np.nan
    row["tread_width_section_width_ratio"] = tw / sw if pd.notna(tw) and pd.notna(sw) and sw != 0 else np.nan
    row["shoulder_dia_od_ratio"] = sd / od if pd.notna(sd) and pd.notna(od) and od != 0 else np.nan
    row["rim_width_section_width_ratio"] = rw / sw if pd.notna(rw) and pd.notna(sw) and sw != 0 else np.nan
    row["rim_height_od_ratio"] = rh / od if pd.notna(rh) and pd.notna(od) and od != 0 else np.nan
    row["tread_development_od_ratio"] = td / od if pd.notna(td) and pd.notna(od) and od != 0 else np.nan
    row["nsd_tread_width_ratio"] = nsd / tw if pd.notna(nsd) and pd.notna(tw) and tw != 0 else np.nan
    row["nsd_section_width_ratio"] = nsd / sw if pd.notna(nsd) and pd.notna(sw) and sw != 0 else np.nan
    row["nsd_od_ratio"] = nsd / od if pd.notna(nsd) and pd.notna(od) and od != 0 else np.nan
    row["ply_reinforcement_index"] = pri
    row["breaker_to_ply_ratio"] = breakers / plies if pd.notna(breakers) and pd.notna(plies) and plies != 0 else np.nan

    return row


# ---------------------------------------------------------------------------
# v2 feature engineering (additive; the v1 functions above are unchanged).
# Every v2 feature uses only design/specification inputs plus the allowed test
# conditions load_percent and pressure_psi. No force, deflection or SLR.
# ---------------------------------------------------------------------------

V2_PARSED_SIZE_NUMERIC = ["nominal_width_mm", "aspect_series", "nominal_rim_dia_in"]
V2_PARSED_SIZE_CATEGORICAL = ["flexion_class", "construction"]
V2_PHYSICS_FEATURES = [
    "rim_dia_mm",
    "section_height_mm",
    "measured_aspect_ratio",
    "relative_inflation",
    "cord_dtex",
    "carcass_strength_index",
]
V2_DERIVED_FEATURE_NAMES = V2_PARSED_SIZE_NUMERIC + V2_PARSED_SIZE_CATEGORICAL + V2_PHYSICS_FEATURES

_SIZE_METRIC = re.compile(r"^(IF|VF)?(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)R(\d+(?:\.\d+)?)(IND)?$")
_SIZE_LR = re.compile(r"^(\d+(?:\.\d+)?)LR(\d+(?:\.\d+)?)$")
_PLY_MATERIAL = re.compile(r"^(\d+(?:\.\d+)?)D?/(\d+)$")


def parse_tyre_size(size: Any) -> Dict[str, Any]:
    """Parses the tyre-size designation. Unparseable parts are NaN, never guessed."""
    s = str(size).strip().upper()
    out = {"nominal_width_mm": np.nan, "aspect_series": np.nan, "nominal_rim_dia_in": np.nan,
           "flexion_class": "STD", "construction": "UNKNOWN"}
    m = _SIZE_METRIC.match(s)
    if m:
        out.update(nominal_width_mm=float(m.group(2)), aspect_series=float(m.group(3)),
                   nominal_rim_dia_in=float(m.group(4)), flexion_class=m.group(1) or "STD",
                   construction="R")
        return out
    m = _SIZE_LR.match(s)
    if m:
        # e.g. 28LR26: width code is not in mm, so only the rim diameter is parsed.
        out.update(nominal_rim_dia_in=float(m.group(2)), construction="LR")
    return out


def parse_ply_material(material: Any) -> Dict[str, float]:
    """'1260D/2' -> cord linear density 1260 (dtex) x 2 cords."""
    m = _PLY_MATERIAL.match(str(material).strip().upper())
    if not m:
        return {"cord_dtex": np.nan, "cord_count": np.nan}
    return {"cord_dtex": float(m.group(1)), "cord_count": float(m.group(2))}


def _v2_physics(od, rim_height, sw, pressure, std_pressure, dtex, cords, epi, plies):
    rim_dia_mm = rim_height * 25.4
    h = (od - rim_dia_mm) / 2.0
    return {
        "rim_dia_mm": rim_dia_mm,
        "section_height_mm": h,
        "measured_aspect_ratio": h / sw if sw not in (0, None) and pd.notna(sw) else np.nan,
        "relative_inflation": pressure / std_pressure if pd.notna(std_pressure) and std_pressure != 0 else np.nan,
        "cord_dtex": dtex,
        "carcass_strength_index": dtex * cords * epi * plies,
    }


def apply_feature_engineering_v2_df(df: pd.DataFrame) -> pd.DataFrame:
    fe = apply_feature_engineering_df(df)
    sizes = pd.DataFrame([parse_tyre_size(s) for s in fe["tyre_size"]], index=fe.index)
    ply = pd.DataFrame([parse_ply_material(m) for m in fe["ply_material"]], index=fe.index)
    for c in sizes.columns:
        fe[c] = sizes[c]
    rim_dia_mm = fe["rim_height"] * 25.4
    h = (fe["outer_dia_(mm)"] - rim_dia_mm) / 2.0
    fe["rim_dia_mm"] = rim_dia_mm
    fe["section_height_mm"] = h
    fe["measured_aspect_ratio"] = h / fe["section_width_(mm)"].replace(0, np.nan)
    fe["relative_inflation"] = fe["pressure_psi"] / fe["std._inflation_pressure_(dim._report)_psi"].replace(0, np.nan)
    fe["cord_dtex"] = ply["cord_dtex"]
    fe["carcass_strength_index"] = ply["cord_dtex"] * ply["cord_count"] * fe["ply_epi_numeric"] * fe["qty_plies"]
    return fe


def engineer_features_v2_for_input(record: Dict[str, Any]) -> Dict[str, Any]:
    row = engineer_features_for_input(record)
    for k in ("outer_dia_(mm)", "section_width_(mm)", "rim_height", "qty_plies", "pressure_psi",
              "std._inflation_pressure_(dim._report)_psi"):
        try:
            row[k] = float(row[k]) if row.get(k) is not None else np.nan
        except (ValueError, TypeError):
            row[k] = np.nan
    row.update(parse_tyre_size(row.get("tyre_size", "")))
    ply = parse_ply_material(row.get("ply_material", ""))
    nan = np.nan
    row.update(_v2_physics(
        od=row.get("outer_dia_(mm)", nan), rim_height=row.get("rim_height", nan),
        sw=row.get("section_width_(mm)", nan), pressure=row.get("pressure_psi", nan),
        std_pressure=row.get("std._inflation_pressure_(dim._report)_psi", nan),
        dtex=ply["cord_dtex"], cords=ply["cord_count"], epi=row.get("ply_epi_numeric", nan),
        plies=row.get("qty_plies", nan),
    ))
    return row
