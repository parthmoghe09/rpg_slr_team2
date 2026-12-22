"""Deterministic cleaning pipeline. The source CSV is never written; every changed cell is logged with its rule.

Rules only correct values that the same record contradicts or that are physically impossible. Anything that cannot
be resolved from the record itself becomes NaN (never a guessed value) and is counted.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

import config as K

TEXT_NUMERIC = ["Tyre Weight D&D Spec. (kg)", "Tyre Weight Plant Spec. (kg)", "Qty of Breakers",
                "Rubber Off-Shoulder C2 (Layout, mm)", "Rubber Off-Shoulder C4 (Layout, mm)"]
CODE_COLUMNS = ["SS 1", "SS 2", "TL/TT", "Type (TL/TT)", "Belt Type", "Construction Turn-up (U)",
                "Construction Turn-down (D)", "Construction Breaker / Belt (B)", "Breaker Cord Type",
                "Breaker Cord (Denier / Steel construction)", "Tread Compound Code", "Rim Code", "VF/IF", "CHO/CFO/NRO",
                "Tyre Type", "Size"]

# Plausibility limits (physical, not statistical). Values outside become NaN and are flagged.
PRESSURE_MAX_PSI = 200            # agricultural / truck tyres in this file run 9-130 psi
WIDTH_TO_NOMINAL = (0.75, 1.35)   # measured inflated width vs the width in the size designation
WEIGHT_TO_SPEC = (0.6, 1.5)       # measured tyre weight vs D&D specification weight
SECTION_HEIGHT_TO_GEOMETRY = (0.8, 1.2)  # Sec. Height vs (OD - rim diameter) / 2, flag only


class ChangeLog:
    def __init__(self):
        self.cells: list[dict] = []
        self.steps: list[dict] = []

    def set(self, df, mask, col, new, rule):
        newvals = new if isinstance(new, pd.Series) else pd.Series(new, index=df.index, dtype=float)
        same = (df[col] == newvals) | (df[col].isna() & newvals.isna())
        idx = df.index[mask.fillna(False) & ~same]
        for i in idx:
            self.cells.append({"source_row": int(df.at[i, "source_row"]), "Size": df.at[i, "Size"], "column": col,
                               "old": df.at[i, col], "new": newvals.at[i], "rule": rule})
        if len(idx):
            df.loc[idx, col] = newvals.loc[idx]
        return len(idx)

    def step(self, name, rows, detail):
        self.steps.append({"step": name, "rows_affected": int(rows), "detail": detail})


def parse_size(size: str):
    """Returns (format, nominal width, aspect ratio, rim diameter in) from a tyre size designation."""
    s = str(size).strip().upper().replace(" ", "")
    patterns = [
        ("metric radial", r"^(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)R(\d+(?:\.\d+)?)"),
        ("metric bias", r"^(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)"),
        ("low-section (L) series", r"^(\d+(?:\.\d+)?)LR?-?(\d+(?:\.\d+)?)"),
        ("inch radial", r"^(\d+(?:\.\d+)?)R(\d+(?:\.\d+)?)"),
        ("inch bias", r"^(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)"),
    ]
    for fmt, pat in patterns:
        m = re.match(pat, s)
        if m:
            g = [float(x) for x in m.groups()]
            return (fmt, g[0], g[1], g[2]) if len(g) == 3 else (fmt, g[0], np.nan, g[1])
    return ("unparsed", np.nan, np.nan, np.nan)


def breaker_cord_family(v) -> str | float:
    """Merges spelling variants of the same breaker cord; the mapping is reported in the audit."""
    if pd.isna(v):
        return np.nan
    s = str(v).upper().replace(" ", "")
    if re.fullmatch(r"\d{3,4}/\d", s):
        return f"TEXTILE {s}"
    if "SHIELD" in s:
        return "STEEL SHIELD"
    if re.match(r"^3[+X]0\.20[+X]6X0\.35", s):
        return "STEEL 3x0.20+6x0.35"
    if re.match(r"^3[+X]9\+15\+?X0\.175", s):
        return "STEEL 3+9+15x0.175"
    if s.startswith("3+9+15"):
        return "STEEL 3+9+15 (other filament)"
    return f"OTHER {s}"


def clean(raw: pd.DataFrame):
    log = ChangeLog()
    df = raw.copy()
    df.insert(0, "source_row", raw.index)

    # 1. Codes: trim whitespace, upper-case. Spelling variants are merged only where provably identical.
    for c in CODE_COLUMNS:
        before = df[c].copy()
        df[c] = df[c].where(df[c].isna(), df[c].astype(str).str.strip().str.upper())
        changed = (before.astype(str) != df[c].astype(str)) & before.notna()
        log.step(f"normalise codes: {c}", changed.sum(), "strip + upper-case")

    # 2. Numbers stored as text. Format-only fixes (decimal comma, doubled decimal point); other text -> NaN.
    for c in TEXT_NUMERIC:
        s = df[c].astype(object)
        txt = s.where(s.isna(), s.astype(str).str.strip())
        fixed = txt.str.replace(r"^(\d+),(\d+)$", r"\1.\2", regex=True).str.replace(r"^(\d+)\.\.(\d+)$", r"\1.\2", regex=True)
        n_fmt = int(((fixed != txt) & txt.notna()).sum())
        parsed = pd.to_numeric(fixed, errors="coerce")
        bad = txt.notna() & parsed.isna()
        for i in df.index[(fixed != txt) & txt.notna()]:
            log.cells.append({"source_row": int(df.at[i, "source_row"]), "Size": df.at[i, "Size"], "column": c,
                              "old": txt.at[i], "new": parsed.at[i], "rule": "number format (decimal comma / double dot)"})
        for i in df.index[bad]:
            log.cells.append({"source_row": int(df.at[i, "source_row"]), "Size": df.at[i, "Size"], "column": c,
                              "old": txt.at[i], "new": np.nan, "rule": "non-numeric text -> NaN"})
        df[c] = parsed
        log.step(f"parse numeric: {c}", n_fmt + bad.sum(),
                 f"{n_fmt} format fixes, {int(bad.sum())} non-numeric -> NaN: {sorted(txt[bad].unique())[:6]}")

    # 3. Qty of Breakers: the construction code (e.g. '2BRK', '4B', '2SB') states the breaker count. Where both are
    #    present they agree on 99%+ of rows, so blanks and cord specs typed into the quantity are filled from the code.
    code_n = df["Construction Breaker / Belt (B)"].str.extract(r"^(\d+)")[0].astype(float)
    both = df["Qty of Breakers"].notna() & code_n.notna()
    agree = int((df.loc[both, "Qty of Breakers"] == code_n[both]).sum())
    fill = df["Qty of Breakers"].isna() & code_n.notna()
    df["Qty of Breakers from construction code"] = fill.astype(int)
    n = log.set(df, fill, "Qty of Breakers", code_n, "filled from construction breaker code")
    log.step("Qty of Breakers from construction code", n, f"code and quantity agree on {agree}/{int(both.sum())} rows")

    # 4. Breaker cord family.
    df["Breaker Cord Family"] = df["Breaker Cord (Denier / Steel construction)"].map(breaker_cord_family)
    log.step("breaker cord family", df["Breaker Cord Family"].notna().sum(),
             f"{df['Breaker Cord (Denier / Steel construction)'].nunique()} raw spellings -> "
             f"{df['Breaker Cord Family'].nunique()} families")

    # 5. Rim diameter must equal the rim diameter in the record's own size designation.
    parsed = pd.DataFrame(df["Size"].map(parse_size).tolist(), index=df.index,
                          columns=["Size Format", "_w", "_ar", "_rim"])
    df["Size Format"] = parsed["Size Format"]
    wrong_rim = parsed["_rim"].notna() & (parsed["_rim"] != df["Rim Diameter (in)"])
    df["Rim Diameter corrected from Size"] = wrong_rim.astype(int)
    n = log.set(df, wrong_rim, "Rim Diameter (in)", parsed["_rim"], "contradicts rim diameter in Size; Size value used")
    metric = parsed["Size Format"].isin(["metric radial", "metric bias"])
    log.step("rim diameter vs Size", n, f"size unparsed for {int((parsed['Size Format'] == 'unparsed').sum())} rows; "
             f"nominal width disagrees with Size on {int((metric & ((parsed['_w'] - df['Nominal Section Width (mm)']).abs() > 0.5)).sum())} metric rows; "
             f"aspect ratio disagrees on {int(((parsed['_ar'] - df['Aspect Ratio']).abs() > 0.5).sum())}")

    # 6. Physically impossible measurements -> NaN (flagged).
    flags = pd.Series(0, index=df.index)
    rules = [
        ("Pressure (PSI)", df["Pressure (PSI)"] > PRESSURE_MAX_PSI, f"pressure > {PRESSURE_MAX_PSI} psi"),
        ("Width (mm)", ~df["Width (mm)"].div(df["Nominal Section Width (mm)"]).between(*WIDTH_TO_NOMINAL)
         & df["Width (mm)"].notna() & df["Nominal Section Width (mm)"].notna(),
         f"measured width outside {WIDTH_TO_NOMINAL} x nominal width"),
        ("Weight (kgf)", df["Weight (kgf)"] <= 0, "weight <= 0"),
        ("Hardness SW", df["Hardness SW"] <= 0, "hardness <= 0"),
        ("Hardness Tread", df["Hardness Tread"] <= 0, "hardness <= 0"),
    ]
    for col, mask, why in rules:
        mask = mask.fillna(False)
        flags += mask.astype(int)
        log.step(f"implausible: {col}", log.set(df, mask, col, np.nan, f"implausible ({why}) -> NaN"), why)
    ratio = df["Weight (kgf)"] / df["Tyre Weight D&D Spec. (kg)"]
    mask = (~ratio.between(*WEIGHT_TO_SPEC) & ratio.notna()).fillna(False)
    flags += mask.astype(int)
    log.step("implausible: Weight (kgf) vs spec", log.set(df, mask, "Weight (kgf)", np.nan,
             f"measured weight outside {WEIGHT_TO_SPEC} x D&D spec -> NaN"), "measured weight vs spec weight")
    geo = df["Sec. Height (mm)"] / ((df["Tyre OD (mm)"] - df["Rim Diameter (in)"] * 25.4) / 2)
    geo_bad = (~geo.between(*SECTION_HEIGHT_TO_GEOMETRY) & geo.notna()).fillna(False)
    flags += geo_bad.astype(int)
    log.step("flag only: Sec. Height vs (OD - rim)/2", geo_bad.sum(),
             f"outside {SECTION_HEIGHT_TO_GEOMETRY}; kept (cannot tell which of OD, rim or height is wrong)")
    df["Measurement flags (count)"] = flags

    # 7. Target quality. The stage durations of a test add up to its Total Duration; where they contradict it by more
    #    than 10 h (and all stages fit in the 10 columns) the target itself is unreliable.
    dur = df[[f"Stage {i} Duration (hrs)" for i in range(1, K.N_STAGE_COLS + 1)]]
    gap = (dur.sum(axis=1) - df[K.TARGET]).abs()
    checkable = df["Stages Recorded"] <= K.N_STAGE_COLS
    df["Stage sum gap (hrs)"] = gap.where(checkable)
    df["Target inconsistent"] = (checkable & (gap > 10)).astype(int)
    df["Stages truncated (>10)"] = (~checkable).astype(int)

    # 8. Duplicates: identical in every field except Row ID. Kept (they share a Size, so they cannot cross a split).
    body = df.drop(columns=["source_row", "Row ID"])
    first = body.duplicated(keep="first")
    df["Duplicate of earlier row"] = first.astype(int)

    # 9. Modelling population.
    df["Excluded from modelling"] = ""
    df.loc[df["Target inconsistent"] == 1, "Excluded from modelling"] = \
        "Total Duration contradicts its own stage durations by > 10 h"
    log.step("exclude: target inconsistent", int((df["Target inconsistent"] == 1).sum()),
             "rows kept in the cleaned file, flagged, excluded from training and evaluation")
    return df, log
