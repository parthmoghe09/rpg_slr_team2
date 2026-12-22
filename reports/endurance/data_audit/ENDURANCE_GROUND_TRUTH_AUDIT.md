# ENDURANCE GROUND-TRUTH AUDIT

**Audit date:** 2026-12-08.

**Scope:** read-only. No model was trained or evaluated, and no source, script, artifact, report or application file was modified.

**Reproducibility:** every number comes from `audit.py`, `audit_part2.py`, `audit_part3.py` and `column_classification.py` in this folder. Evidence tables are in `evidence/`.

**Evidence labels**
- **[CONFIRMED]** — directly checked in the source data.
- **[PATTERN]** — supported by observed patterns but not proven.
- **[INFERRED]** — interpretation.
- **[CEAT]** — requires confirmation from CEAT.

## 1. Executive Findings

1. **[CONFIRMED] Single source.** The only endurance source is `data/Endurance_Database(Endurance_Data).csv`: 834 rows × 129 columns, one row per test. No workbook, Data_Dictionary sheet, separate stage sheet or protocol document exists in the repository or project folders.
2. **[CONFIRMED] Stage structure.** Stages are stored as columns Stage 1–10 (load kg, load %, speed, duration). They are strictly sequential: in 0 of 834 tests is a stage skipped.
3. **[CONFIRMED] Durations are fixed per stage within a protocol and vary between protocols.** Each completed stage has a fixed duration within its protocol, and the protocols differ. Examples: the 7-16-24-28-20 h schedule (237 tests, exactly 95.00 h); 7-16-24-28-75 h (86 tests, exactly 150.00 h); 7-16-24 followed by five 8 h stages with a speed ramp from 20 to 65 km/h (68 tests, up to 87.00 h); and a run-to-failure protocol of 2 h at 100%, then 130%, then repeated 1 h stages at 120% (64 tests).
4. **[CONFIRMED] Reconstruction works for most tests.** Total Duration equals the sum of stage durations within 0.05 h for 780 of 834 tests. The other 54 are 34 tests whose stage records are truncated at 10 columns (Stages Recorded runs up to 121) and 20 genuine inconsistencies.
5. **[CONFIRMED] The 95-hour rule does not match the stored labels.** Of 832 labelled tests, 520 agree and 312 disagree (37.5%):
   - 113 are stored PASS but ended exactly at the end of a shorter schedule (87, 47 or 75 h).
   - 180 are stored PASS below 95 h and did not end at a recognised stage end. 163 of these clearly stopped part-way through a stage (fractional final-stage hours), with no failure recorded.
   - 19 are stored FAIL at or after 95 h; 6 of these are at exactly 95.00 h.
6. **[PATTERN] The stored Test Result means "did the tyre fail during its own planned schedule".** It does not mean "did it reach 95 h". The applicable acceptance rule appears to depend on the protocol. [CEAT]
7. **[CONFIRMED] Final Stage fields describe the last recorded stage.** The Final Stage fields equal the last recorded stage's values: load kg on 833 of 834, load % on 817 (the other 16 are rounding, plus one value of 0). They identify the failure stage only when Test Result = FAIL and the record isn't truncated. For PASS tests they describe the stage in which the test ended.
8. **[CONFIRMED] A stage-level dataset can be built.** It has 4,112 stage rows from 800 tests with complete stage records and 68 failure events in them. A discrete-time or piecewise-exponential hazard model is technically feasible.
   - **[CEAT] Duration prediction also needs the planned schedule.** To turn hazards into a predicted Total Duration for a new tyre, the test protocol must be known before the test. Protocols are standardised in the data, but no protocol ID is recorded.

## 2. Source Files and Workbook Structure

| Item | Finding |
|---|---|
| Endurance source | `data/Endurance_Database(Endurance_Data).csv`, CSV, 386,966 bytes. **[CONFIRMED] Authoritative**: it is the only original file. The parenthetical name suggests an export of sheet "Endurance_Data" from a workbook "Endurance_Database". **[INFERRED]** |
| Workbook / Data_Dictionary / stage sheet | **[CONFIRMED] None exist.** Searched the whole project tree, including `SLR-Prediction-integrated.zip` (122,398 entries); no endurance workbook was found. |
| Other workbooks | `data/raw/CEAT_Tyre_Data.xlsx` (sheet "Deflection Data(Radial)"), `data/additional/ADDITIONAL PARAMETERS.xlsx` (Sheet1, 21×8) and `Docs/RPG - Project Charter Sheet (1).xlsx`. None contain endurance data. |
| Documents | Text-searched every .docx, .pptx, .txt and .pdf. The only endurance mentions are in `CEAT SLR+_Summary_4_Dec_26.docx`, which restates our earlier model results, so it is not independent evidence. Four PDFs are image-only and have no extractable text. |
| Derived copies (not sources) | `endurance_experiment/data_clean/endurance_clean.csv` and `model_development/endurance/data_clean/endurance_targets.csv`: cleaned versions written by earlier experiments. |
| Shape | 834 rows × 129 columns. |
| Test identifier | `Row ID`: 1–834, unique, no gaps. **[CONFIRMED]** There is no test number, date, campaign or machine ID. |
| Duplicates | 0 exact duplicate rows. 3 pairs are identical in every column except `Row ID`: (126, 158), (389, 427), (636, 642). They may be duplicate entries or genuine identical repeats. **[CEAT]** |
| Missing values | Design fields are sparse by product line: `CHO/CFO/NRO` blank on 757 rows, `Ply Rating (num)` 751, `VF/IF` 626. Outcome fields are nearly complete: `Test Result` blank on 2, `Final Stage Load %` blank on 1, `Duration in Last Stage (hrs)` blank on 1. `OD Growth (%)` is blank on 316: filled for 511 PASS but only 7 FAIL. Full table: `evidence/column_profile.csv`. |
| Workbook vs CSV equivalence | Cannot be checked: no workbook exists. |

