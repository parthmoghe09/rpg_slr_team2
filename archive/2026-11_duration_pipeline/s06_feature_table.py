"""Step 6: final feature inclusion/exclusion table and feature-engineering documentation, joining the column policy
(config), the development-set correlations (step 2), in-fold selection frequencies (step 3) and SHAP importance of the
final model (step 5). Outputs: outputs/06_features/feature_table.csv|md, feature_engineering.md."""

from __future__ import annotations

import pandas as pd

import config as K
import features as F
from report import Md

OUT = K.OUT / "06_features"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    raw_cols = pd.read_csv(K.SOURCE, nrows=1).columns
    corr = pd.read_csv(K.OUT / "02_eda" / "target_correlations.csv", index_col=0)
    shap = pd.read_csv(K.OUT / "05_explain" / "shap_global_importance.csv", index_col=0)
    sel = {}
    for name in ("importance", "SHAP", "correlation", "collinearity"):
        p = K.OUT / "03_experiments" / f"selection_frequency_ExtraTrees_{name}.csv"
        if p.exists():
            s = pd.read_csv(p, index_col=0).iloc[:, 0]
            sel[name] = s.groupby(lambda n: n[len("missingindicator_"):] if n.startswith("missingindicator_") else n).max()
    final_feats = set(pd.read_json(K.OUT / "04_final" / "final_model_metadata.json", typ="series")["features_numeric"]) | \
        set(pd.read_json(K.OUT / "04_final" / "final_model_metadata.json", typ="series")["features_categorical"])

    rows = []
    for c in list(raw_cols) + ["Breaker Cord Family"] + list(F.ENGINEERED):
        if c in K.POST_TEST:
            dec, role, why = "excluded", "post-test / outcome", K.POST_TEST[c]
        elif c == K.TARGET:
            dec, role, why = "target", "target", "Predicted quantity (hours)."
        elif c in K.NOT_FEATURES:
            dec, role, why = "excluded", "identifier / duplicate / group key", K.NOT_FEATURES[c]
        elif c in F.ENGINEERED:
            dec, role = ("included" if c in final_feats else "not used"), "engineered (pre-test only)"
            why = f"{F.ENGINEERED[c][0]}. {F.ENGINEERED[c][1]}"
        else:
            grp = next((g for g, cols in K.FEATURE_GROUPS.items() if c in cols), None)
            dec, role = ("included" if c in final_feats else "not used"), grp or "?"
            why = "Pre-test " + (grp or "") + " field." + (" Categorical: ordinal-coded with missing/unknown codes."
                                                          if c in K.CATEGORICAL else
                                                          " Numeric; blanks passed as NaN to boosting models, median + "
                                                          "indicator for forests/linear models, inside each fold.")
            if c == "Initial Circumference (mm)":
                why += " Redundant with OD (= pi x OD); kept because no in-fold filter improved CV (step 3)."
            if c in ("Tyre OD (mm)", "Width (mm)", "Sec. Height (mm)", "Weight (kgf)", "Hardness Tread", "Hardness SW"):
                why += " Assumed measured on the new tyre before the test (no dictionary to confirm)."
        rows.append({"column": c, "decision": dec, "role": role,
                     "spearman_with_target (dev)": corr["spearman"].get(c), "pearson_with_target (dev)": corr["pearson"].get(c),
                     "selected by in-fold importance top-25 (share of splits)": sel.get("importance", pd.Series()).get(c),
                     "selected by in-fold SHAP top-25 (share of splits)": sel.get("SHAP", pd.Series()).get(c),
                     "kept by collinearity filter (share of splits)": sel.get("collinearity", pd.Series()).get(c),
                     "final model mean |SHAP| (h)": shap["mean_abs_shap_development"].get(c), "reason": why})
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "feature_table.csv", index=False)
    md = Md("Feature inclusion / exclusion table")
    md.p(f"{(t.decision == 'included').sum()} features used by the final model, {(t.decision == 'excluded').sum()} "
         "columns excluded. Correlations are on development rows; selection shares come from the ExtraTrees runs of "
         "iteration 3 (selectors fitted inside each of the 15 training folds). The final configuration uses no "
         "selector because none improved CV MAE (see experiment log).")
    md.t(t.round(3))
    md.write(OUT / "feature_table.md")

    doc = Md("Feature engineering")
    doc.p("All engineered features are row-wise formulas on pre-test fields: no statistic is learned from data, so they "
          "cannot leak across folds. Each has a stated physical meaning; features without one were not created.")
    eng = F.documentation().set_index("feature")
    eng["spearman with target (dev)"] = corr["spearman"].reindex(eng.index)
    eng["final model mean |SHAP| (h)"] = shap["mean_abs_shap_development"].reindex(eng.index)
    doc.t(eng.round(3), index=True)
    doc.p("Effect (iteration 3, ExtraTrees, 15 group-CV splits): MAE 21.94 h with base features vs 21.86 h with "
          "engineered features added; LightGBM 23.04 vs 22.84 h. The gain is small and within one fold-standard-"
          "deviation. Engineered features were kept because they are cheap, physically interpretable and several "
          "(load per envelope, load per weight, bead wires per load) rank among the top SHAP features.")
    doc.write(OUT / "feature_engineering.md")
    print(t.decision.value_counts().to_dict())


if __name__ == "__main__":
    main()
