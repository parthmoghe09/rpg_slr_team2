"""Loading of the locked v2 split and the predefined-fold CV runner shared by all experiments."""

import json
import time

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.model_selection import GroupKFold

from src.feature_engineering_pipeline import apply_feature_engineering_v2_df
from src.slr_v2.data import GROUP, QA_RULE_PATH, SPLITS_PATH, TARGET, load_with_qa, sha256_json
from src.slr_v2.evaluation import group_summary, metrics
from src.slr_v2.features import model_input_columns

EXPECTED_SPLIT_SHA = "afeaba4561b903e17417b5367c1d041ecab5bf00b0d53ae05497ce88cab74994"
EXPECTED_QA_SHA = "cca948eed3b0e7d58bff5fef5f7f20660b1c36a29232485a48fabd3c1df0cc76"
SIZE_FOLDS = ("size_seed0", "size_seed1", "size_seed2")


def verify_locks():
    splits = json.load(open(SPLITS_PATH))
    sha = sha256_json({k: splits[k] for k in ("holdout_raw_rows", "train_raw_rows", "cv_folds_val_raw_rows")})
    assert sha == splits["sha256"] == EXPECTED_SPLIT_SHA, "split changed after locking"
    rule = json.load(open(QA_RULE_PATH))
    assert rule["rule_sha256"] == EXPECTED_QA_SHA, "QA rule changed after freezing"
    return splits


def load_split(include_holdout=False):
    """Returns (train, folds) or (train, folds, holdout). folds: name -> [(tr_idx, va_idx), ...]."""
    splits = verify_locks()
    df = apply_feature_engineering_v2_df(load_with_qa())
    train = df[df.raw_row.isin(set(splits["train_raw_rows"]))].sort_values("raw_row").reset_index(drop=True)
    pos = {r: i for i, r in enumerate(train.raw_row)}
    folds = {}
    for name, vals in splits["cv_folds_val_raw_rows"].items():
        fl = []
        for v in vals:
            va = np.array(sorted(pos[r] for r in v))
            tr = np.setdiff1d(np.arange(len(train)), va)
            fl.append((tr, va))
        folds[name] = fl
    if not include_holdout:
        return train, folds
    hold = df[df.raw_row.isin(set(splits["holdout_raw_rows"]))].sort_values("raw_row").reset_index(drop=True)
    hold["ood"] = hold.raw_row.isin(set(splits["holdout_ood_raw_rows"]))
    assert not set(hold[GROUP]) & set(train[GROUP])
    return train, folds, hold


def run_cv(build, train, folds, num, cat, fold_names=SIZE_FOLDS, qa_filter_train=False,
           selector=None, collect=None):
    """
    build: () -> unfitted estimator (fresh per fold). All learned steps live inside it.
    qa_filter_train: drop qa_load_inconsistent rows from each training fold (validation rows untouched).
    selector: optional callable(train_fold_df) -> (num, cat) run on the training fold only.
    collect: optional callable(fitted_estimator) -> dict of per-fold diagnostics.
    Returns dict with per-fold records and OOF predictions per fold set.
    """
    y = train[TARGET].to_numpy(float)
    flag = train["qa_load_inconsistent"].to_numpy(bool)
    records, oof = [], {}
    t0 = time.time()
    for fname in fold_names:
        pred = np.full(len(train), np.nan)
        for k, (tr, va) in enumerate(folds[fname]):
            if qa_filter_train:
                tr = tr[~flag[tr]]
            n_, c_ = (num, cat) if selector is None else selector(train.iloc[tr])
            cols = model_input_columns(n_, c_)
            est = build(n_, c_).fit(train.iloc[tr][cols], y[tr])
            p = est.predict(train.iloc[va][cols])
            pred[va] = p
            rec = {"fold_set": fname, "fold": k, **metrics(y[va], p)}
            cons = ~flag[va]
            rec["mape_consistent"] = metrics(y[va][cons], p[cons])["mape"]
            rec["n_features_num"] = len(n_)
            if collect is not None:
                rec.update(collect(est))
            records.append(rec)
        oof[fname] = pred
    res = {"records": records, "oof": oof, "seconds": time.time() - t0}
    # group-wise summary on the first fold set's OOF predictions
    p0 = oof[fold_names[0]]
    res["group"] = group_summary(y, p0, train[GROUP].to_numpy())
    return res


