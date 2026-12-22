"""Step 3: iterations 1-6 on the DEVELOPMENT set only (the hold-out is never read here).

Every candidate is scored on the same 15 splits (GroupKFold by Size, 5 folds x 3 shuffled repeats). Preprocessing,
feature selection and target transforms are refit inside each training fold. Tuning is nested (inner group CV).
Outputs: outputs/03_experiments/ (experiment_log.csv|md, per-split scores, tuning results, diagnostics, figures)
and outputs/03_experiments/shortlist.json, the candidates pre-registered for the one-time hold-out evaluation.
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.model_selection import GroupKFold, KFold, RandomizedSearchCV

import config as K
import features as F
import modelling as M
from report import BLUE, GRID, INK, MUTED, ORANGE, Md, dump, plt, save

OUT = K.OUT / "03_experiments"
LOG: list[dict] = []
PER_SPLIT: list[pd.DataFrame] = []


def load_dev():
    df = pd.read_csv(K.CLEAN_DIR / "endurance_clean.csv", low_memory=False)
    dev = df[df.partition == "development"].reset_index(drop=True)
    assert (dev.partition == "development").all()
    return dev


def minimal_clean_dev(dev: pd.DataFrame) -> pd.DataFrame:
    """Iteration-1 view: the raw values of the same development tests with only a type coercion (text -> NaN)."""
    raw = pd.read_csv(K.SOURCE, low_memory=False).loc[dev["source_row"]].reset_index(drop=True)
    for c in ["Tyre Weight D&D Spec. (kg)", "Tyre Weight Plant Spec. (kg)", "Qty of Breakers",
              "Rubber Off-Shoulder C2 (Layout, mm)", "Rubber Off-Shoulder C4 (Layout, mm)"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["Breaker Cord Family"] = raw["Breaker Cord (Denier / Steel construction)"]  # uncleaned spellings
    return raw


def run(iteration: str, exp_id: str, description: str, factory, X, y, g, splits, config: dict):
    res = M.cross_validate(factory, X, y, g, splits)
    row = {"iteration": iteration, "experiment": exp_id, "description": description, **config, **res["summary"],
           "splits": len(splits), "seconds": res["seconds"]}
    LOG.append(row)
    PER_SPLIT.append(res["per_split"].assign(experiment=exp_id))
    s = res["summary"]
    print(f"[{iteration}] {exp_id:58s} MAE {s['cv_MAE_mean']:6.2f}+/-{s['cv_MAE_std']:5.2f}  MAPE {s['cv_MAPE_%_mean']:6.1f}%  "
          f"R2 {s['cv_R2_mean']:6.3f}  ({res['seconds']}s)", flush=True)
    return res


def best(prefix_rows, key="cv_MAE_mean"):
    return min(prefix_rows, key=lambda r: r[key])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    dev = load_dev()
    y, g = dev[K.TARGET].astype(float), dev[K.GROUP]
    splits = M.repeated_group_splits(g)
    dump([{"repeat": r, "fold": f, "train_rows": len(tr), "val_rows": len(va), "train_groups": int(g.iloc[tr].nunique()),
           "val_groups": int(g.iloc[va].nunique())} for r, f, tr, va in splits], OUT / "cv_splits.json")
    num_b, cat_b = F.feature_lists(engineered=False)
    num_e, cat_e = F.feature_lists(engineered=True)
    Xb, Xe = dev[num_b + cat_b], dev[num_e + cat_e]

    # ------------------------------------------------------------ iteration 1: leakage-free baseline
    raw = minimal_clean_dev(dev)
    Xr = raw[num_b + cat_b]
    for name in ["Dummy (mean)", "Dummy (median)", "Ridge", "ExtraTrees"]:
        run("1 baseline", f"I1 {name} | raw values, base features", "Leakage-free baseline on minimally coerced raw values",
            lambda n=name: M.build(n, num_b, cat_b), Xr, y, g, splits,
            {"data": "raw (text->NaN only)", "features": "base eligible", "selector": "none", "model": name, "log_target": False})

    # ------------------------------------------------------------ iteration 2: cleaning
    for name in ["Ridge", "ExtraTrees", "LightGBM"]:
        run("2 cleaning", f"I2 {name} | cleaned, base features", "Same features after the documented cleaning pipeline",
            lambda n=name: M.build(n, num_b, cat_b), Xb, y, g, splits,
            {"data": "cleaned", "features": "base eligible", "selector": "none", "model": name, "log_target": False})
    run("2 cleaning", "I2 LightGBM | raw values, base features", "LightGBM on raw values (cleaning control)",
        lambda: M.build("LightGBM", num_b, cat_b), Xr, y, g, splits,
        {"data": "raw (text->NaN only)", "features": "base eligible", "selector": "none", "model": "LightGBM", "log_target": False})

    # ------------------------------------------------------------ iteration 3: feature configurations
    configs = [("base eligible", False, "none")] + [("base + engineered", True, s) for s in M.SELECTORS]
    i3 = []
    for fname, eng, sel in configs:
        num, cat = (num_e, cat_e) if eng else (num_b, cat_b)
        X = Xe if eng else Xb
        for name in ["ExtraTrees", "LightGBM"]:
            res = run("3 features", f"I3 {name} | {fname} | {sel}", "Feature-set / in-fold selection comparison",
                      lambda n=name, nu=num, ca=cat, s=sel: M.build(n, nu, ca, s), X, y, g, splits,
                      {"data": "cleaned", "features": fname, "selector": sel, "model": name, "log_target": False})
            i3.append({"features": fname, "selector": sel, "model": name, **LOG[-1]})
            if sel != "none":
                pd.Series(res["selection_frequency"], name="selected_fraction_of_splits").to_csv(
                    OUT / f"selection_frequency_{name}_{sel.split()[0]}.csv")
    i3df = pd.DataFrame(i3)
    cfg = i3df.groupby(["features", "selector"])["cv_MAE_mean"].mean().sort_values()
    best_features, best_selector = cfg.index[0]
    eng = best_features == "base + engineered"
    num, cat = (num_e, cat_e) if eng else (num_b, cat_b)
    X = Xe if eng else Xb
    for name in ["ExtraTrees", "LightGBM"]:
        run("3 features", f"I3 {name} | {best_features} | {best_selector} | log target",
            "Best configuration with a log-transformed target (fitted inside the fold)",
            lambda n=name: M.build(n, num, cat, best_selector, log_target=True), X, y, g, splits,
            {"data": "cleaned", "features": best_features, "selector": best_selector, "model": name, "log_target": True})
    log_rows = [r for r in LOG if r["iteration"] == "3 features" and r["selector"] == best_selector and r["features"] == best_features]
    use_log = np.mean([r["cv_MAE_mean"] for r in log_rows if r["log_target"]]) < \
        np.mean([r["cv_MAE_mean"] for r in log_rows if not r["log_target"]])
    chosen = {"features": best_features, "selector": best_selector, "log_target": bool(use_log),
              "rule": "lowest mean CV MAE averaged over ExtraTrees and LightGBM; log target kept only if it lowers that mean"}
    dump(chosen, OUT / "chosen_feature_configuration.json")
    print("chosen configuration:", chosen, flush=True)

    # ------------------------------------------------------------ iteration 4: model families
    i4 = {}
    for name in M.estimators():
        lt = use_log and not name.startswith("Dummy")
        res = run("4 models", f"I4 {name}", "Model family comparison on the chosen configuration",
                  lambda n=name, l=lt: M.build(n, num, cat, best_selector, log_target=l), X, y, g, splits,
                  {"data": "cleaned", "features": best_features, "selector": best_selector, "model": name, "log_target": lt})
        i4[name] = (LOG[-1], res)
    ranked = sorted([n for n in i4 if not n.startswith("Dummy") and n in M.TUNING_SPACES],
                    key=lambda n: i4[n][0]["cv_MAE_mean"])
    top3 = ranked[:3]
    print("top-3 families for tuning:", top3, flush=True)

    # ------------------------------------------------------------ iteration 5: nested tuning of the top 3
    outer = [(r, f, tr, va) for r, f, tr, va in splits if r == 0]  # 5 outer folds
    tuned = {}
    tuning_rows = []
    for name in top3:
        prefix = M.param_prefix(use_log)
        space = {prefix + k: v for k, v in M.TUNING_SPACES[name].items()}
        nested = []
        for r, f, tr, va in outer:
            search = RandomizedSearchCV(M.build(name, num, cat, best_selector, use_log), space, n_iter=K.TUNE_ITER,
                                        scoring="neg_mean_absolute_error",
                                        cv=GroupKFold(K.INNER_FOLDS, shuffle=True, random_state=K.SEED),
                                        random_state=K.SEED, n_jobs=3, refit=True)
            search.fit(X.iloc[tr], y.iloc[tr], groups=g.iloc[tr])
            p = search.predict(X.iloc[va])
            nested.append({"repeat": r, "fold": f, **M.metrics(y.iloc[va], p)})
        nested = pd.DataFrame(nested)
        untuned = i4[name][1]["per_split"].query("repeat == 0")
        # final hyper-parameters: one search over the whole development set
        search = RandomizedSearchCV(M.build(name, num, cat, best_selector, use_log), space, n_iter=K.TUNE_ITER,
                                    scoring="neg_mean_absolute_error",
                                    cv=GroupKFold(K.CV_FOLDS, shuffle=True, random_state=K.SEED),
                                    random_state=K.SEED, n_jobs=3, refit=False)
        search.fit(X, y, groups=g)
        cvres = pd.DataFrame(search.cv_results_)
        cvres.to_csv(OUT / f"tuning_results_{name.replace(' ', '_')}.csv", index=False)
        params = {k[len(prefix):]: (v.item() if hasattr(v, "item") else v) for k, v in search.best_params_.items()}
        tuned[name] = params
        row = {"iteration": "5 tuning", "experiment": f"I5 {name} tuned (nested)",
               "description": f"RandomizedSearchCV n_iter={K.TUNE_ITER}, inner GroupKFold({K.INNER_FOLDS}); scored on the 5 outer folds of repeat 0",
               "data": "cleaned", "features": best_features, "selector": best_selector, "model": name, "log_target": use_log,
               **{f"cv_{k}_mean": float(nested[k].mean()) for k in M.METRICS},
               **{f"cv_{k}_std": float(nested[k].std()) for k in M.METRICS}, "splits": len(nested), "seconds": None}
        LOG.append(row)
        PER_SPLIT.append(nested.assign(experiment=row["experiment"]))
        tuning_rows.append({"model": name, "untuned MAE (same 5 folds)": untuned.MAE.mean(),
                            "nested tuned MAE": nested.MAE.mean(), "untuned MAPE %": untuned["MAPE_%"].mean(),
                            "nested tuned MAPE %": nested["MAPE_%"].mean(),
                            "best inner-CV MAE (full-dev search)": -search.best_score_, "final params": json.dumps(params)})
        print(f"[5 tuning] {name}: nested MAE {nested.MAE.mean():.2f} vs untuned {untuned.MAE.mean():.2f}; params {params}", flush=True)
    pd.DataFrame(tuning_rows).to_csv(OUT / "tuning_summary.csv", index=False)

    # tuned singles on the full 15 splits (params chosen on all development data: slightly optimistic, flagged)
    specs = {}
    for name in top3:
        specs[name] = {"kind": "single", "name": name, "model": name, "params": tuned[name], "selector": best_selector,
                       "log_target": use_log, "features": best_features}
        run("5 tuning", f"I5 {name} tuned (15 splits, params from full-dev search)",
            "Tuned single model; hyper-parameters were searched on all development data, so this estimate is optimistic",
            lambda s=specs[name]: M.from_spec(s, num, cat), X, y, g, splits,
            {"data": "cleaned", "features": best_features, "selector": best_selector, "model": name, "log_target": use_log})

    # ------------------------------------------------------------ iteration 6: ensembles
    members = [specs[n] for n in top3]
    ens = {"Mean ensemble (top 3 tuned)": {"kind": "mean", "name": "mean", "members": members, "features": best_features},
           "Group stacking (top 3 tuned, NN-ridge meta)": {"kind": "stack", "name": "stack", "members": members,
                                                            "features": best_features}}
    for label, spec in ens.items():
        run("6 ensembles", f"I6 {label}", "Ensemble of the tuned top-3 (optimistic in the same way as tuned singles)",
            lambda s=spec: M.from_spec(s, num, cat), X, y, g, splits,
            {"data": "cleaned", "features": best_features, "selector": best_selector, "model": label, "log_target": use_log})

    # ------------------------------------------------------------ diagnostics (development set only)
    diag = {}
    best_single = min(top3, key=lambda n: next(r for r in LOG if r["experiment"] == f"I5 {n} tuned (15 splits, params from full-dev search)")["cv_MAE_mean"])
    kf = [(r, f, tr, va) for r in range(K.CV_REPEATS) for f, (tr, va) in
          enumerate(KFold(K.CV_FOLDS, shuffle=True, random_state=K.SEED + r).split(X))]
    rr = M.cross_validate(lambda: M.from_spec(specs[best_single], num, cat), X, y, g, kf)
    grp = next(r for r in LOG if r["experiment"] == f"I5 {best_single} tuned (15 splits, params from full-dev search)")
    diag["random_row_vs_group_cv"] = {"model": best_single, "random_row_KFold": rr["summary"],
                                      "group_KFold": {k: v for k, v in grp.items() if k.startswith("cv_")},
                                      "note": "Random-row CV puts tests of the same Size in train and validation; the "
                                              "gap is the optimism from memorising Sizes."}

    measured = {"Weight (kgf)", "Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Hardness Tread", "Hardness SW",
                "Initial Circumference (mm)"}
    spec_cols = [c for c in K.BASE_FEATURES if c not in measured]
    key = dev[spec_cols].astype(str).agg("|".join, axis=1)
    rep = dev.assign(_k=key)[key.duplicated(keep=False)]
    loo = rep.groupby("_k")[K.TARGET].transform(lambda s: (s.sum() - s) / (len(s) - 1))
    within = rep.groupby("_k")[K.TARGET].var(ddof=0).mul(rep.groupby("_k").size()).sum() / len(rep)
    diag["noise_ceiling_identical_specification"] = {
        "definition": "tests whose every pre-test specification and test-condition field is identical (per-tyre "
                      "measured dimensions/weight/hardness ignored)",
        "tests": int(len(rep)), "specifications": int(rep["_k"].nunique()),
        "leave_one_out_same_spec_mean": M.metrics(rep[K.TARGET], loo),
        "within_spec_share_of_variance": float(within / rep[K.TARGET].var(ddof=0)),
        "examples": rep.groupby("_k")[K.TARGET].agg(lambda s: ", ".join(f"{v:g}" for v in sorted(s)))
                       .sort_values(key=lambda s: s.str.len(), ascending=False).head(8).tolist(),
        "note": "Identical pre-test inputs, different durations: no pre-test model can fit both. The LOO same-spec "
                "mean is the best a perfect pre-test model could do on these tests."}

    # Oracle (DIAGNOSTIC ONLY, uses post-test fields): how much of the variance is the unrecorded test schedule?
    sched = dev[["Stage 1 Duration (hrs)", "Stage 1 Load %", "Stage 1 Speed (km/h)", "Max Speed (km/h)"]].copy()
    sched["PASS"] = (dev["Test Result"] == "PASS").astype(float)
    Xo = pd.concat([X.reset_index(drop=True), sched], axis=1)
    numo = num + list(sched.columns)
    oracle = M.cross_validate(lambda: M.build("ExtraTrees", numo, cat), Xo, y, g, splits)
    sched_only = M.cross_validate(lambda: M.build("ExtraTrees", list(sched.columns), []), sched, y, g, splits)
    diag["schedule_oracle_NOT_A_CANDIDATE"] = {
        "inputs_added": list(sched.columns), "pre_test_plus_schedule_proxy": oracle["summary"],
        "schedule_proxy_only": sched_only["summary"],
        "note": "Leaky by construction (post-test fields as a stand-in for the planned schedule and censoring status). "
                "Shows where the variance lives; never used for selection or the final model."}
    dump(diag, OUT / "diagnostics.json")

    # ------------------------------------------------------------ shortlist (pre-registered before the hold-out)
    log = pd.DataFrame(LOG)
    log.to_csv(OUT / "experiment_log.csv", index=False)
    pd.concat(PER_SPLIT).to_csv(OUT / "per_split_scores.csv", index=False)
    final_rows = log[log.iteration.isin(["5 tuning", "6 ensembles"]) & (log.splits == len(splits))]
    cand = {}
    for r in final_rows.to_dict("records"):
        spec = next((s for n, s in specs.items() if r["experiment"].startswith(f"I5 {n} ")), None) or \
            next(s for lbl, s in ens.items() if r["experiment"] == f"I6 {lbl}")
        cand[r["experiment"]] = {"spec": spec, "cv_MAE_mean": r["cv_MAE_mean"], "cv_MAE_std": r["cv_MAE_std"],
                                 "cv_MAPE_mean": r["cv_MAPE_%_mean"], "cv_R2_mean": r["cv_R2_mean"]}
    short = sorted(cand.items(), key=lambda kv: kv[1]["cv_MAE_mean"])[:3]
    dump({"registered_at": time.strftime("%Y-%m-%d %H:%M:%S"), "rule": "3 lowest mean CV MAE among tuned singles and "
          "ensembles (15 identical group splits); fixed before the hold-out is read",
          "feature_configuration": chosen, "candidates": [{"experiment": k, **v} for k, v in short]}, OUT / "shortlist.json")

    # ------------------------------------------------------------ figures and report
    ps = pd.concat(PER_SPLIT)
    show = [r["experiment"] for r in LOG if r["iteration"] in ("4 models", "6 ensembles")
            or r["experiment"].endswith("(15 splits, params from full-dev search)")]
    data = [ps.loc[ps.experiment == e, "MAE"] for e in show]
    fig, ax = plt.subplots(figsize=(11, 0.42 * len(show) + 1.5))
    ax.boxplot(data, vert=False, patch_artist=True, widths=0.6, boxprops=dict(facecolor="#dbe7f7", edgecolor=BLUE),
               medianprops=dict(color=ORANGE, linewidth=1.5), whiskerprops=dict(color=MUTED), capprops=dict(color=MUTED),
               flierprops=dict(markersize=3, markeredgecolor=MUTED))
    ax.set_yticks(range(1, len(show) + 1), [e[3:62] for e in show], fontsize=7)
    ax.set(title="Fold-wise MAE on the 15 group-CV splits (development set)", xlabel="MAE per validation fold (hours)")
    ax.grid(False, axis="y")
    save(fig, OUT / "fold_wise_mae.png")
    fig, ax = plt.subplots(figsize=(11, 0.42 * len(show) + 1.5))
    ax.boxplot([ps.loc[ps.experiment == e, "MAPE_%"] for e in show], vert=False, patch_artist=True, widths=0.6,
               boxprops=dict(facecolor="#dbe7f7", edgecolor=BLUE), medianprops=dict(color=ORANGE, linewidth=1.5))
    ax.axvline(K.GOAL["MAPE_%"], color=INK, linestyle="--", linewidth=1)
    ax.text(K.GOAL["MAPE_%"], len(show) + 0.6, " 3% goal", fontsize=7, color=INK)
    ax.set_yticks(range(1, len(show) + 1), [e[3:62] for e in show], fontsize=7)
    ax.set(title="Fold-wise MAPE on the 15 group-CV splits (development set)", xlabel="MAPE per validation fold (%)")
    ax.grid(False, axis="y")
    save(fig, OUT / "fold_wise_mape.png")

    md = Md("Experiment log: iterations 1-6 (development set only)")
    md.p(f"{len(dev)} development tests, {g.nunique()} Sizes. Every row below is scored on the same "
         f"{len(splits)} splits (GroupKFold by Size, {K.CV_FOLDS} folds x {K.CV_REPEATS} repeats) unless marked "
         "otherwise. Metrics are means (and standard deviations) over validation folds.")
    cols = ["iteration", "experiment", "cv_MAPE_%_mean", "cv_MAE_mean", "cv_MAE_std", "cv_RMSE_mean", "cv_R2_mean",
            "cv_R2_std", "cv_MedAE_mean", "splits"]
    md.t(log[cols].rename(columns=lambda c: c.replace("cv_", "").replace("_mean", "")), nd=3)
    md.h("Chosen feature configuration (iteration 3)")
    md.t(cfg.rename("mean CV MAE (ExtraTrees, LightGBM)").reset_index(), nd=3)
    md.p(json.dumps(chosen))
    md.h("Tuning (iteration 5)").t(pd.DataFrame(tuning_rows), nd=3)
    md.h("Fold-wise comparison").img("fold_wise_mae.png").img("fold_wise_mape.png")
    md.h("Diagnostics")
    md.p("```json\n" + json.dumps(diag, indent=2, default=float) + "\n```")
    md.h("Shortlist for the one-time hold-out evaluation")
    md.t(pd.DataFrame([{"experiment": k, "cv MAE": v["cv_MAE_mean"], "cv MAE std": v["cv_MAE_std"],
                        "cv MAPE %": v["cv_MAPE_mean"], "cv R2": v["cv_R2_mean"]} for k, v in short]))
    md.write(OUT / "experiment_log.md")
    print(f"done in {(time.time() - t0) / 60:.1f} min; shortlist: {[k for k, _ in short]}")


if __name__ == "__main__":
    main()
