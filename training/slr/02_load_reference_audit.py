"""
Stage 2: load-reference semantics audit and FREEZE of the campaign-aware QA rule.
Uses force_kgf / load_percent / pressure_psi / size / raw-row order only. SLR is never read here.
Writes reports/v2/qa_rule.json (frozen rule + hash + counts) and private row-level flags.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import pandas as pd

from src.slr_v2.data import (GROUP, PRIVATE_DIR, QA_MIN_LOAD_LEVELS, QA_REL_TOL, QA_RULE_PATH,
                             REPORTS_DIR, compute_load_qa, load_base, sha256_json)

REPORTS_DIR.mkdir(parents=True, exist_ok=True)
PRIVATE_DIR.mkdir(parents=True, exist_ok=True)

df = load_base().drop(columns=["slr_mm"])  # target deliberately removed from this stage
qa = compute_load_qa(df)
d = pd.concat([df, qa], axis=1)
d["implied_ref"] = d.force_kgf / d.load_percent * 100

# --- semantics -------------------------------------------------------------------------------
size_reg = d.groupby(GROUP).qa_n_campaigns_in_size.first()
# pressure dependence: within a size, does the set of legitimate references used change with pressure?
press_dep = 0
for s, g in d[~d.qa_load_inconsistent].groupby(GROUP):
    per_p = g.groupby("pressure_psi").qa_campaign_ref.agg(lambda x: tuple(sorted(set(x))))
    if per_p.nunique() > 1:
        press_dep += 1
# dominant regime per size, and ratio of flagged rows to it
dom = (d[~d.qa_load_inconsistent].groupby([GROUP, "qa_campaign_ref"]).size()
       .reset_index().sort_values(0).groupby(GROUP).tail(1).set_index(GROUP).qa_campaign_ref)
flag = d[d.qa_load_inconsistent].copy()
flag["ratio_to_dominant"] = flag.implied_ref / flag[GROUP].map(dom)
ratio_counts = flag.ratio_to_dominant.round(2).value_counts().head(10)
# contiguity in the raw sheet: are flagged rows inside the size's sweep block?
inside = 0
for _, r in flag.iterrows():
    rr = d[d[GROUP] == r[GROUP]].raw_row
    inside += int(rr.min() <= r.raw_row <= rr.max())
# condition-cell ambiguity left after flagging (legitimate multi-campaign cells)
k = [GROUP, "load_percent", "pressure_psi"]
ok = d[~d.qa_load_inconsistent]
cell_refs = ok.groupby(k).qa_campaign_ref.transform("nunique")

rule = {
    "name": "campaign_aware_load_reference_v1",
    "inputs": ["tyre_size", "force_kgf", "load_percent"],
    "uses_slr": False,
    "definition": (
        "implied_ref = force_kgf / load_percent * 100. Within each tyre_size, sort unique implied_ref values "
        f"and cluster consecutive values within relative tolerance {QA_REL_TOL}. A cluster is a legitimate "
        f"campaign regime if it occurs at >= {QA_MIN_LOAD_LEVELS} distinct load_percent levels (supported by a "
        "load sweep). qa_load_inconsistent = row's implied_ref matches (within tolerance) no legitimate regime "
        "of its size."),
    "rel_tol": QA_REL_TOL,
    "min_load_levels": QA_MIN_LOAD_LEVELS,
    "role": "offline QA only - never a predictor; qa_* columns are blocked by assert_no_forbidden",
}
rule["rule_sha256"] = sha256_json({k: rule[k] for k in ("name", "definition", "rel_tol", "min_load_levels")})
rule["counts"] = {
    "rows": int(len(d)),
    "flagged_rows": int(d.qa_load_inconsistent.sum()),
    "flagged_pct": round(100 * d.qa_load_inconsistent.mean(), 2),
    "sizes_with_flagged_rows": int(flag[GROUP].nunique()),
    "flagged_load_percent_values": flag.load_percent.value_counts().to_dict(),
    "flagged_ratio_to_dominant_ref_top": {str(k_): int(v) for k_, v in ratio_counts.items()},
    "flagged_rows_inside_size_sweep_block": int(inside),
    "sizes_total": int(d[GROUP].nunique()),
    "sizes_single_regime": int((size_reg == 1).sum()),
    "sizes_multi_regime": int((size_reg > 1).sum()),
    "sizes_with_pressure_dependent_regime_use": int(press_dep),
    "unflagged_rows_in_cells_with_multiple_regimes": int((cell_refs > 1).sum()),
}
rule["semantics_findings"] = [
    "load_percent is relative to a campaign-specific reference load; 41+ sizes were tested under more than one "
    "reference (e.g. 6150/6300/7500 kgf), so identical (size, load%, pressure) can mean different applied loads.",
    "Some sizes use different references at different pressures (load-inflation style), counted above.",
    "All flagged rows are labelled load%=100 and most carry a force equal to ~30% of the dominant reference "
    "(e.g. 771 kgf vs 2570 kgf): consistent with a low-load point mislabelled as 100%. Not corrected - only flagged.",
    "Residual ambiguity from legitimate multi-campaign cells is NOT removed by this flag.",
]
json.dump(rule, open(QA_RULE_PATH, "w"), indent=2)
d[["raw_row", GROUP, "load_percent", "pressure_psi", "qa_load_inconsistent", "qa_campaign_ref",
   "qa_n_campaigns_in_size", "qa_campaign_id"]].to_csv(PRIVATE_DIR / "qa_flags.csv", index=False)
print(json.dumps(rule["counts"], indent=1))
print("rule sha256:", rule["rule_sha256"])