def summarise(res):
    df = pd.DataFrame(res["records"])
    out = {}
    for m in ("mape", "mae", "rmse", "r2", "mape_consistent"):
        out[f"{m}_mean"] = float(df[m].mean())
        out[f"{m}_std"] = float(df[m].std(ddof=1))
    g = res["group"]
    out.update({"group_mape_median": g["group_mape_median"], "group_mape_p90": g["group_mape_p90"],
                "group_mape_max": g["group_mape_max"], "seconds": round(res["seconds"], 1),
                "n_fold_evals": int(len(df))})
    if "n_components" in df:
        out["n_components_mean"] = float(df["n_components"].mean())
    out["n_features_num_mean"] = float(df["n_features_num"].mean())
    return out


def cv_predict_selection(sel, train, folds, fold_names=SIZE_FOLDS, qa_filter_train=False):
    """OOF predictions for a Stage-6 selection record (supports group-aware stacking)."""
    from sklearn.base import clone
    from src.slr_v2.models import build_from_selection

    est0, cols, needs_groups = build_from_selection(sel)
    y = train[TARGET].to_numpy(float)
    flag = train["qa_load_inconsistent"].to_numpy(bool)
    out, recs = {}, []
    for fname in fold_names:
        pred = np.full(len(train), np.nan)
        for k, (tr, va) in enumerate(folds[fname]):
            if qa_filter_train:
                tr = tr[~flag[tr]]
            est = clone(est0) if not needs_groups else build_from_selection(sel)[0]
            if needs_groups:
                est.fit(train.iloc[tr][cols], y[tr], groups=train[GROUP].to_numpy()[tr])
            else:
                est.fit(train.iloc[tr][cols], y[tr])
            pred[va] = est.predict(train.iloc[va][cols])
            recs.append({"fold_set": fname, "fold": k, **metrics(y[va], pred[va]),
                         "mape_consistent": metrics(y[va][~flag[va]], pred[va][~flag[va]])["mape"]})
        out[fname] = pred
    return out, recs


def make_group_selector(build, num, cat, prune_threshold=0.95, inner_splits=3, n_repeats=3, seed=0):
    """
    Fold-safe feature selection (F4). Run on a TRAINING fold only:
      1) Spearman |rho| > threshold pruning among numeric features (priority = list order);
      2) permutation importance (MAPE on SLR) on inner GroupKFold(tyre_size) validation parts;
         keep features with mean importance > 0. Categorical columns are permuted as whole columns.
    """

    def selector(tr_df):
        nums = list(num)
        X = tr_df[nums]
        corr = X.rank().corr().abs().fillna(0)
        keep = []
        for c in nums:
            if all(corr.loc[c, k] <= prune_threshold for k in keep):
                keep.append(c)
        cand_num, cand_cat = keep, list(cat)
        cols = model_input_columns(cand_num, cand_cat)
        feats = cand_num + cand_cat
        imp = pd.Series(0.0, index=feats)
        gkf = GroupKFold(n_splits=inner_splits, shuffle=True, random_state=seed)
        y = tr_df[TARGET].to_numpy(float)
        for a, b in gkf.split(tr_df, groups=tr_df[GROUP]):
            est = build(cand_num, cand_cat).fit(tr_df.iloc[a][cols], y[a])
            r = permutation_importance(est, tr_df.iloc[b][cols], y[b], n_repeats=n_repeats,
                                       random_state=seed, scoring="neg_mean_absolute_percentage_error")
            imp += pd.Series(r.importances_mean, index=cols).reindex(feats).fillna(0)
        imp /= inner_splits
        sel_num = [c for c in cand_num if imp[c] > 0]
        sel_cat = [c for c in cand_cat if imp[c] > 0]
        if not sel_num:
            sel_num = cand_num
        return sel_num, sel_cat

    return selector