## 3. Data Dictionary Interpretation

No Data_Dictionary exists, so column meanings are derived from headers and verified with identities in the data. **[CONFIRMED]** unless noted.

- **`Stage i Load %` = `Stage i Load (kg)` ÷ `Load 100% (kgf)` × 100.** This holds within 0.1 for every recorded stage on 804 of 834 tests. So "100% load" is a per-tyre standard load, and stage loads are set as percentages of it.
- **`Total Duration (hrs)` = Σ `Stage i Duration (hrs)`.** This holds for 780 of 834 tests, so stage durations are elapsed hours per stage and the unit is hours.
- **`Final Stage Load (kg)` and `Final Stage Load %`** equal the last recorded stage's values: kg on 833 of 834, % on 817 of 834.
- **`Duration in Last Stage (hrs)`** equals the last recorded stage's duration on 787 of 833 non-blank rows. Of the 46 mismatches, 21 are truncated records and 25 are listed in §9.
- **`Max Speed (km/h)`** equals the highest recorded stage speed on 834 of 834 tests.
- **`Total Distance (km)`** equals Σ speed × duration within 1 km on 697 tests. On the other 137 (34 truncated) the recorded figure is usually slightly higher, for example Row 103: 1,882.7 vs 1,863.6 km. **[INFERRED]** The recorded distance is measured, not computed.
- **`Initial Circumference (mm)`** ≈ π × `Tyre OD (mm)` on 832 rows.
- **`Stages Recorded`** equals the number of filled stage columns on 800 tests. On 34 tests it exceeds 10 (values 12–121) while only 10 stage columns exist. **[CONFIRMED] Those stage records are truncated.**
- **`OD Growth (%)`** is filled almost only for PASS tests (511 PASS vs 7 FAIL). **[INFERRED]** It is a post-test measurement, taken after a test completes.

## 4. Actual Endurance Test Protocol

| Question | Finding |
|---|---|
| 1. One test | One row (`Row ID`): a tyre run on the drum at one inflation pressure through a stage sequence. **[CONFIRMED]** |
| 2. Stage representation | Columns `Stage 1…10 Load (kg)`, `Load %`, `Speed (km/h)` and `Duration (hrs)`. All four fields are filled together on every stage of every test. **[CONFIRMED]** |
| 3. Sequential? | Yes. No test has an empty stage before a filled one (0 of 834). **[CONFIRMED]** |
| 4. Same sequence for all? | No. There are several protocol families (table below). **[CONFIRMED]** |
| 5. Can a stage be skipped? | Never observed (0 gaps). **[CONFIRMED]** |
| 6. Predetermined durations? | Within a family, completed stages have fixed durations. Among tests that completed the stage: stage 1 is 7 h in 727 of 812, stage 2 is 16 h in 726 of 808, stage 3 is 24 h in 706 of 756. Stage 4 depends on protocol: 28 h (444), 8 h (155) or 24 h (31). **[CONFIRMED]** That these durations are *planned* is **[PATTERN]**; the plan itself is not recorded. |
| 7. Duration varies between tests? | Yes, between protocols, and in the final recorded stage (§5). |
| 8. Load and speed change each stage? | Not always. Of 3,618 stage transitions, load % rises in 2,650, stays the same in 895 and falls in 73. Speed rises in 748, stays the same in 2,767 and falls in 103. 641 tests run at constant speed. **[CONFIRMED]** |
| 9. Fixed or protocol-dependent? | Protocol-dependent. |
| 10. Failure during a stage | The record ends in that stage with a partial duration. 69% of FAIL tests end on a fractional-hour stage duration. Test Result = FAIL. **[CONFIRMED]** |

**Main protocol families** (`evidence/duration_pattern_families.csv`, `evidence/protocol_family_examples.csv`)

| Stage durations (h) | Typical load % per stage | Speed (km/h) | Tests | Total Duration | Stored result | Example Row IDs |
|---|---|---|---|---|---|---|
| 7 · 16 · 24 · 28 · 20 | 75 · 95 · 114 · 136 · 158 | 20 constant | 237 | exactly 95.00 | 232 PASS, 5 FAIL | 1, 2, 4, 6 |
| 7 · 16 · 24 · 28 · 75 | 71 · 91 · 109 · 130 · 151 | 20 | 86 | exactly 150.00 | 86 PASS | 25, 26, 28 |
| 7 · 16 · 24 · 8 · 8 · 8 · 8 · 8 | 73 · 92 · 111 · 132 · 132 · 132 · 132 · 132 | 20 · 20 · 20 · 25 · 35 · 45 · 55 · 65 | 68 | 80.6–87.00 | 67 PASS, 1 FAIL | 97, 99, 100 |
| 7 · 16 · 24 | 73 · 93 · 112 | 20 (one test at 15) | 21 | exactly 47.00 | 21 PASS | 33, 63, 73 |
| 7 · 16 · 24 · 28 | 73 · 92 · 111 · 132 | 20 | 18 | 75–78 | 18 PASS | 80, 83, 86 |
| 2 · 8 · 8 · 16 · 1 · 1 · … (>10 stages) | 100 · 130 · 120 · 120 · … | 20, then alternating 10 / 30 | 12 | 41.7–109.4 | 12 FAIL | 252, 253, 255 |
| 2 · 8 · 24 · 1 · 1 · … (>10 stages) | 100 · 130 · 120 · … | 20, then alternating 10 / 30 | 12 | 46–152 | 6 PASS, 6 FAIL | 231, 232, 298 |
| 7 · 16 · 24 · 24 · 24 · 24 · 24 · 7 | 75 · 96 · 115 · 131 · 143 · 154 · 154 · 154 | 20 | 7 | exactly 150.00 | 7 PASS | 338, 351 |
| 7 · 16 · 24 · 103 | 73 · 92 · 111 · 132 | 20 | 6 | exactly 150.00 | 6 PASS | 280, 286 |
| 7 · 16 · 24 · 24 · 24 | 74 · 94 · 114 · 135 · 135 | 20 | 5 | exactly 95.00 | 5 PASS | 196, 489 |
| single stage of 150 h | 100 | 20 | 4 | 150.00 | 4 PASS | 180, 581 |

