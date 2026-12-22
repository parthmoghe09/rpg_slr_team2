"""Endurance audit part 3 (read-only): ending type of every test using the last stage's recorded duration
(fractional hours = stopped part-way through a stage; whole hours = ambiguous, may be a complete planned stage)."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
EV = HERE / "evidence"
T = "Total Duration (hrs)"
e = pd.read_csv(HERE.parents[2] / "data" / "Endurance_Database(Endurance_Data).csv", low_memory=False)
d = pd.read_csv(EV / "per_test_derived.csv")[["Row ID", "_last_stage", "_duration_pattern", "_diff"]]
e = e.merge(d, on="Row ID")
dur = e[[f"Stage {i} Duration (hrs)" for i in range(1, 11)]].to_numpy(float)
last = dur[np.arange(len(e)), e["_last_stage"].to_numpy() - 1]
e["last_stage_hours"] = last
e["last_stage_fractional"] = np.abs(last - np.round(last)) > 1e-6
e["total_is_family_length"] = e[T].isin([95, 150, 87, 75, 47])
e["rule_95h"] = np.where(e[T] >= 95, "PASS", "FAIL")
trunc = e["Stages Recorded"] > 10
tab = (e[~trunc].assign(ending=np.where(e.loc[~trunc, "last_stage_fractional"], "last stage fractional (stopped part-way)",
                                        "last stage whole hours"))
       .groupby(["Test Result", "rule_95h", "ending"], dropna=False).agg(tests=("Row ID", "size"),
       at_family_total=("total_is_family_length", "sum"), example_row_ids=("Row ID", lambda s: ", ".join(map(str, s.head(6))))))
tab.to_csv(EV / "ending_type_by_result_and_rule.csv")
print(tab.to_string())
pf = e[~trunc & (e["Test Result"] == "PASS") & (e[T] < 95) & e["last_stage_fractional"]]
print("\nPASS<95 fractional: last stage index", pf["_last_stage"].value_counts().to_dict())
print("examples", pf[["Row ID", "Size", "_duration_pattern", T]].head(8).to_string(index=False))
ff = e[e["Test Result"] == "FAIL"]
print("\nFAIL last-stage fractional share", round(ff.last_stage_fractional.mean(), 3), "(n=", len(ff), ")")
pg = e[(e["Test Result"] == "PASS") & (e[T] >= 95) & ~trunc]
print("PASS>=95: total is a family length", int(pg.total_is_family_length.sum()), "of", len(pg),
      "; fractional last stage", int(pg.last_stage_fractional.sum()))
print("PASS>=95 not at family length examples:", pg.loc[~pg.total_is_family_length, ["Row ID", "_duration_pattern", T]].head(8).to_string(index=False))
