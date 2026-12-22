"""Step 4 (iteration 7): one-time evaluation of the pre-registered shortlist on the untouched hold-out Sizes, final
model selection, error analysis, and the saved final pipeline.

Nothing here feeds back into steps 1-3. Each run is counted in outputs/04_final/holdout_evaluation_count.json so a
repeated look at the hold-out is visible in the record.
"""

from __future__ import annotations

import json
import time

import joblib
import numpy as np
import pandas as pd

import config as K
import features as F
import modelling as M
from report import BLUE, INK, MUTED, ORANGE, Md, dump, plt, save

OUT = K.OUT / "04_final"
SHORTLIST = K.OUT / "03_experiments" / "shortlist.json"


def fit(model, X, y, g):
    if getattr(model, "accepts_groups", False):
        return model.fit(X, y, groups=g.to_numpy())
    return model.fit(X, y)


def complexity(spec) -> int:
    return 1 if spec["kind"] == "single" else 1 + len(spec["members"])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    counter = OUT / "holdout_evaluation_count.json"
    count = json.loads(counter.read_text())["count"] + 1 if counter.exists() else 1
    dump({"count": count, "last_run": time.strftime("%Y-%m-%d %H:%M:%S"),
          "note": "Number of times the hold-out has been scored. Re-running reproduces identical numbers (fixed seeds "
                  "and a shortlist frozen in step 3); it must not be used to iterate on models."}, counter)

    df = pd.read_csv(K.CLEAN_DIR / "endurance_clean.csv", low_memory=False)
    dev, hold = df[df.partition == "development"].reset_index(drop=True), df[df.partition == "holdout"].reset_index(drop=True)
    assert not set(dev[K.GROUP]) & set(hold[K.GROUP])
    short = json.loads(SHORTLIST.read_text())
    eng = short["feature_configuration"]["features"] == "base + engineered"
    num, cat = F.feature_lists(engineered=eng)
    Xd, yd, gd = dev[num + cat], dev[K.TARGET].astype(float), dev[K.GROUP]
    Xh, yh = hold[num + cat], hold[K.TARGET].astype(float)

    rows, fitted, preds = [], {}, {}
    for c in short["candidates"]:
        t = time.time()
        m = fit(M.from_spec(c["spec"], num, cat), Xd, yd, gd)
        fit_s = time.time() - t
        t = time.time()
        p = m.predict(Xh)
        pred_ms = (time.time() - t) / len(Xh) * 1000
        fitted[c["experiment"]], preds[c["experiment"]] = m, p
        mt = M.metrics(yh, p)
        near = yh >= K.NEAR_ZERO_HOURS
        rows.append({"candidate": c["experiment"], **{f"holdout_{k}": v for k, v in mt.items()},
                     "holdout_MAPE_% (tests >= 10 h)": M.metrics(yh[near], p[near])["MAPE_%"],
                     "cv_MAE_mean": c["cv_MAE_mean"], "cv_MAE_std": c["cv_MAE_std"], "cv_MAPE_%": c["cv_MAPE_mean"],
                     "cv_R2": c["cv_R2_mean"], "models_in_candidate": complexity(c["spec"]),
                     "fit_seconds": round(fit_s, 1), "predict_ms_per_test": round(pred_ms, 3)})
    comp = pd.DataFrame(rows)
    # Reference only (never a candidate): what the development median scores on the same hold-out.
    base_p = np.full(len(yh), yd.median())
    reference = {"candidate": "reference: development median (not a candidate)",
                 **{f"holdout_{k}": v for k, v in M.metrics(yh, base_p).items()},
                 "holdout_MAPE_% (tests >= 10 h)": M.metrics(yh[yh >= 10], base_p[(yh >= 10).to_numpy()])["MAPE_%"]}

    # Selection rule (stated before looking): lowest hold-out MAE; candidates within 2% of it are tied and the tie is
    # broken by lower CV MAE std (stability), then by fewer models (complexity).
    best_mae = comp.holdout_MAE.min()
    tied = comp[comp.holdout_MAE <= best_mae * 1.02].sort_values(["cv_MAE_std", "models_in_candidate"])
    final = tied.iloc[0]["candidate"]
    comp["selected"] = comp.candidate == final
    comp = pd.concat([comp, pd.DataFrame([reference])], ignore_index=True)
    comp.to_csv(OUT / "holdout_comparison.csv", index=False)
    spec = next(c for c in short["candidates"] if c["experiment"] == final)["spec"]
    model, p = fitted[final], preds[final]
    res = yh.to_numpy() - p
    mt = M.metrics(yh, p)
    goal_met = bool(mt["MAPE_%"] < K.GOAL["MAPE_%"] and mt["R2"] > K.GOAL["R2"])

    # ------------------------------------------------------------------- error analysis
    hp = hold[["source_row", K.GROUP, "Tyre Type", "Test Result", "Construction Breaker / Belt (B)"]].copy()
    hp["actual"], hp["predicted"], hp["residual"], hp["abs_error"] = yh, p, res, np.abs(res)
    hp["ape_%"] = hp.abs_error / hp.actual * 100
    hp["duration band"] = pd.cut(hp.actual, [0, 50, 85, 94.99, 95.01, 140, 1000],
                                 labels=["< 50 h", "50-85 h", "85-95 h", "= 95 h", "95-140 h", ">= 140 h"])
    hp.to_csv(OUT / "holdout_predictions.csv", index=False)

    def by(col):
        return hp.groupby(col, observed=True).agg(tests=("residual", "size"), MAE=("abs_error", "mean"),
                                                  mean_residual=("residual", "mean"), MAPE=("ape_%", "mean")).round(2)

    band, ttype, result = by("duration band"), by("Tyre Type"), by("Test Result")
    size_err = by(K.GROUP).sort_values("MAE", ascending=False)
    size_err.to_csv(OUT / "holdout_error_by_size.csv")

    lo, hi = float(min(yh.min(), p.min())), float(max(yh.max(), p.max()))
    fig, ax = plt.subplots(figsize=(6.5, 6))
    ax.plot([lo, hi], [lo, hi], color=ORANGE, linewidth=2, label="perfect prediction")
    ax.scatter(yh, p, s=18, color=BLUE, alpha=0.6, edgecolors="none", label="hold-out test")
    ax.set(title=f"Hold-out: actual vs predicted\nMAE {mt['MAE']:.1f} h, MAPE {mt['MAPE_%']:.1f}%, R2 {mt['R2']:.3f}",
           xlabel="actual Total Duration (h)", ylabel="predicted (h)")
    ax.legend(frameon=False)
    save(fig, OUT / "actual_vs_predicted.png")

    fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
    ax[0].hist(res, bins=35, color=BLUE, edgecolor="white")
    ax[0].axvline(0, color=ORANGE, linewidth=2)
    ax[0].set(title=f"Residual distribution (mean {res.mean():+.1f} h, median {np.median(res):+.1f} h)",
              xlabel="actual - predicted (h)", ylabel="tests")
    ax[1].scatter(p, res, s=16, color=BLUE, alpha=0.6, edgecolors="none")
    ax[1].axhline(0, color=ORANGE, linewidth=2)
    ax[1].set(title="Residual vs predicted", xlabel="predicted (h)", ylabel="actual - predicted (h)")
    save(fig, OUT / "residuals.png")

    fig, ax = plt.subplots(1, 3, figsize=(17, 4.8), gridspec_kw={"width_ratios": [1, 1.3, 1.6]})
    for a, (col, tab) in zip(ax[:2], [("Tyre Type", ttype), ("duration band", band)]):
        lv = list(tab.index)
        a.boxplot([hp.loc[hp[col] == v, "residual"] for v in lv], vert=False, patch_artist=True, widths=0.6,
                  boxprops=dict(facecolor="#dbe7f7", edgecolor=BLUE), medianprops=dict(color=ORANGE, linewidth=1.5))
        a.axvline(0, color=MUTED, linewidth=1)
        a.set_yticks(range(1, len(lv) + 1), [f"{v} (n={tab.at[v, 'tests']})" for v in lv], fontsize=8)
        a.set(title=f"Residual by {col}", xlabel="actual - predicted (h)")
        a.grid(False, axis="y")
    top = size_err.head(20)[::-1]
    ax[2].barh([f"{s} (n={n})" for s, n in zip(top.index, top.tests)], top.MAE, color=BLUE, height=0.7)
    ax[2].set(title="Hold-out MAE by Size (20 worst of " + str(len(size_err)) + ")", xlabel="MAE (h)")
    ax[2].tick_params(axis="y", labelsize=7)
    ax[2].grid(False, axis="y")
    save(fig, OUT / "error_by_tyre_type_band_and_size.png")

    # ------------------------------------------------------------------- artifacts
    joblib.dump(model, OUT / "final_model.joblib")
    meta = {
        "target": K.TARGET, "unit": "hours", "selected_candidate": final, "spec": spec,
        "selection_rule": "lowest hold-out MAE among the pre-registered shortlist; within 2% -> lower CV MAE std, then "
                          "fewer models",
        "features_numeric": num, "features_categorical": cat, "feature_configuration": short["feature_configuration"],
        "training_rows": int(len(dev)), "training_groups": int(gd.nunique()), "holdout_rows": int(len(hold)),
        "holdout_groups": int(hold[K.GROUP].nunique()), "group_key": K.GROUP, "seed": K.SEED,
        "holdout_metrics": mt, "holdout_MAPE_excluding_tests_below_10h": M.metrics(yh[yh >= 10], p[(yh >= 10).to_numpy()])["MAPE_%"],
        "tests_below_10h_in_holdout": int((yh < K.NEAR_ZERO_HOURS).sum()),
        "cv_on_development": {k: v for k, v in next(c for c in short["candidates"] if c["experiment"] == final).items()
                              if k.startswith("cv_")},
        "goal": K.GOAL, "goal_met": goal_met, "holdout_evaluation_count": count,
        "artifact": "final_model.joblib: sklearn-compatible estimator (preprocessing + model[s]) fitted on the "
                    "development Sizes only; input = DataFrame with features_numeric + features_categorical after "
                    "cleaning.clean() and features.add_engineered().",
        "versions": {m: __import__(m).__version__ for m in ["sklearn", "pandas", "numpy", "xgboost", "lightgbm", "catboost"]},
    }
    dump(meta, OUT / "final_model_metadata.json")

    md = Md("Final hold-out evaluation (iteration 7)")
    md.p(f"Hold-out: {len(hold)} tests in {hold[K.GROUP].nunique()} Sizes never used in steps 2-3. The shortlist was "
         f"frozen in step 3 ({short['registered_at']}). Hold-out evaluation count: {count}.")
    md.t(comp.drop(columns=["fit_seconds"]), nd=3)
    md.p(f"**Selected: {final}.** Goal (MAPE < {K.GOAL['MAPE_%']}% and R2 > {K.GOAL['R2']}) met: **{goal_met}**.")
    md.img("actual_vs_predicted.png").img("residuals.png").img("error_by_tyre_type_band_and_size.png")
    md.h("Systematic over- and under-prediction")
    md.t(band, index=True).t(ttype, index=True)
    md.p("By recorded test result (post-test, used for error analysis only):")
    md.t(result, index=True)
    md.p(f"MAPE is computed on all {len(hold)} hold-out tests; {meta['tests_below_10h_in_holdout']} of them last under "
         f"10 h. MAPE excluding those: {meta['holdout_MAPE_excluding_tests_below_10h']:.1f}% (shown for transparency, "
         "not used for selection).")
    md.write(OUT / "final_evaluation.md")
    print(comp[["candidate", "holdout_MAPE_%", "holdout_MAE", "holdout_RMSE", "holdout_R2", "holdout_MedAE", "selected"]].to_string(index=False))
    print("goal met:", goal_met)


if __name__ == "__main__":
    main()
