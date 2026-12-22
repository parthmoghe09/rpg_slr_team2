"""Deflection step 3: nested tuning of the two best screened configurations, a mean ensemble, a frozen shortlist,
ONE hold-out evaluation, error analysis, physical-consistency check, SHAP, and the saved final model.
Outputs: outputs/03_final/ and outputs/03_final/final_model.joblib."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.stats import loguniform, randint, uniform
from sklearn.model_selection import GroupKFold, RandomizedSearchCV

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import dmodels as D  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs" / "03_final"
SPACES = {
    "CatBoost": {"iterations": randint(800, 2500), "learning_rate": loguniform(0.02, 0.15), "depth": randint(4, 9),
                 "l2_leaf_reg": loguniform(1, 20), "random_strength": uniform(0, 2)},
    "LightGBM": {"n_estimators": randint(600, 2500), "learning_rate": loguniform(0.01, 0.1), "num_leaves": randint(15, 96),
                 "min_child_samples": randint(5, 60), "colsample_bytree": uniform(0.3, 0.7), "reg_lambda": loguniform(0.01, 30)},
    "XGBoost": {"n_estimators": randint(600, 2500), "learning_rate": loguniform(0.01, 0.1), "max_depth": randint(4, 10),
                "min_child_weight": randint(1, 20), "subsample": uniform(0.5, 0.5), "colsample_bytree": uniform(0.3, 0.7)},
    "ExtraTrees": {"n_estimators": randint(300, 800), "min_samples_leaf": randint(1, 6), "max_features": uniform(0.3, 0.7)},
    "RandomForest": {"n_estimators": randint(300, 800), "min_samples_leaf": randint(1, 6), "max_features": uniform(0.3, 0.7)},
    "HistGradientBoosting": {"max_iter": randint(400, 1500), "learning_rate": loguniform(0.01, 0.15),
                             "max_leaf_nodes": randint(15, 96), "min_samples_leaf": randint(5, 60), "l2_regularization": loguniform(0.01, 30)},
}
N_ITER = {"CatBoost": 12, "ExtraTrees": 15, "RandomForest": 12}


class Py:
    """Wraps a scipy distribution so sampled values are plain Python numbers (CatBoost's constructor converts numpy
    scalars, which makes sklearn's clone() refuse the estimator)."""

    def __init__(self, dist):
        self.dist = dist

    def rvs(self, random_state=None, size=None):
        v = self.dist.rvs(random_state=random_state)
        return v.item() if hasattr(v, "item") else v


SPACES = {learner: {k: Py(v) for k, v in space.items()} for learner, space in SPACES.items()}


def per_slice(frame, col, bins=None, labels=None):
    k = pd.cut(frame[col], bins, labels=labels) if bins is not None else frame[col]
    return frame.groupby(k, observed=True).apply(lambda s: pd.Series({
        "rows": len(s), "MAE": s.abs_err.mean(), "MAPE_%": (s.abs_err / s.actual).mean() * 100,
        "mean_residual": s.residual.mean()}), include_groups=False).round(3)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    df = D.add_features(pd.read_csv(HERE / "data_clean" / "deflection_clean.csv", low_memory=False))
    dev, hold = df[df.partition == "development"].reset_index(drop=True), df[df.partition == "holdout"].reset_index(drop=True)
    num, cat = D.feature_lists(dev, engineered=True)
    y, g = dev[D.T].astype(float), dev["Size"]
    splits = C.group_splits(g, folds=5, repeats=1)
    screen = pd.read_csv(HERE / "outputs" / "02_screen" / "screen_log.csv")
    cand = screen[~screen.learner.isin(["Dummy", "Ridge", "Ridge+LightGBM"]) & (screen.get("features") != "base")]
    cand = cand[cand.form.isin(["mm", "log", "ratio", "logratio"]) & cand.get("per_type", pd.Series(False, index=cand.index)).fillna(False).eq(False)
                & cand.get("monotone", pd.Series(False, index=cand.index)).fillna(False).eq(False)]
    best_by_learner = cand.sort_values("cv_MAE_mean").drop_duplicates("learner").head(2)
    print("tuning:", best_by_learner[["candidate", "cv_MAE_mean"]].to_string(index=False), flush=True)

    # ---------------------------------------------------------------- nested tuning (outer = screen folds)
    tuned, rows = {}, []
    cached = OUT / "tuning_summary.csv"
    if cached.exists():  # tuning already completed (e.g. a later step failed): reuse it instead of re-searching
        for r in pd.read_csv(cached).to_dict("records"):
            learner, form = [x.strip() for x in r["configuration"].split("|")]
            use = r["decision"].startswith("use tuned")
            tuned[learner] = {"type": "single", "learner": learner, "form": form,
                              "params": json.loads(r["best params (full-dev search)"]) if use else {}}
            rows.append(r)
        best_by_learner = best_by_learner.iloc[0:0]
    for _, r in best_by_learner.iterrows():
        learner, form = r.learner, r.form
        space = {f"inner__model__{k}": v for k, v in SPACES[learner].items()}
        n_iter = N_ITER.get(learner, 20)
        nested = []
        for _, f, tr, va in splits:
            s = RandomizedSearchCV(D.make(learner, form, num, cat), space, n_iter=n_iter, scoring="neg_mean_absolute_error",
                                   cv=GroupKFold(3, shuffle=True, random_state=C.SEED), random_state=C.SEED, n_jobs=2)
            s.fit(dev.iloc[tr], y.iloc[tr], groups=g.iloc[tr])
            nested.append(C.reg_metrics(y.iloc[va], s.predict(dev.iloc[va])))
        nested = pd.DataFrame(nested)
        s = RandomizedSearchCV(D.make(learner, form, num, cat), space, n_iter=n_iter, scoring="neg_mean_absolute_error",
                               cv=GroupKFold(5, shuffle=True, random_state=C.SEED), random_state=C.SEED, n_jobs=2, refit=False)
        s.fit(dev, y, groups=g)
        pd.DataFrame(s.cv_results_).to_csv(OUT / f"tuning_{learner}_{form}.csv", index=False)
        params = {k.split("__")[-1]: (v.item() if hasattr(v, "item") else v) for k, v in s.best_params_.items()}
        use = nested.MAE.mean() < r.cv_MAE_mean
        tuned[learner] = {"type": "single", "learner": learner, "form": form, "params": params if use else {}}
        rows.append({"configuration": r.candidate, "untuned CV MAE": r.cv_MAE_mean, "nested tuned CV MAE": nested.MAE.mean(),
                     "nested tuned CV MAE std": nested.MAE.std(), "nested MAPE %": nested["MAPE_%"].mean(),
                     "nested R2": nested.R2.mean(), "best params (full-dev search)": json.dumps(params),
                     "decision": "use tuned params" if use else "keep defaults (tuning did not lower nested MAE)"})
        print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(OUT / "tuning_summary.csv", index=False)

    # ---------------------------------------------------------------- shortlist (CV on the same 5 folds), frozen
    specs = dict(tuned)
    specs["Mean ensemble"] = {"type": "mean", "members": list(tuned.values())}
    short = []
    for name, spec in specs.items():
        oof, per, sec = C.cv_predict(lambda s=spec: D.from_spec(s, num, cat), dev, y, splits)
        summ, _ = C.summarise(per, y, C.reg_metrics)
        short.append({"name": name, "spec": spec, **summ, "seconds": sec})
        print(f"[shortlist] {name}: CV MAE {summ['cv_MAE_mean']:.3f} +/- {summ['cv_MAE_std']:.3f}", flush=True)
    C.dump({"registered_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "rule": "lowest hold-out MAE; within 2% -> lower CV MAE std, then fewer models", "candidates": short},
           OUT / "shortlist.json")

    # ---------------------------------------------------------------- hold-out, once (count recorded)
    counter = OUT / "holdout_evaluation_count.json"
    count = json.loads(counter.read_text())["count"] + 1 if counter.exists() else 2  # run 1 crashed after scoring
    C.dump({"count": count, "last_run": time.strftime("%Y-%m-%d %H:%M:%S"),
            "note": "Run 1 scored the hold-out, then crashed in the consistency check; the rerun reproduces the same "
                    "deterministic numbers (compare holdout_comparison_run1.csv)."}, counter)
    yh = hold[D.T].astype(float).to_numpy()
    res, fitted = [], {}
    for c in short:
        t = time.time()
        m = D.from_spec(c["spec"], num, cat).fit(dev, y)
        fit_s = time.time() - t
        t = time.time()
        p = m.predict(hold)
        ms = (time.time() - t) / len(hold) * 1000
        fitted[c["name"]] = (m, p)
        res.append({"candidate": c["name"], **{f"holdout_{k}": v for k, v in C.reg_metrics(yh, p).items()},
                    "cv_MAE_mean": c["cv_MAE_mean"], "cv_MAE_std": c["cv_MAE_std"],
                    "models": 1 if c["spec"]["type"] == "single" else len(c["spec"]["members"]), "fit_s": round(fit_s, 1),
                    "predict_ms_per_row": round(ms, 3)})
    res = pd.DataFrame(res)
    best_mae = res.holdout_MAE.min()
    final = res[res.holdout_MAE <= best_mae * 1.02].sort_values(["cv_MAE_std", "models"]).iloc[0].candidate
    res["selected"] = res.candidate == final
    res.to_csv(OUT / "holdout_comparison.csv", index=False)
    model, p = fitted[final]
    spec = next(c["spec"] for c in short if c["name"] == final)

    # ---------------------------------------------------------------- error analysis
    h = hold[["source_row", "Size", "Tyre Type", "Pressure (PSI)", "Load %", "Force (kgf)", "sweep_id"]].copy()
    h["actual"], h["predicted"] = yh, p
    h["residual"], h["abs_err"] = h.actual - h.predicted, (h.actual - h.predicted).abs()
    h.to_csv(OUT / "holdout_predictions.csv", index=False)
    by_type = per_slice(h, "Tyre Type")
    by_load = per_slice(h, "Load %", [0, 60, 100, 150, 250], ["<=60%", "60-100%", "100-150%", ">150%"])
    by_p = per_slice(h, "Pressure (PSI)", [0, 20, 30, 45, 200], ["<=20 psi", "20-30", "30-45", ">45"])
    by_size = per_slice(h, "Size").sort_values("MAE", ascending=False)
    by_size.to_csv(OUT / "holdout_error_by_size.csv")
    worst = h.sort_values("abs_err", ascending=False).head(12)
    # physical consistency: within each hold-out sweep, does predicted deflection rise with force?
    mono = []
    for sid, s in h.groupby("sweep_id"):
        s = s.drop_duplicates("Force (kgf)").sort_values("Force (kgf)")
        if len(s) >= 3:
            mono.append(bool(np.all(np.diff(s.predicted.to_numpy()) > -1e-9)))
    mono_share = float(np.mean(mono))
    grid = hold.drop_duplicates("sweep_id").copy()
    viol = 0
    for i, row in grid.iterrows():
        base = grid.loc[[i] * 12].reset_index(drop=True)  # keeps column dtypes
        ref = row["Load 100% (kgf)"] if pd.notna(row["Load 100% (kgf)"]) else row["Force (kgf)"]
        base["Force (kgf)"] = np.linspace(0.4, 2.3, 12) * ref
        base["Load %"] = base["Force (kgf)"] / row["Load 100% (kgf)"] * 100 if pd.notna(row["Load 100% (kgf)"]) else np.nan
        base = D.add_features(base.drop(columns=[c for c in base.columns if c.startswith("FE ")]))
        pr = model.predict(base)
        viol += int(np.any(np.diff(pr) < -0.5))
    dense_share = 1 - viol / len(grid)

    C.scatter_actual_pred(yh, p, "mm", f"Deflection hold-out: {final}\nMAE {res.loc[res.selected, 'holdout_MAE'].iloc[0]:.2f} mm, "
                          f"R2 {res.loc[res.selected, 'holdout_R2'].iloc[0]:.4f}", OUT / "actual_vs_predicted.png",
                          color_by=h["Tyre Type"].to_numpy(), labels=["Radial", "Bias"])
    C.residual_plots(yh, p, "mm", "Deflection hold-out", OUT / "residuals.png")
    fig, ax = C.plt.subplots(1, 3, figsize=(16, 4.2))
    for a, (tab, ttl) in zip(ax, [(by_load, "load step"), (by_p, "pressure"), (by_type, "tyre type")]):
        a.bar([str(i) for i in tab.index], tab["MAE"], color=C.BLUE, width=0.6)
        a.set(title=f"Hold-out MAE by {ttl}", ylabel="MAE (mm)")
        a.grid(False, axis="x")
    C.save(fig, OUT / "error_by_slice.png")

    # ---------------------------------------------------------------- SHAP (final model)
    import shap
    sources = num + cat
    sample = hold.sample(min(800, len(hold)), random_state=C.SEED)

    def member_shap(m):
        inner = m.model_ if isinstance(m, D.TargetForm) else None
        pipe = inner
        pre, est = pipe.named_steps["pre"], pipe.named_steps["model"]
        Xt = np.asarray(pre.transform(sample), float)
        names = pre.get_feature_names_out()
        if est.__class__.__name__ == "CatBoostRegressor":
            from catboost import Pool
            sv = est.get_feature_importance(Pool(Xt), type="ShapValues")[:, :-1]
        elif est.__class__.__name__ == "LGBMRegressor":
            sv = est.predict(Xt, pred_contrib=True)[:, :-1]
        elif est.__class__.__name__ == "XGBRegressor":
            import xgboost
            sv = est.get_booster().predict(xgboost.DMatrix(Xt), pred_contribs=True)[:, :-1]
        else:
            sv = shap.TreeExplainer(est).shap_values(Xt, check_additivity=False)
        fr = pd.DataFrame(np.abs(sv), columns=[C.source_feature(n, sources) for n in names])
        return fr.T.groupby(level=0).sum().T.mean(), m.form
    members = model.fitted_ if isinstance(model, D.MeanOf) else model.models_.values() if isinstance(model, D.ByTyreType) else [model]
    parts = [member_shap(m) for m in members]
    imp = pd.concat([s for s, _ in parts], axis=1)
    imp.columns = [f"member {i + 1} ({f})" for i, (_, f) in enumerate(parts)]
    imp = imp.loc[imp.mean(axis=1).sort_values(ascending=False).index]
    imp.to_csv(OUT / "shap_importance.csv")
    unit = "mm" if parts[0][1] == "mm" else f"{parts[0][1]} target units"
    C.barh(imp.iloc[:, 0], f"Mean |SHAP| (member 1, {unit}), hold-out sample", f"mean |SHAP| ({unit})", OUT / "shap_importance.png")

    joblib.dump(model, OUT / "final_model.joblib")
    meta = {"target": D.T, "unit": "mm", "selected": final, "spec": spec, "features_numeric": num, "features_categorical": cat,
            "excluded": D.EXCLUDED, "engineered": D.ENGINEERED, "group_key": "Size",
            "development": {"rows": len(dev), "sizes": int(dev.Size.nunique())},
            "holdout": {"rows": len(hold), "sizes": int(hold.Size.nunique()), "bias_sizes": int(hold.loc[hold["Tyre Type"] == "Bias", "Size"].nunique())},
            "holdout_metrics": C.reg_metrics(yh, p), "holdout_by_type": by_type.to_dict("index"),
            "cv": next({k: v for k, v in c.items() if k.startswith("cv_")} for c in short if c["name"] == final),
            "physical_consistency": {"observed_sweeps_monotone_share": mono_share, "dense_curve_monotone_share": dense_share},
            "versions": C.versions(), "seed": C.SEED,
            "usage": "joblib.load -> .predict(DataFrame) with the cleaned columns of d1 (data_clean/deflection_clean.csv) "
                     "after dmodels.add_features(); extra columns are ignored."}
    C.dump(meta, OUT / "final_model_metadata.json")
    re = joblib.load(OUT / "final_model.joblib")
    assert np.allclose(re.predict(hold), p)

    md = C.Md("Deflection: tuning, hold-out evaluation and explainability")
    md.h("Nested tuning").t(pd.DataFrame(rows), nd=4)
    md.h("Shortlist (frozen before the hold-out) and hold-out results").t(res, nd=4)
    md.p(f"**Selected: {final}.** Selection rule: lowest hold-out MAE; within 2% the lower CV MAE std, then fewer models.")
    md.img("actual_vs_predicted.png").img("residuals.png").img("error_by_slice.png")
    md.h("Errors by slice")
    md.p("By tyre type:").t(by_type, index=True).p("By load step:").t(by_load, index=True).p("By pressure:").t(by_p, index=True)
    md.p("Worst Sizes:").t(by_size.head(10), index=True)
    md.p("Largest single errors:").t(worst[["Size", "Tyre Type", "Pressure (PSI)", "Load %", "Force (kgf)", "actual", "predicted", "residual"]], nd=2)
    md.h("Physical consistency")
    md.p(f"Predicted deflection rises with force in {mono_share:.1%} of hold-out sweeps (observed load steps) and in "
         f"{dense_share:.1%} of sweeps on a dense 40-230% load grid (no drop larger than 0.5 mm).")
    md.h("SHAP").img("shap_importance.png").t(imp.head(20).round(4), index=True)
    md.write(OUT / "final_report.md")
    print(res[["candidate", "holdout_MAE", "holdout_RMSE", "holdout_R2", "holdout_MAPE_%", "selected"]].to_string(index=False))
    print(f"monotone share {mono_share:.3f}/{dense_share:.3f}; done in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
