"""Builds the per-column availability / leakage classification for the report (read-only)."""
import re
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
raw = pd.read_csv(HERE.parents[2] / "data" / "Endurance_Database(Endurance_Data).csv", low_memory=False)
MEASURED = {"Weight (kgf)", "Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Hardness Tread", "Hardness SW"}
rows = []
for c in raw.columns:
    m = re.match(r"Stage (\d+) (.*)", c)
    if c == "Row ID":
        cls, meaning, use = "Identifier", "Sequential row number 1-834 (only test identifier present)", "never a feature"
    elif m:
        i, f = int(m.group(1)), m.group(2)
        meaning = f"Recorded {f.lower()} of stage {i}"
        if i == 1 and f != "Duration (hrs)":
            cls, use = "B planned test setting (also observed)", "pre-test: stage 1 is entered by every test, so its set value exists before the outcome"
        elif f == "Duration (hrs)":
            cls, use = "C during-test (observed exposure)", "post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates"
        else:
            cls, use = "C during-test (condition of a reached stage)", "post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed"
    elif c in ("Final Stage Load %", "Final Stage Load (kg)", "Duration in Last Stage (hrs)", "Total Duration (hrs)",
               "Total Distance (km)", "OD Growth (%)", "Test Result", "Stages Recorded"):
        cls = "D post-test outcome"
        meaning = {"Final Stage Load %": "Load % of the last recorded stage", "Final Stage Load (kg)": "Load (kg) of the last recorded stage",
                   "Duration in Last Stage (hrs)": "Hours run in the last recorded stage", "Total Duration (hrs)": "Total hours on the drum (target)",
                   "Total Distance (km)": "Total km run (close to sum speed x duration)", "OD Growth (%)": "OD change measured after the test",
                   "Test Result": "Stored PASS / FAIL", "Stages Recorded": "Number of stages actually run (may exceed the 10 stage columns)"}[c]
        use = "target / leakage: never a pre-test feature"
    elif c == "Max Speed (km/h)":
        cls, meaning, use = "D post-test (derived from stages reached)", "Highest recorded stage speed (equals max of stage speeds on 834/834)", "leakage for ramp protocols; the planned max speed would be B if recorded separately"
    elif c in ("Pressure (PSI)", "Load 100% (kgf)", "Rim Code", "Rim Width (in)", "Rim Diameter (in)"):
        cls, use = "B planned test set-up", "pre-test"
        meaning = {"Pressure (PSI)": "Test inflation pressure", "Load 100% (kgf)": "Standard (100%) load; stage kg = stage % x this / 100",
                   "Rim Code": "Test rim code", "Rim Width (in)": "Test rim width", "Rim Diameter (in)": "Test rim diameter"}[c]
    elif c == "Initial Circumference (mm)":
        cls, meaning, use = "B test-start measurement", "= pi x Tyre OD on 832/834 rows", "pre-test (redundant with OD)"
    elif c in MEASURED:
        cls, meaning, use = "A pre-test tyre (measured; timing unconfirmed)", "Measured tyre property", "pre-test if measured on the new tyre (CEAT to confirm)"
    else:
        cls, meaning, use = "A pre-test tyre design", "Design / construction / material specification", "pre-test"
    rows.append({"column": c, "meaning": meaning, "source": "Endurance_Database(Endurance_Data).csv", "class": cls, "use": use,
                 "fill_rate": round(raw[c].notna().mean(), 3)})
t = pd.DataFrame(rows)
t.to_csv(HERE / "evidence" / "column_classification.csv", index=False)
print(t["class"].value_counts().to_string())
miss = raw.drop(columns=[c for c in raw.columns if c.startswith("Stage ")]).isna().sum()
print(miss[miss > 0].sort_values(ascending=False).to_string())
