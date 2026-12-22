"""Deflection (mm) model: training, group-aware validation, evaluation, explainability, artifacts.

Run from anywhere:  python deflection_endurance/train_deflection.py
Reads data/Deflection_Database(Deflection_Data).csv (read-only). Writes only to deflection_endurance/outputs/deflection.
"""

from __future__ import annotations

import time

import numpy as np
import pandas as pd

import common as C

SOURCE = "Deflection_Database(Deflection_Data).csv"
OUT = C.ROOT / "outputs" / "deflection"
TARGET, UNIT, GROUP = "Deflection (mm)", "mm", "Size"
# One physical tyre = one sweep of load steps; used only to describe the repeated-measures structure.
TYRE_KEY = ["Size", "Tyre Weight D&D Spec. (kg)", "Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Weight (kgf)"]

TEXT_NUMERIC = ["Tyre Weight D&D Spec. (kg)", "Tyre Weight Plant Spec. (kg)", "Qty of Breakers"]

EXCLUDED = {
    "Row ID": ("identifier", "Row number; carries no tyre or test information."),
    "Size": ("group key", "Used as the validation group. As a raw category it cannot generalise to unseen sizes; "
                          "its parts are already present (Nominal Section Width, Aspect Ratio, Rim Diameter)."),
    "S.L.R. (mm)": ("forbidden / leakage", "Forbidden by the brief. Also S.L.R. = OD/2 - Deflection on almost every row (data-quality identity checks)."),
    "Radial Stiffness (kgf/mm)": ("leakage", "= Force / Deflection (data-quality identity checks): computed from the target."),
    "Deflection %": ("leakage", "= Deflection / Sec. Height x 100 (data-quality identity checks): computed from the target."),
    "Static Load (kgf)": ("unverifiable", "Not the applied force, varies within one tyre/pressure sweep and often equals that "
                                          "sweep's maximum force, so it encodes the other load steps (data-quality checks). "
                                          "No data dictionary to confirm its meaning."),
    "Ply IP Cord (Denier)": ("duplicate", "Text form of 'Ply IP Cord Denier (num)', which is used instead."),
    "Ply OP Cord (Denier)": ("duplicate", "Text form of 'Ply OP Cord Denier (num)', which is used instead."),
}
TEST_CONDITIONS = {"Pressure (PSI)", "Force (kgf)", "Load %", "Load 100% (kgf)"}
MEASURED = {"Weight (kgf)", "Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Hardness Tread", "Hardness SW"}


