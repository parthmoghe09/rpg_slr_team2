"""Endurance step 1: audit, inferred dictionary, pre-test availability (with evidence), the 95-h rule versus the
recorded result, censoring structure (Kaplan-Meier), target definitions and feasibility, cleaned dataset + split.

The cleaning rules and the group hold-out are the ones from endurance_experiment (2026-11-02), copied unchanged; the
split is regenerated and checked to be identical. Outputs: outputs/01_audit_eda/, data_clean/endurance_targets.csv.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common as C  # noqa: E402
import cleaning  # noqa: E402
import config as K  # noqa: E402
import features as F  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs" / "01_audit_eda"
T = K.TARGET
STAGE1 = ["Stage 1 Load (kg)", "Stage 1 Load %", "Stage 1 Speed (km/h)"]


def kaplan_meier(time_, event):
    t, e = np.asarray(time_, float), np.asarray(event, int)
    order = np.argsort(t)
    t, e = t[order], e[order]
    xs, ys, s, n = [0.0], [1.0], 1.0, len(t)
    for u in np.unique(t[e == 1]):
        at_risk = (t >= u).sum()
        d = ((t == u) & (e == 1)).sum()
        s *= 1 - d / at_risk
        xs.append(u)
        ys.append(s)
    return np.array(xs), np.array(ys)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (HERE / "data_clean").mkdir(exist_ok=True)
    raw = pd.read_csv(K.SOURCE, low_memory=False)
    df, log = cleaning.clean(raw)
    df = F.add_engineered(df)

    model_rows = df["Excluded from modelling"] == ""
    m = df[model_rows]
    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=K.HOLDOUT_FRACTION, random_state=K.SEED).split(m, groups=m[K.GROUP]))
    df["partition"] = "excluded"
    df.loc[m.index[tr], "partition"] = "development"
    df.loc[m.index[te], "partition"] = "holdout"
    prev = K.ROOT.parents[1] / "endurance_experiment" / "data_clean" / "splits.csv"
    same_split = None
    if prev.exists():
        p = pd.read_csv(prev)
        same_split = bool((p.set_index("source_row")["partition"] == df.set_index("source_row")["partition"]).all())

    # ------------------------------------------------------------ targets
    fail = (df["Test Result"] == "FAIL").astype(float).where(df["Test Result"].notna())
    df["event_failure"] = fail
    df["survival_target"] = np.where(fail == 1, df[T], -df[T])     # signed time: + failure observed, - censored
    df["reached_95h"] = (df[T] >= 95).astype(int)
    lab = pd.Series(np.nan, index=df.index)
    lab[(df[T] >= 95)] = 0                                          # survived 95 h (passes the 95-h criterion)
    lab[(fail == 1) & (df[T] < 95)] = 1                             # failed before 95 h
    df["fail_before_95h"] = lab                                     # NaN: terminated before 95 h without failure
    df["failed_recorded"] = fail
    df.to_csv(HERE / "data_clean" / "endurance_targets.csv", index=False)
    d = df[df.partition == "development"]

    # ------------------------------------------------------------ pre-test availability with evidence
    sp = df[[f"Stage {i} Speed (km/h)" for i in range(1, 11)]]
    ramp = sp.apply(lambda r: "-".join(str(int(x)) for x in r.dropna()), axis=1)
    std_ramp = ramp.str.startswith("20-20-20-25-35-45-55")
    avail = pd.DataFrame([
        {"field": "Design, construction, material, geometry, weights, hardness", "decision": "pre-test (used)",
         "evidence": "Properties of the tyre as built; do not depend on the test. Measured dimensions/weight/hardness assumed "
                     "taken on the new tyre (no dictionary to confirm)."},
        {"field": "Rim, Pressure (PSI), Load 100% (kgf)", "decision": "pre-test (used)", "evidence": "Test set-up; constant per test."},
        {"field": "Stage 1 Load (kg), Stage 1 Load %, Stage 1 Speed (km/h)", "decision": "pre-test, verified (used in feature set B)",
         "evidence": f"Every test starts in stage 1, so its set load and speed exist for {int(df['Stage 1 Load (kg)'].notna().sum())}/"
                     f"{len(df)} tests whatever the outcome; Stage 1 Load % = Stage 1 Load / Load 100% on "
                     f"{int(((df['Stage 1 Load (kg)'] / df['Load 100% (kgf)'] * 100 - df['Stage 1 Load %']).abs() < 0.1).sum())} rows. "
                     "This is the only verifiable part of the planned schedule."},
        {"field": "Stage 1 Duration (hrs)", "decision": "post-test (excluded)",
         "evidence": f"Cut short when the tyre fails in stage 1 ({int((df['Stages Recorded'] == 1).sum())} tests stop in stage 1)."},
        {"field": "Stages 2-10 (load, %, speed, duration)", "decision": "post-test (excluded)",
         "evidence": "A filled stage reveals that the previous stage was survived; durations add up to Total Duration. "
                     "The stages a test would have run after it stopped are not recorded, so the planned schedule cannot be "
                     "reconstructed without inferring it (not allowed)."},
        {"field": "Max Speed (km/h)", "decision": "post-test (excluded)",
         "evidence": f"Equals the highest recorded stage speed on {int((sp.max(axis=1) == df['Max Speed (km/h)']).sum())}/{len(df)} "
                     f"tests; on the same 20-20-20-25-35-45-55-65 ramp ({int(std_ramp.sum())} tests) it is 55 for tests "
                     "that stopped in stage 7 and 65 for those that reached stage 8."},
        {"field": "Stages Recorded, Final Stage Load %/kg, Duration in Last Stage, Total Distance, OD Growth, Test Result",
         "decision": "post-test (excluded; some are targets)", "evidence": "Outcomes of the test."},
    ])

    # ------------------------------------------------------------ 95-h rule vs recorded result
    ct = pd.crosstab(df["Test Result"].fillna("blank"), np.where(df[T] >= 95, ">= 95 h", "< 95 h"))
    const20 = (sp.nunique(axis=1) == 1) & (df["Stage 1 Speed (km/h)"] == 20)
    std = const20 & df["Stage 1 Load %"].between(70, 78)
    ct_std = pd.crosstab(df.loc[std, "Test Result"].fillna("blank"), np.where(df.loc[std, T] >= 95, ">= 95 h", "< 95 h"))
    du = df[[f"Stage {i} Duration (hrs)" for i in range(1, 11)]]
    last = du.ffill(axis=1).iloc[:, -1]
    early_pass = (df["Test Result"] == "PASS") & (df[T] < 95)

    # ------------------------------------------------------------ figures
    plt, FG = C.plt, OUT / "figures"
    fig, ax = plt.subplots(1, 3, figsize=(17, 4.6))
    for res, col in (("PASS", C.BLUE), ("FAIL", C.ORANGE)):
        ax[0].hist(d.loc[d["Test Result"] == res, T], bins=50, alpha=0.65, color=col, label=f"{res} (n={int((d['Test Result'] == res).sum())})")
    ax[0].axvline(95, color=C.INK, linestyle="--", linewidth=1)
    ax[0].set(title="Total Duration by recorded result (development)", xlabel="hours", ylabel="tests")
    ax[0].legend(frameon=False)
    for t, col in (("BIAS", "#6250d6"), ("RADIAL", C.BLUE)):
        s = d[d["Tyre Type"] == t]
        x, yk = kaplan_meier(s[T], s["event_failure"].fillna(0))
        ax[1].step(x, yk, where="post", color=col, label=f"{t.title()} (n={len(s)}, failures={int(s['event_failure'].sum())})")
    x, yk = kaplan_meier(d[T], d["event_failure"].fillna(0))
    ax[1].step(x, yk, where="post", color=C.INK, linewidth=1, label="all")
    ax[1].axvline(95, color=C.MUTED, linestyle="--", linewidth=1)
    ax[1].set(title="Kaplan-Meier: share of tyres not yet failed\n(PASS = censored at its stop time)", xlabel="hours",
              ylabel="survival probability", ylim=(0, 1.02))
    ax[1].legend(frameon=False, fontsize=8)
    for res, col in (("PASS", C.BLUE), ("FAIL", C.ORANGE)):
        ax[2].hist(d.loc[d["Test Result"] == res, "Final Stage Load %"], bins=40, alpha=0.65, color=col, label=res)
    ax[2].set(title="Final Stage Load % by recorded result", xlabel="% of rated load", ylabel="tests")
    ax[2].legend(frameon=False)
    C.save(fig, FG / "01_targets_and_survival.png")
    km_at95 = float(np.interp(95, x, yk, right=yk[-1]))

    fig, ax = plt.subplots(1, 2, figsize=(13, 4.4))
    ax[0].scatter(d["Load 100% (kgf)"], d["Final Stage Load (kg)"], s=10, color=C.BLUE, alpha=0.5, edgecolors="none")
    ax[0].set(title="Final Stage Load (kg) vs rated load: scale dominates", xlabel="Load 100% (kgf)", ylabel="Final Stage Load (kg)")
    ax[1].scatter(d["Stage 1 Load %"], d["Final Stage Load %"], s=10, color=C.BLUE, alpha=0.5, edgecolors="none")
    ax[1].set(title="Final Stage Load % vs stage-1 load % (schedule start)", xlabel="Stage 1 Load %", ylabel="Final Stage Load %")
    C.save(fig, FG / "02_final_stage_load.png")

    corr = d[[c for c in K.BASE_FEATURES + list(F.ENGINEERED) + STAGE1 if c not in K.CATEGORICAL]].apply(pd.to_numeric, errors="coerce")
    tg = {"Total Duration": d[T], "Final Stage Load %": d["Final Stage Load %"], "Final Stage Load (kg)": d["Final Stage Load (kg)"],
          "failed (recorded)": d["failed_recorded"], "failed before 95 h": d["fail_before_95h"]}
    cm = pd.DataFrame({k: corr.corrwith(v, method="spearman") for k, v in tg.items()})
    cm.to_csv(OUT / "spearman_features_vs_targets.csv")
    top = cm.abs().max().round(3)

    # ------------------------------------------------------------ report
    md = C.Md("Endurance: audit, pre-test availability, targets and EDA")
    md.p(f"Source: `data/{K.SOURCE.name}` (read-only). **No `Endurance_Database.xlsx`, no Data_Dictionary sheet and no "
         "separate load-stage sheet exist in the project**; the stage information is the Stage 1-10 columns of the CSV "
         "and column meanings are inferred. Cleaning reuses the documented rules of `endurance_experiment` (copied): "
         f"{len(log.cells)} cell changes, 2 tests excluded because Total Duration contradicts their own stage durations "
         f"by more than 10 h. Hold-out identical to the 2026-11-02 split: {same_split}.")
    md.h("Rows and groups")
    md.bullets([f"{len(df)} tests (one row per test; stages are columns), {df[K.GROUP].nunique()} Sizes; "
                f"Bias {int((df['Tyre Type'] == 'BIAS').sum())}, Radial {int((df['Tyre Type'] == 'RADIAL').sum())} tests.",
                f"Development {int((df.partition == 'development').sum())} tests / {d[K.GROUP].nunique()} Sizes; hold-out "
                f"{int((df.partition == 'holdout').sum())} / {df.loc[df.partition == 'holdout', K.GROUP].nunique()} Sizes. "
                "Grouping by Size keeps repeat tests and design revisions of a size together."])
    md.h("What is known before the test starts")
    md.t(avail)
    md.h("The 95-hour rule versus the recorded Test Result")
    md.t(ct, index=True)
    md.p("In the standard 20 km/h protocol (stage 1 at 70-78% load, constant speed):")
    md.t(ct_std, index=True)
    md.bullets([
        f"{int(early_pass.sum())} tests are recorded PASS but stopped before 95 h. Their stage records show the run ending "
        "part-way through a stage without a failure, i.e. the test was terminated, not completed. Under the ground "
        "truth (a pass requires 95 h) these are **neither passes nor failures: right-censored**.",
        f"{int(((df['Test Result'] == 'FAIL') & (df[T] >= 95)).sum())} tests failed after 95 h: they met the 95-h criterion.",
        "Therefore the recorded Test Result is used as what it measures (was a failure observed), and a ground-truth "
        "95-h label is derived only where it is determined: failed before 95 h (1) vs ran at least 95 h (0). "
        f"Determinable: {int(df['fail_before_95h'].notna().sum())} tests ({int((df['fail_before_95h'] == 1).sum())} failed before "
        f"95 h); {int(df['fail_before_95h'].isna().sum())} are undetermined and excluded from that target, with this reason.",
    ])
    md.h("Censoring structure and survival")
    md.img("figures/01_targets_and_survival.png")
    md.p(f"Treating a recorded failure as the event and every PASS as censored at its stop time, the Kaplan-Meier "
         f"estimate (development) of surviving 95 h is {km_at95:.2f}. Total Duration is therefore a mixture of failure "
         "times (FAIL) and stop times (PASS: planned end or termination). Only the failure part is a property of the "
         "tyre; the stop time depends on the schedule chosen for the test, which is not recorded.")
    md.h("Target definitions and feasibility")
    tgt = pd.DataFrame([
        {"target": "Total Duration (hrs)", "type": "regression (censored mixture)", "rows": int(df[T].notna().sum()),
         "note": f"{df[T].round(2).value_counts().head(5).sum() / len(df):.0%} of tests end at 95, 150, 87, 75 or 47 h (schedule ends)"},
        {"target": "Time to failure (signed: failure / censored)", "type": "survival (XGBoost Cox and AFT)", "rows": int(df["survival_target"].notna().sum()),
         "note": f"{int(fail.sum())} observed failures, {int((fail == 0).sum())} censored"},
        {"target": "Final Stage Load %", "type": "regression", "rows": int((df['Final Stage Load %'] > 0).sum()),
         "note": "for PASS tests it is the last stage reached by the schedule; for FAIL tests the failure stage"},
        {"target": "Final Stage Load (kg)", "type": "regression", "rows": int(df['Final Stage Load (kg)'].notna().sum()),
         "note": "= Final Stage Load % x rated load: largely tyre scale (see figure)"},
        {"target": "Test Result (recorded)", "type": "classification", "rows": int(df["Test Result"].notna().sum()),
         "note": f"{int(fail.sum())} FAIL ({fail.mean():.1%}); measures 'failure observed', not the 95-h criterion"},
        {"target": "Failed before 95 h (ground-truth label)", "type": "classification", "rows": int(df["fail_before_95h"].notna().sum()),
         "note": f"{int((df['fail_before_95h'] == 1).sum())} positives; {int(df['fail_before_95h'].isna().sum())} undetermined tests excluded"},
    ])
    md.t(tgt)
    md.img("figures/02_final_stage_load.png")
    md.p("Strongest |Spearman| between any single pre-test feature (incl. stage-1 settings) and each target (development): "
         + ", ".join(f"{k}: {v}" for k, v in top.items()) + ". Full matrix: `spearman_features_vs_targets.csv`.")
    md.write(OUT / "endurance_audit_eda.md")
    print("same split as 2026-11-02:", same_split, "| 95h label determinable:", int(df["fail_before_95h"].notna().sum()),
          "| KM S(95):", round(km_at95, 3), "| top |rho|:", top.to_dict())


if __name__ == "__main__":
    main()