- **[PATTERN] Totals land on a few planned lengths.** Many tests stop exactly at 95, 150, 87, 75 or 47 h, so these are the planned lengths of different protocols.
- **[PATTERN] The 2 h at 100% protocol behaves as a step-stress run-to-failure test.** It covers 64 tests in total: 45 FAIL, and 32 have more than 10 stages.
- **[CEAT]** Which protocol applies to which tyre, and why.

## 5. Stage-Duration Investigation

- **Recording:** duration is recorded for every reached stage. All four stage fields are filled together, so a blank stage means the stage was not reached. Blanks never appear in the middle of a sequence. **[CONFIRMED]**
- **Unit and meaning:** hours of elapsed running time per stage, since the durations sum to Total Duration in 780 of 834 tests. **[CONFIRMED]**
- **Completed stages:** these have protocol-fixed durations (§4). The deviations are protocol variants, not noise (`evidence/completed_stage_durations_by_index.csv`). **[CONFIRMED]**
- **Final recorded stage:** this is where durations vary (`evidence/last_stage_durations_by_index_and_result.csv`, `evidence/ending_type_by_result_and_rule.csv`). **[CONFIRMED]**
  - FAIL tests mostly end on a fractional-hour duration (62 of 90), which is a failure part-way through a stage.
  - PASS tests end either on a whole-hour duration (482), most of them exactly at a family total such as 95 or 150 h, or on a fractional duration (248). Example of a fractional PASS ending: Row 32, durations 7-16-24-28-13.22 = 88.22 h, stored PASS.
- **Partial vs full final stage:** the two can be told apart only by comparing with the protocol's full stage duration. For the *last planned* stage of a schedule, the full duration never appears as a completed stage in another test, so completion of a schedule is **[PATTERN]**: the total equals the family total. It is not explicitly recorded.
- **Missing stage durations** mean "stage not reached", except in the 34 truncated tests, where stages 11 and beyond exist but are not recorded. **[CONFIRMED]**

## 6. Total Duration Reconstruction

Reconstructed Total = Σ `Stage 1…10 Duration (hrs)`.

| Group | Tests | Match within 0.05 h | Mismatch |
|---|---|---|---|
| All tests | 834 | 780 | 54 |
| Stage record ≤ 10 stages | 800 | 780 | 20 |
| `Stages Recorded` > 10 (truncated) | 34 | 0 | 34 |

- **Size of the mismatches:** absolute differences range from 0.11 h to 116 h, with a median of 22 h. In 37 cases the sum is lower than the recorded total, and in 17 it is higher.
- **Representative matches:** Row 1, 7+16+24+28+20 = 95.00 h. Row 25, 7+16+24+28+75 = 150.00 h. Row 97, 7+16+24+8+8+8+8+8 = 87.00 h.
- **Representative mismatches** (`evidence/reconstruction_mismatches.csv`):
  - Row 234: 2+8+24+58+58 = 150.00 h against a recorded 34.00 h, a 116 h gap.
  - Row 303: 7+16+24+37.1 = 84.10 h against a recorded 150.00 h.
  - Rows 171 and 181: 7+16+24+28 = 75 h against a recorded 78 h.
  - Row 200: sum 71 h against a recorded 69.41 h.
  - Row 808: sum 87 h against a recorded 80.57 h.
- **Explanations:**
  - Truncation fully explains the 34 records with more than 10 stages. **[CONFIRMED]**
  - Of the 20 others, 11 differ by under 1 h, 7 by 1.6–6.4 h, and 2 are clear entry errors (Rows 234 and 303). **[INFERRED]** Which field is wrong in each is **[CEAT]**.

## 7. Final Stage and Failure Semantics

- **The Final Stage fields always describe the last *recorded* stage**, whatever the outcome. **[CONFIRMED]**
  - `Final Stage Load (kg)` matches on 833 of 834.
  - `Final Stage Load %` matches on 817. The other 16 differ only in the second decimal, except Row 637 (stored 0.0, recorded stage load 114.01%).
- **Final Stage Load % vs kg:** % = kg ÷ `Load 100% (kgf)` × 100 within 1 point on 822 rows. The exceptions include Rows 70, 125, 128, 232, 451, 594 and 684 (for example Row 684: 1,458 kg ÷ 2,430 = 60% against a stored 120%). **[CONFIRMED]**
- **Failure stage:** "Final Stage" is the failure stage only when Test Result = FAIL and the record is not truncated, which is 68 of 90 FAIL tests. For the 22 truncated FAIL tests the failure stage is beyond stage 10 and unknown. **[CONFIRMED]**
- **Completing all stages without failure:** yes. For example, 232 PASS tests ran exactly 7-16-24-28-20 h to 95.00 h. **[CONFIRMED]**
- **Stopping for reasons other than failure:** yes, apparently. 248 PASS tests end part-way through a stage, 163 of them before 95 h. **[PATTERN]** No termination reason is recorded. **[CEAT]**
- **Failure vs termination:** the stored outcome does not distinguish failure from termination beyond PASS/FAIL. There is no termination-reason or failure-mode column. **[CONFIRMED]**
- **Stage 1:** only 1 test failed in stage 1 (Row 61, 710/45-26.5, 27.94 h). Every test enters stage 1. **[CONFIRMED]**

