"""Endurance step 4: 95% group-bootstrap intervals (resampling hold-out Sizes) for the saved models' hold-out
metrics. Uses the already-saved models' deterministic predictions; makes no selection. Outputs: outputs/04_uncertainty/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common as C  # noqa: E402
import config as K  # noqa: E402
import e2_experiments as X2  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs" / "04_uncertainty"
B = 2000


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(HERE / "data_clean" / "endurance_targets.csv", low_memory=False)
    short = json.loads((HERE / "outputs" / "02_experiments" / "shortlist.json").read_text())["targets"]
    rng = np.random.default_rng(C.SEED)
    rows = []
    for f in sorted((HERE / "outputs" / "03_holdout").glob("model_*.joblib")):
        target = f.stem[len("model_"):]
        s, model = short[target], joblib.load(f)
        hold = df[X2.TARGETS[target]["rows"](df) & (df.partition == "holdout")].reset_index(drop=True)
        y = hold[s["y"]].astype(float).to_numpy()
        if s["kind"] == "classification":
            p = model.predict_proba(hold)[:, 1]
            stat = lambda idx: {"ROC_AUC": C.clf_metrics(y[idx], p[idx])["ROC_AUC"], "PR_AUC": C.clf_metrics(y[idx], p[idx])["PR_AUC"]}
        else:
            r = model.predict(hold)
            stat = lambda idx: {"C_index": C.concordance(np.abs(y[idx]), (y[idx] > 0).astype(int), r[idx])}
        groups = hold[K.GROUP].to_numpy()
        uniq = np.unique(groups)
        members = {gname: np.where(groups == gname)[0] for gname in uniq}
        point = stat(np.arange(len(y)))
        boots = []
        for _ in range(B):
            idx = np.concatenate([members[gname] for gname in rng.choice(uniq, len(uniq), replace=True)])
            if len(set(y[idx] > 0 if s["kind"] == "survival" else y[idx])) > 1:
                boots.append(stat(idx))
        bt = pd.DataFrame(boots)
        for k, v in point.items():
            rows.append({"target": target, "metric": k, "holdout_point": v, "ci95_low": bt[k].quantile(0.025),
                         "ci95_high": bt[k].quantile(0.975), "positives_or_events_in_holdout": int((y > 0).sum() if s["kind"] == "survival" else y.sum()),
                         "holdout_rows": len(y), "holdout_sizes": len(uniq), "bootstrap_reps": len(bt)})
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "holdout_confidence_intervals.csv", index=False)
    C.Md("Endurance: hold-out uncertainty (group bootstrap over Sizes, 95%)").t(res, nd=3).write(OUT / "uncertainty.md")
    print(res.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
