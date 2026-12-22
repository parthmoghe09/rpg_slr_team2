"""Endurance ground-truth audit (read-only). Reads the raw CSV, applies NO cleaning, writes evidence tables to
endurance_ground_truth_audit/evidence/. No model is trained; no existing file is modified."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2] / "data" / "Endurance_Database(Endurance_Data).csv"
EV = HERE / "evidence"
N = 10
T = "Total Duration (hrs)"
F = ("Load (kg)", "Load %", "Speed (km/h)", "Duration (hrs)")
TOL = 0.05


def col(i, f):
    return f"Stage {i} {f}"


def save(df, name, index=False):
    df.to_csv(EV / f"{name}.csv", index=index)
    return df


def main():
    EV.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(SRC, low_memory=False)
    e = raw.copy()
    out = {}

    # ---------------------------------------------------------------- 1. file structure
    out["rows"], out["columns"] = raw.shape
    out["row_id_unique"] = bool(raw["Row ID"].is_unique)
    out["row_id_range"] = [int(raw["Row ID"].min()), int(raw["Row ID"].max())]
    out["row_id_gaps"] = int(raw["Row ID"].max() - raw["Row ID"].min() + 1 - raw["Row ID"].nunique())
    out["exact_duplicate_rows"] = int(raw.duplicated().sum())
    dup = raw.drop(columns="Row ID")
    out["duplicate_rows_ignoring_row_id"] = int(dup.duplicated().sum())
    save(raw.loc[dup.duplicated(keep=False), ["Row ID", "Size", T, "Test Result", "Stages Recorded"]], "duplicates_ignoring_row_id")
    miss = pd.DataFrame({"dtype": raw.dtypes.astype(str), "non_null": raw.notna().sum(), "null": raw.isna().sum(),
                         "fill_rate": raw.notna().mean().round(4), "distinct": raw.nunique(),
                         "examples": [", ".join(map(str, raw[c].dropna().unique()[:4])) for c in raw.columns]})
    save(miss, "column_profile", index=True)

    dur = e[[col(i, "Duration (hrs)") for i in range(1, N + 1)]].to_numpy(float)
    load = e[[col(i, "Load %") for i in range(1, N + 1)]].to_numpy(float)
    kg = e[[col(i, "Load (kg)") for i in range(1, N + 1)]].to_numpy(float)
    spd = e[[col(i, "Speed (km/h)") for i in range(1, N + 1)]].to_numpy(float)
    filled = ~np.isnan(dur)

    # ---------------------------------------------------------------- 2. stage representation and sequencing
    n_filled = filled.sum(1)
    last_idx = np.where(filled.any(1), N - 1 - np.argmax(filled[:, ::-1], axis=1), -1)
    gaps = np.array([bool((~filled[r, :last_idx[r] + 1]).any()) for r in range(len(e))])
    incons = np.array([not (np.array_equal(np.isnan(dur[r]), np.isnan(load[r])) and np.array_equal(np.isnan(dur[r]), np.isnan(spd[r]))
                            and np.array_equal(np.isnan(dur[r]), np.isnan(kg[r]))) for r in range(len(e))])
    e["_filled"], e["_last_stage"] = n_filled, last_idx + 1
    out["sequencing"] = {
        "tests_with_a_gap_(stage_i_empty_but_later_stage_filled)": int(gaps.sum()),
        "tests_where_load/kg/speed/duration_filled_pattern_differs": int(incons.sum()),
        "stages_recorded_equals_filled_stage_columns": int((n_filled == e["Stages Recorded"]).sum()),
        "stages_recorded_gt_10": int((e["Stages Recorded"] > N).sum()),
        "stages_recorded_lt_filled": int((e["Stages Recorded"] < n_filled).sum()),
        "filled_stage_count_distribution": pd.Series(n_filled).value_counts().sort_index().to_dict(),
        "stages_recorded_distribution": e["Stages Recorded"].value_counts().sort_index().to_dict(),
    }
    save(e.loc[incons, ["Row ID", "Size", "Stages Recorded"] + [col(i, f) for i in range(1, 4) for f in F]], "stage_field_inconsistency")

    # monotone load progression, changes per step
    steps = []
    for r in range(len(e)):
        k = last_idx[r] + 1
        for i in range(1, k):
            steps.append({"Row ID": e.at[r, "Row ID"], "from_stage": i, "load_pct_change": load[r, i] - load[r, i - 1],
                          "speed_change": spd[r, i] - spd[r, i - 1], "kg_change": kg[r, i] - kg[r, i - 1]})
    st = pd.DataFrame(steps)
    out["stage_transitions"] = {
        "transitions": len(st),
        "load_pct_increases": int((st.load_pct_change > 0.01).sum()), "load_pct_unchanged": int((st.load_pct_change.abs() <= 0.01).sum()),
        "load_pct_decreases": int((st.load_pct_change < -0.01).sum()),
        "speed_increases": int((st.speed_change > 0).sum()), "speed_unchanged": int((st.speed_change == 0).sum()),
        "speed_decreases": int((st.speed_change < 0).sum()),
        "tests_with_constant_speed": int(np.array([np.nanmax(spd[r]) == np.nanmin(spd[r]) for r in range(len(e))]).sum()),
    }

    # ---------------------------------------------------------------- 3. stage-duration semantics
    rows = []
    for r in range(len(e)):
        k = last_idx[r]
        for i in range(k + 1):
            rows.append({"Row ID": e.at[r, "Row ID"], "stage": i + 1, "is_last_recorded": i == k, "duration": dur[r, i],
                         "load_pct": load[r, i], "speed": spd[r, i], "result": e.at[r, "Test Result"], "total": e.at[r, T]})
    lg = pd.DataFrame(rows)
    save(lg, "stage_long_table")
    comp = lg[~lg.is_last_recorded]
    last = lg[lg.is_last_recorded]
    by_stage = comp.groupby("stage").duration.agg(n="size", distinct="nunique", mode=lambda s: s.mode().iloc[0],
                                                  share_at_mode=lambda s: (s == s.mode().iloc[0]).mean(),
                                                  top_values=lambda s: str(s.round(2).value_counts().head(5).to_dict()))
    save(by_stage, "completed_stage_durations_by_index", index=True)
    by_stage_last = last.groupby(["stage", "result"]).duration.agg(n="size", distinct="nunique",
                                                                   top_values=lambda s: str(s.round(2).value_counts().head(5).to_dict()))
    save(by_stage_last, "last_stage_durations_by_index_and_result", index=True)

    # protocol signatures: completed-stage (load%, speed, duration) up to the last completed stage, rounded
    def sig(r, k):
        return " | ".join(f"{dur[r, i]:g}h@{load[r, i]:.0f}%/{spd[r, i]:g}" for i in range(k))
    e["_first_stage_sig"] = [f"{dur[r, 0]:g}h@{load[r, 0]:.0f}%/{spd[r, 0]:g}" for r in range(len(e))]
    e["_stage1_setting"] = [f"{round(load[r, 0] / 2) * 2:.0f}%/{spd[r, 0]:g}km/h" for r in range(len(e))]
    e["_completed_sig"] = [sig(r, last_idx[r]) for r in range(len(e))]
    dur_pattern = [" ".join(f"{dur[r, i]:g}" for i in range(last_idx[r] + 1)) for r in range(len(e))]
    e["_duration_pattern"] = dur_pattern
    save(pd.Series(dur_pattern).value_counts().head(40).rename("tests").to_frame(), "duration_patterns_top40", index=True)
    loadpat = [" ".join(f"{load[r, i]:.0f}" for i in range(last_idx[r] + 1)) for r in range(len(e))]
    speedpat = [" ".join(f"{spd[r, i]:g}" for i in range(last_idx[r] + 1)) for r in range(len(e))]
    save(pd.Series(speedpat).value_counts().head(30).rename("tests").to_frame(), "speed_patterns_top30", index=True)
    # load% increment pattern (differences) to compare progression across tests
    inc = [" ".join(f"{load[r, i] - load[r, i - 1]:+.0f}" for i in range(1, last_idx[r] + 1)) for r in range(len(e))]
    save(pd.Series(inc).value_counts().head(30).rename("tests").to_frame(), "load_pct_increment_patterns_top30", index=True)

    # ---------------------------------------------------------------- 4. reconstruction
    recon = np.nansum(dur, axis=1)
    diff = recon - e[T].to_numpy(float)
    e["_reconstructed_total"], e["_diff"] = recon, diff
    trunc = e["Stages Recorded"] > N
    match = np.abs(diff) <= TOL
    out["reconstruction"] = {
        "all_tests": len(e), "match_within_0.05h": int(match.sum()), "mismatch": int((~match).sum()),
        "mismatch_among_tests_with_<=10_stages": int((~match & ~trunc).sum()),
        "mismatch_among_tests_with_>10_stages": int((~match & trunc).sum()),
        "tests_with_>10_stages_that_still_match": int((match & trunc).sum()),
        "abs_diff_distribution_mismatches": pd.Series(np.abs(diff[~match])).describe().round(3).to_dict(),
        "sign_of_mismatch_(recon_minus_total)": {"recon_lower": int((diff < -TOL).sum()), "recon_higher": int((diff > TOL).sum())},
    }
    keep = ["Row ID", "Size", "Stages Recorded", T, "_reconstructed_total", "_diff", "Test Result", "Duration in Last Stage (hrs)",
            "_duration_pattern"]
    save(e.loc[~match, keep].sort_values("_diff"), "reconstruction_mismatches")
    save(e.loc[match, keep].sample(12, random_state=0), "reconstruction_matches_sample")

    # ---------------------------------------------------------------- 5. final stage semantics
    lastload = np.array([load[r, last_idx[r]] if last_idx[r] >= 0 else np.nan for r in range(len(e))])
    lastkg = np.array([kg[r, last_idx[r]] if last_idx[r] >= 0 else np.nan for r in range(len(e))])
    lastdur = np.array([dur[r, last_idx[r]] if last_idx[r] >= 0 else np.nan for r in range(len(e))])
    lastspd = np.array([spd[r, last_idx[r]] if last_idx[r] >= 0 else np.nan for r in range(len(e))])
    fsp, fsk, dls = e["Final Stage Load %"].to_numpy(float), e["Final Stage Load (kg)"].to_numpy(float), e["Duration in Last Stage (hrs)"].to_numpy(float)
    ld100 = e["Load 100% (kgf)"].to_numpy(float)
    dist = np.array([np.nansum(spd[r] * dur[r]) for r in range(len(e))])
    out["final_stage"] = {
        "Final Stage Load % == last recorded stage Load % (+-0.01)": int((np.abs(fsp - lastload) <= 0.01).sum()),
        "Final Stage Load (kg) == last recorded stage Load (kg) (+-0.5)": int((np.abs(fsk - lastkg) <= 0.5).sum()),
        "Duration in Last Stage == last recorded stage duration (+-0.05)": int((np.abs(dls - lastdur) <= TOL).sum()),
        "Final Stage Load % == Final Stage Load kg / Load 100% x 100 (+-0.1)": int((np.abs(fsk / ld100 * 100 - fsp) <= 0.1).sum()),
        "Final Stage Load % == ... (+-1.0)": int((np.abs(fsk / ld100 * 100 - fsp) <= 1.0).sum()),
        "Stage-i Load % == Stage-i kg / Load 100% x 100 (+-0.1), all recorded stages": int(sum(
            (np.abs(kg[r, :last_idx[r] + 1] / ld100[r] * 100 - load[r, :last_idx[r] + 1]) <= 0.1).all() for r in range(len(e)))),
        "Total Distance == sum(speed x duration) (+-1 km)": int((np.abs(dist - e["Total Distance (km)"]) <= 1).sum()),
        "Max Speed == highest recorded stage speed": int((np.nanmax(spd, axis=1) == e["Max Speed (km/h)"]).sum()),
        "Final Stage Load % blank or 0": int((~(fsp > 0)).sum()),
    }
    save(e.loc[~(np.abs(fsp - lastload) <= 0.01) | ~(np.abs(dls - lastdur) <= TOL),
               ["Row ID", "Size", "Stages Recorded", "Final Stage Load %", "Final Stage Load (kg)", "Duration in Last Stage (hrs)",
                T, "Test Result"]].assign(last_recorded_load_pct=lastload[~(np.abs(fsp - lastload) <= 0.01) | ~(np.abs(dls - lastdur) <= TOL)],
                                          last_recorded_duration=lastdur[~(np.abs(fsp - lastload) <= 0.01) | ~(np.abs(dls - lastdur) <= TOL)]),
         "final_stage_exceptions")

    # last stage complete vs partial: compare the last stage's duration with the duration the SAME stage index takes
    # in tests that completed it under the same stage-1 setting and the same completed history (no assumption of a
    # fixed schedule: if no completed reference exists, status = 'no reference').
    ref = comp.merge(e[["Row ID", "_stage1_setting"]], on="Row ID")
    ref_mode = ref.groupby(["_stage1_setting", "stage"]).duration.agg(lambda s: s.mode().iloc[0])
    ref_n = ref.groupby(["_stage1_setting", "stage"]).duration.size()
    status = []
    for r in range(len(e)):
        k = last_idx[r] + 1
        key = (e.at[r, "_stage1_setting"], k)
        if key not in ref_mode.index:
            status.append("no reference")
        elif lastdur[r] < ref_mode[key] - TOL:
            status.append("partial (shorter than completed reference)")
        elif abs(lastdur[r] - ref_mode[key]) <= TOL:
            status.append("full (equals completed reference)")
        else:
            status.append("longer than completed reference")
    e["_last_stage_status"] = status
    e["_last_stage_ref_duration"] = [ref_mode.get((e.at[r, "_stage1_setting"], last_idx[r] + 1), np.nan) for r in range(len(e))]
    out["last_stage_status_by_result"] = pd.crosstab(e["_last_stage_status"], e["Test Result"].fillna("blank")).to_dict()

    # ---------------------------------------------------------------- 6. 95-h rule
    valid = e[T].notna()
    derived = np.where(e[T] >= 95, "PASS", "FAIL")
    e["_derived_95h"] = derived
    stored = e["Test Result"]
    cmp = valid & stored.notna()
    agree = cmp & (stored == derived)
    out["rule_95h"] = {
        "valid_total_duration": int(valid.sum()), "derived_PASS": int((valid & (derived == "PASS")).sum()),
        "derived_FAIL": int((valid & (derived == "FAIL")).sum()), "stored_result_present": int(cmp.sum()),
        "stored_blank": int(stored.isna().sum()), "agree": int(agree.sum()), "disagree": int((cmp & ~agree).sum()),
        "disagree_pct": round(float((cmp & ~agree).sum() / cmp.sum() * 100), 2),
        "crosstab_stored_vs_derived": pd.crosstab(stored.fillna("blank"), derived).to_dict(),
    }
    disc = e.loc[cmp & ~agree, ["Row ID", "Size", "Tyre Type", T, "Test Result", "_derived_95h", "Stages Recorded", "_last_stage",
                                "Final Stage Load %", "Duration in Last Stage (hrs)", "_last_stage_ref_duration", "_last_stage_status",
                                "_stage1_setting", "Max Speed (km/h)", "_reconstructed_total", "_duration_pattern"]]
    save(disc.sort_values(["Test Result", T]), "rule_95h_discrepancies")
    out["discrepancy_breakdown"] = {
        "stored PASS but < 95 h": disc[disc["Test Result"] == "PASS"].groupby("_last_stage_status").size().to_dict(),
        "stored FAIL but >= 95 h": disc[disc["Test Result"] == "FAIL"].groupby("_last_stage_status").size().to_dict(),
        "stored PASS < 95 h, by stage-1 setting (top)": disc[disc["Test Result"] == "PASS"]["_stage1_setting"].value_counts().head(8).to_dict(),
        "stored PASS < 95 h, total duration top values": disc[disc["Test Result"] == "PASS"][T].round(2).value_counts().head(10).to_dict(),
        "stored FAIL >= 95 h, total durations": sorted(disc[disc["Test Result"] == "FAIL"][T].round(2).tolist()),
        "stored PASS < 95 h with total-duration reconstruction mismatch": int((disc["Test Result"].eq("PASS") & (np.abs(disc["_reconstructed_total"] - disc[T]) > TOL)).sum()),
    }
    # agreement within stage-1 settings
    out["agreement_by_stage1_setting"] = (e[cmp].assign(agree=agree[cmp]).groupby("_stage1_setting")
                                          .agg(tests=("agree", "size"), agree=("agree", "mean"),
                                               stored_fail=("Test Result", lambda s: int((s == "FAIL").sum())))
                                          .sort_values("tests", ascending=False).head(12).round(3).to_dict("index"))

    # ---------------------------------------------------------------- 7. stage-wise feasibility
    lg2 = lg.merge(e[["Row ID", "_last_stage_status", "Stages Recorded"]], on="Row ID")
    lg2["failed_here"] = lg2.is_last_recorded & (lg2.result == "FAIL")
    lg2["survived"] = ~lg2.is_last_recorded
    lg2["censored_in_stage"] = lg2.is_last_recorded & (lg2.result == "PASS")
    ok = lg2["Stages Recorded"] <= N
    haz = lg2[ok].groupby("stage").agg(at_risk=("Row ID", "size"), failures=("failed_here", "sum"),
                                       ended_without_failure=("censored_in_stage", "sum"))
    haz["hazard"] = (haz.failures / haz.at_risk).round(4)
    save(haz, "stage_level_failure_counts", index=True)
    haz_load = lg2[ok].assign(load_band=pd.cut(lg2[ok].load_pct, [0, 80, 100, 120, 140, 160, 200])).groupby("load_band", observed=True).agg(
        stage_rows=("Row ID", "size"), failures=("failed_here", "sum"))
    haz_load["failures_per_stage_row"] = (haz_load.failures / haz_load.stage_rows).round(4)
    save(haz_load, "stage_level_failure_by_load_band", index=True)
    out["stage_wise"] = {"stage_rows_(tests_with_<=10_stages)": int(ok.sum()), "tests_used": int(e[e["Stages Recorded"] <= N].shape[0]),
                         "failure_events": int(lg2[ok].failed_here.sum()), "tests_with_>10_stages_(sequence_truncated)": int(trunc.sum()),
                         "failures_among_truncated": int((trunc & (e["Test Result"] == "FAIL")).sum())}

    # ---------------------------------------------------------------- 8. misc evidence
    out["test_result_counts"] = e["Test Result"].fillna("blank").value_counts().to_dict()
    out["total_duration_top_values"] = e[T].round(2).value_counts().head(10).to_dict()
    out["stage1_setting_counts"] = e["_stage1_setting"].value_counts().head(10).to_dict()
    out["first_stage_signature_counts"] = e["_first_stage_sig"].value_counts().head(10).to_dict()
    out["OD_growth_by_result_nonnull"] = e.groupby(e["Test Result"].fillna("blank"))["OD Growth (%)"].apply(lambda s: int(s.notna().sum())).to_dict()
    save(e[["Row ID", "Size", "Test Result", T, "_reconstructed_total", "_diff", "Stages Recorded", "_last_stage",
            "_last_stage_status", "_last_stage_ref_duration", "_stage1_setting", "_duration_pattern"]], "per_test_derived")
    (EV / "summary.json").write_text(json.dumps(out, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)), encoding="utf-8")
    print(json.dumps(out, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))[:12000])


if __name__ == "__main__":
    main()