## 8. Pass/Fail Rule Verification

The rule tested: Total Duration ≥ 95 h means PASS, otherwise FAIL.

| | Count |
|---|---|
| Tests with valid Total Duration | 834 |
| Derived PASS (≥ 95 h) | 468 |
| Derived FAIL (< 95 h) | 366 |
| Stored result present | 832 (2 blank: Rows 401 and 558) |
| Agree | 520 |
| **Disagree** | **312 (37.5%)** |

| Stored \ derived | FAIL (< 95 h) | PASS (≥ 95 h) |
|---|---|---|
| FAIL | 71 | 19 |
| PASS | 293 | 449 |

**Mechanisms behind the 312 disagreements** (`evidence/rule_95h_discrepancy_mechanisms.csv`; the per-test table, including Row IDs and final stage, is `evidence/rule_95h_discrepancies.csv`)

| Mechanism | Tests | Example Row IDs | Assessment |
|---|---|---|---|
| Stored PASS < 95 h, ended exactly at the end of a shorter schedule: 87 h ramp (66), 47 h (21), 75 h (16), others | 113 | 33, 63, 70, 73, 80, 83, 97 | **Different protocols** with a planned length under 95 h. The tyre completed its own schedule. [PATTERN] |
| Stored PASS < 95 h, stopped part-way through a stage, no failure recorded | 180 (163 non-truncated with a fractional final stage) | 32, 37, 39, 40, 44, 45 | **Termination without recorded failure**, or a missing failure record. [CEAT] |
| Stored FAIL at exactly 95.00 h | 6 | 475, 657, 660, 692, 702 (7-16-24-28-20 schedule), 722 | Schedule completed, yet FAIL. Possibly an end-of-test inspection criterion. [CEAT] |
| Stored FAIL > 95 h during a schedule longer than 95 h | 7 | 283, 284, 301, 429, 672, 679, 729 | Failed in a 150 h-type schedule after 95 h. A **different acceptance criterion** (the full planned length). [PATTERN] |
| Stored FAIL > 95 h in the run-to-failure protocol (> 10 stages) | 6 | 255, 285, 300, 331, 733, 739 | Step-stress test. Failure is expected eventually, so the 95 h rule is not its criterion. [PATTERN] |

- **[PATTERN] Stored results don't follow the 95 h rule:**
  - Agreement varies by stage-1 setting: 0.64 for the standard 74% / 20 km/h start, 0.50 for 76%, 0.75 for 100%.
  - The stored label is consistent with "failure observed during the tyre's own planned schedule".
- **[CEAT] The rule's scope is unknown.** It isn't known whether the 95 h rule applies only to the standard 95 h protocol, or how shorter protocols (47, 75, 87 h) and longer ones (150 h) are judged.
- **No labels were changed.**

## 9. Data Inconsistencies and Exceptions

| Issue | Rows | Evidence |
|---|---|---|
| Stage records truncated at 10 columns (`Stages Recorded` 12–121) | 34 tests: 22 FAIL, 12 PASS | `per_test_derived.csv` |
| Total contradicts the stage sum by more than 10 h, not truncated | Row 234 (recorded 34 vs stage sum 150) and Row 303 (recorded 150 vs 84.1) | `reconstruction_mismatches.csv` |
| Smaller total vs stage-sum differences (0.11–6.43 h) | 18 tests (for example Rows 171, 181, 187, 200, 216, 241–250, 790, 808) | same |
| `Duration in Last Stage` ≠ last recorded stage duration, not truncated | 25 tests (for example Row 303: 103 vs 37.1; Row 526: 28 vs 75) | §3 check |
| `Final Stage Load %` = 0 | Row 637 | §7 |
| Final % inconsistent with kg ÷ Load 100% (> 1 point) | 11 rows (for example Rows 70, 684) | §7 |
| `Total Distance` ≠ Σ speed × duration (> 1 km), not truncated | 103 tests, mostly small (+1–20 km) | §3 |
| Identical rows except `Row ID` | (126, 158), (389, 427), (636, 642) | `duplicates_ignoring_row_id.csv` |
| Blank Test Result | Rows 401 and 558 (both stopped part-way) | §8 |
| PASS tests stopped part-way through a stage | 248 (163 before 95 h) | `ending_type_by_result_and_rule.csv` |

## 10. Feature Availability and Leakage Audit

The full per-column table (exact name, meaning, source and class) is in the **Appendix** and in `evidence/column_classification.csv`.

| Class | Columns | Count |
|---|---|---|
| **A. Pre-test tyre design** | `Tyre Type`, `Size`, `VF/IF`, `CHO/CFO/NRO`, `Nominal Section Width (mm)`, `Aspect Ratio`, `LI 1`, `SS 1`, `LI 2`, `SS 2`, `Ply Rating (num)`, `TL/TT`, `Belt Type`, tyre weight specs, `Drum Set`, construction codes (U/D/B), all `(Layout, mm)` fields, ply/breaker angle, EPI and cord fields, `Qty of Plies`, `Qty of Breakers`, bead wire, `Tread Compound Code`, denier numerics, `Type (TL/TT)` | 67 |
| A (measured tyre; timing unconfirmed **[CEAT]**) | `Weight (kgf)`, `Tyre OD (mm)`, `Width (mm)`, `Sec. Height (mm)`, `Hardness Tread`, `Hardness SW` | 6 |
| **B. Planned test information** | `Pressure (PSI)`, `Load 100% (kgf)`, `Rim Code`, `Rim Width (in)`, `Rim Diameter (in)`, `Initial Circumference (mm)`, plus `Stage 1 Load (kg)`, `Stage 1 Load %`, `Stage 1 Speed (km/h)` (every test enters stage 1, so these exist regardless of the outcome) | 9 |
| B, not recorded | Planned stage loads, speeds and durations for stages 2+, protocol identifier, planned total length | **0: absent** |
| **C. During-test information** | `Stage 2…10 Load (kg)`, `Load %`, `Speed (km/h)` (the condition of a reached stage; its presence reveals survival); `Stage 1…10 Duration (hrs)` (observed exposure) | 37 |
| **D. Post-test** | `Stages Recorded`, `Final Stage Load %`, `Final Stage Load (kg)`, `Duration in Last Stage (hrs)`, `Total Duration (hrs)`, `Total Distance (km)`, `OD Growth (%)`, `Test Result`, `Max Speed (km/h)` (= highest reached speed) | 9 |

