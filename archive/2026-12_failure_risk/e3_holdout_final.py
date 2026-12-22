"""Endurance step 3: ONE hold-out evaluation per target using the frozen shortlist and reliability rules from step 2.
Saves a model only for targets that pass their rule; reports every target, including those that do not.
Outputs: outputs/03_holdout/."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common as C  # noqa: E402
import config as K  # noqa: E402
import e2_experiments as X2  # noqa: E402
import emodels as E  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs" / "03_holdout"


def shap_importance(model, Xs, sources):
    """Mean |SHAP| per source feature (TreeSHAP via each library's native implementation)."""
    if isinstance(model, E.XGBSurvival):
        import xgboost
        Xt = np.asarray(model.pre_.transform(Xs), float)
        names = model.pre_.get_feature_names_out()
        sv = model.booster_.predict(xgboost.DMatrix(Xt), pred_contribs=True)[:, :-1]
    else:
        pre, est = model.named_steps["pre"], model.named_steps["model"]
        Xt = np.asarray(pre.transform(Xs), float)
        names = pre.get_feature_names_out()
        cls = est.__class__.__name__
        if cls.startswith("CatBoost"):
            from catboost import Pool
            sv = est.get_feature_importance(Pool(Xt), type="ShapValues")[:, :-1]
        elif cls.startswith("LGBM"):
            sv = est.predict(Xt, pred_contrib=True)[:, :-1]
        elif cls.startswith("XGB"):
            import xgboost
            sv = est.get_booster().predict(xgboost.DMatrix(Xt), pred_contribs=True)[:, :-1]
        else:
            import shap
            sv = shap.TreeExplainer(est).shap_values(Xt, check_additivity=False)
            sv = sv[1] if isinstance(sv, list) else sv
            sv = sv[:, :, 1] if sv.ndim == 3 else sv
    fr = pd.DataFrame(np.abs(sv), columns=[C.source_feature(n, sources) for n in names])
    return fr.T.groupby(level=0).sum().T.mean().sort_values(ascending=False)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    counter = OUT / "holdout_evaluation_count.json"
    count = json.loads(counter.read_text())["count"] + 1 if counter.exists() else 1
    C.dump({"count": count, "last_run": time.strftime("%Y-%m-%d %H:%M:%S")}, counter)
    short = json.loads((HERE / "outputs" / "02_experiments" / "shortlist.json").read_text())
    df = pd.read_csv(HERE / "data_clean" / "endurance_targets.csv", low_memory=False)
    results, md = [], C.Md("Endurance: one-time hold-out evaluation per target")
    md.p(f"Shortlist frozen {short['registered_at']}; hold-out evaluation count {count}. Rules: {json.dumps(short['rules'])}")
    aft_prob = None

    for target, s in short["targets"].items():
        spec = X2.TARGETS[target]
        kind = s["kind"]
        rows = spec["rows"](df)
        dev, hold = df[rows & (df.partition == "development")].reset_index(drop=True), df[rows & (df.partition == "holdout")].reset_index(drop=True)
        yd, yh = dev[s["y"]].astype(float), hold[s["y"]].astype(float).to_numpy()
        num, cat = s["features_numeric"], s["features_categorical"]
        model = X2.build(kind, s["learner"], num, cat, s["params"]).fit(dev, yd)
        row = {"target": target, "kind": kind, "model": f"{s['learner']} / {s['feature_set']}", "dev_rows": len(dev),
               "holdout_rows": len(hold), "holdout_groups": int(hold[K.GROUP].nunique())}
        if kind == "regression":
            p = model.predict(hold)
            m = C.reg_metrics(yh, p)
            b = s["baseline"]
            bnum, bcat = X2.feature_sets()[b["feature_set"]]
            bp = X2.build(kind, b["learner"], bnum, bcat).fit(dev, yd).predict(hold)
            bm = C.reg_metrics(yh, bp)
            skill_h = 1 - m["MAE"] / bm["MAE"]
            ok = s["cv_skill_vs_baseline"] >= 0.2 and skill_h >= 0.2 and m["R2"] >= 0.5
            row.update({**{f"holdout_{k}": v for k, v in m.items()}, "baseline": b["learner"], "baseline_holdout_MAE": bm["MAE"],
                        "baseline_holdout_R2": bm["R2"], "cv_skill": s["cv_skill_vs_baseline"], "holdout_skill": skill_h,
                        "cv_MAE": s["cv"]["cv_MAE_mean"], "cv_R2": s["cv"].get("cv_R2_mean")})
            C.scatter_actual_pred(yh, p, "", f"{target}: hold-out (MAE {m['MAE']:.2f}, R2 {m['R2']:.3f})", OUT / f"{target}_actual_vs_predicted.png")
        elif kind == "classification":
            p = model.predict_proba(hold)[:, 1]
            m = C.clf_metrics(yh, p, s["threshold"])
            ok = s["cv"]["cv_ROC_AUC_mean"] >= 0.75 and m["ROC_AUC"] >= 0.75 and m["PR_AUC"] >= 2 * m["prevalence"]
            row.update({**{f"holdout_{k}": v for k, v in m.items()}, "cv_ROC_AUC": s["cv"]["cv_ROC_AUC_mean"],
                        "cv_PR_AUC": s["cv"].get("cv_PR_AUC_mean")})
            fig, ax = C.plt.subplots(figsize=(4.2, 3.8))
            cm = np.array([[m["TN"], m["FP"]], [m["FN"], m["TP"]]])
            ax.imshow(cm, cmap=C.matplotlib.colors.LinearSegmentedColormap.from_list("c", ["#f6f5f2", C.BLUE]))
            for (i, j), v in np.ndenumerate(cm):
                ax.text(j, i, str(v), ha="center", va="center", color=C.INK, fontsize=12)
            neg, pos = ("survived 95 h", "failed < 95 h") if target == "fail_before_95h" else ("PASS", "FAIL")
            ax.set_xticks([0, 1], [f"pred {neg}", f"pred {pos}"], fontsize=7)
            ax.set_yticks([0, 1], [f"actual {neg}", f"actual {pos}"], fontsize=7)
            ax.set_title(f"{target}\nthreshold {s['threshold']:.2f} (chosen on dev OOF)", fontsize=9)
            ax.grid(False)
            C.save(fig, OUT / f"{target}_confusion_matrix.png")
        else:
            risk = model.predict(hold)
            ci = C.concordance(np.abs(yh), (yh > 0).astype(int), risk)
            ok = s["cv"]["cv_C_index_mean"] >= 0.70 and ci >= 0.70
            row.update({"holdout_C_index": ci, "cv_C_index": s["cv"]["cv_C_index_mean"]})
            if isinstance(model, E.XGBSurvival) and model.objective == "aft":
                lab = hold["fail_before_95h"]
                k = lab.notna().to_numpy()
                aft_prob = C.clf_metrics(lab[k].astype(int), model.prob_fail_before(hold[k], 95.0))
                row["AFT P(fail<95h) hold-out ROC_AUC vs 95-h label"] = aft_prob["ROC_AUC"]
        row["reliable"] = bool(ok)
        if ok:
            joblib.dump(model, OUT / f"model_{target}.joblib")
            sample = hold.sample(min(len(hold), 300), random_state=C.SEED)
            imp = shap_importance(model, sample, num + cat)
            imp.rename("mean_abs_shap").to_csv(OUT / f"shap_{target}.csv")
            C.barh(imp.head(20), f"{target}: mean |SHAP| on hold-out", "mean |SHAP|", OUT / f"shap_{target}.png")
            row["top_features"] = ", ".join(imp.head(6).index)
            C.dump({"target": target, "spec": s, "holdout": row, "versions": C.versions(),
                    "usage": "joblib.load -> predict / predict_proba on rows of data_clean/endurance_targets.csv (cleaned)"},
                   OUT / f"model_{target}_metadata.json")
        else:
            row["top_features"] = ""
        results.append(row)
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()}, flush=True)

    res = pd.DataFrame(results)
    res.to_csv(OUT / "holdout_results.csv", index=False)
    md.t(res.drop(columns=[c for c in res.columns if res[c].isna().all()]), nd=3)
    for f in sorted(OUT.glob("*.png")):
        md.img(f.name)
    md.write(OUT / "holdout_report.md")


if __name__ == "__main__":
    main()
