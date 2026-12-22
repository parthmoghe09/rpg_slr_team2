| column | decision | role | reason |
|---|---|---|---|
| Row ID | excluded | identifier | Row number; carries no tyre or test information. |
| Size | excluded | group key | Used as the validation group; as a raw category it cannot generalise to unseen sizes. |
| Ply IP Cord (Denier) | excluded | duplicate | Text form of 'Ply IP Cord Denier (num)', which is used instead. |
| Ply OP Cord (Denier) | excluded | duplicate | Text form of 'Ply OP Cord Denier (num)', which is used instead. |
| Initial Circumference (mm) | excluded | duplicate | = pi x Tyre OD on almost every row (data-quality checks); OD is used instead. |
| Stages Recorded | excluded | post-test | Number of stages the tyre actually ran: known only after the test. |
| Max Speed (km/h) | excluded | post-test | Equals the highest speed among the recorded stages on every row, so it depends on how far the test got. |
| Stage 1 Duration (hrs) | excluded | post-test | Actual time in stage 1. It is cut short when the tyre fails in stage 1, so it partly encodes the outcome. The planned stage-1 duration is not recorded. |
| Final Stage Load % | excluded | post-test / optional target | Load of the last stage reached: an outcome. |
| Final Stage Load (kg) | excluded | post-test / optional target | Load of the last stage reached: an outcome. |
| Duration in Last Stage (hrs) | excluded | post-test | Time in the last stage reached; part of the target. |
| Total Distance (km) | excluded | post-test | Sum of speed x duration over the stages run: computed from the outcome. |
| OD Growth (%) | excluded | post-test | Measured after the test. |
| Test Result | excluded | post-test | Outcome label. |
| Stage 2 Load (kg) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 2 Load % | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 2 Speed (km/h) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 2 Duration (hrs) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 3 Load (kg) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 3 Load % | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 3 Speed (km/h) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 3 Duration (hrs) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 4 Load (kg) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 4 Load % | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 4 Speed (km/h) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 4 Duration (hrs) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 5 Load (kg) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 5 Load % | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 5 Speed (km/h) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 5 Duration (hrs) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 6 Load (kg) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 6 Load % | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 6 Speed (km/h) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 6 Duration (hrs) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 7 Load (kg) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 7 Load % | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 7 Speed (km/h) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 7 Duration (hrs) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 8 Load (kg) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 8 Load % | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 8 Speed (km/h) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 8 Duration (hrs) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 9 Load (kg) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 9 Load % | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 9 Speed (km/h) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 9 Duration (hrs) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 10 Load (kg) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 10 Load % | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 10 Speed (km/h) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Stage 10 Duration (hrs) | excluded | post-test | Stage columns hold the stages actually run (their durations add up to Total Duration). Whether stage i is filled reveals that the tyre survived stage i-1, so none of stages 2-10 can be used. |
| Total Duration (hrs) | target | target | Total time on the endurance drum, hours. |
| Tyre Type | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| VF/IF | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| CHO/CFO/NRO | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Nominal Section Width (mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Aspect Ratio | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| LI 1 | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| SS 1 | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| LI 2 | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| SS 2 | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Ply Rating (num) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| TL/TT | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Belt Type | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Tyre Weight D&D Spec. (kg) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. Stored as text; non-numeric entries set to NaN (see data-quality report). |
| Tyre Weight Plant Spec. (kg) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. Stored as text; non-numeric entries set to NaN (see data-quality report). |
| Drum Set | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Construction Turn-up (U) | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Construction Turn-down (D) | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Construction Breaker / Belt (B) | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Bead Width BW (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Toe to Toe Width (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Under Tread Centre UT (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Under Tread Shoulder UT1 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Rubber Centre AA (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Rubber Shoulder C1 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Rubber Off-Shoulder C2 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. Stored as text; non-numeric entries set to NaN (see data-quality report). |
| Rubber Off-Shoulder C3 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Rubber Off-Shoulder C4 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. Stored as text; non-numeric entries set to NaN (see data-quality report). |
| Rubber Off-Shoulder C5 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Rubber Off-Shoulder C6 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Rubber RCL F1 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Rubber SW F (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Carcass Centre M (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Carcass Shoulder M1 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Carcass Section Width M2 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Total Centre (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Total Shoulder (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Total SW (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Breaker Width #1 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Breaker Width #2 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Cured Mat Under Bead (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Turn-up Height Ply1 Q1 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Turn-up Height Ply2 Q2 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Turn-up Height Ply3 Q3 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Flipper Height 1 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Chaffer Height 1 (Layout, mm) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Ply IP Angle (deg) (Spec) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Ply IP EPI (Spec) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Ply OP Angle (deg) (Spec) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Ply OP EPI (Spec) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Breaker Angle (deg) (Spec) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Breaker EPI (Spec) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Ply IP Cord EPI | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Ply OP Cord EPI | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Qty of Plies | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Breaker Cord Type | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Breaker Cord (Denier / Steel construction) | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Breaker Cord EPI | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Qty of Breakers | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. Stored as text; non-numeric entries set to NaN (see data-quality report). |
| Bead Wire Strands (W) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Bead Wire Turns (T) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Tread Compound Code | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Ply IP Cord Denier (num) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Ply OP Cord Denier (num) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Type (TL/TT) | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Weight (kgf) | included | measured tyre property (assumed pre-test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Tyre OD (mm) | included | measured tyre property (assumed pre-test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Width (mm) | included | measured tyre property (assumed pre-test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Sec. Height (mm) | included | measured tyre property (assumed pre-test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Hardness Tread | included | measured tyre property (assumed pre-test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Hardness SW | included | measured tyre property (assumed pre-test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Rim Code | included | design / specification | Categorical, ordinal-coded with a MISSING level. |
| Rim Width (in) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Rim Diameter (in) | included | design / specification | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Pressure (PSI) | included | test condition (set before the test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Load 100% (kgf) | included | test condition (set before the test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Stage 1 Load (kg) | included | planned test condition (stage 1, set before the test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Stage 1 Load % | included | planned test condition (stage 1, set before the test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Stage 1 Speed (km/h) | included | planned test condition (stage 1, set before the test) | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Qty of Breakers is text | included | derived flag | Numeric; median-imputed inside each training fold plus a missing-indicator. |
| Tyre Weight D&D Spec. is Tentative | included | derived flag | Numeric; median-imputed inside each training fold plus a missing-indicator. |
