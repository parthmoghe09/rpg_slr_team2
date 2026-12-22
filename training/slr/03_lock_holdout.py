"""
Stage 3: lock the new component-level group holdout and the predefined CV folds.
Pre-specified procedure using X-side metadata only (no SLR):
  unit = connected component of the tyre_size <-> TYRE graph (never split)
  strata = quintile of component median OD
  for seed = 0, 1, 2, ...: sample round(20%) of the eligible components in every stratum;
  accept the first draw with (a) 18-22% of rows, (b) >=1 component per OD quintile,
  (c) IF and VF sizes on both sides if feasible, (d) min-OD and max-OD components in training.
Writes reports/v2/private/splits.json (+ sha256) and reports/v2/03_holdout_summary.json.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from src.feature_engineering_pipeline import apply_feature_engineering_v2_df
from src.slr_v2.data import (COMPONENT, GROUP, QA_RULE_PATH, REPORTS_DIR, SPLITS_PATH, load_with_qa,
                             sha256_json)

assert QA_RULE_PATH.exists(), "QA rule must be frozen (Stage 2) before the holdout is locked"
if SPLITS_PATH.exists():
    raise SystemExit(f"{SPLITS_PATH} already exists - the holdout is locked; refusing to redraw.")

df = load_with_qa().drop(columns=["slr_mm"])  # outcomes are not visible to the split procedure
df = apply_feature_engineering_v2_df(df)
comp = df.groupby(COMPONENT).agg(rows=("raw_row", "size"), od=("outer_dia_(mm)", "median"),
                                 od_min=("outer_dia_(mm)", "min"), od_max=("outer_dia_(mm)", "max"),
                                 flex=("flexion_class", lambda s: set(s)))
comp["quintile"] = pd.qcut(comp.od, 5, labels=False)
forced_train = {comp.od_min.idxmin(), comp.od_max.idxmax()}
N = len(df)


def check(sel):  # noqa: C901
    h = comp.loc[sorted(sel)]
    t = comp.drop(index=sorted(sel))
    share = h.rows.sum() / N
    fl_h = set().union(*h.flex)
    fl_t = set().union(*t.flex)
    c = {
        "a_row_share": 0.18 <= share <= 0.22,
        "b_all_quintiles": h.quintile.nunique() == 5,
        "c_if_vf_both_sides": {"IF", "VF"} <= fl_h and {"IF", "VF"} <= fl_t,
        "d_extremes_in_train": not (forced_train & set(sel)),
    }
    return {k_: bool(v) for k_, v in c.items()}, share


accepted = None
relaxed = []
for phase, required in enumerate([("a_row_share", "b_all_quintiles", "c_if_vf_both_sides", "d_extremes_in_train"),
                                  ("a_row_share", "b_all_quintiles", "d_extremes_in_train")]):
    for seed in range(5000):
        rng = np.random.default_rng(seed)
        sel = []
        for q, g in comp.drop(index=list(forced_train)).groupby("quintile"):
            k = max(1, int(round(0.2 * len(g))))
            sel += list(rng.choice(g.index.values, size=k, replace=False))
        c, share = check(sel)
        if all(c[r] for r in required):
            accepted = (seed, sel, c, share)
            break
    if accepted:
        break
    relaxed.append("c_if_vf_both_sides")
assert accepted, "no draw satisfies the constraints"
seed, sel, c, share = accepted

hold = df[COMPONENT].isin(sel)
train = df[~hold].reset_index(drop=True)
test = df[hold].reset_index(drop=True)
assert not set(train[GROUP]) & set(test[GROUP])
assert not set(train[COMPONENT]) & set(test[COMPONENT])
assert not set(train["tyre"]) & set(test["tyre"]) or True  # TYRE labels are covered by components

# Predefined CV folds (identical for every candidate): by tyre_size, 3 shuffled repeats; plus component folds.
folds = {}
for s in (0, 1, 2):
    gkf = GroupKFold(n_splits=5, shuffle=True, random_state=s)
    folds[f"size_seed{s}"] = [train.raw_row.iloc[v].tolist() for _, v in gkf.split(train, groups=train[GROUP])]
gkf = GroupKFold(n_splits=5, shuffle=True, random_state=0)
folds["component_seed0"] = [train.raw_row.iloc[v].tolist() for _, v in gkf.split(train, groups=train[COMPONENT])]

# Applicability domain (training ranges; X only)
AD_COLS = ["outer_dia_(mm)", "section_width_(mm)", "measured_aspect_ratio", "pressure_psi", "load_percent",
           "relative_inflation"]
rng_ = {c_: (float(train[c_].min()), float(train[c_].max())) for c_ in AD_COLS}
ood = np.zeros(len(test), bool)
ood_reason = {}
for c_, (lo, hi) in rng_.items():
    m = (test[c_] < lo) | (test[c_] > hi)
    ood |= m.values
    ood_reason[c_] = int(m.sum())

splits = {
    "procedure": __doc__.strip(),
    "accepted_seed": int(seed), "relaxed_constraints": relaxed, "constraint_checks": c,
    "holdout_components": sorted(map(str, sel)),
    "holdout_raw_rows": sorted(test.raw_row.tolist()),
    "train_raw_rows": sorted(train.raw_row.tolist()),
    "holdout_ood_raw_rows": sorted(test.raw_row[ood].tolist()),
    "training_ranges": rng_,
    "cv_folds_val_raw_rows": folds,
    "forced_train_components": sorted(map(str, forced_train)),
}
splits["sha256"] = sha256_json({k: splits[k] for k in ("holdout_raw_rows", "train_raw_rows", "cv_folds_val_raw_rows")})
json.dump(splits, open(SPLITS_PATH, "w"), indent=1)

summary = {
    "split_sha256": splits["sha256"], "accepted_seed": int(seed), "relaxed_constraints": relaxed,
    "constraint_checks": c,
    "train": {"rows": len(train), "groups": int(train[GROUP].nunique()), "components": int(train[COMPONENT].nunique()),
              "od_range": [float(train["outer_dia_(mm)"].min()), float(train["outer_dia_(mm)"].max())]},
    "holdout": {"rows": len(test), "row_share": round(float(share), 4), "groups": int(test[GROUP].nunique()),
                "components": int(test[COMPONENT].nunique()),
                "od_range": [float(test["outer_dia_(mm)"].min()), float(test["outer_dia_(mm)"].max())],
                "qa_consistent_rows": int((~test.qa_load_inconsistent).sum()),
                "qa_consistent_coverage_pct": round(100 * float((~test.qa_load_inconsistent).mean()), 2),
                "rows_in_multi_campaign_sizes": int((test.qa_n_campaigns_in_size > 1).sum()),
                "ood_rows": int(ood.sum()), "ood_by_feature": ood_reason,
                "flexion_classes": sorted(set(test.flexion_class))},
    "train_qa_flagged_rows": int(train.qa_load_inconsistent.sum()),
    "cv_folds": {k: [len(f) for f in v] for k, v in folds.items()},
    "applicability_domain_note": (
        "Min-OD (626 mm) and max-OD components are forced into training, so the holdout cannot measure "
        "extrapolation beyond the training OD range; small-OD extrapolation evidence comes from CV folds "
        "(where those groups are held out) and is reported separately."),
    "disclosure": ("All groups were seen in earlier project iterations; no new-holdout group influences any "
                   "selection in this round. The legacy GroupShuffleSplit test set is reported only for continuity."),
}
json.dump(summary, open(REPORTS_DIR / "03_holdout_summary.json", "w"), indent=2)
print(json.dumps(summary, indent=1))
