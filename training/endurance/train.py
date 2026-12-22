"""Trains and evaluates the two endurance predictors on Endurance_Model_Clean_Database(Test_Level).csv.

Targets: Total Duration (hrs) = `Observed Hours`; Final Stage Load (kg) = joined from the original export by Row ID
(the clean file's H-#### IDs equal the original Row IDs; Size, OD and hours are checked to match exactly).
Validation: Size-grouped hold-out (20%), repeated GroupKFold(5)x3 on the development Sizes, nested tuning for the two
best learners per target. The 8 'New product tests' rows have no final-load target and are kept apart as a
demonstration set. Source files are only read.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import loguniform, randint, uniform
from sklearn.base import BaseEstimator, RegressorMixin, clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, median_absolute_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, RandomizedSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

import predictor as P

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "data"
NEW = DATA / "Endurance_Model_Clean_Database(Test_Level).csv"
OLD = DATA / "Endurance_Database(Endurance_Data).csv"
OUT, MOD = HERE / "outputs", HERE.parents[1] / "models" / "endurance"
SEED, NJ = 42, 6
DUR, KG = "Total Duration (hrs)", "Final Stage Load (kg)"
BLUE, ORANGE, INK, MUTED, GRID = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "axes.titlelocation": "left", "axes.titlesize": 10, "font.size": 9, "savefig.dpi": 130})


class Py:
    def __init__(self, d):
        self.d = d

    def rvs(self, random_state=None, size=None):
        v = self.d.rvs(random_state=random_state)
        return v.item() if hasattr(v, "item") else v








def pre(kind):
    cat = Pipeline([("f", SimpleImputer(strategy="constant", fill_value="MISSING")),
                    ("o", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=5, sparse_output=False))])
    if kind == "native":
        return ColumnTransformer([("num", "passthrough", P.NUMERIC), ("cat", cat, P.FEATURES_CATEGORICAL)], verbose_feature_names_out=False)
    imp = SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)
    num = Pipeline([("i", imp), ("s", StandardScaler())]) if kind == "linear" else imp
    return ColumnTransformer([("num", num, P.NUMERIC), ("cat", cat, P.FEATURES_CATEGORICAL)], verbose_feature_names_out=False)


def learners():
    import lightgbm as lgb
    from xgboost import XGBRegressor
    pp = lambda k, e: Pipeline([("pre", pre(k)), ("model", e)])
    S = lambda d: {k: Py(v) for k, v in d.items()}
    return {
        "Ridge": (pp("linear", Ridge(alpha=30.0)), S({"model__alpha": loguniform(1, 3000)})),
        "Random Forest": (pp("impute", RandomForestRegressor(n_estimators=400, min_samples_leaf=3, max_features=0.4, random_state=SEED, n_jobs=NJ)),
                          S({"model__min_samples_leaf": randint(1, 15), "model__max_features": uniform(0.15, 0.6)})),
        "Extra Trees": (pp("impute", ExtraTreesRegressor(n_estimators=400, min_samples_leaf=3, max_features=0.4, random_state=SEED, n_jobs=NJ)),
                        S({"model__min_samples_leaf": randint(1, 15), "model__max_features": uniform(0.15, 0.6)})),
        "LightGBM": (pp("native", lgb.LGBMRegressor(n_estimators=400, learning_rate=0.03, num_leaves=15, min_child_samples=15,
                                                    colsample_bytree=0.6, subsample=0.8, subsample_freq=1, random_state=SEED, n_jobs=NJ, verbose=-1)),
                     S({"model__n_estimators": randint(150, 900), "model__learning_rate": loguniform(0.01, 0.1), "model__num_leaves": randint(4, 32),
                        "model__min_child_samples": randint(5, 50), "model__colsample_bytree": uniform(0.3, 0.6), "model__reg_lambda": loguniform(0.1, 30)})),
        "XGBoost": (pp("native", XGBRegressor(n_estimators=500, learning_rate=0.03, max_depth=4, subsample=0.8, colsample_bytree=0.6,
                                              min_child_weight=3, random_state=SEED, n_jobs=NJ)),
                    S({"model__n_estimators": randint(150, 900), "model__learning_rate": loguniform(0.01, 0.1), "model__max_depth": randint(2, 7),
                       "model__min_child_weight": randint(1, 20), "model__colsample_bytree": uniform(0.3, 0.6)})),
        "CatBoost": (P.CatBoostNative(), None),
    }


def metrics(y, p, protocol=None, fail=None):
    y, p = np.asarray(y, float), np.asarray(p, float)
    m = {"MAE": mean_absolute_error(y, p), "RMSE": float(np.sqrt(mean_squared_error(y, p))), "R2": r2_score(y, p),
         "MedAE": median_absolute_error(y, p), "MAPE_%": float(np.mean(np.abs((y - p) / y)) * 100)}
    if fail is not None and np.asarray(fail).any():
        f = np.asarray(fail, bool)
        m["MAE_failed_tests"] = float(np.abs(y[f] - p[f]).mean())
    return {k: float(v) for k, v in m.items()}


def splits(groups, folds=5, repeats=3):
    return [(r, k, tr, va) for r in range(repeats)
            for k, (tr, va) in enumerate(GroupKFold(folds, shuffle=True, random_state=SEED + r).split(groups, groups=groups))]


def evaluate(name, factory, X, y, g, fail, tune=None):
    rows, t0 = [], time.time()
    for r, k, tr, va in splits(g):
        if tune:
            s = RandomizedSearchCV(factory(), tune, n_iter=12, scoring="neg_mean_absolute_error",
                                   cv=GroupKFold(3, shuffle=True, random_state=SEED), random_state=SEED, n_jobs=2)
            s.fit(X.iloc[tr], y.iloc[tr], groups=g.iloc[tr])
            m = s.best_estimator_
        else:
            m = factory().fit(X.iloc[tr], y.iloc[tr])
        rows.append(metrics(y.iloc[va], m.predict(X.iloc[va]), fail=fail.iloc[va]))
    fr = pd.DataFrame(rows)
    return {"model": name, **{f"cv_{c}": float(fr[c].mean()) for c in fr}, **{f"cv_{c}_std": float(fr[c].std()) for c in ("MAE", "R2")},
            "tuned": "nested" if tune else "fixed", "seconds": round(time.time() - t0, 1)}


def main():
    OUT.mkdir(exist_ok=True)
    MOD.mkdir(exist_ok=True)
    t0 = time.time()
    new = pd.read_csv(NEW, low_memory=False, encoding="cp1252")
    old = pd.read_csv(OLD, low_memory=False)

    # ---------------------------------------------------------------- target join + audit
    new["Row ID"] = np.where(new["Test ID"].str.startswith("H-"), pd.to_numeric(new["Test ID"].str[2:], errors="coerce"), np.nan)
    j = new.merge(old[["Row ID", "Size", "Tyre OD (mm)", DUR, KG, "Final Stage Load %", "Stages Recorded"]],
                  on="Row ID", how="left", suffixes=("", "_orig"))
    hist = j["Test ID"].str.startswith("H-")
    checks = {"historical rows": int(hist.sum()), "matched to original Row ID": int(j.loc[hist, KG].notna().sum()),
              "Size identical": float((j.loc[hist, "Size"] == j.loc[hist, "Size_orig"]).mean()),
              "Tyre OD identical": float((j.loc[hist, "Tyre OD (mm)"] - j.loc[hist, "Tyre OD (mm)_orig"]).abs().lt(0.01).mean()),
              "Observed Hours = original Total Duration": float((j.loc[hist, "Observed Hours"] - j.loc[hist, DUR]).abs().lt(0.01).mean()),
              "original rows not in clean file": int(len(old) - hist.sum())}
    j[DUR] = j["Observed Hours"]
    j.loc[j[KG] <= 0, KG] = np.nan                                         # one impossible 0 kg value in the source
    X_all = P.add_features(j)
    demo = X_all[~hist].copy()
    hx = X_all[hist].reset_index(drop=True)
    fail = hx["Test Result"].eq("FAIL")

    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED)
    dev_i, hold_i = next(gss.split(hx, groups=hx.Size))
    dev, hold = hx.iloc[dev_i].reset_index(drop=True), hx.iloc[hold_i].reset_index(drop=True)
    assert not set(dev.Size) & set(hold.Size)
    audit = {**checks, "development tests": len(dev), "development Sizes": int(dev.Size.nunique()), "hold-out tests": len(hold),
             "hold-out Sizes": int(hold.Size.nunique()), "demo (new product) tests": len(demo),
             "protocol x result": pd.crosstab(hx["Protocol Family"], hx["Test Result"]).to_dict(),
             "duration by protocol (median h)": hx.groupby("Protocol Family")[DUR].median().to_dict(),
             "final load missing (historical)": int(hx[KG].isna().sum())}
    print(json.dumps(audit, indent=1, default=str), flush=True)

    # ---------------------------------------------------------------- candidates
    L = learners()
    results = {}
    for target in (DUR, KG):
        keep = dev[target].notna()
        X, y, g, fl = dev[keep].reset_index(drop=True), dev.loc[keep, target].reset_index(drop=True), dev.loc[keep, "Size"].reset_index(drop=True), fail[dev_i][keep.to_numpy()].reset_index(drop=True)
        res = []
        if target == DUR:
            res.append(evaluate("Baseline: overall median", lambda: DummyRegressor(strategy="median"), X, y, g, fl))
            res.append(evaluate("Baseline: median per protocol family", lambda: P.ProtocolMedian(), X, y, g, fl))
            for n, (est, _) in L.items():
                res.append(evaluate(n, lambda e=est: clone(e), X, y, g, fl))
                print(f"[{target}] {res[-1]['model']:38s} MAE {res[-1]['cv_MAE']:.2f}  R2 {res[-1]['cv_R2']:.3f}", flush=True)
        else:
            res.append(evaluate("Baseline: rated load x median ratio", lambda: P.RatioTarget(DummyRegressor(strategy="median")), X, y, g, fl))
            res.append(evaluate("Baseline: rated load x median ratio per protocol", lambda: P.ProtocolMedian(ratio=True), X, y, g, fl))
            for n, (est, _) in L.items():
                res.append(evaluate(f"{n} (direct kg)", lambda e=est: clone(e), X, y, g, fl))
                res.append(evaluate(f"{n} (ratio to rated load)", lambda e=est: P.RatioTarget(clone(e)), X, y, g, fl))
                print(f"[{target}] {n:20s} direct MAE {res[-2]['cv_MAE']:.0f} R2 {res[-2]['cv_R2']:.3f} | ratio MAE {res[-1]['cv_MAE']:.0f} R2 {res[-1]['cv_R2']:.3f}", flush=True)
        # nested tuning of the two best tunable learners
        tab = pd.DataFrame(res)
        tunable = tab[~tab.model.str.startswith(("Baseline", "CatBoost"))].sort_values("cv_MAE").head(2)
        for _, r in tunable.iterrows():
            base = r.model.split(" (")[0]
            est, space = L[base]
            ratio = "(ratio" in r.model
            fac = (lambda e=est: P.RatioTarget(clone(e))) if ratio else (lambda e=est: clone(e))
            sp = {(f"model__{k}" if ratio else k): v for k, v in space.items()}
            res.append(evaluate(f"{r.model} [tuned]", fac, X, y, g, fl, tune=sp))
            print(f"[{target}] {res[-1]['model']:38s} MAE {res[-1]['cv_MAE']:.2f}  R2 {res[-1]['cv_R2']:.3f}", flush=True)
        results[target] = pd.DataFrame(res).sort_values("cv_MAE").reset_index(drop=True)
        results[target].to_csv(OUT / f"cv_comparison_{'duration' if target == DUR else 'final_load'}.csv", index=False)

    # ---------------------------------------------------------------- selection, hold-out (once), final fit
    final, report = {}, {}
    for target in (DUR, KG):
        tab = results[target]
        base_mae = tab[tab.model.str.startswith("Baseline")].cv_MAE.min()
        best = tab[~tab.model.str.startswith("Baseline")].iloc[0]
        simpler = tab[~tab.model.str.startswith("Baseline") & (tab.cv_MAE <= best.cv_MAE * 1.02)]
        order = ["Ridge", "Extra Trees", "Random Forest", "LightGBM", "XGBoost", "CatBoost"]
        chosen = sorted(simpler.model, key=lambda m: (order.index(m.split(" (")[0].split(" [")[0]), "[tuned]" in m))[0]
        tuned_params = None
        factory = _factory_for(chosen, L)
        keep_d, keep_h = dev[target].notna(), hold[target].notna()
        if "[tuned]" in chosen:   # re-run the search on all development Sizes to fix the final hyper-parameters
            base = chosen.split(" (")[0].split(" [")[0]
            ratio = "(ratio" in chosen
            est, space = L[base]
            s = RandomizedSearchCV(P.RatioTarget(clone(est)) if ratio else clone(est), {f"model__{k}" if ratio else k: v for k, v in space.items()},
                                   n_iter=12, scoring="neg_mean_absolute_error", cv=GroupKFold(5, shuffle=True, random_state=SEED),
                                   random_state=SEED, n_jobs=2)
            s.fit(dev[keep_d], dev.loc[keep_d, target], groups=dev.loc[keep_d, "Size"])
            tuned_params = {k: v for k, v in s.best_params_.items()}
            factory = lambda s=s: clone(s.best_estimator_)
        m_dev = factory().fit(dev[keep_d], dev.loc[keep_d, target])
        ph = m_dev.predict(hold[keep_h])
        yh = hold.loc[keep_h, target].to_numpy(float)
        bname = tab[tab.model.str.startswith("Baseline")].iloc[0].model
        bfac = {"Baseline: overall median": lambda: DummyRegressor(strategy="median"),
                "Baseline: median per protocol family": lambda: P.ProtocolMedian(),
                "Baseline: rated load x median ratio": lambda: P.RatioTarget(DummyRegressor(strategy="median")),
                "Baseline: rated load x median ratio per protocol": lambda: P.ProtocolMedian(ratio=True)}[bname]
        pb = bfac().fit(dev[keep_d], dev.loc[keep_d, target]).predict(hold[keep_h])
        fh = hold.loc[keep_h, "Test Result"].eq("FAIL").to_numpy()
        hm, bm = metrics(yh, ph, fail=fh), metrics(yh, pb, fail=fh)
        by_proto = pd.DataFrame({"protocol": hold.loc[keep_h, "Protocol Family"].to_numpy(), "ae": np.abs(yh - ph), "y": yh}).groupby("protocol").agg(
            tests=("ae", "size"), MAE=("ae", "mean"), mean_actual=("y", "mean")).round(2)
        rep = {"selected": chosen, "tuned_params": tuned_params, "cv": best.to_dict() if best.model == chosen else tab[tab.model == chosen].iloc[0].to_dict(),
               "best_baseline": bname, "baseline_cv_MAE": float(base_mae), "holdout": hm, "holdout_baseline": bm,
               "holdout_by_protocol": by_proto.to_dict("index")}
        if target == DUR:
            obs95, pr95 = yh >= 95, ph >= 95
            rep["derived_95h_decision_holdout"] = {"tests": int(len(yh)), "observed >=95 & predicted PASS": int((obs95 & pr95).sum()),
                                                   "observed >=95 & predicted FAIL": int((obs95 & ~pr95).sum()),
                                                   "observed <95 & predicted FAIL": int((~obs95 & ~pr95).sum()),
                                                   "observed <95 & predicted PASS": int((~obs95 & pr95).sum()),
                                                   "recorded failures predicted FAIL": f"{int((fh & ~pr95).sum())}/{int(fh.sum())}"}
        # plots
        fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
        lo, hi = min(yh.min(), ph.min()), max(yh.max(), ph.max())
        ax[0].plot([lo, hi], [lo, hi], color=ORANGE, lw=2)
        ax[0].scatter(yh, ph, s=14, c=np.where(fh, ORANGE, BLUE), alpha=0.6, edgecolors="none")
        unit = "h" if target == DUR else "kg"
        ax[0].set(title=f"{target}: hold-out (orange = recorded FAIL)\nMAE {hm['MAE']:.1f} {unit}, R² {hm['R2']:.3f}", xlabel=f"actual ({unit})", ylabel=f"predicted ({unit})")
        ax[1].scatter(ph, yh - ph, s=14, color=BLUE, alpha=0.6, edgecolors="none")
        ax[1].axhline(0, color=ORANGE, lw=2)
        ax[1].set(title="Residual vs predicted", xlabel=f"predicted ({unit})", ylabel=f"actual - predicted ({unit})")
        fig.tight_layout()
        fig.savefig(OUT / f"holdout_{'duration' if target == DUR else 'final_load'}.png")
        plt.close(fig)
        # final model on all historical tests (hold-out already scored)
        keep_all = hx[target].notna()
        m_final = factory().fit(hx[keep_all], hx.loc[keep_all, target])
        joblib.dump(m_final, MOD / ("duration_model.joblib" if target == DUR else "final_load_model.joblib"))
        final[target], report[target] = m_final, rep
        print(target, "selected", chosen, "| hold-out", {k: round(v, 3) for k, v in hm.items()}, "| baseline", {k: round(v, 3) for k, v in bm.items()}, flush=True)

    # ---------------------------------------------------------------- importance (tree models: native contributions)
    imp = {}
    for target, m in final.items():
        inner = m.model_ if isinstance(m, P.RatioTarget) else m
        try:
            if isinstance(inner, P.CatBoostNative):
                from catboost import Pool
                Z = inner._X(hx)
                sv = inner.model_.get_feature_importance(Pool(Z, cat_features=list(range(len(P.NUMERIC), Z.shape[1]))), type="ShapValues")[:, :-1]
                names = list(Z.columns)
            else:
                pipe = inner
                Zt = np.asarray(pipe.named_steps["pre"].transform(hx), float)
                names = list(pipe.named_steps["pre"].get_feature_names_out())
                est = pipe.named_steps["model"]
                if est.__class__.__name__ == "LGBMRegressor":
                    sv = est.predict(Zt, pred_contrib=True)[:, :-1]
                elif est.__class__.__name__ == "XGBRegressor":
                    import xgboost
                    sv = est.get_booster().predict(xgboost.DMatrix(Zt), pred_contribs=True)[:, :-1]
                elif hasattr(est, "coef_"):
                    sv = (Zt - Zt.mean(0)) * est.coef_
                else:
                    import shap
                    sv = shap.TreeExplainer(est).shap_values(Zt[:300], check_additivity=False)
            srcs = P.NUMERIC + P.FEATURES_CATEGORICAL
            key = lambda n: next((s for s in sorted(srcs, key=len, reverse=True) if n.replace("missingindicator_", "").startswith(s)), n)
            s = pd.DataFrame(np.abs(sv), columns=[key(n) for n in names]).T.groupby(level=0).sum().T.mean().sort_values(ascending=False)
            imp[target] = s
            s.rename("mean_abs_contribution").to_csv(OUT / f"importance_{'duration' if target == DUR else 'final_load'}.csv")
        except Exception as e:   # importance is informative only; never blocks the artifacts
            imp[target] = pd.Series(dtype=float)
            print("importance skipped:", e)

    # ---------------------------------------------------------------- demo: new product tests
    demo_pred = pd.concat([demo[["Test ID", "Size", "Protocol Family", "Observed Hours", "Test Result"]].reset_index(drop=True),
                           P.predict(demo).reset_index(drop=True)], axis=1)
    demo_pred.to_csv(OUT / "new_product_tests_predictions.csv", index=False)
    json.dump({"audit": audit, "report": report}, open(OUT / "summary.json", "w"), indent=2, default=str)
    write_readme(audit, results, report, imp, demo_pred)
    print(demo_pred.to_string(index=False))
    print(f"done in {(time.time() - t0) / 60:.1f} min")


def _factory_for(name, L):
    if name.startswith("Baseline"):
        raise ValueError
    base = name.split(" (")[0].split(" [")[0]
    est = L[base][0]
    if "(ratio" in name:
        return lambda: P.RatioTarget(clone(est))
    return lambda: clone(est)


def write_readme(audit, results, report, imp, demo):
    f = lambda v, n=2: "" if v is None or (isinstance(v, float) and np.isnan(v)) else (f"{v:.{n}f}" if isinstance(v, float) else str(v))
    L = ["# Endurance predictor v2: Total Duration (hrs) and Final Stage Load (kg)", "",
         "Data: `data/Endurance_Model_Clean_Database(Test_Level).csv` (813 tests, read-only). Final Stage Load (kg) is not in that "
         "file; it is joined from `data/Endurance_Database(Endurance_Data).csv` by Row ID (= the clean file's H-#### number; "
         f"Size {audit['Size identical']:.0%}, OD {audit['Tyre OD identical']:.0%} and hours {audit['Observed Hours = original Total Duration']:.0%} identical). "
         "The 8 'New product tests' have no final-load value and are used as a demonstration set.", "",
         f"Validation: Size-grouped hold-out ({audit['hold-out tests']} tests, {audit['hold-out Sizes']} Sizes, scored once) and "
         f"GroupKFold(5) x 3 by Size on the {audit['development tests']} development tests ({audit['development Sizes']} Sizes). "
         "Inputs: the design, as-tested and test-condition columns of the clean file, the planned `Protocol Family`, and 8 "
         "engineered ratios. Blanks are allowed (boosted trees route them natively; other models impute inside the pipeline).", ""]
    for target, name in ((DUR, "Total Duration (hrs)"), (KG, "Final Stage Load (kg)")):
        r = report[target]
        L += [f"## {name}", "", f"**Selected: {r['selected']}** (lowest CV MAE; within 2% the simpler model wins).", "",
              "| | MAE | RMSE | R² | MAPE % | MAE on recorded failures |", "|---|---|---|---|---|---|",
              f"| Hold-out, selected model | {f(r['holdout']['MAE'])} | {f(r['holdout']['RMSE'])} | {f(r['holdout']['R2'], 3)} | {f(r['holdout']['MAPE_%'], 1)} | {f(r['holdout'].get('MAE_failed_tests'))} |",
              f"| Hold-out, {r['best_baseline']} | {f(r['holdout_baseline']['MAE'])} | {f(r['holdout_baseline']['RMSE'])} | {f(r['holdout_baseline']['R2'], 3)} | {f(r['holdout_baseline']['MAPE_%'], 1)} | {f(r['holdout_baseline'].get('MAE_failed_tests'))} |", "",
              "Hold-out MAE by protocol family:", "", "| protocol | tests | MAE | mean actual |", "|---|---|---|---|"]
        L += [f"| {p} | {v['tests']} | {v['MAE']} | {v['mean_actual']} |" for p, v in r["holdout_by_protocol"].items()]
        if "derived_95h_decision_holdout" in r:
            L += ["", "Derived 95-hour decision on the hold-out (predicted >= 95 h = PASS): " + json.dumps(r["derived_95h_decision_holdout"])]
        tab = results[target]
        L += ["", "Cross-validated comparison (development set):", "", "| model | CV MAE | ± | CV R² | ± | MAE on failures | tuning |", "|---|---|---|---|---|---|---|"]
        L += [f"| {t.model} | {f(t.cv_MAE)} | {f(t.cv_MAE_std)} | {f(t.cv_R2, 3)} | {f(t.cv_R2_std, 3)} | {f(getattr(t, 'cv_MAE_failed_tests', None))} | {t.tuned} |" for t in tab.itertuples()]
        if len(imp.get(target, [])):
            L += ["", "Top drivers (mean |contribution|, final model): " + ", ".join(f"{k} ({v:.3g})" for k, v in imp[target].head(10).items())]
        L += [f"", f"![]({'outputs/holdout_duration.png' if target == DUR else 'outputs/holdout_final_load.png'})", ""]
    L += ["## New product tests (demonstration)", "", "| Test ID | Size | Protocol | Observed h | Result | Predicted h | Predicted load kg | Predicted load % | Derived |",
          "|---|---|---|---|---|---|---|---|---|"]
    L += [f"| {r['Test ID']} | {r.Size} | {r['Protocol Family'][:1]} | {r['Observed Hours']} | {r['Test Result']} | {r.predicted_total_duration_h} | "
          f"{r.predicted_final_stage_load_kg:.0f} | {r.predicted_final_stage_load_pct} | {r.derived_result_95h} |" for _, r in demo.iterrows()]
    L += ["", "## Use", "", "```bash", "python predictor.py input.csv predictions.csv", "```", "",
          "Input: rows with the clean file's columns (any subset of design parameters may be blank). Output: predicted total "
          "duration (h), final stage load (kg and % of rated load), and PASS/FAIL derived as predicted duration >= 95 h.", "",
          "## Limitations", "",
          "- Total Duration mixes failure times with planned stop times. `Protocol Family` is the only planned-schedule input in "
          "the clean file; the planned length within a family (e.g. 95 h vs 150 h in family A) is not recorded, so part of the "
          "duration variance cannot be explained by any pre-test input.",
          "- PASS tests stopped before their planned end are treated as observed durations (no stop reason is recorded).",
          "- Final Stage Load is mostly the rated load times the schedule step reached; the model's gain over the rated-load baseline is reported above.",
          "- Final models are refitted on all 805 historical tests after the hold-out was scored once."]
    (HERE / "README.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
