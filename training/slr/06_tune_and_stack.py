"""
Stage 6: group-safe nested tuning of the top-3 Stage-5 candidates, OOF stacking, and the
pre-specified finalist selection. Holdout never loaded.

Nested tuning: for every outer fold (3 fold sets x 5), RandomizedSearchCV with an inner
GroupKFold(3, by tyre_size) runs on the outer-training part only; the outer-validation fold is
scored once with the inner-best params. Per-fold best params are stored and reused by stacking.
Stacking: inside each outer-training part, base models (with that fold's tuned params) produce
inner-GroupKFold OOF predictions; a non-negative linear meta-learner is fitted on them; bases are
refitted on the whole outer-training part; the outer fold is scored once.
Final hyper-parameters for each candidate: the same RandomizedSearchCV on the full v2 training split.

Selection rule (fixed before running): lowest repeated-CV MAPE; candidates whose paired fold
difference to the best is within 1 SD of that paired difference are 'tied'; among tied candidates
pick the simplest (single untuned < single tuned < stack), tie-break by lower fold-SD.
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import pandas as pd
from scipy.stats import loguniform, randint, uniform
from sklearn.base import clone
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GridSearchCV, GroupKFold, ParameterSampler

from src.slr_v2.cv import SIZE_FOLDS, load_split
from src.slr_v2.data import GROUP, PRIVATE_DIR, REPORTS_DIR, TARGET
from src.slr_v2.evaluation import metrics, paired_delta
from src.slr_v2.features import feature_columns, model_input_columns
from src.slr_v2.models import SCALED_MODELS, build_model

N_ITER = 30
INNER = 3
STATE = PRIVATE_DIR / "06_state.json"

SPACES = {
    "rf": {"n_estimators": randint(200, 800), "max_depth": [None, 12, 18, 25],
           "min_samples_leaf": randint(1, 9), "max_features": uniform(0.3, 0.7)},
    "et": {"n_estimators": randint(200, 800), "max_depth": [None, 12, 18, 25],
           "min_samples_leaf": randint(1, 9), "max_features": uniform(0.3, 0.7)},
    "xgb": {"n_estimators": randint(300, 1500), "max_depth": randint(2, 8), "learning_rate": loguniform(0.01, 0.1),
            "subsample": uniform(0.6, 0.4), "colsample_bytree": uniform(0.5, 0.5),
            "min_child_weight": randint(1, 11), "reg_lambda": loguniform(0.1, 10)},
    "cat": {"iterations": randint(400, 1500), "depth": randint(3, 9), "learning_rate": loguniform(0.01, 0.15),
            "l2_leaf_reg": loguniform(1, 20)},
    "cat_mape": {"iterations": randint(400, 1500), "depth": randint(3, 9), "learning_rate": loguniform(0.01, 0.15),
                 "l2_leaf_reg": loguniform(1, 20)},
    "hgb": {"max_iter": randint(200, 1000), "learning_rate": loguniform(0.01, 0.15),
            "max_leaf_nodes": randint(7, 64), "min_samples_leaf": randint(5, 41), "l2_regularization": loguniform(1e-3, 10)},
    "lgbm": {"n_estimators": randint(300, 1500), "learning_rate": loguniform(0.01, 0.1), "num_leaves": randint(7, 64),
             "min_child_samples": randint(5, 41), "subsample": uniform(0.6, 0.4), "colsample_bytree": uniform(0.5, 0.5),
             "reg_lambda": loguniform(1e-3, 10)},
    "svr": {"C": loguniform(0.1, 300), "epsilon": loguniform(1e-3, 0.2), "gamma": loguniform(1e-3, 1)},
    "ridge_spline": {"alpha": loguniform(1e-3, 100)},
    "knn": {"n_neighbors": randint(3, 40)},
}
COMPLEXITY = {"single": 0, "tuned": 1, "stack": 2}


def prefix(model):
    if model == "ridge_spline":
        return "estimator__regressor__regressor__ridge__"
    return "estimator__regressor__regressor__" if model in SCALED_MODELS else "estimator__regressor__"


def search(model, fs, target, X, y, groups, seed):
    num, cat = feature_columns(fs)
    est = build_model(model, num, cat, target=target)
    space = {prefix(model) + k: v for k, v in SPACES[model].items()}
    # Random search: N_ITER candidates pre-sampled and cast to native Python types (CatBoost rejects
    # numpy scalars on clone), then evaluated exhaustively -> equivalent to RandomizedSearchCV.
    cands = [{k: [v.item() if hasattr(v, "item") else v] for k, v in p.items()}
             for p in ParameterSampler(space, n_iter=N_ITER, random_state=seed)]
    rs = GridSearchCV(est, cands, scoring="neg_mean_absolute_percentage_error",
                      cv=GroupKFold(n_splits=INNER, shuffle=True, random_state=seed), n_jobs=6, refit=True)
    rs.fit(X, y, groups=groups)
    best = {k.replace(prefix(model), ""): (v.item() if hasattr(v, "item") else v) for k, v in rs.best_params_.items()}
    return rs.best_estimator_, best, float(-rs.best_score_)


def main():
    S5 = pd.read_csv(REPORTS_DIR / "05_model_matrix.csv")
    S5 = S5[S5.model != "rf_baseline"].sort_values("mape_mean")
    top = S5.head(3)[["config", "model", "fs", "target"]].to_dict("records")
    print("Top-3 for nested tuning:", [t["config"] for t in top], flush=True)

    train, folds = load_split()
    y = train[TARGET].to_numpy(float)
    flag = train["qa_load_inconsistent"].to_numpy(bool)
    g = train[GROUP].to_numpy()
    state = json.load(open(STATE)) if STATE.exists() else {"nested": {}, "final": {}, "stack": None}

    def save():
        json.dump(state, open(STATE, "w"), indent=1, default=str)

    # ---- nested tuning ----
    for t in top:
        key = f"T|{t['model']}|{t['fs']}|{t['target']}"
        if key in state["nested"]:
            continue
        num, cat = feature_columns(t["fs"])
        cols = model_input_columns(num, cat)
        recs, t0 = [], time.time()
        for fname in SIZE_FOLDS:
            for k, (tr, va) in enumerate(folds[fname]):
                est, best, inner = search(t["model"], t["fs"], t["target"], train.iloc[tr][cols], y[tr], g[tr], seed=k)
                p = est.predict(train.iloc[va][cols])
                m = metrics(y[va], p)
                recs.append({"fold_set": fname, "fold": k, **m, "mape_consistent": metrics(y[va][~flag[va]], p[~flag[va]])["mape"],
                             "inner_mape": inner, "params": best})
                print(f"  {key} {fname}/{k}: outer {m['mape']:.3f} inner {inner:.3f}", flush=True)
        state["nested"][key] = {"base": t, "records": recs, "seconds": time.time() - t0}
        save()

    # ---- final hyper-parameters on the full training split (5-fold inner GroupKFold) ----
    for key, v in state["nested"].items():
        if key in state["final"]:
            continue
        t = v["base"]
        num, cat = feature_columns(t["fs"])
        cols = model_input_columns(num, cat)
        _, best, inner = search(t["model"], t["fs"], t["target"], train[cols], y, g, seed=0)
        state["final"][key] = {"params": best, "inner_cv_mape": inner}
        save()
        print(f"  final params {key}: {best} (inner {inner:.3f})", flush=True)

    # ---- OOF stacking with per-outer-fold tuned params ----
    if state["stack"] is None:
        keys = list(state["nested"])
        recs = []
        for fname in SIZE_FOLDS:
            for k, (tr, va) in enumerate(folds[fname]):
                bases = []
                for key in keys:
                    t = state["nested"][key]["base"]
                    prm = next(r["params"] for r in state["nested"][key]["records"] if r["fold_set"] == fname and r["fold"] == k)
                    num, cat = feature_columns(t["fs"])
                    bases.append((build_model(t["model"], num, cat, target=t["target"], params=prm),
                                  model_input_columns(num, cat)))
                # inner OOF on the outer-training part only
                Z = np.zeros((len(tr), len(bases)))
                for a, b in GroupKFold(n_splits=INNER, shuffle=True, random_state=k).split(tr, groups=g[tr]):
                    for j, (est, cols) in enumerate(bases):
                        Z[b, j] = clone(est).fit(train.iloc[tr[a]][cols], y[tr[a]]).predict(train.iloc[tr[b]][cols])
                meta = LinearRegression(positive=True).fit(Z, y[tr])
                Zv = np.column_stack([clone(est).fit(train.iloc[tr][cols], y[tr]).predict(train.iloc[va][cols])
                                      for est, cols in bases])
                p = meta.predict(Zv)
                m = metrics(y[va], p)
                recs.append({"fold_set": fname, "fold": k, **m,
                             "mape_consistent": metrics(y[va][~flag[va]], p[~flag[va]])["mape"],
                             "meta_coef": meta.coef_.tolist(), "meta_intercept": float(meta.intercept_)})
                print(f"  STACK {fname}/{k}: {m['mape']:.3f} w={np.round(meta.coef_, 3)}", flush=True)
        state["stack"] = {"bases": keys, "records": recs}
        save()

    # ---- assemble comparison & apply the pre-specified selection rule ----
    fm = pd.read_csv(REPORTS_DIR / "05_fold_mapes.csv")
    rows, fold_mapes = [], {}

    def add(name, kind, recs_df, desc):
        recs_df = recs_df.sort_values(["fold_set", "fold"])
        fold_mapes[name] = recs_df.mape.values
        rows.append({"candidate": name, "kind": kind, "desc": desc, "mape_mean": recs_df.mape.mean(),
                     "mape_std": recs_df.mape.std(ddof=1), "mae_mean": recs_df.mae.mean() if "mae" in recs_df else np.nan,
                     "rmse_mean": recs_df.rmse.mean() if "rmse" in recs_df else np.nan,
                     "r2_mean": recs_df.r2.mean() if "r2" in recs_df else np.nan,
                     "mape_consistent_mean": recs_df.mape_consistent.mean()})

    s5full = pd.read_csv(REPORTS_DIR / "05_model_matrix.csv")
    for t in top:
        add(t["config"], "single", fm[fm.config == t["config"]], "untuned (fixed defaults)")
    for key, v in state["nested"].items():
        add(key, "tuned", pd.DataFrame(v["records"]), "nested-tuned")
    add("STACK|" + "+".join(state["stack"]["bases"]), "stack", pd.DataFrame(state["stack"]["records"]), "OOF stacking")
    ref = fm[fm.config == "S|rf_baseline|F0|T0"].sort_values(["fold_set", "fold"]).mape.values
    comp = pd.DataFrame(rows)
    # fill MAE/RMSE/R2 for untuned singles from Stage 5 summary
    for i, r in comp.iterrows():
        if r.kind == "single":
            s = s5full[s5full.config == r.candidate].iloc[0]
            comp.loc[i, ["mae_mean", "rmse_mean", "r2_mean"]] = [s.mae_mean, s.rmse_mean, s.r2_mean]
    comp["vs_baseline"] = [paired_delta(fold_mapes[c], ref)["delta_mean"] for c in comp.candidate]
    best = comp.sort_values("mape_mean").iloc[0]
    tied = []
    for _, r in comp.iterrows():
        d = paired_delta(fold_mapes[r.candidate], fold_mapes[best.candidate])
        r_tied = r.candidate == best.candidate or d["delta_mean"] <= d["delta_std"]
        tied.append(r_tied)
    comp["tied_with_best"] = tied
    comp["complexity"] = comp.kind.map(COMPLEXITY)
    finalist = comp[comp.tied_with_best].sort_values(["complexity", "mape_std"]).iloc[0]
    comp["selected"] = comp.candidate == finalist.candidate
    comp.sort_values("mape_mean").to_csv(REPORTS_DIR / "06_candidates.csv", index=False)
    sel = {"finalist": finalist.candidate, "kind": finalist.kind,
           "rule": __doc__.split("Selection rule")[1].strip(),
           "best_by_mean": best.candidate}
    if finalist.kind == "single":
        t = next(x for x in top if x["config"] == finalist.candidate)
        sel.update(model=t["model"], fs=t["fs"], target=t["target"], params={})
    elif finalist.kind == "tuned":
        t = state["nested"][finalist.candidate]["base"]
        sel.update(model=t["model"], fs=t["fs"], target=t["target"], params=state["final"][finalist.candidate]["params"])
    else:
        sel.update(bases=[{**state["nested"][k]["base"], "params": state["final"][k]["params"]} for k in state["stack"]["bases"]])
    json.dump(sel, open(REPORTS_DIR / "06_selection.json", "w"), indent=2, default=str)
    print(comp.sort_values("mape_mean").to_string(index=False))
    print("FINALIST:", json.dumps(sel, default=str))


if __name__ == "__main__":
    main()
