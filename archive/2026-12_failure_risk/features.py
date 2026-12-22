"""Engineered features: row-wise formulas on pre-test fields only (no statistics learned from data, so they cannot
leak across folds). Each entry: name -> (formula, physical rationale, function)."""

from __future__ import annotations

import numpy as np
import pandas as pd

import config as K


def _div(a, b):
    out = a / b
    return out.replace([np.inf, -np.inf], np.nan)


def _plies_from_code(s: pd.Series) -> pd.Series:
    return s.astype(str).str.findall(r"(\d+)[UD]").apply(lambda l: float(sum(map(int, l))) if l else np.nan)


ENGINEERED = {
    "FE Section Ratio (H/W)": (
        "Sec. Height / Width", "Measured aspect ratio of the inflated section; taller sections flex more per load.",
        lambda d: _div(d["Sec. Height (mm)"], d["Width (mm)"])),
    "FE Aspect Deviation": (
        "100 x Sec. Height / Width - Aspect Ratio", "How far the built tyre departs from its nominal aspect ratio "
        "(radial sizes only; blank for bias sizes, which have no nominal ratio).",
        lambda d: 100 * _div(d["Sec. Height (mm)"], d["Width (mm)"]) - d["Aspect Ratio"]),
    "FE Width / Nominal": (
        "Width / Nominal Section Width", "Inflated growth of the section relative to its designation.",
        lambda d: _div(d["Width (mm)"], d["Nominal Section Width (mm)"])),
    "FE Rim Width Ratio": (
        "Rim Width x 25.4 / Width", "Rim-to-section fit; a narrow rim pinches the bead area.",
        lambda d: _div(d["Rim Width (in)"] * 25.4, d["Width (mm)"])),
    "FE Weight per Envelope": (
        "Tyre Weight D&D Spec / (OD x Width x Sec. Height) [kg per m3]",
        "Material density of the build; more rubber and cord per envelope volume.",
        lambda d: _div(d["Tyre Weight D&D Spec. (kg)"], d["Tyre OD (mm)"] * d["Width (mm)"] * d["Sec. Height (mm)"] * 1e-9)),
    "FE Load per Pressure": (
        "Load 100% / Pressure [kgf per psi]", "Rated load carried per unit inflation; a proxy for the footprint the "
        "air pressure must support.",
        lambda d: _div(d["Load 100% (kgf)"], d["Pressure (PSI)"])),
    "FE Load per Weight": (
        "Load 100% / Tyre Weight D&D Spec", "Rated load relative to the amount of material carrying it.",
        lambda d: _div(d["Load 100% (kgf)"], d["Tyre Weight D&D Spec. (kg)"])),
    "FE Load per Envelope": (
        "Load 100% / (Width x OD) [kgf per m2]", "Rated load relative to the tyre's side-view footprint dimensions.",
        lambda d: _div(d["Load 100% (kgf)"], d["Width (mm)"] * d["Tyre OD (mm)"] * 1e-6)),
    "FE Carcass Strength Index": (
        "Qty of Plies x mean(IP EPI x IP denier, OP EPI x OP denier) / 1000",
        "Total cord strength in the carcass (ends per inch x linear density x plies).",
        lambda d: d["Qty of Plies"] * pd.concat([d["Ply IP Cord EPI"] * d["Ply IP Cord Denier (num)"],
                                                 d["Ply OP Cord EPI"] * d["Ply OP Cord Denier (num)"]], axis=1).mean(axis=1) / 1000),
    "FE Carcass Strength per Load": (
        "Carcass Strength Index / Load 100% x 1000", "Reinforcement reserve per kgf of rated load.",
        lambda d: _div(ENGINEERED["FE Carcass Strength Index"][2](d), d["Load 100% (kgf)"]) * 1000),
    "FE Breaker Reinforcement": (
        "Qty of Breakers x Breaker EPI (Spec)", "Crown reinforcement density.",
        lambda d: d["Qty of Breakers"] * d["Breaker EPI (Spec)"]),
    "FE Bead Wires": (
        "Bead Wire Strands x Bead Wire Turns", "Number of bead wire ends anchoring the carcass.",
        lambda d: d["Bead Wire Strands (W)"] * d["Bead Wire Turns (T)"]),
    "FE Bead Wires per Load": (
        "Bead Wires / Load 100% x 1000", "Bead anchoring per kgf of rated load.",
        lambda d: _div(d["Bead Wire Strands (W)"] * d["Bead Wire Turns (T)"], d["Load 100% (kgf)"]) * 1000),
    "FE Shoulder/Centre Gauge": (
        "Total Shoulder / Total Centre", "Shoulder rubber thickness relative to the crown; shoulders run hottest.",
        lambda d: _div(d["Total Shoulder (Layout, mm)"], d["Total Centre (Layout, mm)"])),
    "FE Undertread Fraction": (
        "Under Tread Centre UT / Total Centre", "Share of crown gauge that is undertread (heat build-up layer).",
        lambda d: _div(d["Under Tread Centre UT (Layout, mm)"], d["Total Centre (Layout, mm)"])),
    "FE Turn-up Ratio": (
        "Turn-up Height Ply1 / Sec. Height", "Height of the main ply turn-up relative to the section (sidewall "
        "reinforcement reach).",
        lambda d: _div(d["Turn-up Height Ply1 Q1 (Layout, mm)"], d["Sec. Height (mm)"])),
    "FE Plies from Construction": (
        "sum of the numbers in the turn-up and turn-down codes (e.g. 3U+3U, 1D -> 7)",
        "Ply count implied by the construction code; cross-checks Qty of Plies.",
        lambda d: _plies_from_code(d["Construction Turn-up (U)"]) + _plies_from_code(d["Construction Turn-down (D)"])),
}


def add_engineered(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for name, (_, _, fn) in ENGINEERED.items():
        out[name] = fn(out)
    return out


def feature_lists(engineered: bool) -> tuple[list[str], list[str]]:
    feats = list(K.BASE_FEATURES) + (list(ENGINEERED) if engineered else [])
    cat = [c for c in feats if c in K.CATEGORICAL]
    num = [c for c in feats if c not in cat]
    return num, cat


def documentation() -> pd.DataFrame:
    return pd.DataFrame([{"feature": k, "formula": v[0], "physical rationale": v[1]} for k, v in ENGINEERED.items()])
