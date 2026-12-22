"""Deflection step 1: data audit, dictionary interpretation (inferred: no Data_Dictionary sheet exists), cleaning,
experimental-structure analysis, leakage audit, EDA and the fixed group hold-out split.

Reads data/Deflection_Database(Deflection_Data).csv (read-only). Writes model_development/deflection/outputs/01_*.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs" / "01_audit_eda"
CLEAN = Path(__file__).resolve().parent / "data_clean"
SOURCE = C.DATA / "Deflection_Database(Deflection_Data).csv"
T = "Deflection (mm)"
TYRE_KEY = ["Size", "Tyre Weight D&D Spec. (kg)", "Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Weight (kgf)"]
RESPONSE = {"Deflection (mm)": "target", "S.L.R. (mm)": "response (forbidden: = OD/2 - deflection)",
            "Radial Stiffness (kgf/mm)": "response (= Force / deflection)",
            "Deflection %": "response (= deflection / Sec. Height x 100)"}
MEASURED = ["Weight (kgf)", "Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Hardness Tread", "Hardness SW"]
CONDITIONS = ["Pressure (PSI)", "Load 100% (kgf)", "Static Load (kgf)", "Load %", "Force (kgf)"]
RIM = ["Rim Code", "Rim Width (in)", "Rim Diameter (in)"]
TEXT_NUMERIC = ["Tyre Weight D&D Spec. (kg)", "Tyre Weight Plant Spec. (kg)", "Qty of Breakers"]


def parse_size(size):
    s = str(size).strip().upper().replace(" ", "")
    for fmt, pat in [("metric radial", r"^(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)R(\d+(?:\.\d+)?)"),
                     ("metric bias", r"^(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)"),
                     ("low-section (L)", r"^(\d+(?:\.\d+)?)LR?-?(\d+(?:\.\d+)?)"),
                     ("inch radial", r"^(\d+(?:\.\d+)?)R(\d+(?:\.\d+)?)"),
                     ("inch bias", r"^(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)")]:
        m = re.match(pat, s)
        if m:
            g = [float(x) for x in m.groups()]
            return fmt, g[-1]
    return "unparsed", np.nan


def breaker_family(v):
    if pd.isna(v):
        return np.nan
    s = str(v).upper().replace(" ", "")
    if re.fullmatch(r"\d{3,4}/\d", s):
        return f"TEXTILE {s}"
    if "SHIELD" in s:
        return "STEEL SHIELD"
    if re.match(r"^3[+X]0\.20[+X]6X0\.35", s):
        return "STEEL 3x0.20+6x0.35"
    if s.startswith("3+9+15") or s.startswith("3X9+15"):
        return "STEEL 3+9+15"
    return f"OTHER {s}"


def clean(raw: pd.DataFrame):
    log, steps = [], []
    df = raw.copy()
    df.insert(0, "source_row", raw.index)

    def change(mask, col, new, rule):
        mask = mask.fillna(False)
        newv = new if isinstance(new, pd.Series) else pd.Series(new, index=df.index, dtype=float)
        idx = df.index[mask & ~((df[col] == newv) | (df[col].isna() & newv.isna()))]
        for i in idx:
            log.append({"source_row": int(i), "Size": df.at[i, "Size"], "column": col, "old": df.at[i, col],
                        "new": newv.at[i], "rule": rule})
        df.loc[idx, col] = newv.loc[idx]
        steps.append({"step": rule, "column": col, "rows": len(idx)})

    for c in TEXT_NUMERIC:
        txt = df[c].astype(object).where(df[c].isna(), df[c].astype(str).str.strip())
        fixed = txt.str.replace(r"^(\d+),(\d+)$", r"\1.\2", regex=True).str.replace(r"^(\d+)\.\.(\d+)$", r"\1.\2", regex=True)
        parsed = pd.to_numeric(fixed, errors="coerce")
        for i in df.index[txt.notna() & ((fixed != txt) | parsed.isna())]:
            log.append({"source_row": int(i), "Size": df.at[i, "Size"], "column": c, "old": txt.at[i], "new": parsed.at[i],
                        "rule": "number stored as text: format fix or non-numeric -> NaN"})
        steps.append({"step": "parse numbers stored as text", "column": c,
                      "rows": int((txt.notna() & ((fixed != txt) | parsed.isna())).sum())})
        df[c] = parsed
    code_n = df["Construction Breaker / Belt (B)"].astype(str).str.extract(r"^(\d+)")[0].astype(float)
    df["Qty of Breakers from construction code"] = (df["Qty of Breakers"].isna() & code_n.notna()).astype(int)
    change(df["Qty of Breakers"].isna() & code_n.notna(), "Qty of Breakers", code_n, "breaker count from construction code")
    df["Breaker Cord Family"] = df["Breaker Cord (Denier / Steel construction)"].map(breaker_family)
    fmt_rim = pd.DataFrame(df["Size"].map(parse_size).tolist(), index=df.index, columns=["Size Format", "_rim"])
    df["Size Format"] = fmt_rim["Size Format"]
    change(fmt_rim["_rim"].notna() & (fmt_rim["_rim"] != df["Rim Diameter (in)"]), "Rim Diameter (in)", fmt_rim["_rim"],
           "rim diameter contradicts the Size designation: Size value used")
    change(df["Pressure (PSI)"] < 5, "Pressure (PSI)", np.nan, "pressure < 5 psi is physically impossible under load -> NaN")
    ratio = df["Width (mm)"] / df["Nominal Section Width (mm)"]
    change(~ratio.between(0.75, 1.35) & ratio.notna(), "Width (mm)", np.nan, "width outside 0.75-1.35 x nominal -> NaN")
    change(df["Weight (kgf)"] <= 0, "Weight (kgf)", np.nan, "weight <= 0 -> NaN")
    for h in ("Hardness Tread", "Hardness SW"):
        change(df[h] <= 0, h, np.nan, "hardness <= 0 -> NaN")
    return df, pd.DataFrame(log), pd.DataFrame(steps)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    CLEAN.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(SOURCE, low_memory=False)
    df, log, steps = clean(raw)

    # ---------------------------------------------------------------- experimental structure
    sweep_key = df[TYRE_KEY + ["Pressure (PSI)"]].astype(str).agg("|".join, axis=1)
    df["sweep_id"] = (sweep_key != sweep_key.shift()).cumsum()
    df["tyre_id"] = df[TYRE_KEY].astype(str).agg("|".join, axis=1).factorize()[0]
    spec_cols = [c for c in raw.columns[1:79] if c not in MEASURED + CONDITIONS]
    df["design_id"] = df[spec_cols].astype(str).agg("|".join, axis=1).factorize()[0]
    rows = []
    for sid, s in df.groupby("sweep_id"):
        ok = s[T].gt(0) & s["Force (kgf)"].gt(0)
        if ok.sum() >= 4 and s.loc[ok, "Force (kgf)"].nunique() >= 3:
            b, a = np.polyfit(np.log(s.loc[ok, "Force (kgf)"]), np.log(s.loc[ok, T]), 1)
            fit = a + b * np.log(s.loc[ok, "Force (kgf)"])
            rows.append({"sweep_id": sid, "Tyre Type": s["Tyre Type"].iloc[0], "Size": s["Size"].iloc[0],
                         "Pressure (PSI)": s["Pressure (PSI)"].iloc[0], "steps": len(s), "exponent_b": b,
                         "log_a": a, "max_abs_log_residual": float(np.abs(np.log(s.loc[ok, T]) - fit).max()),
                         "r2_power_law": 1 - ((np.log(s.loc[ok, T]) - fit) ** 2).sum() / ((np.log(s.loc[ok, T]) - np.log(s.loc[ok, T]).mean()) ** 2).sum()})
    curves = pd.DataFrame(rows)
    curves.to_csv(OUT / "sweep_power_law_fits.csv", index=False)

    # ---------------------------------------------------------------- hold-out split (identical to 2026-10-26 split)
    tr, te = C.group_holdout(df["Size"])
    df["partition"] = "development"
    df.loc[te, "partition"] = "holdout"
    df.to_csv(CLEAN / "deflection_clean.csv", index=False)
    log.to_csv(OUT / "cell_change_log.csv", index=False)

    # ---------------------------------------------------------------- dictionary interpretation (inferred)
    def role(c):
        if c == "Row ID":
            return "identifier"
        if c in RESPONSE:
            return RESPONSE[c]
        if c in MEASURED:
            return "measured tyre property (assumed pre-test)"
        if c in CONDITIONS:
            return "test condition"
        if c in RIM:
            return "rim"
        if "(Layout" in c:
            return "construction layout dimension"
        if "(Spec)" in c or "Cord" in c or "EPI" in c or "Bead Wire" in c or "Qty of" in c or "Compound" in c:
            return "material / construction specification"
        return "tyre specification"
    unit = lambda c: (re.search(r"\(([^()]*?(mm|kg|kgf|in|psi|PSI|deg|kgf/mm))\)", c) or [None, ""])[1] or \
        ("%" if "%" in c else "")
    dic = pd.DataFrame([{"column": c, "inferred role": role(c), "unit (from header)": unit(c),
                         "dtype": str(raw[c].dtype), "fill rate": raw[c].notna().mean(), "distinct values": raw[c].nunique(),
                         "examples": ", ".join(map(str, raw[c].dropna().unique()[:4]))} for c in raw.columns])
    dic.to_csv(OUT / "data_dictionary_inferred.csv", index=False)

    # ---------------------------------------------------------------- structural absence
    U = df["Construction Turn-up (U)"].astype(str).str.findall(r"(\d+)U").apply(lambda l: sum(map(int, l)) if l else np.nan)
    qb = df["Qty of Breakers"]
    absent = pd.DataFrame([
        {"field": "Turn-up Height Ply2 Q2", "blank": int(df["Turn-up Height Ply2 Q2 (Layout, mm)"].isna().sum()),
         "blank where component absent": int((df["Turn-up Height Ply2 Q2 (Layout, mm)"].isna() & (U < 2)).sum()),
         "rule": "fewer than 2 turn-up plies (construction code U)"},
        {"field": "Turn-up Height Ply3 Q3", "blank": int(df["Turn-up Height Ply3 Q3 (Layout, mm)"].isna().sum()),
         "blank where component absent": int((df["Turn-up Height Ply3 Q3 (Layout, mm)"].isna() & (U < 3)).sum()),
         "rule": "fewer than 3 turn-up plies"},
        {"field": "Breaker Width #2", "blank": int(df["Breaker Width #2 (Layout, mm)"].isna().sum()),
         "blank where component absent": int((df["Breaker Width #2 (Layout, mm)"].isna() & (qb <= 1)).sum()),
         "rule": "0 or 1 breaker"},
        {"field": "Breaker Angle / EPI / cord", "blank": int(df["Breaker Angle (deg) (Spec)"].isna().sum()),
         "blank where component absent": int((df["Breaker Angle (deg) (Spec)"].isna() & (qb == 0)).sum()),
         "rule": "no breaker"},
        {"field": "VF/IF, CHO/CFO/NRO, Ply Rating", "blank": int(df["VF/IF"].isna().sum()),
         "blank where component absent": None, "rule": "product-line designations, filled only for some lines"},
    ])
    absent["blank, absence not explained by construction"] = absent["blank"] - absent["blank where component absent"].fillna(0)

    # ---------------------------------------------------------------- EDA figures
    plt, F = C.plt, OUT / "figures"
    d = df[df.partition == "development"]
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.4))
    for t, col in (("Radial", C.BLUE), ("Bias", "#6250d6")):
        s = d[d["Tyre Type"] == t]
        ax[0].hist(s[T], bins=60, alpha=0.6, color=col, label=f"{t} (n={len(s)})")
        ax[1].scatter(s["Force (kgf)"], s[T], s=3, alpha=0.3, color=col, label=t)
        ax[2].scatter(s["Load %"], s[T] / s["Sec. Height (mm)"], s=3, alpha=0.3, color=col, label=t)
    ax[0].set(title="Deflection distribution (development rows)", xlabel="mm", ylabel="rows")
    ax[1].set(title="Deflection vs applied force", xlabel="Force (kgf)", ylabel="Deflection (mm)")
    ax[2].set(title="Deflection / section height vs load %", xlabel="Load % of rated", ylabel="deflection ratio")
    for a in ax:
        a.legend(frameon=False, markerscale=4)
    C.save(fig, F / "01_target_and_load_response.png")

    cd = curves[curves.sweep_id.isin(d.sweep_id.unique())]
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.2))
    for t, col in (("Radial", C.BLUE), ("Bias", "#6250d6")):
        s = cd[cd["Tyre Type"] == t]
        ax[0].hist(s.exponent_b, bins=40, alpha=0.6, color=col, label=f"{t}: median b = {s.exponent_b.median():.3f}")
        ax[1].scatter(s["Pressure (PSI)"], s.exponent_b, s=8, alpha=0.5, color=col, label=t)
    ax[0].set(title="Per-sweep power-law exponent b (deflection = a x Force^b)", xlabel="b", ylabel="sweeps")
    ax[1].set(title="Exponent vs inflation pressure", xlabel="psi", ylabel="b")
    ax[2].hist(cd.max_abs_log_residual, bins=40, color=C.BLUE)
    ax[2].set(title="Largest point deviation from its own sweep's power law", xlabel="|log residual| (0.1 = 10%)", ylabel="sweeps")
    for a in ax[:2]:
        a.legend(frameon=False)
    C.save(fig, F / "02_sweep_power_law.png")

    ex = d[d.sweep_id.isin(d.groupby("Size").sweep_id.first().sample(8, random_state=C.SEED))]
    fig, ax = plt.subplots(figsize=(8, 5))
    for sid, s in ex.groupby("sweep_id"):
        ax.plot(s["Force (kgf)"], s[T], marker="o", markersize=3, linewidth=1.2,
                label=f"{s.Size.iloc[0]} @ {s['Pressure (PSI)'].iloc[0]:g} psi ({s['Tyre Type'].iloc[0]})")
    ax.set(title="Example load sweeps (8 Sizes)", xlabel="Force (kgf)", ylabel="Deflection (mm)")
    ax.legend(frameon=False, fontsize=7)
    C.save(fig, F / "03_example_sweeps.png")

    # sweep-level correlations: deflection ratio at 100% load vs design/pressure
    at100 = d[d["Load %"].round() == 100].groupby("sweep_id").first()
    at100["defl_ratio_100"] = at100[T] / at100["Sec. Height (mm)"]
    numc = [c for c in raw.columns if c not in RESPONSE and c != "Row ID" and pd.api.types.is_numeric_dtype(df[c])
            and c not in ("Load %", "Force (kgf)", "Static Load (kgf)")]
    sp = at100[numc + ["defl_ratio_100"]].corr(method="spearman")["defl_ratio_100"].drop("defl_ratio_100").dropna()
    sp = sp.reindex(sp.abs().sort_values(ascending=False).index)
    sp.rename("spearman_with_deflection_ratio_at_100pct").to_csv(OUT / "sweep_level_correlations.csv")
    C.barh(sp.head(20).abs(), "|Spearman| with deflection / section height at 100% load (one row per sweep)", "|rho|",
           F / "04_sweep_level_correlations.png")
    rowsp = d[numc + [T]].corr(method="spearman")[T].drop(T).dropna()
    rowsp = rowsp.reindex(rowsp.abs().sort_values(ascending=False).index)
    rowsp.rename("spearman_with_deflection_mm").to_csv(OUT / "row_level_correlations.csv")

    miss = d.sort_values("Size")[[c for c in raw.columns if raw[c].isna().any() and c not in RESPONSE]].isna()
    fig, ax = plt.subplots(figsize=(15, 6))
    ax.imshow(miss.to_numpy().T, aspect="auto", interpolation="nearest",
              cmap=C.matplotlib.colors.LinearSegmentedColormap.from_list("m", ["#f6f5f2", C.BLUE]))
    ax.set_yticks(range(miss.shape[1]), [c[:40] for c in miss.columns], fontsize=6)
    ax.set(title="Blank cells (blue) in development rows, sorted by Size", xlabel="rows")
    ax.grid(False)
    C.save(fig, F / "05_missing_heatmap.png")

    # ---------------------------------------------------------------- leakage audit
    od2 = df["Tyre OD (mm)"] / 2
    leak = pd.DataFrame([
        {"column": "S.L.R. (mm)", "identity": "OD/2 - Deflection (within 1 mm)",
         "rows matching": int(((od2 - df[T] - df["S.L.R. (mm)"]).abs() <= 1).sum()), "decision": "excluded (forbidden, target-derived)"},
        {"column": "Radial Stiffness (kgf/mm)", "identity": "Force / Deflection (within 1%)",
         "rows matching": int(((df["Force (kgf)"] / df[T] / df["Radial Stiffness (kgf/mm)"] - 1).abs() < 0.01).sum()),
         "decision": "excluded (target-derived)"},
        {"column": "Deflection %", "identity": "Deflection / Sec. Height x 100 (within 0.01)",
         "rows matching": int(((df[T] / df["Sec. Height (mm)"] * 100 - df["Deflection %"]).abs() < 0.01).sum()),
         "decision": "excluded (target-derived)"},
        {"column": "Static Load (kgf)", "identity": "equals the maximum force of its sweep",
         "rows matching": int((df.groupby("sweep_id")["Force (kgf)"].transform("max") == df["Static Load (kgf)"]).sum()),
         "decision": "excluded: not the applied force, varies within a sweep, encodes the other load steps"},
        {"column": "Load %", "identity": "Force / Load 100% x 100 (within 1 kgf)",
         "rows matching": int(((df["Load %"] * df["Load 100% (kgf)"] / 100 - df["Force (kgf)"]).abs() <= 1).sum()),
         "decision": "kept: a test setting, not target-derived"},
    ])

    # ---------------------------------------------------------------- report
    md = C.Md("Deflection: data audit, dictionary interpretation and EDA")
    md.p(f"Source: `data/{SOURCE.name}` (read-only). **No `Deflection_Database.xlsx` and no Data_Dictionary sheet exist "
         "in the project**; the dictionary below is inferred from headers and values and is unverified.")
    md.h("Rows, tests and groups")
    n_sweeps = df.sweep_id.nunique()
    md.bullets([
        f"{len(df)} rows = load steps. {n_sweeps} load sweeps (one tyre at one pressure, consecutive rows), "
        f"{df.tyre_id.nunique()} physical tyres, {df.design_id.nunique()} distinct design specifications, "
        f"{df.Size.nunique()} Sizes. Tyre types: {df['Tyre Type'].value_counts().to_dict()} rows; Bias covers "
        f"{df.loc[df['Tyre Type'] == 'Bias', 'Size'].nunique()} Sizes, Radial {df.loc[df['Tyre Type'] == 'Radial', 'Size'].nunique()}.",
        f"Steps per sweep: median {df.groupby('sweep_id').size().median():.0f} (usual sequence 40-60-80-100-120-150-200-230% "
        f"of rated load); max {df.groupby('sweep_id').size().max()} (sweeps that repeat every step, i.e. repeated measurements).",
        f"Pressures per physical tyre: mean {df.groupby('tyre_id')['Pressure (PSI)'].nunique().mean():.2f}; most tyres were "
        "tested at one pressure and different pressures use different tyres of the same Size.",
        "Design specifications never span two Sizes; 78 Sizes contain more than one specification (revisions).",
        "Exact duplicate rows: " + str(int(raw.duplicated().sum())) + "; repeated force values inside a sweep: "
        f"{int(df.groupby('sweep_id')['Force (kgf)'].apply(lambda s: s.duplicated().sum()).sum())} (duplicate readings).",
    ])
    md.h("Load-step relationship (key finding)")
    md.p(f"Within every sweep, deflection follows a power law in force, deflection = a x Force^b: median per-sweep R2 (log "
         f"space) {curves.r2_power_law.median():.4f}; {int((curves.r2_power_law > 0.99).mean() * 100)}% of sweeps above 0.99; "
         f"no point deviates from its own sweep's curve by more than {curves.max_abs_log_residual.max():.0%}. Exponent b: "
         f"median {curves.exponent_b.median():.3f} (Bias {curves.loc[curves['Tyre Type'] == 'Bias', 'exponent_b'].median():.3f}, "
         f"Radial {curves.loc[curves['Tyre Type'] == 'Radial', 'exponent_b'].median():.3f}), IQR "
         f"{curves.exponent_b.quantile(.25):.3f}-{curves.exponent_b.quantile(.75):.3f}. The response to load is therefore "
         "smooth, monotone and almost scale-free: what varies between tyres is the curve's level (a) and, less, its "
         "shape (b). This motivates log-space and curve-parameter formulations, tested in step 2.")
    md.img("figures/02_sweep_power_law.png").img("figures/03_example_sweeps.png").img("figures/01_target_and_load_response.png")
    md.h("Bias vs Radial")
    bt = df.groupby("Tyre Type").agg(rows=(T, "size"), sizes=("Size", "nunique"), sweeps=("sweep_id", "nunique"),
                                     deflection_median=(T, "median"), pressure_median=("Pressure (PSI)", "median"))
    bt["deflection/SecH median"] = df.groupby("Tyre Type").apply(lambda s: (s[T] / s["Sec. Height (mm)"]).median())
    bt["exponent b median"] = curves.groupby("Tyre Type").exponent_b.median()
    md.t(bt.round(3), index=True)
    md.p("Bias tyres run at lower pressure, deflect relatively less per section height and have a lower exponent "
         "(stiffer progression). With only 15 Bias Sizes, Bias-specific generalisation is measured on few groups.")
    md.h("Target distribution")
    md.t(df[T].describe(percentiles=[.01, .05, .5, .95, .99]).rename("Deflection (mm)").to_frame().T.round(2))
    md.p(f"Skewness {df[T].skew():.2f}; range spans {df[T].min():.1f}-{df[T].max():.1f} mm across tyres from 9.5-20 to "
         "1050/50R32, so absolute errors scale with tyre size; relative metrics (MAPE) are meaningful (no zero deflections).")
    md.h("Leakage audit")
    md.t(leak)
    md.h("Missing values and structural absence")
    md.t(absent)
    md.p("Blanks that coincide with an absent component (e.g. no third turn-up ply) are structural. They stay NaN: "
         "gradient-boosting models route them to their own branch; models that need complete inputs get median + an "
         "explicit missing-indicator fitted inside each training fold. Nothing is imputed as if the component existed.")
    md.img("figures/05_missing_heatmap.png")
    md.h("Correlations")
    md.p("Row-level correlations are dominated by force (load step). One row per sweep at 100% load isolates what "
         "drives the tyre's stiffness level:")
    md.img("figures/04_sweep_level_correlations.png")
    md.t(sp.head(15).round(3).rename("Spearman with deflection/SecH at 100% load").to_frame(), index=True)
    md.h("Cleaning")
    md.t(steps[steps.rows > 0])
    md.p(f"{len(log)} cell changes, each logged in `cell_change_log.csv`. No row is removed.")
    md.h("Dictionary interpretation (inferred)")
    md.t(dic, nd=3)
    md.h("Hold-out split")
    md.p(f"GroupShuffleSplit(test_size=0.2, random_state=42) on Size over all {len(df)} rows: identical to the split used "
         f"on 2026-10-26, so results are comparable (that hold-out was scored then; no selection was made on it). "
         f"Development {int((df.partition == 'development').sum())} rows / {d.Size.nunique()} Sizes; hold-out "
         f"{int((df.partition == 'holdout').sum())} rows / {df.loc[df.partition == 'holdout', 'Size'].nunique()} Sizes "
         f"({df.loc[(df.partition == 'holdout') & (df['Tyre Type'] == 'Bias'), 'Size'].nunique()} Bias).")
    md.write(OUT / "deflection_audit_eda.md")
    print(f"rows {len(df)}, sweeps {n_sweeps}, tyres {df.tyre_id.nunique()}, sizes {df.Size.nunique()}, "
          f"cell changes {len(log)}, dev {int((df.partition == 'development').sum())}, holdout {int((df.partition == 'holdout').sum())}")


if __name__ == "__main__":
    main()
