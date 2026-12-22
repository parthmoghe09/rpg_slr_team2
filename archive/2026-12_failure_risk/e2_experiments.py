"""Endurance step 2: all targets on the DEVELOPMENT rows (hold-out never read). For each target: baselines and
candidate learners on two pre-test feature sets, nested tuning of the winner, decision threshold (classifiers) chosen
on out-of-fold predictions, and a frozen shortlist + reliability rules for the one-time hold-out step.

Feature set A: tyre design / construction / geometry / rim / pressure / rated load (+ engineered).
Feature set B: A + the verified planned stage-1 settings (load kg, load %, speed). Nothing from stages that depend on
the outcome. Outputs: outputs/02_experiments/.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import loguniform, randint, uniform
from sklearn.model_selection import GroupKFold, RandomizedSearchCV

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common as C  # noqa: E402
import config as K  # noqa: E402
import emodels as E  # noqa: E402
import features as F  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs" / "02_experiments"
STAGE1 = ["Stage 1 Load (kg)", "Stage 1 Load %", "Stage 1 Speed (km/h)"]
RULES = {
    "regression": "CV MAE >= 20% below the best baseline's CV MAE, AND hold-out MAE >= 20% below that baseline's hold-out "
                  "MAE, AND hold-out R2 >= 0.5",
    "classification": "CV ROC-AUC >= 0.75 AND hold-out ROC-AUC >= 0.75 AND hold-out PR-AUC >= 2 x prevalence",
    "survival": "CV concordance >= 0.70 AND hold-out concordance >= 0.70",
}
TARGETS = {
    "total_duration": {"kind": "regression", "y": K.TARGET, "rows": lambda d: d[K.TARGET].notna()},
    "final_stage_load_pct": {"kind": "regression", "y": "Final Stage Load %", "rows": lambda d: d["Final Stage Load %"] > 0},
    "final_stage_load_kg": {"kind": "regression", "y": "Final Stage Load (kg)", "rows": lambda d: d["Final Stage Load (kg)"] > 0},
    "test_result_recorded": {"kind": "classification", "y": "failed_recorded", "rows": lambda d: d["failed_recorded"].notna()},
    "fail_before_95h": {"kind": "classification", "y": "fail_before_95h", "rows": lambda d: d["fail_before_95h"].notna()},
    "time_to_failure": {"kind": "survival", "y": "survival_target", "rows": lambda d: d["survival_target"].notna() & d["failed_recorded"].notna()},
}
REG_LEARNERS = ["Dummy (median)", "Ridge", "ExtraTrees", "LightGBM", "CatBoost", "XGBoost"]
CLF_LEARNERS = ["Dummy (prior)", "Logistic (balanced)", "RandomForest (balanced)", "ExtraTrees (balanced)", "LightGBM", "CatBoost", "XGBoost"]
SURV_LEARNERS = {"XGB Cox": {"objective": "cox"}, "XGB AFT (normal)": {"objective": "aft", "distribution": "normal"},
                 "XGB AFT (logistic)": {"objective": "aft", "distribution": "logistic"}}
SPACES = {
    "LightGBM": {"n_estimators": randint(100, 900), "learning_rate": loguniform(0.01, 0.1), "num_leaves": randint(4, 32),
                 "min_child_samples": randint(5, 60), "colsample_bytree": uniform(0.3, 0.7), "reg_lambda": loguniform(0.01, 30)},
    "ExtraTrees": {"min_samples_leaf": randint(1, 20), "max_features": uniform(0.2, 0.8), "n_estimators": randint(300, 800)},
    "ExtraTrees (balanced)": {"min_samples_leaf": randint(1, 20), "max_features": uniform(0.2, 0.8), "n_estimators": randint(300, 800)},
    "RandomForest (balanced)": {"min_samples_leaf": randint(1, 20), "max_features": uniform(0.2, 0.8), "n_estimators": randint(300, 800)},
    "CatBoost": {"iterations": randint(200, 1000), "learning_rate": loguniform(0.01, 0.1), "depth": randint(3, 8),
                 "l2_leaf_reg": loguniform(1, 30)},
    "XGBoost": {"n_estimators": randint(150, 900), "learning_rate": loguniform(0.01, 0.1), "max_depth": randint(2, 6),
                "min_child_weight": randint(1, 20), "subsample": uniform(0.5, 0.5), "colsample_bytree": uniform(0.3, 0.7)},
    "Logistic (balanced)": {"C": loguniform(1e-3, 10)},
    "Ridge": {},
    "survival": {"n_estimators": randint(100, 800), "learning_rate": loguniform(0.01, 0.1), "max_depth": randint(2, 5),
                 "min_child_weight": randint(1, 20), "subsample": uniform(0.5, 0.5), "colsample_bytree": uniform(0.3, 0.7)},
}
LOG, PER = [], []


def feature_sets():
    num, cat = F.feature_lists(engineered=True)
    return {"A design": (num, cat), "B design + stage-1 settings": (num + STAGE1, cat)}


def build(kind, learner, num, cat, params=None):
    params = params or {}
    if kind == "regression":
        if learner == "Baseline: median per stage-1 load step":
            return E.StepBaseline()
        if learner == "Baseline: rated load x median ratio":
            return E.ScaleBaseline()
        return E.regressor(learner, num, cat, **params)
    if kind == "classification":
        return E.classifier(learner, num, cat, **params)
    return E.XGBSurvival(num, cat, **SURV_LEARNERS[learner], **params)


def scorer(kind):
    if kind == "regression":
        return lambda y, p: C.reg_metrics(y, p)
    if kind == "classification":
        return lambda y, p: {k: v for k, v in C.clf_metrics(y, p).items() if k in ("ROC_AUC", "PR_AUC", "Brier", "prevalence")}
    return lambda y, p: {"C_index": C.concordance(np.abs(y), (np.asarray(y) > 0).astype(int), p)}


PRIMARY = {"regression": ("cv_MAE_mean", 1), "classification": ("cv_ROC_AUC_mean", -1), "survival": ("cv_C_index_mean", -1)}


def run(target, kind, learner, fset, num, cat, X, y, splits):
    predict = "predict_proba" if kind == "classification" else "predict"
    oof, per, sec = C.cv_predict(lambda: build(kind, learner, num, cat), X, y, splits, predict=predict)
    summ, frame = C.summarise(per, y, scorer(kind))
    LOG.append({"target": target, "kind": kind, "learner": learner, "feature_set": fset, **summ, "splits": len(splits), "seconds": sec})
    PER.append(frame.assign(target=target, learner=learner, feature_set=fset))
    key, _ = PRIMARY[kind]
    print(f"[{target}] {learner:38s} {fset:28s} {key.replace('cv_', '').replace('_mean', '')} {summ.get(key, np.nan):8.3f} "
          f"+/- {summ.get(key.replace('mean', 'std'), np.nan):.3f} ({sec}s)", flush=True)
    return oof


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    df = pd.read_csv(HERE / "data_clean" / "endurance_targets.csv", low_memory=False)
    dev_all = df[df.partition == "development"].reset_index(drop=True)
    fsets = feature_sets()
    shortlist, oofs, tuning = {}, {}, []
    for target, spec in TARGETS.items():
        kind = spec["kind"]
        dev = dev_all[spec["rows"](dev_all)].reset_index(drop=True)
        y, g = dev[spec["y"]].astype(float), dev[K.GROUP]
        splits = C.group_splits(g, folds=5, repeats=3)
        C.dump(C.split_table(g, splits), OUT / f"cv_splits_{target}.json")
        learners = REG_LEARNERS if kind == "regression" else CLF_LEARNERS if kind == "classification" else list(SURV_LEARNERS)
        for fset, (num, cat) in fsets.items():
            for learner in learners:
                if learner.startswith("Dummy") and fset.startswith("B"):
                    continue
                oofs[(target, learner, fset)] = run(target, kind, learner, fset, num, cat, dev, y, splits)
        if kind == "regression":
            num, cat = fsets["B design + stage-1 settings"]
            run(target, kind, "Baseline: median per stage-1 load step", "B design + stage-1 settings", num, cat, dev, y, splits)
            if target == "final_stage_load_kg":
                run(target, kind, "Baseline: rated load x median ratio", "A design", num, cat, dev, y, splits)
        if kind == "survival":
            for fset in fsets:
                LOG.append({"target": target, "kind": kind, "learner": "Baseline: constant risk", "feature_set": fset,
                            "cv_C_index_mean": 0.5, "cv_C_index_std": 0.0, "splits": len(splits), "seconds": 0})

        # ---------------------------------------------------------- winner + nested tuning
        key, sign = PRIMARY[kind]
        cand = pd.DataFrame([r for r in LOG if r["target"] == target and not r["learner"].startswith(("Dummy", "Baseline"))])
        best = cand.sort_values(key, ascending=(sign == 1)).iloc[0]
        learner, fset = best.learner, best.feature_set
        num, cat = fsets[fset]
        space_key = "survival" if kind == "survival" else learner
        space = SPACES.get(space_key, {})
        prefix = "" if kind == "survival" else "model__"
        space = {prefix + k: v for k, v in space.items()}
        scoring = {"regression": "neg_mean_absolute_error", "classification": "roc_auc", "survival": E.c_index_scorer}[kind]
        params, nested = {}, None
        if space:
            outer = [s for s in splits if s[0] == 0]
            nested_rows = []
            for r, f, tr, va in outer:
                srch = RandomizedSearchCV(build(kind, learner, num, cat), space, n_iter=20, scoring=scoring,
                                          cv=GroupKFold(3, shuffle=True, random_state=C.SEED), random_state=C.SEED, n_jobs=3)
                srch.fit(dev.iloc[tr], y.iloc[tr], groups=g.iloc[tr])
                p = srch.predict_proba(dev.iloc[va])[:, 1] if kind == "classification" else srch.predict(dev.iloc[va])
                nested_rows.append(scorer(kind)(y.iloc[va].to_numpy(), p))
            nested = pd.DataFrame(nested_rows).mean(numeric_only=True).to_dict()
            srch = RandomizedSearchCV(build(kind, learner, num, cat), space, n_iter=20, scoring=scoring,
                                      cv=GroupKFold(5, shuffle=True, random_state=C.SEED), random_state=C.SEED, n_jobs=3, refit=False)
            srch.fit(dev, y, groups=g)
            pd.DataFrame(srch.cv_results_).to_csv(OUT / f"tuning_{target}.csv", index=False)
            params = {k[len(prefix):]: (v.item() if hasattr(v, "item") else v) for k, v in srch.best_params_.items()}
        untuned = cand.sort_values(key, ascending=(sign == 1)).iloc[0][key]
        tuned_oof, per, _ = C.cv_predict(lambda: build(kind, learner, num, cat, params), dev, y, splits,
                                         predict="predict_proba" if kind == "classification" else "predict")
        tuned_summ, _ = C.summarise(per, y, scorer(kind))
        use_tuned = (tuned_summ[key] - untuned) * (-sign) > 0
        final_params = params if use_tuned else {}
        tuning.append({"target": target, "learner": learner, "feature_set": fset, f"untuned {key}": untuned,
                       f"tuned {key} (15 splits, params from full-dev search: optimistic)": tuned_summ[key],
                       "nested (5 outer folds)": json.dumps({k: round(v, 4) for k, v in (nested or {}).items()}),
                       "params used": json.dumps(final_params), "decision": "tuned" if use_tuned else "untuned (tuning did not help)"})
        print(f"  -> {target}: {learner} / {fset}; untuned {untuned:.4f}, tuned {tuned_summ[key]:.4f}; using "
              f"{'tuned' if use_tuned else 'untuned'}", flush=True)
        oof_final = tuned_oof if use_tuned else oofs[(target, learner, fset)]

        entry = {"kind": kind, "y": spec["y"], "learner": learner, "feature_set": fset, "params": final_params,
                 "features_numeric": num, "features_categorical": cat, "cv": tuned_summ if use_tuned else
                 {k: v for k, v in best.items() if str(k).startswith("cv_")}}
        if kind == "regression":
            base = pd.DataFrame([r for r in LOG if r["target"] == target and r["learner"].startswith(("Dummy", "Baseline"))])
            bb = base.sort_values("cv_MAE_mean").iloc[0]
            entry["baseline"] = {"learner": bb.learner, "feature_set": bb.feature_set, "cv_MAE_mean": bb.cv_MAE_mean}
            entry["cv_skill_vs_baseline"] = 1 - entry["cv"]["cv_MAE_mean"] / bb.cv_MAE_mean
        if kind == "classification":
            grid = np.linspace(0.02, 0.98, 97)
            ba = [C.clf_metrics(y, oof_final, t)["balanced_accuracy"] for t in grid]
            entry["threshold"] = float(grid[int(np.argmax(ba))])
            entry["cv_oof_at_threshold"] = C.clf_metrics(y, oof_final, entry["threshold"])
        if kind == "survival" and SURV_LEARNERS[learner]["objective"] == "aft":
            entry["note"] = "AFT also gives P(fail before 95 h), evaluated against the 95-h label in step 3"
        shortlist[target] = entry

    log = pd.DataFrame(LOG)
    log.to_csv(OUT / "experiment_log.csv", index=False)
    pd.concat(PER).to_csv(OUT / "per_split_scores.csv", index=False)
    pd.DataFrame(tuning).to_csv(OUT / "tuning_summary.csv", index=False)
    C.dump({"registered_at": time.strftime("%Y-%m-%d %H:%M:%S"), "rules": RULES, "targets": shortlist}, OUT / "shortlist.json")

    md = C.Md("Endurance: candidate comparison and tuning (development set, 15 group-CV splits by Size)")
    md.p("Feature set A = design/geometry/rim/pressure/rated load (+ engineered); B = A + verified stage-1 settings. "
         "Baselines: median / prior / constant risk, the stage-1 load-step median, and for Final Stage Load (kg) the "
         "rated load x median ratio. Reliability rules (fixed before the hold-out): " + json.dumps(RULES))
    for target in TARGETS:
        sub = log[log.target == target].dropna(axis=1, how="all")
        cols = [c for c in sub.columns if c in ("learner", "feature_set") or (c.startswith("cv_") and c.endswith("_mean")) or c == "seconds"]
        md.h(target).t(sub[cols].rename(columns=lambda c: c.replace("cv_", "").replace("_mean", "")), nd=3)
    md.h("Tuning").t(pd.DataFrame(tuning), nd=4)
    md.write(OUT / "experiment_report.md")
    print(f"done in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
