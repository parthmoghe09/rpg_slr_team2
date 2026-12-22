"""Step 1: data audit, cleaning pipeline, cleaned analytical dataset, and the group-based hold-out split.

Outputs: outputs/01_audit/ (report, change log, tables), data_clean/endurance_clean.csv, data_clean/splits.csv.
The hold-out Sizes are fixed here, once, and every later step reads them; nothing downstream redraws the split.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

import cleaning
import config as K
import features as F
from report import Md, dump

OUT = K.OUT / "01_audit"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    K.CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(K.SOURCE, low_memory=False)
    df, log = cleaning.clean(raw)
    df = F.add_engineered(df)
    y = df[K.TARGET]

    # ---------------------------------------------------------------- hold-out split (modelling rows only)
    model_rows = df["Excluded from modelling"] == ""
    m = df[model_rows]
    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=K.HOLDOUT_FRACTION, random_state=K.SEED)
                  .split(m, groups=m[K.GROUP]))
    df["partition"] = "excluded"
    df.loc[m.index[tr], "partition"] = "development"
    df.loc[m.index[te], "partition"] = "holdout"
    assert not set(df.loc[df.partition == "development", K.GROUP]) & set(df.loc[df.partition == "holdout", K.GROUP])
    df[["source_row", K.GROUP, "partition"]].to_csv(K.CLEAN_DIR / "splits.csv", index=False)
    df.to_csv(K.CLEAN_DIR / "endurance_clean.csv", index=False)
    pd.DataFrame(log.cells).to_csv(OUT / "cell_change_log.csv", index=False)
    pd.DataFrame(log.steps).to_csv(OUT / "cleaning_steps.csv", index=False)

    # ------------------------------------------------------------------------------------- audit tables
    md = Md("Endurance data audit and cleaning report")
    md.p(f"Source: `data/{K.SOURCE.name}` (read-only; the only endurance source in the project: no "
         "`Endurance_Database.xlsx`, no load-stage sheet and no Data_Dictionary exist, so units and meanings below are "
         "inferred from the data and stated as assumptions).")

    md.h("Before / after")
    counts = pd.DataFrame([
        {"stage": "raw rows (tests)", "rows": len(raw), "Sizes": raw[K.GROUP].nunique()},
        {"stage": "after cleaning (no row removed; values corrected or set to NaN)", "rows": len(df), "Sizes": df[K.GROUP].nunique()},
        {"stage": "excluded from modelling: target contradicts own stage records", "rows": int((~model_rows).sum()),
         "Sizes": df.loc[~model_rows, K.GROUP].nunique()},
        {"stage": "modelling population", "rows": int(model_rows.sum()), "Sizes": m[K.GROUP].nunique()},
        {"stage": "  development (CV, tuning, selection)", "rows": int((df.partition == "development").sum()),
         "Sizes": df.loc[df.partition == "development", K.GROUP].nunique()},
        {"stage": "  untouched hold-out (final evaluation only)", "rows": int((df.partition == "holdout").sum()),
         "Sizes": df.loc[df.partition == "holdout", K.GROUP].nunique()},
    ])
    md.t(counts)
    md.t(df.loc[~model_rows, ["source_row", "Size", "Stages Recorded", K.TARGET, "Stage sum gap (hrs)", "Test Result",
                              "Excluded from modelling"]])

    md.h("Cleaning steps")
    md.t(pd.DataFrame(log.steps))
    md.p(f"Every changed cell is in `cell_change_log.csv` ({len(log.cells)} cells) with old value, new value and rule.")

    md.h("Duplicates and repeated tests")
    full_dup = int(raw.duplicated().sum())
    body_dup = int(df["Duplicate of earlier row"].sum())
    md.bullets([
        f"Exact duplicate rows: {full_dup}. Rows identical in every field except Row ID: {body_dup} "
        "(3 pairs). Each pair shares a Size and all stage records; for standard tests that end at the planned time "
        "(e.g. 95.0 h PASS) a genuine repeat would look identical, so they are kept and flagged, not removed. They can "
        "never straddle the train/test split because grouping is by Size.",
        f"Tests per Size: median {m.groupby(K.GROUP).size().median():.0f}, max {m.groupby(K.GROUP).size().max()} "
        f"({m.groupby(K.GROUP).size().idxmax()}); {int((m.groupby(K.GROUP).size() == 1).sum())} Sizes have one test.",
        "Rows that are identical on every eligible pre-test feature never occur under two different Sizes, so grouping "
        "by Size keeps every repeated design on one side of each split.",
    ])

    md.h("Relationship between summary and stage records")
    dur = df[[f"Stage {i} Duration (hrs)" for i in range(1, K.N_STAGE_COLS + 1)]]
    checks = pd.DataFrame([
        {"check": "stage durations sum to Total Duration (+-0.05 h), tests with <= 10 stages",
         "matching": int(((df["Stage sum gap (hrs)"]) <= 0.05).sum()), "of": int(df["Stage sum gap (hrs)"].notna().sum())},
        {"check": "  gap 0.05-10 h (kept)", "matching": int(df["Stage sum gap (hrs)"].between(0.05, 10, inclusive="right").sum()), "of": ""},
        {"check": "  gap > 10 h (excluded: target unreliable)", "matching": int((df["Stage sum gap (hrs)"] > 10).sum()), "of": ""},
        {"check": "tests with > 10 stages (columns hold only 10; sum not checkable)",
         "matching": int(df["Stages truncated (>10)"].sum()), "of": len(df)},
        {"check": "Stages Recorded = filled stage columns", "matching": int((dur.notna().sum(axis=1) == df["Stages Recorded"]).sum()), "of": len(df)},
    ])
    md.t(checks)
    md.p("Conclusion: the stage columns are the stages **actually run**; they are post-test and excluded (see feature table).")

    md.h("Target: Total Duration (hrs)")
    desc = y.describe(percentiles=[.01, .05, .25, .5, .75, .95, .99])
    md.t(desc.rename("value").to_frame().T.round(2))
    mode = y.round(2).value_counts().head(8)
    md.bullets([
        f"Skewness {y.skew():.3f}, excess kurtosis {y.kurt():.3f}.",
        "The distribution is dominated by a few exact values: " + ", ".join(f"{v:g} h x{n}" for v, n in mode.items())
        + f" ({mode.head(5).sum() / len(y):.0%} of tests). These are schedule end points (tests stopped at the planned "
          "time), i.e. **right-censored** durations, not failure times.",
        f"Durations below {K.NEAR_ZERO_HOURS:g} h (inflate MAPE, kept): {int((y < K.NEAR_ZERO_HOURS).sum())} tests "
        f"({', '.join(f'{v:g}' for v in sorted(y[y < K.NEAR_ZERO_HOURS]))} h). No zero durations.",
    ])
    ext = df[(y > 170) | (y < 10)][["source_row", "Size", K.TARGET, "Test Result", "Stage 1 Duration (hrs)",
                                    "Stage 1 Load %", "Stage 1 Speed (km/h)", "Stages Recorded"]].sort_values(K.TARGET)
    md.p("Extreme durations (post-test columns shown for documentation only). They follow distinct test protocols "
         "(e.g. 290 h at 5 km/h and 39% load; 1-8 h at 170% load in stage 1) and are genuine tests, so they are kept:")
    md.t(ext, nd=2)

    md.h("Missing values")
    miss = df[K.BASE_FEATURES].isna().mean().sort_values(ascending=False)
    md.t(miss[miss > 0].rename("missing fraction").to_frame(), nd=3, index=True)
    # construction-dependent missingness
    U = F._plies_from_code(df["Construction Turn-up (U)"])
    qb = df["Qty of Breakers"]
    app = pd.DataFrame([
        {"column": "Turn-up Height Ply2 Q2", "blank": int(df["Turn-up Height Ply2 Q2 (Layout, mm)"].isna().sum()),
         "blank where construction has < 2 turn-up plies": int((df["Turn-up Height Ply2 Q2 (Layout, mm)"].isna() & (U < 2)).sum()),
         "rows with < 2 turn-up plies": int((U < 2).sum())},
        {"column": "Turn-up Height Ply3 Q3", "blank": int(df["Turn-up Height Ply3 Q3 (Layout, mm)"].isna().sum()),
         "blank where construction has < 2 turn-up plies": int((df["Turn-up Height Ply3 Q3 (Layout, mm)"].isna() & (U < 3)).sum()),
         "rows with < 2 turn-up plies": int((U < 3).sum())},
        {"column": "Breaker Width #2", "blank": int(df["Breaker Width #2 (Layout, mm)"].isna().sum()),
         "blank where construction has < 2 turn-up plies": int((df["Breaker Width #2 (Layout, mm)"].isna() & (qb <= 1)).sum()),
         "rows with < 2 turn-up plies": int((qb <= 1).sum())},
    ]).rename(columns={"blank where construction has < 2 turn-up plies": "blank where component absent (U<2 / U<3 / breakers<=1)",
                       "rows with < 2 turn-up plies": "rows where component absent"})
    md.p("Construction-dependent blanks: many blanks coincide with the component not existing. They are **not "
         "imputed as if a value existed**: gradient-boosting models receive NaN and learn a separate branch for it; "
         "models that cannot take NaN get median + an explicit missing-indicator column.")
    md.t(app)

    md.h("Categories, sizes and construction variants")
    cats = []
    for c in K.CATEGORICAL:
        vc = df[c].value_counts(dropna=False)
        cats.append({"column": c, "levels": int(df[c].nunique()), "blank": int(df[c].isna().sum()),
                     "top levels": ", ".join(f"{k} ({v})" for k, v in vc.head(6).items())})
    md.t(pd.DataFrame(cats))
    md.t(df["Size Format"].value_counts().rename("rows").to_frame(), index=True)
    fam = df.groupby(["Breaker Cord (Denier / Steel construction)", "Breaker Cord Family"]).size().rename("rows").reset_index()
    md.p("Breaker cord spellings merged into families (steel constructions with typo variants such as '+015', "
         "'+X0.1751' were mapped to their family; ambiguous ones to '(other filament)'):")
    md.t(fam)
    tc = df["Tread Compound Code"].dropna().unique()
    lead0 = sorted({c for c in tc if c.startswith("T0") and ("T" + c[2:]) in tc})
    md.p(f"Possible leading-zero variants in Tread Compound Code (not merged: no dictionary to confirm they are the "
         f"same compound): {', '.join(f'{c} / T{c[2:]}' for c in lead0) or 'none'}.")

    md.h("Units and plausibility")
    md.bullets([
        "Units as named in the headers: lengths mm, rim width/diameter inches, pressure psi, loads kgf/kg, durations h, "
        "speeds km/h. Inch rim values match the size designations after correction; pressure ranges 9-130 psi after "
        "removing one impossible 3373 psi entry.",
        f"Rim diameter contradicted the tyre's own size designation on {int(df['Rim Diameter corrected from Size'].sum())} "
        "rows (e.g. 48 in on a 460/85R38); the designation value is used.",
        "Measured width outside 0.75-1.35 x nominal (e.g. 3250 or 4560 mm), weights of 0 kg or outside 0.6-1.5 x spec, "
        "and hardness 0 were set to NaN. The original values are in the change log.",
        "After the rim correction, Sec. Height agrees with (OD - rim diameter)/2 within +-20% on all but "
        f"{int(((df['Sec. Height (mm)'] / ((df['Tyre OD (mm)'] - df['Rim Diameter (in)'] * 25.4) / 2)).between(0.8, 1.2) == False).sum())} "
        f"rows (blanks included); rows with any plausibility flag: {int((df['Measurement flags (count)'] > 0).sum())}.",
    ])

    md.h("Outliers in numeric predictors (robust z = |x - median| / (1.4826 MAD) > 6)")
    num_cols = [c for c in K.BASE_FEATURES if c not in K.CATEGORICAL]
    rows = []
    for c in num_cols:
        x = df[c].astype(float)
        mad = 1.4826 * (x - x.median()).abs().median()
        if mad and np.isfinite(mad):
            z = (x - x.median()).abs() / mad
            n = int((z > 6).sum())
            if n:
                rows.append({"column": c, "rows": n, "examples": ", ".join(f"{v:g}" for v in x[z > 6].head(4))})
    md.t(pd.DataFrame(rows))
    md.p("These are mostly genuine large/small tyres (the file spans 9.5-20 to 900/65R32), so they are kept; only the "
         "physically impossible values listed above were removed.")

    md.h("Hold-out split")
    md.bullets([
        f"Grouping key: **{K.GROUP}**. All tests of a Size (repeats, design revisions, identical-spec retests) stay on "
        "one side of every split, so evaluation measures prediction for unseen tyre sizes/designs.",
        f"GroupShuffleSplit(test_size={K.HOLDOUT_FRACTION}, random_state={K.SEED}) on the {int(model_rows.sum())} "
        "modelling rows; Sizes in common between development and hold-out: 0.",
        "The hold-out rows are not used by EDA, feature engineering choices, selection, tuning or model choice.",
    ])
    md.write(OUT / "data_audit_report.md")
    dump({"raw_rows": len(raw), "clean_rows": len(df), "modelling_rows": int(model_rows.sum()),
          "excluded_rows": df.loc[~model_rows, ["source_row", "Excluded from modelling"]].to_dict("records"),
          "development_rows": int((df.partition == "development").sum()),
          "development_groups": int(df.loc[df.partition == "development", K.GROUP].nunique()),
          "holdout_rows": int((df.partition == "holdout").sum()),
          "holdout_groups": int(df.loc[df.partition == "holdout", K.GROUP].nunique()),
          "cells_changed": len(log.cells), "steps": log.steps}, OUT / "audit_summary.json")
    print(counts.to_string(index=False))


if __name__ == "__main__":
    main()
