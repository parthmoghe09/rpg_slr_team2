"""Endurance ground-truth audit, part 2 (read-only): protocol families, stage-boundary vs mid-stage endings, the
95-h discrepancies by mechanism, and the remaining exceptions. Uses only the raw CSV and part-1 evidence."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
EV = HERE / "evidence"
SRC = HERE.parents[2] / "data" / "Endurance_Database(Endurance_Data).csv"
T, N, TOL = "Total Duration (hrs)", 10, 0.05


def main():
    e = pd.read_csv(SRC, low_memory=False)
    lg = pd.read_csv(EV / "stage_long_table.csv")
    der = pd.read_csv(EV / "per_test_derived.csv")
    e = e.merge(der[["Row ID", "_reconstructed_total", "_diff", "_last_stage", "_duration_pattern"]], on="Row ID")
    dur = e[[f"Stage {i} Duration (hrs)" for i in range(1, N + 1)]].to_numpy(float)
    spd = e[[f"Stage {i} Speed (km/h)" for i in range(1, N + 1)]].to_numpy(float)
    load = e[[f"Stage {i} Load %" for i in range(1, N + 1)]].to_numpy(float)
    li = e["_last_stage"].to_numpy() - 1
    lastdur = dur[np.arange(len(e)), li]
    out = {}

    # completed durations observed at each stage index (any test that went beyond that stage)
    comp = lg[~lg.is_last_recorded]
    completed_values = comp.groupby("stage").duration.apply(lambda s: set(np.round(s, 2)))
    boundary = np.array([round(lastdur[r], 2) in completed_values.get(li[r] + 1, set()) for r in range(len(e))])
    e["_ended_at_stage_boundary"] = boundary
    e["_last_dur"] = lastdur

    # protocol family = rounded completed-stage pattern of PASS tests that ended on a boundary (descriptive only)
    pat = e["_duration_pattern"]
    fam = e.assign(pattern=pat).groupby("pattern").agg(tests=("Row ID", "size"), total_min=(T, "min"), total_max=(T, "max"),
                                                        PASS=("Test Result", lambda s: int((s == "PASS").sum())),
                                                        FAIL=("Test Result", lambda s: int((s == "FAIL").sum())),
                                                        example_row_ids=("Row ID", lambda s: ", ".join(map(str, s.head(4)))))
    fam = fam.sort_values("tests", ascending=False)
    fam.to_csv(EV / "duration_pattern_families.csv")
    speedpat = [" ".join(f"{spd[r, i]:g}" for i in range(li[r] + 1)) for r in range(len(e))]
    loadpat = [" ".join(f"{load[r, i]:.0f}" for i in range(li[r] + 1)) for r in range(len(e))]
    e["_speed_pattern"], e["_load_pattern"] = speedpat, loadpat

    # examples of each major family
    ex = []
    for p in fam.index[:12]:
        s = e[pat == p].head(2)
        for _, r in s.iterrows():
            ex.append({"Row ID": r["Row ID"], "Size": r["Size"], "durations": p, "load % per stage": r["_load_pattern"],
                       "speed per stage": r["_speed_pattern"], T: r[T], "Test Result": r["Test Result"]})
    pd.DataFrame(ex).to_csv(EV / "protocol_family_examples.csv", index=False)

    # 95-h discrepancies by mechanism
    stored, tot = e["Test Result"], e[T]
    p_lt = (stored == "PASS") & (tot < 95)
    f_ge = (stored == "FAIL") & (tot >= 95)
    trunc = e["Stages Recorded"] > N
    cat = pd.Series("", index=e.index)
    cat[p_lt & boundary & ~trunc] = "PASS < 95 h: ended exactly at a stage boundary (completed a shorter schedule)"
    cat[p_lt & ~boundary & ~trunc] = "PASS < 95 h: ended part-way through a stage (stopped without recorded failure)"
    cat[p_lt & trunc] = "PASS < 95 h: >10 stages, stage record truncated"
    cat[f_ge & (tot == 95)] = "FAIL at exactly 95 h"
    cat[f_ge & (tot > 95) & trunc] = "FAIL > 95 h: >10 stages (run-to-failure protocol)"
    cat[f_ge & (tot > 95) & ~trunc] = "FAIL > 95 h: failed during a schedule longer than 95 h"
    e["_discrepancy_mechanism"] = cat
    mech = e[cat != ""].groupby("_discrepancy_mechanism").agg(tests=("Row ID", "size"),
                                                              example_row_ids=("Row ID", lambda s: ", ".join(map(str, s.head(8)))),
                                                              totals=(T, lambda s: str(s.round(2).value_counts().head(6).to_dict())))
    mech.to_csv(EV / "rule_95h_discrepancy_mechanisms.csv")
    out["discrepancy_mechanisms"] = mech.tests.to_dict()

    # PASS < 95 h at a boundary: which totals / patterns
    b = e[p_lt & boundary & ~trunc]
    out["pass_lt95_boundary_totals"] = b[T].round(2).value_counts().to_dict()
    out["pass_lt95_boundary_patterns"] = b["_duration_pattern"].value_counts().head(10).to_dict()
    m = e[p_lt & ~boundary & ~trunc]
    out["pass_lt95_midstage_last_stage_index"] = m["_last_stage"].value_counts().to_dict()
    out["pass_lt95_midstage_patterns_top"] = m["_duration_pattern"].value_counts().head(10).to_dict()
    out["pass_lt95_midstage_reconstruction_mismatch"] = int((m["_diff"].abs() > TOL).sum())
    # same mid-stage behaviour among FAIL tests (failure is always mid-stage?)
    fail = e[stored == "FAIL"]
    out["FAIL_end_boundary_vs_midstage"] = {"boundary": int(fail["_ended_at_stage_boundary"].sum()),
                                            "mid-stage": int((~fail["_ended_at_stage_boundary"]).sum())}
    out["PASS_>=95_end_boundary_vs_midstage"] = {"boundary": int(e[(stored == "PASS") & (tot >= 95)]["_ended_at_stage_boundary"].sum()),
                                                  "mid-stage": int((~e[(stored == "PASS") & (tot >= 95)]["_ended_at_stage_boundary"]).sum())}
    f95 = e[f_ge & (tot == 95)]
    out["FAIL_at_95_details"] = f95[["Row ID", "Size", "_duration_pattern", "Final Stage Load %", "OD Growth (%)"]].to_dict("records")

    # run-to-failure (2 h @ 100%) protocol
    rtf = e[(dur[:, 0] == 2) & (np.round(load[:, 0]) >= 95)]
    out["run_to_failure_like_protocol"] = {"tests": len(rtf), "FAIL": int((rtf["Test Result"] == "FAIL").sum()),
                                           "PASS": int((rtf["Test Result"] == "PASS").sum()),
                                           "stages_recorded_median": float(rtf["Stages Recorded"].median()),
                                           "truncated_>10_stages": int((rtf["Stages Recorded"] > N).sum()),
                                           "total_duration_range": [float(rtf[T].min()), float(rtf[T].max())],
                                           "load_patterns_top": pd.Series(rtf["_load_pattern"]).value_counts().head(4).to_dict()}

    # other exceptions
    fsp = e["Final Stage Load %"].to_numpy(float)
    lastload = load[np.arange(len(e)), li]
    out["final_stage_load_pct_mismatch_rows"] = e.loc[np.abs(fsp - lastload) > 0.01, ["Row ID", "Size", "Final Stage Load %"]].assign(
        last_recorded_load_pct=lastload[np.abs(fsp - lastload) > 0.01], stages_recorded=e.loc[np.abs(fsp - lastload) > 0.01, "Stages Recorded"]).to_dict("records")
    dist = np.nansum(spd * np.nan_to_num(dur), axis=1)
    dm = np.abs(dist - e["Total Distance (km)"].to_numpy(float)) > 1
    out["total_distance_mismatch"] = {"tests": int(dm.sum()), "of_which_truncated": int((dm & trunc.to_numpy()).sum()),
                                      "examples": e.loc[dm & ~trunc.to_numpy(), ["Row ID", "Total Distance (km)", T]].assign(
                                          recon_km=dist[dm & ~trunc.to_numpy()]).head(8).round(2).to_dict("records")}
    out["stage1_failures"] = e.loc[(e["Test Result"] == "FAIL") & (e["_last_stage"] == 1), ["Row ID", "Size", T, "Stages Recorded"]].to_dict("records")
    out["od_growth_presence"] = {"PASS": int(e.loc[stored == "PASS", "OD Growth (%)"].notna().sum()),
                                 "FAIL": int(e.loc[stored == "FAIL", "OD Growth (%)"].notna().sum())}
    out["blank_results"] = e.loc[stored.isna(), ["Row ID", "Size", T, "_duration_pattern"]].to_dict("records")
    e[["Row ID", "_ended_at_stage_boundary", "_discrepancy_mechanism", "_speed_pattern", "_load_pattern"]].to_csv(EV / "per_test_derived_part2.csv", index=False)
    (EV / "summary_part2.json").write_text(json.dumps(out, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)), encoding="utf-8")
    print(json.dumps(out, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))[:9000])
    print(fam.head(25).to_string())


if __name__ == "__main__":
    main()
