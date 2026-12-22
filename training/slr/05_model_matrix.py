"""
Stage 5: model screening on the 3 best (feature set, target) pairs from Stage 4 block A
(ranked by their best model's repeated-CV MAPE), with fixed default hyper-parameters.
Also runs the Baseline-v1 RF configuration (F0/T0, baseline hyper-parameters) as the paired reference.
Holdout never loaded. Output: reports/v2/05_model_matrix.csv (+ paired deltas).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd

from src.slr_v2.cv import load_split, run_cv, summarise
from src.slr_v2.data import PRIVATE_DIR, REPORTS_DIR
from src.slr_v2.evaluation import paired_delta
from src.slr_v2.features import feature_columns
from src.slr_v2.models import build_model

OUT = REPORTS_DIR / "05_model_matrix.jsonl"
FOLDS_OUT = REPORTS_DIR / "05_fold_mapes.csv"
OOF_DIR = PRIVATE_DIR / "oof"
MODELS = ["rf", "et", "hgb", "xgb", "cat", "cat_mape", "lgbm", "ridge_spline", "svr"]

A = pd.read_csv(REPORTS_DIR / "04_feature_matrix.csv")
A = A[A.block == "A"]
pairs = (A.sort_values("mape_mean").drop_duplicates(["fs", "target"]).head(3)[["fs", "target"]]
         .itertuples(index=False, name=None))
pairs = list(pairs)
print("Screening pairs:", pairs)

train, folds = load_split()
done = {}
if OUT.exists():
    for line in open(OUT):
        r = json.loads(line)
        done[r["config"]] = r


def run(config, model, fs, target):
    if config in done:
        return
    num, cat = feature_columns(fs)
    res = run_cv(lambda n_, c_: build_model(model, n_, c_, target=target), train, folds, num, cat)
    s = summarise(res)
    rec = {"config": config, "model": model, "fs": fs, "target": target, **s}
    with open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n")
    pd.DataFrame(res["records"])[["fold_set", "fold", "mape", "mape_consistent"]].assign(config=config).to_csv(
        FOLDS_OUT, mode="a", header=not FOLDS_OUT.exists(), index=False)
    pd.DataFrame({"raw_row": train.raw_row, **res["oof"]}).to_csv(OOF_DIR / f"{config.replace('|', '_')}.csv", index=False)
    done[config] = rec
    print(f"{config:40s} MAPE {s['mape_mean']:.3f}±{s['mape_std']:.3f} cons {s['mape_consistent_mean']:.3f} "
          f"R2 {s['r2_mean']:.4f} ({s['seconds']}s)", flush=True)


run("S|rf_baseline|F0|T0", "rf_baseline", "F0", "T0")
for fs, target in pairs:
    for m in MODELS:
        run(f"S|{m}|{fs}|{target}", m, fs, target)

res = pd.DataFrame(done.values())
fm = pd.read_csv(FOLDS_OUT)
ref = fm[fm.config == "S|rf_baseline|F0|T0"].sort_values(["fold_set", "fold"]).mape.values
deltas = []
for c in res.config:
    v = fm[fm.config == c].sort_values(["fold_set", "fold"]).mape.values
    deltas.append(paired_delta(v, ref))
res = pd.concat([res.reset_index(drop=True), pd.DataFrame(deltas).add_prefix("vs_baseline_")], axis=1)
res.sort_values("mape_mean").to_csv(REPORTS_DIR / "05_model_matrix.csv", index=False)
print(res.sort_values("mape_mean")[["config", "mape_mean", "mape_std", "mape_consistent_mean", "group_mape_p90",
                                    "vs_baseline_delta_mean", "vs_baseline_delta_std", "vs_baseline_n_better"]]
      .head(15).to_string(index=False))