def main() -> None:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    raw = C.read_source(SOURCE)
    parse_log: list[dict] = []
    df = C.to_numeric(raw, TEXT_NUMERIC, parse_log)
    df["_source_row"] = raw.index
    # 'Qty of Breakers' holds cord specifications (e.g. '840/2-B34-14EPI') on some rows. They are not counts, so
    # they become NaN; a flag keeps "text was entered here" distinct from a genuinely empty cell.
    df["Qty of Breakers is text"] = (raw["Qty of Breakers"].notna() & df["Qty of Breakers"].isna()).astype(int)
    df["Tyre Weight D&D Spec. is Tentative"] = raw["Tyre Weight D&D Spec. (kg)"].astype(str).str.strip().eq("Tentative").astype(int)

    # ---------------------------------------------------------------- data-quality checks (no rows changed)
    od_half = df["Tyre OD (mm)"] / 2
    sweep = df.groupby(TYRE_KEY + ["Pressure (PSI)"], dropna=False)
    mono = df.sort_values("Force (kgf)").groupby(TYRE_KEY + ["Pressure (PSI)"], dropna=False)[TARGET] \
        .apply(lambda s: s.is_monotonic_increasing)
    invalid = [
        {"check": "Deflection <= 0", "rows": int((df[TARGET] <= 0).sum())},
        {"check": "Force <= 0", "rows": int((df["Force (kgf)"] <= 0).sum())},
        {"check": "Deflection > Sec. Height", "rows": int((df[TARGET] > df["Sec. Height (mm)"]).sum())},
        {"check": "Deflection % > 60 (implausibly large)", "rows": int((df["Deflection %"] > 60).sum())},
        {"check": "S.L.R. != OD/2 - Deflection (> 1 mm)", "rows": int(((od_half - df[TARGET] - df["S.L.R. (mm)"]).abs() > 1).sum())},
        {"check": "Force != Load% x Load 100% / 100 (> 1 kgf)",
         "rows": int(((df["Load %"] * df["Load 100% (kgf)"] / 100 - df["Force (kgf)"]).abs() > 1).sum())},
        {"check": "Load % blank (Load 100% also blank on all of them)", "rows": int(df["Load %"].isna().sum())},
        {"check": "Identity: Radial Stiffness = Force / Deflection (within 1%)",
         "rows": int(((df["Force (kgf)"] / df[TARGET] / df["Radial Stiffness (kgf/mm)"] - 1).abs() < 0.01).sum()),
         "of": int(df["Radial Stiffness (kgf/mm)"].notna().sum())},
        {"check": "Identity: Deflection % = Deflection / Sec. Height x 100 (within 0.01)",
         "rows": int(((df[TARGET] / df["Sec. Height (mm)"] * 100 - df["Deflection %"]).abs() < 0.01).sum()),
         "of": int(df["Deflection %"].notna().sum())},
        {"check": "Identity: S.L.R. = OD/2 - Deflection (within 1 mm)",
         "rows": int(((od_half - df[TARGET] - df["S.L.R. (mm)"]).abs() <= 1).sum()), "of": int(df["S.L.R. (mm)"].notna().sum())},
        {"check": "Static Load equals the applied Force", "rows": int((df["Static Load (kgf)"] == df["Force (kgf)"]).sum()),
         "of": len(df)},
        {"check": "Static Load equals the maximum Force of its tyre/pressure sweep",
         "rows": int((sweep["Force (kgf)"].transform("max") == df["Static Load (kgf)"]).sum()), "of": len(df)},
        {"check": "Tyre/pressure sweeps with more than one Static Load value",
         "rows": int((sweep["Static Load (kgf)"].nunique() > 1).sum()), "of": int(sweep.ngroups)},
        {"check": "Sweeps where deflection is not monotonic in force", "rows": int((~mono).sum()),
         "of": int(mono.size)},
    ]
    construction_missing = [
        {"column": "Turn-up Height Ply2 Q2 (Layout, mm)", "missing": int(df["Turn-up Height Ply2 Q2 (Layout, mm)"].isna().sum()),
         "missing_when_U_is_1U_or_2U": int(df.loc[df["Construction Turn-up (U)"].isin(["1U", "2U"]),
                                                   "Turn-up Height Ply2 Q2 (Layout, mm)"].isna().sum()),
         "rows_with_U_1U_or_2U": int(df["Construction Turn-up (U)"].isin(["1U", "2U"]).sum())},
        {"column": "Turn-up Height Ply3 Q3 (Layout, mm)", "missing": int(df["Turn-up Height Ply3 Q3 (Layout, mm)"].isna().sum()),
         "missing_when_U_is_1U_2U_3U": int(df.loc[df["Construction Turn-up (U)"].isin(["1U", "2U", "3U"]),
                                                   "Turn-up Height Ply3 Q3 (Layout, mm)"].isna().sum()),
         "rows_with_U_1U_2U_3U": int(df["Construction Turn-up (U)"].isin(["1U", "2U", "3U"]).sum())},
        {"column": "Breaker Width #2 (Layout, mm)", "missing": int(df["Breaker Width #2 (Layout, mm)"].isna().sum()),
         "missing_when_qty_breakers_le_1": int(df.loc[df["Qty of Breakers"] <= 1, "Breaker Width #2 (Layout, mm)"].isna().sum()),
         "rows_with_qty_breakers_le_1": int((df["Qty of Breakers"] <= 1).sum())},
        {"column": "Breaker Angle (deg) (Spec)", "missing": int(df["Breaker Angle (deg) (Spec)"].isna().sum()),
         "missing_when_qty_breakers_0": int(df.loc[df["Qty of Breakers"] == 0, "Breaker Angle (deg) (Spec)"].isna().sum()),
         "rows_with_qty_breakers_0": int((df["Qty of Breakers"] == 0).sum())},
    ]
    tyres = df.groupby(TYRE_KEY, dropna=False).size()
    q = C.data_quality(raw, TARGET, GROUP, {
        "repeated_measures": {"physical_tyres (key: size + spec weight + measured OD/width/height/weight)": int(tyres.size),
                              "load_steps_per_tyre_median": float(tyres.median()),
                              "load_steps_per_tyre_max": int(tyres.max()),
                              "tyre_pressure_sweeps": int(sweep.ngroups),
                              "distinct_Load_%_steps_top": str(df["Load %"].value_counts().head(8).to_dict())},
        "tyre_type_rows": df["Tyre Type"].value_counts().to_dict(),
        "invalid_or_suspect_values": invalid,
        "text_in_numeric_columns": parse_log,
        "construction_dependent_missingness": construction_missing,
    })
    C.dump_json(q, OUT / "data_quality.json")
    C.write_quality_md(q, OUT / "data_quality.md", "Deflection", [
        "No rows were dropped or edited. Suspect rows are listed above and kept: without a data dictionary or "
        "test sheets it cannot be shown that they are errors rather than unusual tests.",
        "Blanks in layout columns follow construction (e.g. no Ply3 turn-up on 1U-3U tyres). They are kept as "
        "missing, with a missing-indicator per column, instead of being imputed as if they had a value.",
        "Each tyre is measured at ~8 load steps, often at several pressures. All rows of a Size (all its tyres, "
        "pressures and load steps) stay on one side of every split.",
    ])

    # ---------------------------------------------------------------------------------- features
    flags = ["Qty of Breakers is text", "Tyre Weight D&D Spec. is Tentative"]
    candidates = [c for c in raw.columns if c not in EXCLUDED and c != TARGET] + flags
    cat = [c for c in candidates if df[c].dtype == object]
    num = [c for c in candidates if c not in cat]
    table = [{"column": c, "decision": "excluded", "role": r, "reason": why} for c, (r, why) in EXCLUDED.items()]
    table.append({"column": TARGET, "decision": "target", "role": "target", "reason": "Deflection under load, mm."})
    for c in candidates:
        role = ("test condition (set before the test)" if c in TEST_CONDITIONS else
                "measured tyre property (assumed pre-test)" if c in MEASURED else
                "derived flag" if c in flags else "design / specification")
        reason = ("Categorical, ordinal-coded with a MISSING level." if c in cat else
                  "Numeric; median-imputed inside each training fold plus a missing-indicator.")
        if c == "Load %":
            reason += " Equals Force / Load 100% x 100; blank exactly when Load 100% is blank."
        if c in TEXT_NUMERIC:
            reason += " Stored as text; non-numeric entries set to NaN (see data-quality report)."
        table.append({"column": c, "decision": "included", "role": role, "reason": reason})
    C.write_feature_table(table, OUT / "features")

    # ------------------------------------------------------------------------- train and evaluate
    print(f"Deflection: {len(df)} rows, {len(num)} numeric + {len(cat)} categorical features, groups by {GROUP}")
    res = C.run_regression(task="Deflection", df=df, target=TARGET, unit=UNIT, num=num, cat=cat, group_col=GROUP,
                           out=OUT, mape_valid=True, slices=("Tyre Type", "Load %", "Pressure (PSI)"))
    res.update({"source_file": f"data/{SOURCE}", "rows_used": int(len(df)), "rows_dropped": 0,
                "excluded_features": {k: v[1] for k, v in EXCLUDED.items()},
                "runtime_seconds": round(time.time() - t0, 1),
                "assumptions": [
                    "Weight, OD, Width, Sec. Height and hardness are measured on the tyre before the deflection test.",
                    "Force (kgf) is the load applied at each step and is known before the test (it is the test setting).",
                    "Size identifies a design family; tyres sharing a Size may share construction and are kept together.",
                ]})
    C.dump_json(res, OUT / "metadata.json")
    print(f"Selected {res['selected_model']}: hold-out {res['test']}  ({res['runtime_seconds']} s)")


if __name__ == "__main__":
    main()
