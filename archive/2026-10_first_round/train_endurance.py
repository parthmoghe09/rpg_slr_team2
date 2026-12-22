"""Endurance model: Total Duration (hrs) from pre-test information, plus feasibility of the optional targets
(Final Stage Load, Pass/Fail at 95 h). Group-aware validation, evaluation, explainability, artifacts.

Run from anywhere:  python deflection_endurance/train_endurance.py
Reads data/Endurance_Database(Endurance_Data).csv (read-only). Writes only to deflection_endurance/outputs/endurance.
"""

from __future__ import annotations

import time

import numpy as np
import pandas as pd

import common as C

SOURCE = "Endurance_Database(Endurance_Data).csv"
OUT = C.ROOT / "outputs" / "endurance"
TARGET, UNIT, GROUP = "Total Duration (hrs)", "hrs", "Size"
N_STAGE_COLS = 10
STAGE = lambda i, f: f"Stage {i} {f}"
TEXT_NUMERIC = ["Tyre Weight D&D Spec. (kg)", "Tyre Weight Plant Spec. (kg)", "Qty of Breakers",
                "Rubber Off-Shoulder C2 (Layout, mm)", "Rubber Off-Shoulder C4 (Layout, mm)"]
PLANNED_STAGE_1 = [STAGE(1, "Load (kg)"), STAGE(1, "Load %"), STAGE(1, "Speed (km/h)")]

EXCLUDED = {
    "Row ID": ("identifier", "Row number; carries no tyre or test information."),
    "Size": ("group key", "Used as the validation group; as a raw category it cannot generalise to unseen sizes."),
    "Ply IP Cord (Denier)": ("duplicate", "Text form of 'Ply IP Cord Denier (num)', which is used instead."),
    "Ply OP Cord (Denier)": ("duplicate", "Text form of 'Ply OP Cord Denier (num)', which is used instead."),
    "Initial Circumference (mm)": ("duplicate", "= pi x Tyre OD on almost every row (data-quality checks); OD is used instead."),
    "Stages Recorded": ("post-test", "Number of stages the tyre actually ran: known only after the test."),
    "Max Speed (km/h)": ("post-test", "Equals the highest speed among the recorded stages on every row, so it depends on "
                                      "how far the test got."),
    STAGE(1, "Duration (hrs)"): ("post-test", "Actual time in stage 1. It is cut short when the tyre fails in stage 1, "
                                              "so it partly encodes the outcome. The planned stage-1 duration is not recorded."),
    "Final Stage Load %": ("post-test / optional target", "Load of the last stage reached: an outcome."),
    "Final Stage Load (kg)": ("post-test / optional target", "Load of the last stage reached: an outcome."),
    "Duration in Last Stage (hrs)": ("post-test", "Time in the last stage reached; part of the target."),
    "Total Distance (km)": ("post-test", "Sum of speed x duration over the stages run: computed from the outcome."),
    "OD Growth (%)": ("post-test", "Measured after the test."),
    "Test Result": ("post-test", "Outcome label."),
}
for i in range(2, N_STAGE_COLS + 1):
    for f in ("Load (kg)", "Load %", "Speed (km/h)", "Duration (hrs)"):
        EXCLUDED[STAGE(i, f)] = ("post-test", "Stage columns hold the stages actually run (their durations add up to "
                                              "Total Duration). Whether stage i is filled reveals that the tyre survived "
                                              "stage i-1, so none of stages 2-10 can be used.")
MEASURED = {"Weight (kgf)", "Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Hardness Tread", "Hardness SW"}
CONDITIONS = {"Pressure (PSI)", "Load 100% (kgf)", *PLANNED_STAGE_1}


