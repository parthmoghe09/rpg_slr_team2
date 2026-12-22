"""
Stage 7: error-source decomposition on the v2 TRAINING split (before the holdout is opened).

Kept as separate, labelled quantities - not a single 'noise floor':
  1. measurement repeatability   : dispersion inside pure-repeat cells (same size, load%, pressure, campaign)
  2. load-reference ambiguity    : dispersion inside cells mixing campaigns / flagged rows, and finalist
                                   CV error by row category (same model, same folds)
  3. generalisation              : finalist group-CV error vs a LEAKY row-level KFold diagnostic on the same
                                   rows; error vs OD distance to the nearest training group; small-OD extrapolation
Caveat: full-vs-filtered differences also reflect a change of evaluated population and difficulty.
Note: the finalist here uses its final hyper-parameters (tuned on the whole training split), so its CV
numbers in this stage are mildly optimistic and are used only for relative decomposition.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

from src.slr_v2.cv import SIZE_FOLDS, cv_predict_selection, load_split
from src.slr_v2.data import GROUP, PRIVATE_DIR, REPORTS_DIR, TARGET
from src.slr_v2.evaluation import metrics

sel = json.load(open(REPORTS_DIR / "06_selection.json"))
train, folds = load_split()
y = train[TARGET].to_numpy(float)
flag = train.qa_load_inconsistent.to_numpy(bool)
out = {"finalist": sel["finalist"], "caveat": __doc__.split("Caveat:")[1].strip()}


def cell_dispersion(d, keys):
    med = d.groupby(keys)[TARGET].transform("median")
    cnt = d.groupby(keys)[TARGET].transform("count")
    ape = (d[TARGET] - med).abs() / d[TARGET] * 100
    return ape[cnt > 1], int((cnt > 1).sum())


# 1. repeatability: same size, load%, pressure AND same campaign reference (unflagged rows)
ok = train[~train.qa_load_inconsistent]
rep, n_rep = cell_dispersion(ok, [GROUP, "load_percent", "pressure_psi", "qa_campaign_ref"])
out["repeatability"] = {"rows": n_rep, "mape_vs_cell_median": float(rep.mean()),
                        "definition": "rows sharing size, load%, pressure and campaign reference"}
# 2. ambiguity: same size, load%, pressure but >1 campaign reference among unflagged rows
k = [GROUP, "load_percent", "pressure_psi"]
nref = ok.groupby(k).qa_campaign_ref.transform("nunique")
amb, n_amb = cell_dispersion(ok[nref > 1], k)
out["multi_campaign_cells"] = {"rows": n_amb, "mape_vs_cell_median": float(amb.mean())}
allc, _ = cell_dispersion(train, k)
fl = train.assign(f=flag)
cells_with_flag = fl.groupby(k).f.transform("any")
fd, n_fd = cell_dispersion(train[cells_with_flag.values], k)
out["cells_containing_flagged_rows"] = {"rows": n_fd, "mape_vs_cell_median": float(fd.mean())}

# finalist OOF on the predefined folds (all-rows training)
oof, recs = cv_predict_selection(sel, train, folds)
P = np.column_stack([oof[f] for f in SIZE_FOLDS])
ape = np.abs(P - y[:, None]) / y[:, None] * 100  # rows x fold-sets
ape_m = ape.mean(axis=1)
multi_cell = train.groupby(k).qa_campaign_ref.transform("nunique").to_numpy() > 1
cats = {
    "all": np.ones(len(y), bool),
    "flagged_load_inconsistent": flag,
    "unflagged_in_multi_campaign_cell": ~flag & multi_cell,
    "unflagged_single_campaign_cell": ~flag & ~multi_cell,
    "size_has_multiple_campaigns": train.qa_n_campaigns_in_size.to_numpy() > 1,
    "size_single_campaign": train.qa_n_campaigns_in_size.to_numpy() <= 1,
}
out["finalist_group_cv_by_category"] = {c: {"rows": int(m.sum()), "mape": float(ape_m[m].mean())} for c, m in cats.items()}
out["finalist_group_cv_fold_mape"] = {"mean": float(np.mean([r["mape"] for r in recs])),
                                      "std": float(np.std([r["mape"] for r in recs], ddof=1))}

# QA training variant for the finalist (same folds; validation rows untouched). The deployable training
# variant is fixed HERE (pre-holdout): lower CV MAPE on ALL validation rows wins; ties (<0.01 pp) -> all rows.
oof_q, recs_q = cv_predict_selection(sel, train, folds, qa_filter_train=True)
cv_all = float(np.mean([r["mape"] for r in recs]))
cv_q = float(np.mean([r["mape"] for r in recs_q]))
d = np.array([r["mape"] for r in recs_q]) - np.array([r["mape"] for r in recs])
out["qa_training_variant_cv"] = {
    "all_rows": {"mape": cv_all, "mape_consistent": float(np.mean([r["mape_consistent"] for r in recs]))},
    "qa_filtered": {"mape": cv_q, "mape_consistent": float(np.mean([r["mape_consistent"] for r in recs_q]))},
    "paired_delta_filtered_minus_all": {"mean": float(d.mean()), "std": float(d.std(ddof=1))},
    "selected_training_variant": "qa_filtered" if cv_q < cv_all - 0.01 else "all_rows",
}

# 3a. leaky row-level KFold diagnostic (groups seen in training)
row_folds = {"row_seed0": [(a, b) for a, b in KFold(5, shuffle=True, random_state=0).split(train)]}
oof_row, recs_row = cv_predict_selection(sel, train, row_folds, fold_names=("row_seed0",))
out["leaky_row_kfold_diagnostic"] = {
    "mape": float(np.mean(np.abs(oof_row["row_seed0"] - y) / y) * 100),
    "label": "LEAKY diagnostic (same tyre sizes in train and validation) - not a performance estimate"}
out["generalisation_gap_pp"] = out["finalist_group_cv_by_category"]["all"]["mape"] - out["leaky_row_kfold_diagnostic"]["mape"]

# 3b. error vs OD distance to the nearest training group (per fold) and small-OD extrapolation
dist = np.full((len(y), len(SIZE_FOLDS)), np.nan)
ood = np.zeros((len(y), len(SIZE_FOLDS)), bool)
od = train["outer_dia_(mm)"].to_numpy()
for j, f in enumerate(SIZE_FOLDS):
    for tr, va in folds[f]:
        tr_od = np.unique(od[tr])
        dist[va, j] = np.abs(od[va][:, None] - tr_od[None, :]).min(axis=1)
        ood[va, j] = (od[va] < tr_od.min()) | (od[va] > tr_od.max())
bins = pd.cut(dist.ravel(), [-0.1, 5, 15, 30, 60, 1e9], labels=["<=5", "5-15", "15-30", "30-60", ">60"])
by_dist = pd.Series(ape.ravel()).groupby(bins, observed=False).agg(["mean", "count"])
out["error_vs_od_distance_mm"] = {str(i): {"mape": float(r["mean"]), "n": int(r["count"])} for i, r in by_dist.iterrows()}
out["cv_od_extrapolation"] = {"rows_x_folds_ood": int(ood.sum()),
                              "mape_ood": float(ape[ood].mean()) if ood.any() else None,
                              "mape_in_range": float(ape[~ood].mean())}
gm = pd.DataFrame({"g": train[GROUP], "od": od, "ape": ape_m}).groupby("g").agg(od=("od", "first"), mape=("ape", "mean"))
small = gm[gm.od < 748]
out["small_od_groups_cv"] = {"n_groups": int(len(small)), "mape_mean": float(small.mape.mean()) if len(small) else None,
                             "note": "groups below the next-smallest OD; evidence for small-OD extrapolation"}
gm.sort_values("mape", ascending=False).to_csv(PRIVATE_DIR / "07_group_cv_errors.csv")
json.dump(out, open(REPORTS_DIR / "07_error_decomposition.json", "w"), indent=2)
print(json.dumps(out, indent=1))
