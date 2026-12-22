"""Paths, seeds and the column policy for the endurance experiment. Every exclusion carries its reason."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parents[1] / "data" / "Endurance_Database(Endurance_Data).csv"  # read-only (copied config; path adjusted)
OUT = ROOT / "outputs"
CLEAN_DIR = ROOT / "data_clean"

SEED = 42
TARGET = "Total Duration (hrs)"
GROUP = "Size"
HOLDOUT_FRACTION = 0.20
CV_FOLDS, CV_REPEATS = 5, 3          # repeated GroupKFold: 15 identical splits for every candidate
INNER_FOLDS, TUNE_ITER = 3, 30       # nested tuning: inner GroupKFold and random-search budget
N_JOBS = 8
NEAR_ZERO_HOURS = 10.0               # durations below this inflate MAPE; counted and reported, never removed
GOAL = {"MAPE_%": 3.0, "R2": 0.95}

N_STAGE_COLS = 10
STAGE_FIELDS = ("Load (kg)", "Load %", "Speed (km/h)", "Duration (hrs)")

# ---------------------------------------------------------------------------------------- column policy
POST_TEST = {
    "Stages Recorded": "Number of stages actually run: known only after the test.",
    "Final Stage Load %": "Load of the last stage reached: outcome.",
    "Final Stage Load (kg)": "Load of the last stage reached: outcome.",
    "Duration in Last Stage (hrs)": "Part of the target.",
    "Total Distance (km)": "Sum of speed x duration over the stages run: computed from the outcome.",
    "OD Growth (%)": "Measured after the test.",
    "Test Result": "Outcome label.",
    "Max Speed (km/h)": "Listed in the brief as an initial condition, but the data show it is the highest speed among "
                        "the stages actually run: on the same 20-20-20-25-35-45-55-65 km/h ramp, tests that stopped in "
                        "stage 7 record 55 and tests that reached stage 8 record 65. It encodes test progress.",
}
for _i in range(1, N_STAGE_COLS + 1):
    for _f in STAGE_FIELDS:
        POST_TEST[f"Stage {_i} {_f}"] = ("Recorded stage (actual, not planned): stage durations add up to Total "
                                        "Duration and a filled stage reveals survival of the previous one.")

NOT_FEATURES = {
    "Row ID": "Identifier.",
    "Size": "Group key for validation. As a raw label it cannot generalise to unseen sizes; its components "
            "(nominal width, aspect ratio, rim diameter) are used instead.",
    "Ply IP Cord (Denier)": "Text duplicate of 'Ply IP Cord Denier (num)'.",
    "Ply OP Cord (Denier)": "Text duplicate of 'Ply OP Cord Denier (num)'.",
    "Type (TL/TT)": "Duplicate of 'TL/TT' (agrees on 778 of 788 filled rows) with more blanks.",
    "Breaker Cord (Denier / Steel construction)": "Replaced by the normalised 'Breaker Cord Family' (typo variants "
                                                  "of the same steel construction merged; mapping in the audit).",
}

# Brief's candidate groups (only columns present in the data). Used for documentation and EDA grouping.
FEATURE_GROUPS = {
    "tyre specification": ["Tyre Type", "VF/IF", "CHO/CFO/NRO", "Nominal Section Width (mm)", "Aspect Ratio", "LI 1",
                           "SS 1", "LI 2", "SS 2", "Ply Rating (num)", "TL/TT", "Belt Type"],
    "construction": ["Drum Set", "Construction Turn-up (U)", "Construction Turn-down (D)",
                     "Construction Breaker / Belt (B)", "Bead Width BW (Layout, mm)", "Toe to Toe Width (Layout, mm)",
                     "Under Tread Centre UT (Layout, mm)", "Under Tread Shoulder UT1 (Layout, mm)",
                     "Rubber Centre AA (Layout, mm)", "Rubber Shoulder C1 (Layout, mm)",
                     "Rubber Off-Shoulder C2 (Layout, mm)", "Rubber Off-Shoulder C3 (Layout, mm)",
                     "Rubber Off-Shoulder C4 (Layout, mm)", "Rubber Off-Shoulder C5 (Layout, mm)",
                     "Rubber Off-Shoulder C6 (Layout, mm)", "Rubber RCL F1 (Layout, mm)", "Rubber SW F (Layout, mm)",
                     "Carcass Centre M (Layout, mm)", "Carcass Shoulder M1 (Layout, mm)",
                     "Carcass Section Width M2 (Layout, mm)", "Total Centre (Layout, mm)", "Total Shoulder (Layout, mm)",
                     "Total SW (Layout, mm)", "Breaker Width #1 (Layout, mm)", "Breaker Width #2 (Layout, mm)",
                     "Cured Mat Under Bead (Layout, mm)", "Turn-up Height Ply1 Q1 (Layout, mm)",
                     "Turn-up Height Ply2 Q2 (Layout, mm)", "Turn-up Height Ply3 Q3 (Layout, mm)",
                     "Flipper Height 1 (Layout, mm)", "Chaffer Height 1 (Layout, mm)", "Ply IP Angle (deg) (Spec)",
                     "Ply IP EPI (Spec)", "Ply OP Angle (deg) (Spec)", "Ply OP EPI (Spec)", "Breaker Angle (deg) (Spec)",
                     "Breaker EPI (Spec)", "Ply IP Cord EPI", "Ply OP Cord EPI", "Qty of Plies", "Breaker Cord Type",
                     "Breaker Cord Family", "Breaker Cord EPI", "Qty of Breakers", "Bead Wire Strands (W)",
                     "Bead Wire Turns (T)", "Tread Compound Code", "Ply IP Cord Denier (num)", "Ply OP Cord Denier (num)"],
    "physical properties": ["Tyre Weight D&D Spec. (kg)", "Tyre Weight Plant Spec. (kg)", "Weight (kgf)",
                            "Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Hardness Tread", "Hardness SW"],
    "initial test conditions": ["Rim Code", "Rim Width (in)", "Rim Diameter (in)", "Pressure (PSI)",
                                "Load 100% (kgf)", "Initial Circumference (mm)"],
}
BASE_FEATURES = [c for cols in FEATURE_GROUPS.values() for c in cols]
CATEGORICAL = ["Tyre Type", "VF/IF", "CHO/CFO/NRO", "SS 1", "SS 2", "TL/TT", "Belt Type", "Construction Turn-up (U)",
               "Construction Turn-down (D)", "Construction Breaker / Belt (B)", "Breaker Cord Type",
               "Breaker Cord Family", "Tread Compound Code", "Rim Code"]
FLAGS = ["Qty of Breakers from construction code", "Rim Diameter corrected from Size", "Measurement flags (count)"]
