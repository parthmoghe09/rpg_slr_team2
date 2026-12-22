"""
Stage 1: additional-parameter granularity & identifiability audit.
Outputs:
  reports/v2/additional_params_field_assessment.csv  (aggregate)
  reports/v2/01_additional_params_audit.json         (aggregate)
  reports/v2/private/additional_params_per_size.csv  (size-level detail)
No field is added to any model; the exploratory association is labelled and not used for selection.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import pandas as pd

from src.slr_v2.data import ADDITIONAL_XLSX, PRIVATE_DIR, REPORTS_DIR, load_base, sha256_file

REPORTS_DIR.mkdir(parents=True, exist_ok=True)
PRIVATE_DIR.mkdir(parents=True, exist_ok=True)

raw = pd.read_excel(ADDITIONAL_XLSX, sheet_name=None, header=None)
assert list(raw) == ["Sheet1"], f"unexpected sheets {list(raw)}"
add = pd.read_excel(ADDITIONAL_XLSX)
FIELDS = ["BASE WIDTH", "SHOULDER DROP", "TURN_UP HEIGHT", "TREAD ARC RADIUS", "PATTERN TYPE",
          "MAX_HARDNESS", "MIN_HARDNESS"]
assert list(add.columns) == ["TYRE SIZES"] + FIELDS, list(add.columns)

res = {"source_sha256": sha256_file(ADDITIONAL_XLSX), "rows": len(add), "columns": list(add.columns),
       "has_slr_target": any("SLR" in str(c).upper() or "S.L.R" in str(c).upper() for c in add.columns),
       "identifier_columns": ["TYRE SIZES"]}
add["size_key_raw"] = add["TYRE SIZES"].astype(str)
add["size_key"] = add["size_key_raw"].str.strip().str.upper()
res["keys_with_whitespace"] = int((add.size_key_raw != add.size_key_raw.str.strip()).sum())
res["dtypes"] = {c: str(add[c].dtype) for c in FIELDS}
res["missing"] = {c: int(add[c].isna().sum()) for c in FIELDS}
res["exact_duplicate_rows"] = int(add.duplicated(subset=["size_key"] + FIELDS).sum())
res["distinct_sizes"] = int(add.size_key.nunique())

# Per-size variability
per = []
for s, g in add.groupby("size_key"):
    rec = {"size_key": s, "n_records": len(g)}
    for f in FIELDS:
        rec[f"{f}__n_distinct"] = int(g[f].nunique())
        if pd.api.types.is_numeric_dtype(g[f]) and len(g) > 1:
            rec[f"{f}__range"] = float(g[f].max() - g[f].min())
    per.append(rec)
per = pd.DataFrame(per)
multi = per[per.n_records > 1]
res["sizes_with_multiple_records"] = int(len(multi))
res["sizes_with_conflicting_records"] = int((multi[[f"{f}__n_distinct" for f in FIELDS]].max(axis=1) > 1).sum())

# Can any attribute separate conflicting records? (identical PATTERN TYPE => no categorical key)
sep = {}
for s, g in add[add.size_key.isin(multi["size_key"])].groupby("size_key"):
    sep[s] = {f: bool(g[f].nunique() == len(g)) for f in FIELDS}
res["pattern_type_separates_conflicts"] = int(sum(v["PATTERN TYPE"] for v in sep.values()))
res["note_separation"] = ("A field 'separates' records only in the trivial sense that its values differ; "
                          "no column is an identifier (no tyre code / spec id / pattern code), so no "
                          "defensible variant key exists.")

# Mapping to the main dataset
base = load_base()
main_sizes = set(base.tyre_size.str.strip().str.upper())
spec_per_size = base.groupby("tyre_size")[["outer_dia_(mm)", "section_width_(mm)", "tread_width_(mm)"]].nunique().max(axis=1)
res["main_specs_per_size_max"] = int(spec_per_size.max())
per["in_main"] = per["size_key"].isin(main_sizes)
per["conflicting"] = per["size_key"].isin(multi[(multi[[f"{f}__n_distinct" for f in FIELDS]].max(axis=1) > 1)]["size_key"])
per["mapping_status"] = np.where(~per.in_main, "unmatched",
                                 np.where(per.conflicting, "ambiguous (1:many)", "unique 1:1"))
res["mapping"] = per.mapping_status.value_counts().to_dict()
uniq = per[per.mapping_status == "unique 1:1"]["size_key"].tolist()
amb = per[per.mapping_status == "ambiguous (1:many)"]["size_key"].tolist()
rows_by_size = base.groupby(base.tyre_size.str.upper()).size()
res["coverage"] = {
    "main_groups": int(base.tyre_size.nunique()),
    "groups_unique_match": len(uniq), "groups_ambiguous": len(amb),
    "rows_unique_match": int(rows_by_size.reindex(uniq).sum()),
    "rows_ambiguous": int(rows_by_size.reindex(amb).sum()),
    "main_rows": int(len(base)),
}
res["coverage"]["pct_groups_any_match"] = round(100 * (len(uniq) + len(amb)) / res["coverage"]["main_groups"], 1)
res["coverage"]["pct_groups_unique"] = round(100 * len(uniq) / res["coverage"]["main_groups"], 1)

# EXPLORATORY association (uniquely matched sizes only). Assumption: BASE WIDTH and TREAD ARC RADIUS
# are geometric design quantities in mm comparable to section width / OD. Not used for any decision.
spec = base.groupby(base.tyre_size.str.upper())[["section_width_(mm)", "outer_dia_(mm)", "tread_width_(mm)"]].first()
ex = add[add.size_key.isin(uniq)].set_index("size_key").join(spec)
expl = {"n_sizes": int(len(ex)), "label": "EXPLORATORY - n is tiny; not used for selection/deployment"}
if len(ex) >= 3:
    expl["base_width_minus_section_width_mm"] = {
        "mean": float((ex["BASE WIDTH"] - ex["section_width_(mm)"]).mean()),
        "min": float((ex["BASE WIDTH"] - ex["section_width_(mm)"]).min()),
        "max": float((ex["BASE WIDTH"] - ex["section_width_(mm)"]).max())}
    expl["corr_base_width_section_width"] = float(np.corrcoef(ex["BASE WIDTH"], ex["section_width_(mm)"])[0, 1])
    expl["corr_tread_arc_radius_od"] = float(np.corrcoef(ex["TREAD ARC RADIUS"], ex["outer_dia_(mm)"])[0, 1])
    expl["tread_arc_radius_over_od"] = {"min": float((ex["TREAD ARC RADIUS"] / ex["outer_dia_(mm)"]).min()),
                                        "max": float((ex["TREAD ARC RADIUS"] / ex["outer_dia_(mm)"]).max())}
# Within-size spread of conflicting records relative to the field's across-size spread
spread = {}
for f in [x for x in FIELDS if x != "PATTERN TYPE"]:
    within = add[add.size_key.isin(multi["size_key"])].groupby("size_key")[f].agg(lambda s: s.max() - s.min())
    spread[f] = {"median_within_size_range": float(within.median()),
                 "across_size_std": float(add.groupby("size_key")[f].mean().std())}
res["within_vs_across_spread"] = spread
res["exploratory_association"] = expl
res["values_summary"] = {f: (add[f].value_counts().to_dict() if f == "PATTERN TYPE"
                             else {"min": float(add[f].min()), "max": float(add[f].max())}) for f in FIELDS}
res["hardness_order_valid"] = bool((add.MAX_HARDNESS >= add.MIN_HARDNESS).all())

docs_evidence = ("Problem statement PDF ('4. AI-Driven prediction of SLR...') lists 'Base width', 'Shoulder drop', "
                 "'Tread radius' among tyre geometry/construction inputs available from the design database; "
                 "no project document defines TURN_UP HEIGHT, PATTERN TYPE or hardness, or their units/measurement basis.")
res["documentation_evidence"] = docs_evidence

# Redundancy inside the workbook: SHOULDER DROP vs BASE WIDTH (all 20 rows; no SLR involved)
lin = np.polyfit(add["BASE WIDTH"], add["SHOULDER DROP"], 1)
resid = add["SHOULDER DROP"] - np.polyval(lin, add["BASE WIDTH"])
res["shoulder_drop_vs_base_width"] = {
    "pearson_r": float(np.corrcoef(add["BASE WIDTH"], add["SHOULDER DROP"])[0, 1]),
    "linear_fit": [float(lin[0]), float(lin[1])], "max_abs_residual": float(resid.abs().max()),
    "interpretation": "SHOULDER DROP is an (almost exact) linear function of BASE WIDTH -> no independent information"}


def variability(f):
    d = multi[f"{f}__n_distinct"]
    return f"{int((d > 1).sum())}/{len(multi)} multi-record sizes vary"


rows = []
for f in FIELDS:
    cat = f == "PATTERN TYPE"
    if f in ("BASE WIDTH", "SHOULDER DROP", "TREAD ARC RADIUS"):
        gran = "(b) variant-specific geometry (varies within size; no variant key)"
        avail = "Likely design-time (listed as design-database input in problem statement); units not documented"
    elif f == "TURN_UP HEIGHT":
        gran = "(b)/(c) variant-specific; meaning/units undocumented (ply turn-up height assumed)"
        avail = "Plausibly design-time (construction spec); definition unconfirmed"
    elif cat:
        gran = "(a) constant within every size here (LUG except 560/60R22.5 BLOCK); class-level candidate"
        avail = "Design-time categorical; but 1 of 2 classes has a single size -> no learnable contrast"
    else:
        gran = "(b)/(c) compound property; varies within size; measurement basis (Shore A?) undocumented"
        avail = "Design-time compound spec if confirmed; not deflection-derived"
    rows.append({
        "parameter": f,
        "within_size_variability": variability(f),
        "likely_granularity": gran,
        "mapping_status": f"{len(uniq)} sizes unique, {len(amb)} ambiguous, "
                          f"{res['mapping'].get('unmatched', 0)} unmatched; "
                          f"{res['coverage']['pct_groups_any_match']}% of {res['coverage']['main_groups']} groups touched",
        "prediction_time_availability": avail,
        "leakage_risk": "None identified (not test/measurement-derived)",
        "current_decision": "EXCLUDED from training & inference schema",
        "evidence_required_for_inclusion": (
            "Definition + units; a unique spec/variant identifier present in BOTH datasets; coverage of "
            "most of the 118 groups (or new SLR tests carrying these fields); confirmation the value is "
            "known before testing"),
    })
assess = pd.DataFrame(rows)
assess.to_csv(REPORTS_DIR / "additional_params_field_assessment.csv", index=False)
per.to_csv(PRIVATE_DIR / "additional_params_per_size.csv", index=False)

res["conclusion"] = (
    "Insufficient to decide / requires a finer specification key. Rows appear to describe design "
    "variants (6 sizes carry 2 different geometries while the main data holds one spec per size), "
    "there is no variant identifier, no SLR target, and at most "
    f"{res['coverage']['pct_groups_any_match']}% of groups are touched ({res['coverage']['pct_groups_unique']}% "
    "uniquely). Only PATTERN TYPE behaves as class-level, but with a single non-LUG size it carries no "
    "usable contrast. All fields stay excluded from the production schema.")
json.dump(res, open(REPORTS_DIR / "01_additional_params_audit.json", "w"), indent=2, default=str)
print(json.dumps({k: res[k] for k in ("rows", "distinct_sizes", "sizes_with_multiple_records",
                                      "sizes_with_conflicting_records", "mapping", "coverage",
                                      "exploratory_association", "within_vs_across_spread",
                                      "hardness_order_valid", "keys_with_whitespace", "conclusion")}, indent=1, default=str))