- **Target leakage for a pre-test duration or pass/fail model:**
  - every class D column;
  - every stage 2–10 column;
  - all stage durations, including stage 1, which is truncated by a stage-1 failure;
  - `Max Speed (km/h)`.
- **Legitimate pre-test inputs:**
  - class A (with the measured-timing caveat);
  - class B;
  - the planned protocol, if CEAT supplies or confirms it per test.
- **Usable only for updated predictions during a test:** stages completed so far (their load, speed and duration) and elapsed hours, which can condition the prediction on survival to date.
- **Exclusions:** no Deflection data is used.

## 11. Feasibility of Stage-Wise Modelling

Long table: `evidence/stage_long_table.csv`. Failure counts: `evidence/stage_level_failure_counts.csv`.

| Requirement | Available? |
|---|---|
| Test ID | `Row ID` (no campaign or date). |
| Stage number, load %, load kg, speed | Yes, for every reached stage. |
| Stage duration | Yes: exposure hours per stage. The final stage is partial. |
| Survived the stage? | Yes for every non-final recorded stage. |
| Failure at the stage? | Yes, for the final recorded stage when Test Result = FAIL, in 68 non-truncated tests. |
| Tests that ended without failure | Final stage = censored (PASS). Completing the planned schedule and stopping early are not distinguished. **[CEAT]** |
| Reliable sequence | Yes for 800 tests. The 34 truncated tests lack stages 11+, including the failure stage of 22 FAIL tests. |

**Stage-level counts** (800 non-truncated tests)

| Stage | At risk | Failures | Ended without failure | Hazard |
|---|---|---|---|---|
| 1 | 800 | 1 | 21 | 0.001 |
| 2 | 778 | 0 | 4 | 0 |
| 3 | 774 | 15 | 36 | 0.019 |
| 4 | 722 | 26 | 57 | 0.036 |
| 5 | 639 | 22 | 455 | 0.034 |
| 6 | 162 | 0 | 32 | 0 |
| 7 | 130 | 1 | 23 | 0.008 |
| 8 | 105 | 3 | 100 | 0.029 |
| 9 | 2 | 0 | 2 | 0 |

- **Failures by stage load:** failure frequency per stage row rises with load. It is 0 at 80% or below, 0.001 at 80–100%, 0.023 at 100–140%, 0.039 at 140–160% and 0.091 at 160–200% (`stage_level_failure_by_load_band.csv`). **[CONFIRMED]** Load drives failure. **[PATTERN]**
- **Feasibility verdict:** a discrete-time hazard, P(fail in stage i | survived to stage i−1), is technically feasible, with caveats:
  1. **Few events:** 68 usable failures, or 90 if the truncated tests are handled as interval data. This supports a parsimonious model, not a high-capacity one.
  2. **Stage index means different things across protocols** (stage 4 is 28 h at 132% in one, 8 h at 132% and 25 km/h in another). The hazard must be modelled on stage *conditions* (load %, speed, exposure hours, cumulative hours), not on stage number. Because stage durations range from 0.5 to 150 h, a piecewise-exponential (Poisson with log-exposure) formulation fits better than a per-stage Bernoulli.
  3. **Censoring is ambiguous:** a PASS final stage is censored whether the schedule ended or the test was stopped. That's statistically fine for a hazard model, provided "stopped early" is not informative. **[CEAT]**

## 12. Comparison of Modelling Formulations

| Formulation | Inputs | Target information | Supported? | Main limitations | Leakage risk | Deployment |
|---|---|---|---|---|---|---|
| 1. Direct regression of Total Duration | A + B | `Total Duration (hrs)` | Technically yes; **scientifically no** | The target mixes planned schedule length (95, 150, 87, 75, 47 h) with failure times and early stops. Without the protocol, most variance is unexplainable (previous experiments: R² ≈ 0.1). | Low if only A + B are used. | Pre-test, but unreliable. |
| 2. Stage-wise hazard + duration reconstruction | A + B + **planned stage schedule** (load %, speed, duration per stage) | Stage rows: exposure hours, failure flag, censoring | **Yes for the hazard.** Reconstruction needs the planned schedule per test. | 68–90 events; protocol not recorded, so schedule templates must be confirmed by CEAT; censoring semantics. | Low: realised stages are used as training exposures, never as inputs for a new tyre. | Pre-test given the protocol; can also update during a test. |
| 3. Hybrid (regression + stage-wise) | As in 2 | As in 1 and 2 | Possible | Adds the weaknesses of 1 and offers little over 2. Only useful as a fallback when the protocol is unknown. | As in 1 and 2 | Pre-test |
| 4. Survival analysis (continuous time) | A + B (+ time-varying stage load) | Time = Total Duration; event = FAIL; PASS = censored | **Yes: genuine censored observations exist** (742 PASS, of which 248 stopped part-way) | Constant-covariate survival ignores the stepped load; the time-varying version is formulation 2. | Low | Pre-test with the protocol |

