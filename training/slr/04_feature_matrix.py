"""
Stage 4: controlled feature-set x target matrix on the v2 TRAINING split only (predefined folds).
  A) F0..F3 x T0/T1/T2 x {rf, xgb, cat, hgb}           (fixed default hyper-parameters)
  B) PCA 95/98/99% on F-best numerics (categoricals OHE, not PCA) for ridge_spline/svr/knn/rf,
     vs the same models without PCA
  C) F4: fold-safe redundancy pruning + inner-group permutation selection, for the best A config
  D) QA variants (train all rows vs train on load-consistent rows) for the top-3 A configs
The holdout is never loaded. Results are appended to reports/v2/04_feature_matrix.jsonl (resumable).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import pandas as pd

from src.slr_v2.cv import load_split, make_group_selector, run_cv, summarise
from src.slr_v2.data import PRIVATE_DIR, REPORTS_DIR
from src.slr_v2.features import feature_columns
from src.slr_v2.models import build_model

OUT = REPORTS_DIR / "04_feature_matrix.jsonl"
FOLDS_OUT = REPORTS_DIR / "04_fold_mapes.csv"
OOF_DIR = PRIVATE_DIR / "oof"
OOF_DIR.mkdir(parents=True, exist_ok=True)

train, folds = load_split()
done = {}
if OUT.exists():
    for line in open(OUT):
        r = json.loads(line)
        done[r["config"]] = r


def run(config, block, model, fs, target, pca=None, qa=False, selector_on=False, **kw):
    if config in done:
        return done[config]
    num, cat = feature_columns(fs)

    def build(n_, c_):
        return build_model(model, n_, c_, target=target, pca_variance=pca)

    collect = None
    if pca is not None:
        def collect(est):
            return {"n_components": int(est.estimator_["preprocessor"].named_transformers_["num"]["pca"].n_components_)}
    selector = make_group_selector(build, num, cat) if selector_on else None
    res = run_cv(build, train, folds, num, cat, qa_filter_train=qa, selector=selector, collect=collect)
    s = summarise(res)
    rec = {"config": config, "block": block, "model": model, "fs": fs, "target": target,
           "pca": pca, "qa_filter_train": qa, "selection": selector_on, **s}
    with open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n")
    fm = pd.DataFrame(res["records"])[["fold_set", "fold", "mape", "mape_consistent"]].assign(config=config)
    fm.to_csv(FOLDS_OUT, mode="a", header=not FOLDS_OUT.exists(), index=False)
    pd.DataFrame({"raw_row": train.raw_row, **{k: v for k, v in res["oof"].items()}}).to_csv(
        OOF_DIR / f"{config.replace('|', '_')}.csv", index=False)
    done[config] = rec
    print(f"{config:55s} MAPE {s['mape_mean']:.3f}±{s['mape_std']:.3f}  cons {s['mape_consistent_mean']:.3f}  "
          f"grpP90 {s['group_mape_p90']:.2f}  ({s['seconds']}s)", flush=True)
    return rec


# ---- A: core matrix --------------------------------------------------------------------------
for fs in ("F0", "F1", "F2", "F3"):
    for target in ("T0", "T1", "T2"):
        for model in ("rf", "xgb", "cat", "hgb"):
            run(f"A|{model}|{fs}|{target}", "A", model, fs, target)

A = pd.DataFrame([r for r in done.values() if r["block"] == "A"]).sort_values("mape_mean")
best = A.iloc[0]
best_fs = best.fs
print("\nBest A:", best.config, round(best.mape_mean, 4))

# ---- B: PCA vs native for scale-sensitive models (and RF) on the best feature set ------------
for target in ("T0", "T1", "T2"):
    for model in ("ridge_spline", "svr", "knn", "rf"):
        run(f"B|{model}|{best_fs}|{target}|native", "B", model, best_fs, target)
        for v in (0.95, 0.98, 0.99):
            run(f"B|{model}|{best_fs}|{target}|pca{int(v*100)}", "B", model, best_fs, target, pca=v)

# ---- C: fold-safe pruning + selection for the best A configuration ---------------------------
run(f"C|{best.model}|F4({best_fs})|{best.target}", "C", best.model, best_fs, best.target, selector_on=True)

# ---- D: QA training variants for the top-3 A configurations ----------------------------------
for _, r in A.head(3).iterrows():
    run(f"D|{r.model}|{r.fs}|{r.target}|qa_filtered", "D", r.model, r.fs, r.target, qa=True)

allr = pd.DataFrame(done.values())
allr.to_csv(REPORTS_DIR / "04_feature_matrix.csv", index=False)
print("\nTop 10 overall:")
print(allr.sort_values("mape_mean")[["config", "mape_mean", "mape_std", "mape_consistent_mean",
                                     "group_mape_p90", "r2_mean"]].head(10).to_string(index=False))
