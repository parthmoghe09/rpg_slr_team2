"""Deflection step 2: formulation screen, algorithm comparison and refinements on the DEVELOPMENT rows only.
All candidates share the same GroupKFold(5) splits by Size. Outputs: outputs/02_screen/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import dmodels as D  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs" / "02_screen"
LOG, PER = [], []


def load():
    df = pd.read_csv(HERE / "data_clean" / "deflection_clean.csv", low_memory=False)
    df = D.add_features(df)
    dev = df[df.partition == "development"].reset_index(drop=True)
    return dev


def score_slices(y, p, X):
    m = C.reg_metrics(y, p)
    for t in ("Bias", "Radial"):
        k = (X["Tyre Type"] == t).to_numpy()
        if k.any():
            m[f"MAE_{t}"] = float(np.mean(np.abs(y[k] - p[k])))
            m[f"MAPE_{t}_%"] = float(np.mean(np.abs((y[k] - p[k]) / y[k])) * 100)
    return m


def run(stage, name, factory, X, y, splits, extra=None):
    oof, per, sec = C.cv_predict(factory, X, y, splits)
    rows = [score_slices(np.asarray(y)[va], p, X.iloc[va]) for _, _, va, p in per]
    fr = pd.DataFrame(rows)
    summ = {f"cv_{k}_mean": float(fr[k].mean()) for k in fr} | {f"cv_{k}_std": float(fr[k].std()) for k in fr}
    LOG.append({"stage": stage, "candidate": name, **(extra or {}), **summ, "splits": len(splits), "seconds": sec})
    PER.append(fr.assign(candidate=name))
    print(f"[{stage}] {name:58s} MAE {summ['cv_MAE_mean']:6.3f}+/-{summ['cv_MAE_std']:.3f}  MAPE {summ['cv_MAPE_%_mean']:5.2f}%  "
          f"R2 {summ['cv_R2_mean']:.4f}  Bias MAE {summ.get('cv_MAE_Bias_mean', np.nan):6.2f}  ({sec}s)", flush=True)
    return oof


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    dev = load()
    y, g = dev[D.T].astype(float), dev["Size"]
    splits = C.group_splits(g, folds=5, repeats=1)
    C.dump(C.split_table(g, splits), OUT / "cv_splits.json")
    num, cat = D.feature_lists(dev, engineered=True)
    num0, cat0 = D.feature_lists(dev, engineered=False)
    C.dump({"numeric": num, "categorical": cat, "numeric_without_engineered": num0}, OUT / "feature_lists.json")
    X = dev

    # ------------------------------------------------------------ A: formulations
    A = "A formulation"
    run(A, "Dummy mean (mm)", lambda: D.pipe("Dummy", num, cat), X, y, splits, {"form": "mm", "learner": "Dummy"})
    run(A, "Physics log-linear ridge: ln(defl) ~ ln F, ln P, geometry, design", lambda: D.TargetForm(D.pipe("Ridge", num, cat), "log"),
        X, y, splits, {"form": "log", "learner": "Ridge"})
    run(A, "LightGBM | direct mm | base features only", lambda: D.TargetForm(D.pipe("LightGBM", num0, cat0), "mm"), X, y, splits,
        {"form": "mm", "learner": "LightGBM", "features": "base"})
    for form in ("mm", "log", "ratio", "logratio"):
        run(A, f"LightGBM | {form}", lambda f=form: D.TargetForm(D.pipe("LightGBM", num, cat), f), X, y, splits,
            {"form": form, "learner": "LightGBM"})
    for form in ("mm", "log"):
        run(A, f"ExtraTrees | {form}", lambda f=form: D.TargetForm(D.pipe("ExtraTrees", num, cat), f), X, y, splits,
            {"form": form, "learner": "ExtraTrees"})
    run(A, "Curve-parameter (two-stage power law) | LightGBM", lambda: D.CurveParameterModel("LightGBM", num, cat), X, y, splits,
        {"form": "curve", "learner": "LightGBM"})
    run(A, "Physics ridge + LightGBM residual boosting (log)", lambda: D.ResidualBoost(num, cat), X, y, splits,
        {"form": "hybrid", "learner": "Ridge+LightGBM"})
    la = pd.DataFrame([r for r in LOG if r["stage"] == A and r.get("learner") == "LightGBM" and r.get("features") != "base"])
    best_forms = list(la.sort_values("cv_MAE_mean").form.head(2))
    print("best formulations:", best_forms, flush=True)

    # ------------------------------------------------------------ B: algorithms on the best two formulations
    B = "B algorithm"

    def make(learner, form):
        return lambda: D.make(learner, form, num, cat)

    for form in best_forms:
        for learner in ("CatBoost", "XGBoost", "HistGradientBoosting", "RandomForest", "ExtraTrees", "LightGBM"):
            if any(r["candidate"] == f"{learner} | {form}" for r in LOG):
                continue
            run(B, f"{learner} | {form}" if form != "curve" else f"Curve-parameter | {learner}", make(learner, form),
                X, y, splits, {"form": form, "learner": learner})

    # ------------------------------------------------------------ C: refinements on the best configuration
    lb = pd.DataFrame([r for r in LOG if r["stage"] in (A, B) and r.get("learner") not in ("Dummy", "Ridge")
                       and r.get("features") != "base"]).sort_values("cv_MAE_mean")
    top = lb.iloc[0]
    form, learner = top.form, top.learner
    print("best so far:", top.candidate, flush=True)
    Cst = "C refinement"
    if form != "curve":
        run(Cst, f"LightGBM | {form} | monotone (up in force, down in pressure)",
            lambda: D.TargetForm(D.pipe("LightGBM", num, cat, monotone=True), form), X, y, splits,
            {"form": form, "learner": "LightGBM", "monotone": True})
    run(Cst, f"{learner} | {form} | separate Bias and Radial models",
        lambda: D.ByTyreType(learner, form, num, cat), X, y, splits, {"form": form, "learner": learner, "per_type": True})

    # ------------------------------------------------------------ diagnostic: grouping by tyre vs Size
    tyre_splits = C.group_splits(dev["tyre_id"], folds=5, repeats=1)
    oof_t, per_t, _ = C.cv_predict(make(learner, form), X, y, tyre_splits)
    diag = {"configuration": f"{learner} | {form}", "group_by_physical_tyre": C.reg_metrics(y, oof_t),
            "group_by_size": next(r for r in LOG if r["candidate"] == top.candidate),
            "note": "Grouping by physical tyre lets sister tyres of the same Size sit in training; the gap measures how "
                    "much a seen Size helps. Size grouping (strict) is used for all model selection."}
    C.dump(diag, OUT / "grouping_diagnostic.json")

    log = pd.DataFrame(LOG)
    log.to_csv(OUT / "screen_log.csv", index=False)
    pd.concat(PER).to_csv(OUT / "screen_per_split.csv", index=False)
    md = C.Md("Deflection: formulation and algorithm screen (development set, GroupKFold(5) by Size)")
    cols = ["stage", "candidate", "cv_MAE_mean", "cv_MAE_std", "cv_RMSE_mean", "cv_R2_mean", "cv_MAPE_%_mean",
            "cv_MedAE_mean", "cv_MAE_Bias_mean", "cv_MAE_Radial_mean", "cv_MAPE_Bias_%_mean", "seconds"]
    md.t(log[[c for c in cols if c in log]].rename(columns=lambda c: c.replace("cv_", "").replace("_mean", "")), nd=3)
    md.p("Grouping diagnostic: " + json.dumps({k: (v if not isinstance(v, dict) else {kk: round(vv, 4) for kk, vv in v.items()
                                                                                      if isinstance(vv, float) and kk.startswith(("MAE", "R2", "MAPE", "cv_MAE_mean", "cv_R2_mean"))})
                                               for k, v in diag.items()}))
    md.write(OUT / "screen_report.md")
    print("best:", log.loc[log.cv_MAE_mean.idxmin(), "candidate"])


if __name__ == "__main__":
    main()