def finish(res: dict, out) -> dict:
    """A target that does not pass the reliability rule is documented, not shipped: its model file is removed."""
    if not res["reliable"]:
        (out / "model.joblib").unlink(missing_ok=True)
        res["artifact"] = None
        res["status"] = (f"NOT RELIABLE: best CV MAE is only {res['skill_vs_best_baseline']:.1%} below the best baseline "
                         f"({res['best_baseline']}), hold-out R2 {res['test']['R2']}. Evaluation kept for the record; "
                         "no model artifact saved.")
    else:
        res["artifact"] = "model.joblib (sklearn Pipeline: preprocessing + estimator, fitted on the training groups)"
        res["status"] = "trained and evaluated"
    return res


def main() -> None:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    raw = C.read_source(SOURCE)
    parse_log: list[dict] = []
    df = C.to_numeric(raw, TEXT_NUMERIC, parse_log)
    df["_source_row"] = raw.index
    df["Qty of Breakers is text"] = (raw["Qty of Breakers"].notna() & df["Qty of Breakers"].isna()).astype(int)
    df["Tyre Weight D&D Spec. is Tentative"] = raw["Tyre Weight D&D Spec. (kg)"].astype(str).str.strip().eq("Tentative").astype(int)

    # -------------------------------------------------------------- structure and data-quality checks
    dur = df[[STAGE(i, "Duration (hrs)") for i in range(1, N_STAGE_COLS + 1)]]
    load = df[[STAGE(i, "Load (kg)") for i in range(1, N_STAGE_COLS + 1)]]
    filled = dur.notna().sum(axis=1)
    last_dur, last_load = dur.ffill(axis=1).iloc[:, -1], load.ffill(axis=1).iloc[:, -1]
    total = df[TARGET]
    ge95 = total >= 95
    res_ = df["Test Result"]
    structure = [
        {"check": "One row per test (no duplicate rows)", "rows": int((~raw.duplicated()).sum()), "of": len(raw)},
        {"check": "Stage durations sum to Total Duration (within 0.05 h)",
         "rows": int(((dur.sum(axis=1) - total).abs() <= 0.05).sum()), "of": len(df)},
        {"check": "Last filled stage duration = Duration in Last Stage (within 0.05 h)",
         "rows": int(((last_dur - df["Duration in Last Stage (hrs)"]).abs() <= 0.05).sum()),
         "of": int(df["Duration in Last Stage (hrs)"].notna().sum())},
        {"check": "Last filled stage load = Final Stage Load (kg)",
         "rows": int(((last_load - df["Final Stage Load (kg)"]).abs() < 0.5).sum()), "of": len(df)},
        {"check": "Max Speed = highest recorded stage speed",
         "rows": int((df[[STAGE(i, "Speed (km/h)") for i in range(1, N_STAGE_COLS + 1)]].max(axis=1)
                      == df["Max Speed (km/h)"]).sum()), "of": len(df)},
        {"check": "Stages Recorded = number of filled stage columns", "rows": int((filled == df["Stages Recorded"]).sum()),
         "of": len(df)},
        {"check": "Tests with more than 10 stages (stage columns truncated at 10)",
         "rows": int((df["Stages Recorded"] > N_STAGE_COLS).sum()), "of": len(df)},
        {"check": "Initial Circumference = pi x Tyre OD (within 1 mm)",
         "rows": int(((df["Initial Circumference (mm)"] - np.pi * df["Tyre OD (mm)"]).abs() < 1).sum()), "of": len(df)},
        {"check": "Stage 1 Load % = Stage 1 Load / Load 100% x 100 (within 0.1)",
         "rows": int(((df[STAGE(1, "Load (kg)")] / df["Load 100% (kgf)"] * 100 - df[STAGE(1, "Load %")]).abs() < 0.1).sum()),
         "of": len(df)},
    ]
    invalid = [
        {"check": "Total Duration <= 0", "rows": int((total <= 0).sum())},
        {"check": "Total Duration exactly 95 h", "rows": int((total == 95).sum())},
        {"check": "Final Stage Load % = 0", "rows": int((df["Final Stage Load %"] == 0).sum())},
        {"check": "Final Stage Load % blank", "rows": int(df["Final Stage Load %"].isna().sum())},
        {"check": "Test Result blank", "rows": int(res_.isna().sum())},
    ]
    label_check = pd.crosstab(res_.fillna("blank"), np.where(ge95, "Total >= 95 h", "Total < 95 h"))
    stage1_protocol = (df[STAGE(1, "Duration (hrs)")].astype(str) + " h @ " + df[STAGE(1, "Speed (km/h)")].astype(str)
                       + " km/h").to_frame("stage1").assign(result=res_.fillna("blank"))
    proto = pd.crosstab(stage1_protocol.stage1, stage1_protocol.result)
    proto = proto.loc[proto.sum(axis=1).sort_values(ascending=False).index].head(8)
    q = C.data_quality(raw, TARGET, GROUP, {
        "test_level_structure": structure,
        "invalid_or_suspect_values": invalid,
        "test_result_vs_95h_threshold": label_check.reset_index().to_dict("records"),
        "stage1_duration_and_speed_by_result_top8": proto.reset_index().to_dict("records"),
        "test_result_counts": res_.value_counts(dropna=False).rename(str).to_dict(),
        "tests_per_size_top": str(df.groupby(GROUP).size().sort_values(ascending=False).head(5).to_dict()),
        "text_in_numeric_columns": parse_log,
    })
    C.dump_json(q, OUT / "data_quality.json")
    C.write_quality_md(q, OUT / "data_quality.md", "Endurance", [
        "The file is already test-level: one row per endurance test, with its stages spread across the Stage 1-10 "
        "columns. No reshaping was needed and no test is split across rows.",
        "The stage columns record the stages that were run, not a planned schedule: their durations add up to "
        "Total Duration and the last filled stage is the final stage. Only stage 1's load and speed are set before "
        "the test starts, so they are the only stage fields used.",
        "Right-censoring: a PASS test stops at its planned end, so its Total Duration is the schedule length, not a "
        "time to failure. The target therefore mixes schedule length (unknown before the test) with failure time.",
        "No rows were dropped or edited for the primary target.",
    ])

    # ---------------------------------------------------------------------------------- features
    flags = ["Qty of Breakers is text", "Tyre Weight D&D Spec. is Tentative"]
    candidates = [c for c in raw.columns if c not in EXCLUDED and c != TARGET] + flags
    cat = [c for c in candidates if df[c].dtype == object]
    num = [c for c in candidates if c not in cat]
    table = [{"column": c, "decision": "excluded", "role": r, "reason": why} for c, (r, why) in EXCLUDED.items()]
    table.append({"column": TARGET, "decision": "target", "role": "target", "reason": "Total time on the endurance drum, hours."})
    for c in candidates:
        role = ("planned test condition (stage 1, set before the test)" if c in PLANNED_STAGE_1 else
                "test condition (set before the test)" if c in CONDITIONS else
                "measured tyre property (assumed pre-test)" if c in MEASURED else
                "derived flag" if c in flags else "design / specification")
        reason = ("Categorical, ordinal-coded with a MISSING level." if c in cat else
                  "Numeric; median-imputed inside each training fold plus a missing-indicator.")
        if c in TEXT_NUMERIC:
            reason += " Stored as text; non-numeric entries set to NaN (see data-quality report)."
        table.append({"column": c, "decision": "included", "role": role, "reason": reason})
    C.write_feature_table(table, OUT / "features")
    leaked = [c for c in num + cat if c.startswith("Stage ") and c not in PLANNED_STAGE_1]
    assert not leaked, leaked

    # -------------------------------------------------------------------- primary: Total Duration
    print(f"Endurance: {len(df)} tests, {len(num)} numeric + {len(cat)} categorical features, groups by {GROUP}")
    slices = ("Test Result", STAGE(1, "Speed (km/h)"), "Tyre Type")
    # Schedule-only baseline: what the stage-1 load step alone predicts, without any tyre design information.
    schedule = {"Baseline: median per stage-1 load step": (C.BinnedMedianBaseline, {"column": STAGE(1, "Load %"), "step": 5.0})}
    out = OUT / "total_duration"
    res = C.run_regression(task="Endurance total duration", df=df, target=TARGET, unit=UNIT, num=num, cat=cat,
                           group_col=GROUP, out=out, mape_valid=True, slices=slices, extra_baselines=schedule)
    res = finish(res, out)
    res.update({"source_file": f"data/{SOURCE}", "rows_used": int(len(df)), "rows_dropped": 0,
                "mape_note": "Valid (all durations > 0) but inflated by very short tests (min 1.28 h); read MAE first.",
                "censoring_note": "PASS tests are right-censored at the planned end; see data_quality.md.",
                "excluded_features": {k: v[1] for k, v in EXCLUDED.items() if not k.startswith("Stage ") or k.startswith("Stage 1")},
                "assumptions": [
                    "Stage 1 load and speed are the set test conditions at the start, known before the test.",
                    "Weight, OD, Width, Sec. Height and hardness are measured on the new tyre before the test.",
                    "Size identifies a design family; tests of one Size are kept on one side of every split.",
                ]})
    C.dump_json(res, out / "metadata.json")
    print(f"  -> {res['selected_model']}: hold-out {res['test']}  status: {res['status']}")

    # ------------------------------------------------- optional: Final Stage Load % (feasibility, then train)
    fsl = df["Final Stage Load %"]
    keep = fsl.notna() & (fsl > 0)
    out2 = OUT / "final_stage_load_pct"
    res2 = C.run_regression(task="Endurance final stage load", df=df[keep], target="Final Stage Load %", unit="% of rated load",
                            num=num, cat=cat, group_col=GROUP, out=out2, mape_valid=True, slices=slices,
                            extra_baselines=schedule)
    res2 = finish(res2, out2)
    res2.update({"source_file": f"data/{SOURCE}", "rows_used": int(keep.sum()),
                 "rows_dropped": {"blank label": int(fsl.isna().sum()), "label = 0 (impossible final load)": int((fsl == 0).sum())},
                 "why_percent_not_kg": "Final Stage Load (kg) scales with the tyre's rated load; the % form is the "
                                       "load-schedule step reached and is comparable across sizes. % = kg / Load 100% "
                                       "on most rows (data-quality checks).",
                 "label_caveat": "Same right-censoring as Total Duration: a PASS test's final load is the last planned "
                                 "step, not a failure load."})
    C.dump_json(res2, out2 / "metadata.json")
    print(f"  -> optional Final Stage Load %: {res2['selected_model']}: hold-out {res2['test']}  status: {res2['status']}")

    # --------------------------------------------- optional: Pass/Fail at 95 h (label verification only)
    disagree = int(((res_ == "PASS") & ~ge95).sum() + ((res_ == "FAIL") & ge95).sum())
    labelled = int(res_.notna().sum())
    pf = {"decision": "not trained",
          "reasons": [
              f"Test Result disagrees with a 95 h threshold on {disagree} of {labelled} labelled tests "
              f"({disagree / labelled:.0%}): {int(((res_ == 'PASS') & ~ge95).sum())} PASS tests ran < 95 h and "
              f"{int(((res_ == 'FAIL') & ge95).sum())} FAIL tests ran >= 95 h. So Test Result is not a 95 h label.",
              "A label built as Total Duration >= 95 h would encode schedule length as much as tyre quality: "
              "PASS tests stop at their planned end, and the planned schedule is not recorded.",
              "The data dictionary that would define pass/fail is not available, so neither label can be verified.",
              f"FAIL is the minority class ({int((res_ == 'FAIL').sum())} tests across "
              f"{int(df.loc[res_ == 'FAIL', GROUP].nunique())} sizes), too few for a reliable group-aware classifier.",
          ],
          "crosstab_test_result_vs_95h": label_check.to_dict()}
    C.dump_json(pf, OUT / "pass_fail_95h_assessment.json")

    C.dump_json({"total_duration": res["status"], "final_stage_load_pct": res2["status"],
                 "pass_fail_95h": pf["decision"], "runtime_seconds": round(time.time() - t0, 1)}, OUT / "summary.json")
    print(f"done in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