## 13. Recommended Modelling Architecture

The recommended architecture is a **protocol-aware stage-wise hazard model**, from which Total Duration and Pass/Fail are derived.

1. **Inputs before the test:**
   - tyre design (class A);
   - test set-up (`Pressure (PSI)`, `Load 100% (kgf)`, rim);
   - the **planned protocol**: stage load %, speed and planned duration for every stage, from a CEAT-confirmed protocol ID or template (§4 table).
2. **Hazard model:** a piecewise-exponential model at stage level. The failure rate per hour in stage i is a function of design, pressure, stage load % (relative to `Load 100%`), stage speed and cumulative exposure. It is trained on the 4,112 realised stage rows with log(exposure) offsets. FAIL final stages are events and PASS final stages are censored. The 34 truncated tests are handled as interval-censored or excluded, and documented.
   - Use a low-capacity model first: penalised GLM or monotone GBM with monotonicity in load. With so few events, use group-aware validation by Size and by campaign.
3. **Duration reconstruction:** walk the planned schedule stage by stage, multiplying stage survival probabilities. The predicted Total Duration is the expected stop time, min(failure time, planned length). Also report P(survive to 95 h) and P(complete the planned schedule).
4. **Pass/Fail is derived, not a separate model:** **PASS if predicted Total Duration ≥ 95 h**, as you specified. Because tests with planned lengths under 95 h can never reach 95 h, CEAT must confirm whether the rule applies only to ≥ 95 h protocols. If it does, the derived verdict should be P(complete the planned schedule).
5. **Validation:** score the stage-level likelihood and the C-index for failure time, plus Total Duration and the derived Pass/Fail against labels. The labels must be reconciled with the business rule first.

**What was wrong or incomplete in the previous formulations** (from my own earlier work)

1. Total Duration was regressed directly as one target. It is mostly the planned schedule length plus censoring, not a property of the tyre.
2. All stage records were discarded as "post-test". That is correct for direct pre-test inputs, but those rows are valid **training exposures** for a hazard model, and the planned schedule appears as repeatable protocol templates.
3. The earlier statement that "the planned schedule is unavailable" was incomplete. The schedule isn't recorded per test, but the data contains a small number of exact templates. Recovering the plan needs only CEAT's confirmation of the protocol per test, not invention.
4. Pass/Fail was modelled as independent classifiers (recorded result, and a derived "failed before 95 h" label). Per this brief, Pass/Fail should be derived from predicted duration, and the 95 h rule's applicability to non-95 h protocols is unresolved.
5. The 34 truncated tests and their missing failure stages (22 FAIL), the protocol families, and the distinction between ending at a stage boundary and stopping part-way were not analysed explicitly.
6. The survival model used constant covariates (time = total hours). It ignored that load steps up over time, which is the main driver of failure.

## 14. Unresolved Questions Requiring CEAT Confirmation

1. Is there a Data_Dictionary and an original workbook with a load-stage or protocol sheet? Is a protocol or test-specification ID available per test?
2. What are the official endurance protocols? Do the observed families match them (7-16-24-28-20 h at about 75-95-114-136-158% and 20 km/h; the 150 h extension; the 87 h speed ramp; the 47 h and 75 h schedules; the 2 h at 100% step-stress run-to-failure)? How is the protocol chosen for a tyre?
3. Does the 95 h PASS rule apply to all protocols? How are 47, 75, 87 and 150 h protocols judged?
4. Why are 248 tests recorded PASS although they stopped part-way through a stage (163 before 95 h)? Was the test terminated (machine, time, other)? Were failures possibly not recorded?
5. Why are 6 tests that completed the 95 h schedule recorded FAIL (Rows 475, 657, 660, 692, 702, 722)? Is there an end-of-test inspection criterion?
6. Can the stages beyond stage 10 be supplied for the 34 truncated tests?
7. Which values are correct for Rows 234 and 303 (total vs stage sum), Row 637 (final load 0) and Rows 684 and 70 (final % vs kg)?
8. Are Rows (126, 158), (389, 427) and (636, 642) duplicate entries or separate tests?
9. Are `Weight (kgf)`, `Tyre OD (mm)`, `Width (mm)`, `Sec. Height (mm)` and hardness measured before the test?
10. Is there a test date or campaign identifier? Failures cluster strongly by row position: across tenths of the earlier development set the failure rate ranged from 0% to 48%.

---

## Appendix: per-column classification (all 129 columns)

Source of every column: `data/Endurance_Database(Endurance_Data).csv` (sheet name unknown; probably "Endurance_Data").

