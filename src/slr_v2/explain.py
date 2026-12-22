"""
Exact TreeSHAP explanations in millimetres for v2 candidates.

For one TargetTransformRegressor m with affine inversion SLR = a(x) + b(x) * z(x):
    phi_mm_j(x) = b(x) * phi_z_j(x)            (T2: b = -H, so the sign reverses)
    base_mm(x)  = a(x) + b(x) * E[z]
For a non-negative linear stack SLR = c0 + sum_k w_k SLR_k the same applies with weights w_k.
One-hot columns are aggregated back to their source feature. Additivity is asserted numerically.
"""

import numpy as np
import pandas as pd
import shap

from src.slr_v2.targets import affine

# models.py imports every training library (CatBoost, LightGBM, XGBoost). The serving environment may
# lack some of them; a bundle that needs one could not have been unpickled without it, so a missing
# library only means that model type cannot occur here.
try:
    from src.slr_v2.models import GroupOOFStack
except ImportError:
    GroupOOFStack = None


def _tree_shap(reg, Z):
    """Exact TreeSHAP values (n x p) and expected value (scalar or per-row) in the model's output space.
    XGBoost/LightGBM use their built-in TreeSHAP (shap 0.49 cannot parse XGBoost 3 models)."""
    try:
        from xgboost import DMatrix, XGBRegressor
    except ImportError:
        XGBRegressor = None
    try:
        from lightgbm import LGBMRegressor
    except ImportError:
        LGBMRegressor = None

    if XGBRegressor is not None and isinstance(reg, XGBRegressor):
        c = reg.get_booster().predict(DMatrix(np.asarray(Z, dtype=float)), pred_contribs=True)
        return c[:, :-1], c[:, -1]
    if LGBMRegressor is not None and isinstance(reg, LGBMRegressor):
        c = reg.predict(np.asarray(Z, dtype=float), pred_contrib=True)
        return c[:, :-1], c[:, -1]
    expl = shap.TreeExplainer(reg)
    return np.asarray(expl.shap_values(Z, check_additivity=False)), np.ravel(expl.expected_value)[0]


def _components(est):
    if GroupOOFStack is not None and isinstance(est, GroupOOFStack):
        return float(est.meta_.intercept_), [(float(w), m, cols) for w, (m, cols) in zip(est.meta_.coef_, est.bases_)]
    return 0.0, [(1.0, est, None)]


def _source_names(pre, num_in, cat_in):
    names = []
    num_out = pre.named_transformers_["num"]
    n_num = len(num_in)
    if "pruner" in num_out.named_steps:
        num_in = [num_in[i] for i in num_out.named_steps["pruner"].keep_idx_]
        n_num = len(num_in)
    if "pca" in num_out.named_steps:
        raise ValueError("SHAP on PCA components is not mapped back to source features")
    names += list(num_in)
    if "cat" in pre.named_transformers_:
        enc = pre.named_transformers_["cat"].named_steps["encoder"]
        for c, cats in zip(cat_in, enc.categories_):
            names += [c] * len(cats)
    return names


def explain_mm(est, X, cols=None, tol_mm=1e-6):
    """
    Returns (base_mm: array[n], contrib: DataFrame[n x source features] in mm, pred: array[n], max_err_mm).
    Raises if |base + sum(contrib) - prediction| exceeds tol_mm for any row.
    """
    c0, comps = _components(est)
    base = np.full(len(X), c0, dtype=float)
    contrib = None
    for w, m, mcols in comps:
        Xm = X if mcols is None else X[mcols]
        pipe = m.estimator_
        pre, reg = pipe.named_steps["preprocessor"], pipe.named_steps["regressor"]
        num_in = list(pre.transformers_[0][2])
        cat_in = list(pre.transformers_[1][2]) if len(pre.transformers_) > 1 and pre.transformers_[1][0] == "cat" else []
        Z = pre.transform(Xm)
        phi, ev = _tree_shap(reg, Z)
        a, b = affine(Xm, m.target)
        src = _source_names(pre, num_in, cat_in)
        df = pd.DataFrame(phi * b[:, None] * w, columns=src).T.groupby(level=0, sort=False).sum().T
        contrib = df if contrib is None else contrib.add(df, fill_value=0.0)
        base += w * (a + b * ev)
    pred = est.predict(X if cols is None else X[cols])
    contrib = contrib.fillna(0.0)
    err = float(np.abs(base + contrib.sum(axis=1).to_numpy() - pred).max())
    if err > tol_mm:
        raise AssertionError(f"SHAP additivity failed: max |base+sum(phi)-pred| = {err:.3g} mm > {tol_mm}")
    return base, contrib, pred, err
