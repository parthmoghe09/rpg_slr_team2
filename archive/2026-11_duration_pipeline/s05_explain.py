"""Step 5: SHAP explainability for the final model (global, local, dependence, plausibility checks).

Works for single models and for the mean / stacking ensembles: member SHAP values are mapped back to source features
and combined with the ensemble weights (mean: 1/n; stacking: the non-negative meta-learner coefficients), which is
exact for a linear combination of member outputs. With a log target, contributions are in log(1 + hours).
"""

from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from scipy import stats
from sklearn.compose import TransformedTargetRegressor

import config as K
import features as F
import modelling as M
from report import BLUE, INK, MUTED, ORANGE, Md, dump, plt, save

OUT = K.OUT / "05_explain"
CMAP = LinearSegmentedColormap.from_list("blue_gray_orange", [BLUE, "#c9c8c2", ORANGE])

# Directions with a clear physical argument; everything else is reported without a prior.
EXPECTED = {
    "FE Carcass Strength per Load": (+1, "more cord strength per kgf of rated load should run longer"),
    "FE Bead Wires per Load": (+1, "more bead anchoring per kgf should run longer"),
    "FE Breaker Reinforcement": (+1, "denser crown reinforcement should resist crown failures"),
    "FE Load per Pressure": (-1, "more load per psi means more deflection and heat"),
    "Ply Rating (num)": (+1, "higher ply rating = stronger carcass"),
    "Qty of Plies": (+1, "more plies = stronger carcass"),
}


def to_source(name: str, sources: list[str]) -> str:
    if name.startswith("missingindicator_"):
        name = name[len("missingindicator_"):]
    if name in sources:
        return name
    return next((s for s in sorted(sources, key=len, reverse=True) if name.startswith(s)), name)


def unwrap(est):
    return (est.regressor_, True) if isinstance(est, TransformedTargetRegressor) else (est, False)


def member_shap(est, X: pd.DataFrame, background: pd.DataFrame, sources: list[str]):
    """Returns (source-level SHAP DataFrame, base values, indicator share) in the member's output space."""
    pipe, _ = unwrap(est)
    pre, sel, model = pipe.named_steps["pre"], pipe.named_steps["select"], pipe.named_steps["model"]
    Xt, Bt = pre.transform(X), pre.transform(background)
    names = np.asarray(pre.get_feature_names_out())
    if sel != "passthrough":
        Xt, Bt, names = Xt[:, sel.support_], Bt[:, sel.support_], names[sel.support_]
    Xt, Bt = np.asarray(Xt, float), np.asarray(Bt, float)
    kind = model.__class__.__name__
    if kind == "LGBMRegressor":
        c = model.predict(Xt, pred_contrib=True)
        sv, base = c[:, :-1], c[:, -1]
    elif kind == "XGBRegressor":
        import xgboost
        c = model.get_booster().predict(xgboost.DMatrix(Xt), pred_contribs=True)
        sv, base = c[:, :-1], c[:, -1]
    elif kind == "CatBoostRegressor":
        from catboost import Pool
        c = model.get_feature_importance(Pool(Xt), type="ShapValues")
        sv, base = c[:, :-1], c[:, -1]
    elif kind in ("Ridge", "ElasticNet", "LinearRegression"):
        mu = Bt.mean(axis=0)
        sv = (Xt - mu) * model.coef_
        base = np.full(len(Xt), model.intercept_ + float(mu @ model.coef_))
    else:
        import shap
        ex = shap.TreeExplainer(model)
        sv = ex.shap_values(Xt, check_additivity=False)
        base = np.full(len(Xt), float(np.ravel(ex.expected_value)[0]))
    frame = pd.DataFrame(sv, columns=names)
    ind_share = float(np.abs(frame.loc[:, [n.startswith("missingindicator_") for n in names]]).sum().sum()
                      / max(np.abs(frame).sum().sum(), 1e-12))
    frame.columns = [to_source(n, sources) for n in names]
    return frame.T.groupby(level=0).sum().T.reindex(columns=sources, fill_value=0.0), base, ind_share