| # | Column (exact name) | Meaning | Class | Use | Fill rate |
|---|---|---|---|---|---|
| 1 | `Row ID` | Sequential row number 1-834 (only test identifier present) | Identifier | never a feature | 1.000 |
| 2 | `Tyre Type` | Design / construction / material specification | A pre-test tyre design | pre-test | 1.000 |
| 3 | `Size` | Design / construction / material specification | A pre-test tyre design | pre-test | 1.000 |
| 4 | `VF/IF` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.249 |
| 5 | `CHO/CFO/NRO` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.092 |
| 6 | `Nominal Section Width (mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 1.000 |
| 7 | `Aspect Ratio` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.924 |
| 8 | `LI 1` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.996 |
| 9 | `SS 1` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.996 |
| 10 | `LI 2` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.502 |
| 11 | `SS 2` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.502 |
| 12 | `Ply Rating (num)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.100 |
| 13 | `TL/TT` | Design / construction / material specification | A pre-test tyre design | pre-test | 1.000 |
| 14 | `Belt Type` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.992 |
| 15 | `Tyre Weight D&D Spec. (kg)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.957 |
| 16 | `Tyre Weight Plant Spec. (kg)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.959 |
| 17 | `Drum Set` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.968 |
| 18 | `Construction Turn-up (U)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 19 | `Construction Turn-down (D)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.971 |
| 20 | `Construction Breaker / Belt (B)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.962 |
| 21 | `Bead Width BW (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 22 | `Toe to Toe Width (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 23 | `Under Tread Centre UT (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.970 |
| 24 | `Under Tread Shoulder UT1 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.952 |
| 25 | `Rubber Centre AA (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 26 | `Rubber Shoulder C1 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.958 |
| 27 | `Rubber Off-Shoulder C2 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 28 | `Rubber Off-Shoulder C3 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 29 | `Rubber Off-Shoulder C4 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.947 |
| 30 | `Rubber Off-Shoulder C5 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.718 |
| 31 | `Rubber Off-Shoulder C6 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.459 |
| 32 | `Rubber RCL F1 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.930 |
| 33 | `Rubber SW F (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 34 | `Carcass Centre M (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 35 | `Carcass Shoulder M1 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 36 | `Carcass Section Width M2 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 37 | `Total Centre (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 38 | `Total Shoulder (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 39 | `Total SW (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 40 | `Breaker Width #1 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.942 |
| 41 | `Breaker Width #2 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.811 |
| 42 | `Cured Mat Under Bead (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.836 |
| 43 | `Turn-up Height Ply1 Q1 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.963 |
| 44 | `Turn-up Height Ply2 Q2 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.578 |
| 45 | `Turn-up Height Ply3 Q3 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.212 |
| 46 | `Flipper Height 1 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.812 |
| 47 | `Chaffer Height 1 (Layout, mm)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.960 |
| 48 | `Ply IP Angle (deg) (Spec)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.963 |
| 49 | `Ply IP EPI (Spec)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.963 |
| 50 | `Ply OP Angle (deg) (Spec)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.962 |
| 51 | `Ply OP EPI (Spec)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.959 |
| 52 | `Breaker Angle (deg) (Spec)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.928 |
| 53 | `Breaker EPI (Spec)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.928 |
| 54 | `Ply IP Cord (Denier)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 55 | `Ply IP Cord EPI` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 56 | `Ply OP Cord (Denier)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.972 |
| 57 | `Ply OP Cord EPI` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.972 |
| 58 | `Qty of Plies` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 59 | `Breaker Cord Type` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.929 |
| 60 | `Breaker Cord (Denier / Steel construction)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.929 |
| 61 | `Breaker Cord EPI` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.924 |
| 62 | `Qty of Breakers` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.900 |
| 63 | `Bead Wire Strands (W)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 64 | `Bead Wire Turns (T)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 65 | `Tread Compound Code` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.968 |
| 66 | `Ply IP Cord Denier (num)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.974 |
| 67 | `Ply OP Cord Denier (num)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.972 |
| 68 | `Type (TL/TT)` | Design / construction / material specification | A pre-test tyre design | pre-test | 0.945 |
| 69 | `Weight (kgf)` | Measured tyre property | A pre-test tyre (measured; timing unconfirmed) | pre-test if measured on the new tyre (CEAT to confirm) | 0.823 |
| 70 | `Tyre OD (mm)` | Measured tyre property | A pre-test tyre (measured; timing unconfirmed) | pre-test if measured on the new tyre (CEAT to confirm) | 1.000 |
| 71 | `Width (mm)` | Measured tyre property | A pre-test tyre (measured; timing unconfirmed) | pre-test if measured on the new tyre (CEAT to confirm) | 1.000 |
| 72 | `Sec. Height (mm)` | Measured tyre property | A pre-test tyre (measured; timing unconfirmed) | pre-test if measured on the new tyre (CEAT to confirm) | 1.000 |
| 73 | `Hardness Tread` | Measured tyre property | A pre-test tyre (measured; timing unconfirmed) | pre-test if measured on the new tyre (CEAT to confirm) | 0.916 |
| 74 | `Hardness SW` | Measured tyre property | A pre-test tyre (measured; timing unconfirmed) | pre-test if measured on the new tyre (CEAT to confirm) | 0.916 |
| 75 | `Rim Code` | Test rim code | B planned test set-up | pre-test | 0.964 |
| 76 | `Rim Width (in)` | Test rim width | B planned test set-up | pre-test | 1.000 |
| 77 | `Rim Diameter (in)` | Test rim diameter | B planned test set-up | pre-test | 1.000 |
| 78 | `Pressure (PSI)` | Test inflation pressure | B planned test set-up | pre-test | 1.000 |
| 79 | `Load 100% (kgf)` | Standard (100%) load; stage kg = stage % x this / 100 | B planned test set-up | pre-test | 1.000 |
| 80 | `Initial Circumference (mm)` | = pi x Tyre OD on 832/834 rows | B test-start measurement | pre-test (redundant with OD) | 1.000 |
| 81 | `Stages Recorded` | Number of stages actually run (may exceed the 10 stage columns) | D post-test outcome | target / leakage: never a pre-test feature | 1.000 |
| 82 | `Max Speed (km/h)` | Highest recorded stage speed (equals max of stage speeds on 834/834) | D post-test (derived from stages reached) | leakage for ramp protocols; the planned max speed would be B if recorded separately | 1.000 |
| 83 | `Stage 1 Load (kg)` | Recorded load (kg) of stage 1 | B planned test setting (also observed) | pre-test: stage 1 is entered by every test, so its set value exists before the outcome | 1.000 |
| 84 | `Stage 1 Load %` | Recorded load % of stage 1 | B planned test setting (also observed) | pre-test: stage 1 is entered by every test, so its set value exists before the outcome | 1.000 |
| 85 | `Stage 1 Speed (km/h)` | Recorded speed (km/h) of stage 1 | B planned test setting (also observed) | pre-test: stage 1 is entered by every test, so its set value exists before the outcome | 1.000 |
| 86 | `Stage 1 Duration (hrs)` | Recorded duration (hrs) of stage 1 | C during-test (observed exposure) | post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates | 1.000 |
| 87 | `Stage 2 Load (kg)` | Recorded load (kg) of stage 2 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.974 |
| 88 | `Stage 2 Load %` | Recorded load % of stage 2 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.974 |
| 89 | `Stage 2 Speed (km/h)` | Recorded speed (km/h) of stage 2 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.974 |
| 90 | `Stage 2 Duration (hrs)` | Recorded duration (hrs) of stage 2 | C during-test (observed exposure) | post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates | 0.974 |
| 91 | `Stage 3 Load (kg)` | Recorded load (kg) of stage 3 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.969 |
| 92 | `Stage 3 Load %` | Recorded load % of stage 3 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.969 |
| 93 | `Stage 3 Speed (km/h)` | Recorded speed (km/h) of stage 3 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.969 |
| 94 | `Stage 3 Duration (hrs)` | Recorded duration (hrs) of stage 3 | C during-test (observed exposure) | post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates | 0.969 |
| 95 | `Stage 4 Load (kg)` | Recorded load (kg) of stage 4 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.906 |
| 96 | `Stage 4 Load %` | Recorded load % of stage 4 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.906 |
| 97 | `Stage 4 Speed (km/h)` | Recorded speed (km/h) of stage 4 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.906 |
| 98 | `Stage 4 Duration (hrs)` | Recorded duration (hrs) of stage 4 | C during-test (observed exposure) | post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates | 0.906 |
| 99 | `Stage 5 Load (kg)` | Recorded load (kg) of stage 5 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.807 |
| 100 | `Stage 5 Load %` | Recorded load % of stage 5 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.807 |
| 101 | `Stage 5 Speed (km/h)` | Recorded speed (km/h) of stage 5 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.807 |
| 102 | `Stage 5 Duration (hrs)` | Recorded duration (hrs) of stage 5 | C during-test (observed exposure) | post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates | 0.807 |
| 103 | `Stage 6 Load (kg)` | Recorded load (kg) of stage 6 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.235 |
| 104 | `Stage 6 Load %` | Recorded load % of stage 6 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.235 |
| 105 | `Stage 6 Speed (km/h)` | Recorded speed (km/h) of stage 6 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.235 |
| 106 | `Stage 6 Duration (hrs)` | Recorded duration (hrs) of stage 6 | C during-test (observed exposure) | post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates | 0.235 |
| 107 | `Stage 7 Load (kg)` | Recorded load (kg) of stage 7 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.197 |
| 108 | `Stage 7 Load %` | Recorded load % of stage 7 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.197 |
| 109 | `Stage 7 Speed (km/h)` | Recorded speed (km/h) of stage 7 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.197 |
| 110 | `Stage 7 Duration (hrs)` | Recorded duration (hrs) of stage 7 | C during-test (observed exposure) | post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates | 0.197 |
| 111 | `Stage 8 Load (kg)` | Recorded load (kg) of stage 8 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.167 |
| 112 | `Stage 8 Load %` | Recorded load % of stage 8 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.167 |
| 113 | `Stage 8 Speed (km/h)` | Recorded speed (km/h) of stage 8 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.167 |
| 114 | `Stage 8 Duration (hrs)` | Recorded duration (hrs) of stage 8 | C during-test (observed exposure) | post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates | 0.167 |
| 115 | `Stage 9 Load (kg)` | Recorded load (kg) of stage 9 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.043 |
| 116 | `Stage 9 Load %` | Recorded load % of stage 9 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.043 |
| 117 | `Stage 9 Speed (km/h)` | Recorded speed (km/h) of stage 9 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.043 |
| 118 | `Stage 9 Duration (hrs)` | Recorded duration (hrs) of stage 9 | C during-test (observed exposure) | post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates | 0.043 |
| 119 | `Stage 10 Load (kg)` | Recorded load (kg) of stage 10 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.041 |
| 120 | `Stage 10 Load %` | Recorded load % of stage 10 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.041 |
| 121 | `Stage 10 Speed (km/h)` | Recorded speed (km/h) of stage 10 | C during-test (condition of a reached stage) | post-test for pre-test prediction (presence reveals survival); planned value would be B if the protocol is confirmed | 0.041 |
| 122 | `Stage 10 Duration (hrs)` | Recorded duration (hrs) of stage 10 | C during-test (observed exposure) | post-test for pre-test prediction; valid exposure data for a stage-level hazard model; usable for in-test updates | 0.041 |
| 123 | `Final Stage Load %` | Load % of the last recorded stage | D post-test outcome | target / leakage: never a pre-test feature | 0.999 |
| 124 | `Final Stage Load (kg)` | Load (kg) of the last recorded stage | D post-test outcome | target / leakage: never a pre-test feature | 1.000 |
| 125 | `Duration in Last Stage (hrs)` | Hours run in the last recorded stage | D post-test outcome | target / leakage: never a pre-test feature | 0.999 |
| 126 | `Total Duration (hrs)` | Total hours on the drum (target) | D post-test outcome | target / leakage: never a pre-test feature | 1.000 |
| 127 | `Total Distance (km)` | Total km run (close to sum speed x duration) | D post-test outcome | target / leakage: never a pre-test feature | 1.000 |
| 128 | `OD Growth (%)` | OD change measured after the test | D post-test outcome | target / leakage: never a pre-test feature | 0.621 |
| 129 | `Test Result` | Stored PASS / FAIL | D post-test outcome | target / leakage: never a pre-test feature | 0.998 |
