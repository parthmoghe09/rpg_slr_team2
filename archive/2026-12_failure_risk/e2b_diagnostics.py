"""Endurance step 2b (development rows only; does not change the frozen shortlist): how much of the failure signal is
the test protocol, and does it transfer across test campaigns?

1. Protocol-only models (stage-1 load %, load kg, speed) vs design-only vs both, for the failure targets.
2. Campaign transfer: failures cluster in contiguous blocks of the file (likely test campaigns). Row order is used as
   a stand-in for campaign: GroupKFold over 10 contiguous row blocks (each block held out whole) vs GroupKFold by Size.
Outputs: outputs/02b_diagnostics/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common as C  # noqa: E402
import config as K  # noqa: E402
import e2_experiments as X2  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs" / "02b_diagnostics"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(HERE / "data_clean" / "endurance_targets.csv", low_memory=False)
    short = json.loads((HERE / "outputs" / "02_experiments" / "shortlist.json").read_text())
    dev_all = df[df.partition == "development"].reset_index(drop=True)
    numA, catA = X2.feature_sets()["A design"]
    rows = []
    for target in ("test_result_recorded", "fail_before_95h", "time_to_failure"):
        s = short["targets"][target]
        kind = s["kind"]
        dev = dev_all[X2.TARGETS[target]["rows"](dev_all)].reset_index(drop=True)
        y = dev[s["y"]].astype(float)
        sc = X2.scorer(kind)
        key = "ROC_AUC" if kind == "classification" else "C_index"
        predict = "predict_proba" if kind == "classification" else "predict"
        block = pd.qcut(dev["source_row"].rank(method="first"), 10, labels=False)
        schemes = {"GroupKFold by Size (5x3)": C.group_splits(dev[K.GROUP], 5, 3),
                   "10 contiguous row blocks held out (campaign proxy)": C.group_splits(block, 10, 1)}
        variants = {"protocol only (stage-1 settings)": (X2.STAGE1, []), "design only (A)": (numA, catA),
                    "design + protocol (B, shortlisted)": (s["features_numeric"], s["features_categorical"])}
        for sname, splits in schemes.items():
            for vname, (num, cat) in variants.items():
                learner = s["learner"]
                _, per, _ = C.cv_predict(lambda: X2.build(kind, learner, num, cat, s["params"] if vname.startswith("design +") else {}),
                                         dev, y, splits, predict=predict)
                summ, _ = C.summarise(per, y, sc)
                rows.append({"target": target, "validation": sname, "inputs": vname, "learner": learner,
                             f"{key} mean": summ[f"cv_{key}_mean"], f"{key} std": summ[f"cv_{key}_std"]})
                print(rows[-1], flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "protocol_and_campaign_diagnostics.csv", index=False)
    rate = dev_all.sort_values("source_row").assign(block=lambda x: pd.qcut(x.source_row.rank(method="first"), 10, labels=False))
    rates = rate.groupby("block").agg(tests=("failed_recorded", "size"), failure_rate=("failed_recorded", "mean"),
                                      sizes=(K.GROUP, "nunique"), median_stage1_load_pct=("Stage 1 Load %", "median")).round(3)
    rates.to_csv(OUT / "failure_rate_by_row_block.csv")
    md = C.Md("Endurance diagnostics: protocol vs design, and transfer across test campaigns (development set)")
    md.p("Row order is used as a proxy for test campaign because no campaign/date column exists. Holding out a whole "
         "contiguous block tests whether the failure signal transfers to a campaign the model has not seen.")
    md.t(rates, index=True)
    md.t(res, nd=3)
    md.write(OUT / "diagnostics.md")


if __name__ == "__main__":
    main()