def explain(model, X, background, sources):
    """Combines member explanations according to the ensemble type. Returns shap frame, base, output-space prediction."""
    if isinstance(model, M.GroupStackingRegressor):
        parts = [member_shap(m, X, background, sources) for m in model.fitted_]
        w, b0 = model.meta_.coef_, model.meta_.intercept_
    elif isinstance(model, M.MeanEnsemble):
        parts = [member_shap(m, X, background, sources) for m in model.fitted_]
        w, b0 = np.full(len(parts), 1 / len(parts)), 0.0
    else:
        parts, w, b0 = [member_shap(model, X, background, sources)], np.array([1.0]), 0.0
    sv = sum(wi * p[0] for wi, p in zip(w, parts))
    base = b0 + sum(wi * p[1] for wi, p in zip(w, parts))
    return sv, base, float(np.mean([p[2] for p in parts])), w


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = json.loads((K.OUT / "04_final" / "final_model_metadata.json").read_text())
    model = joblib.load(K.OUT / "04_final" / "final_model.joblib")
    df = pd.read_csv(K.CLEAN_DIR / "endurance_clean.csv", low_memory=False)
    dev, hold = df[df.partition == "development"].reset_index(drop=True), df[df.partition == "holdout"].reset_index(drop=True)
    num, cat = meta["features_numeric"], meta["features_categorical"]
    sources = num + cat
    Xd, Xh = dev[sources], hold[sources]
    log_target = bool(meta["spec"].get("log_target") or any(m.get("log_target") for m in meta["spec"].get("members", [])))
    unit = "log(1 + hours)" if log_target else "hours"

    # Global importance on development rows (what the model learned) and hold-out rows (unseen designs).
    sv_d, base_d, ind_share, w = explain(model, Xd, Xd, sources)
    sv_h, base_h, _, _ = explain(model, Xh, Xd, sources)
    pred_h = model.predict(Xh)
    out_space = np.log1p(pred_h) if log_target else pred_h
    additivity = float(np.max(np.abs(sv_h.sum(axis=1) + base_h - out_space)))
    imp = pd.DataFrame({"mean_abs_shap_development": sv_d.abs().mean(), "mean_abs_shap_holdout": sv_h.abs().mean()})
    imp = imp.sort_values("mean_abs_shap_development", ascending=False)
    imp["group"] = [next((g for g, cols in K.FEATURE_GROUPS.items() if f in cols), "engineered") for f in imp.index]
    imp.to_csv(OUT / "shap_global_importance.csv")
    grp = imp.groupby("group")[["mean_abs_shap_development"]].sum().sort_values("mean_abs_shap_development", ascending=False)
    grp["share"] = grp.iloc[:, 0] / grp.iloc[:, 0].sum()

    top = imp.head(20)[::-1]
    fig, ax = plt.subplots(figsize=(9, 7))
    ax.barh([t[:46] for t in top.index], top.mean_abs_shap_development, color=BLUE, height=0.7)
    ax.set(title=f"Global SHAP importance (development rows)", xlabel=f"mean |SHAP| ({unit})")
    ax.tick_params(axis="y", labelsize=8)
    ax.grid(False, axis="y")
    save(fig, OUT / "shap_global_importance.png")

    import shap
    order = list(imp.index[:15])
    Xnum = Xd[order].apply(lambda s: pd.to_numeric(s, errors="coerce") if s.name in num else s.astype("category").cat.codes.replace(-1, np.nan))
    plt.figure()
    shap.summary_plot(sv_d[order].to_numpy(), Xnum, feature_names=[o[:40] for o in order], show=False, cmap=CMAP,
                      plot_size=(10, 7), max_display=15)
    plt.title(f"SHAP values per test (development rows), colour = feature value; units: {unit}", color=INK, fontsize=10, loc="left")
    plt.savefig(OUT / "shap_beeswarm.png", dpi=130, bbox_inches="tight")
    plt.close("all")

    # Dependence and plausibility for the top features.
    plaus, t6 = [], [f for f in imp.index[:12]]
    fig, axes = plt.subplots(2, 3, figsize=(15, 8))
    for a, f in zip(np.ravel(axes), t6[:6]):
        xv = Xnum[f] if f in Xnum else pd.to_numeric(Xd[f], errors="coerce")
        a.scatter(xv, sv_d[f], s=10, color=BLUE, alpha=0.5, edgecolors="none")
        a.axhline(0, color=MUTED, linewidth=0.8)
        a.set(title=f[:44], xlabel="feature value" + (" (category code)" if f in cat else ""), ylabel=f"SHAP ({unit})")
    save(fig, OUT / "shap_dependence_top6.png")
    for f in t6:
        xv = pd.to_numeric(Xd[f], errors="coerce") if f in num else None
        rho = stats.spearmanr(xv, sv_d[f], nan_policy="omit").statistic if xv is not None and xv.notna().sum() > 20 else np.nan
        exp = EXPECTED.get(f)
        verdict = "no physical prior" if exp is None or np.isnan(rho) else ("consistent" if np.sign(rho) == exp[0] else "OPPOSITE to expectation")
        plaus.append({"feature": f, "mean |SHAP|": imp.at[f, "mean_abs_shap_development"],
                      "Spearman(value, SHAP)": rho, "direction": "" if np.isnan(rho) else ("higher -> longer" if rho > 0 else "higher -> shorter"),
                      "share of rows blank": float(Xd[f].isna().mean()), "expected": "" if exp is None else exp[1], "verdict": verdict})
    plaus = pd.DataFrame(plaus)
    plaus.to_csv(OUT / "plausibility_checks.csv", index=False)

    # Local explanations on representative hold-out tests.
    yh = hold[K.TARGET].to_numpy()
    err = yh - pred_h
    picks = {"closest to median error": int(np.argmin(np.abs(err - np.median(err)))), "best prediction": int(np.argmin(np.abs(err))),
             "largest over-prediction": int(np.argmin(err)), "largest under-prediction": int(np.argmax(err))}
    fig, axes = plt.subplots(2, 2, figsize=(15, 9))
    local = []
    for a, (label, i) in zip(np.ravel(axes), picks.items()):
        s = sv_h.iloc[i]
        s = s[s.abs().sort_values(ascending=False).index[:10]][::-1]
        a.barh([f"{n[:34]} = {hold.at[i, n] if not isinstance(hold.at[i, n], float) else round(hold.at[i, n], 2)}" for n in s.index],
               s.values, color=[ORANGE if v > 0 else BLUE for v in s.values], height=0.7)
        a.axvline(0, color=MUTED, linewidth=0.8)
        a.set_title(f"{label}: {hold.at[i, K.GROUP]}  actual {yh[i]:.1f} h, predicted {pred_h[i]:.1f} h\n"
                    f"base {base_h[i]:.2f}, contributions in {unit} (orange raises, blue lowers)", fontsize=9)
        a.tick_params(axis="y", labelsize=7)
        a.grid(False, axis="y")
        local.append({"case": label, "Size": hold.at[i, K.GROUP], "actual_h": yh[i], "predicted_h": pred_h[i],
                      "top_contributions": {k: round(float(v), 4) for k, v in sv_h.iloc[i].abs().sort_values(ascending=False).head(5).items()}})
    save(fig, OUT / "shap_local_explanations.png")

    dump({"unit": unit, "additivity_max_abs_error_holdout": additivity, "ensemble_weights": list(map(float, w)),
          "share_of_attribution_on_missing_indicators": ind_share, "group_share": grp["share"].round(4).to_dict(),
          "top_features": imp.head(15).round(5).to_dict("index"), "local_cases": local}, OUT / "shap_summary.json")

    md = Md("SHAP explainability report")
    md.p(f"Model: **{meta['selected_candidate']}**. Contributions are in {unit}"
         + (" (additive in log space, i.e. multiplicative in hours)" if log_target else "") + ". "
         f"Additivity check on the hold-out (sum of SHAP + base vs model output): max deviation {additivity:.4f}"
         + (" (ensembles of log-target members combine in hours, so additivity in log space is approximate)" if log_target and len(w) > 1 else "") + ".")
    md.h("Global importance").img("shap_global_importance.png").img("shap_beeswarm.png")
    md.t(imp.head(20).round(4), index=True)
    md.p("Share of total attribution by feature group:")
    md.t(grp.round(4), index=True)
    md.p(f"Share of attribution carried by missing-value indicator columns: {ind_share:.1%}.")
    md.h("Dependence and physical plausibility").img("shap_dependence_top6.png")
    md.t(plaus.round(3))
    md.h("Local explanations (hold-out)").img("shap_local_explanations.png")
    md.write(OUT / "shap_report.md")
    print(imp.head(12).round(4).to_string())
    print("additivity:", additivity, "| group share:", grp["share"].round(3).to_dict())


if __name__ == "__main__":
    main()
