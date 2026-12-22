"""Shared plumbing for the Deflection and Endurance model development: paths, metrics (regression, classification,
survival concordance), group-aware CV, preprocessing, report and chart helpers.

Nothing here reads or writes the application, the API, the UI or the SLR model.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import (average_precision_score, balanced_accuracy_score, brier_score_loss, confusion_matrix,
                             f1_score, mean_absolute_error, mean_squared_error, median_absolute_error, r2_score,
                             roc_auc_score)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
DATA = PROJECT / "data"
SEED = 42
N_JOBS = 8          # of 24 cores: leaves headroom for the running UI/API
HOLDOUT_FRACTION = 0.2

BLUE, ORANGE, INK, MUTED, GRID, LIGHT = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e4e3df", "#dbe7f7"
plt.rcParams.update({"figure.dpi": 120, "savefig.dpi": 130, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.titlecolor": INK, "axes.titlesize": 10,
                     "axes.titlelocation": "left", "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True,
                     "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})


# ------------------------------------------------------------------------------------------- metrics
def reg_metrics(y, p) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    out = {"MAE": mean_absolute_error(y, p), "RMSE": float(np.sqrt(mean_squared_error(y, p))), "R2": r2_score(y, p),
           "MedAE": median_absolute_error(y, p)}
    out["MAPE_%"] = float(np.mean(np.abs((y - p) / y)) * 100) if np.all(y > 0) else None
    return {k: (float(v) if v is not None else None) for k, v in out.items()}


def clf_metrics(y, prob, threshold=0.5) -> dict:
    """y = 1 for the positive class (FAIL / did not reach 95 h). Threshold-free and thresholded metrics."""
    y, prob = np.asarray(y, int), np.asarray(prob, float)
    pred = (prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"ROC_AUC": roc_auc_score(y, prob) if len(set(y)) > 1 else None,
            "PR_AUC": average_precision_score(y, prob) if len(set(y)) > 1 else None,
            "prevalence": float(y.mean()), "Brier": brier_score_loss(y, prob),
            "balanced_accuracy": balanced_accuracy_score(y, pred), "F1_positive": f1_score(y, pred, zero_division=0),
            "recall_positive": tp / max(tp + fn, 1), "precision_positive": tp / max(tp + fp, 1),
            "TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp), "threshold": float(threshold)}


def concordance(time_, event, risk) -> float:
    """Harrell's C: among comparable pairs (the earlier time is an observed failure), the share where the earlier
    failure has the higher predicted risk. Ties in risk count 0.5."""
    t, e, r = (np.asarray(a, float) for a in (time_, event, risk))
    num = den = 0.0
    for i in np.where(e == 1)[0]:
        later = t > t[i]
        den += later.sum()
        num += (r[i] > r[later]).sum() + 0.5 * (r[i] == r[later]).sum()
    return float(num / den) if den else float("nan")


# --------------------------------------------------------------------------------------- validation
def group_holdout(groups: pd.Series):
    from sklearn.model_selection import GroupShuffleSplit
    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=HOLDOUT_FRACTION, random_state=SEED)
                  .split(np.zeros(len(groups)), groups=groups))
    assert not set(groups.iloc[tr]) & set(groups.iloc[te])
    return tr, te


def group_splits(groups: pd.Series, folds=5, repeats=1):
    out = []
    for r in range(repeats):
        for f, (tr, va) in enumerate(GroupKFold(folds, shuffle=True, random_state=SEED + r)
                                     .split(np.zeros(len(groups)), groups=groups)):
            out.append((r, f, tr, va))
    return out


def split_table(groups: pd.Series, splits) -> list[dict]:
    return [{"repeat": r, "fold": f, "train_rows": len(tr), "val_rows": len(va),
             "train_groups": int(groups.iloc[tr].nunique()), "val_groups": int(groups.iloc[va].nunique()),
             "groups_shared": len(set(groups.iloc[tr]) & set(groups.iloc[va]))} for r, f, tr, va in splits]


def cv_predict(factory, X, y, splits, fit_kwargs=None, predict="predict"):
    """Fresh model per split (all preprocessing inside the estimator). Returns OOF predictions averaged over
    repeats and the per-split predictions for fold-wise scoring."""
    oof, n, per = np.zeros(len(X)), np.zeros(len(X)), []
    t0 = time.time()
    for r, f, tr, va in splits:
        m = factory()
        kw = fit_kwargs(tr) if callable(fit_kwargs) else (fit_kwargs or {})
        m.fit(X.iloc[tr], y.iloc[tr] if hasattr(y, "iloc") else y[tr], **kw)
        p = getattr(m, predict)(X.iloc[va])
        p = p[:, 1] if p.ndim == 2 else p
        oof[va] += p
        n[va] += 1
        per.append((r, f, va, p))
    return oof / np.maximum(n, 1), per, round(time.time() - t0, 1)


def summarise(per, y, scorer) -> dict:
    rows = [scorer(np.asarray(y)[va], p) for _, _, va, p in per]
    frame = pd.DataFrame(rows)
    out = {}
    for k in frame.columns:
        v = pd.to_numeric(frame[k], errors="coerce")
        if v.notna().any():
            out[f"cv_{k}_mean"], out[f"cv_{k}_std"] = float(v.mean()), float(v.std())
    return out, frame


# ------------------------------------------------------------------------------------ preprocessing
def _ordinal():
    return OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1, encoded_missing_value=-2)


def preprocessor(kind: str, num: list[str], cat: list[str]) -> ColumnTransformer:
    """native : numeric NaN passed through so models with built-in missing handling learn a separate branch for a
                structurally absent component; categories ordinal-coded with separate missing/unknown codes.
       impute : median + missing indicator (models that cannot take NaN).
       linear : median + indicator, standardised; one-hot categories with rare levels pooled."""
    if kind == "native":
        return ColumnTransformer([("num", "passthrough", num), ("cat", _ordinal(), cat)], verbose_feature_names_out=False)
    imp = SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)
    fill = SimpleImputer(strategy="constant", fill_value="MISSING")
    if kind == "impute":
        return ColumnTransformer([("num", imp, num), ("cat", Pipeline([("f", fill), ("e", _ordinal())]), cat)],
                                 verbose_feature_names_out=False)
    return ColumnTransformer([("num", Pipeline([("i", imp), ("s", StandardScaler())]), num),
                              ("cat", Pipeline([("f", fill), ("o", OneHotEncoder(handle_unknown="infrequent_if_exist",
                                                                                 min_frequency=10, sparse_output=False))]), cat)],
                             verbose_feature_names_out=False)


def source_feature(name: str, sources: list[str]) -> str:
    if name.startswith("missingindicator_"):
        name = name[len("missingindicator_"):]
    if name in sources:
        return name
    return next((s for s in sorted(sources, key=len, reverse=True) if name.startswith(s)), name)


# --------------------------------------------------------------------------------------- reporting
def dump(obj, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
                    encoding="utf-8")


def save(fig, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _fmt(v, nd):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ""
    if isinstance(v, (float, np.floating)):
        return f"{v:.{nd}f}"
    return str(v).replace("|", "/")


class Md:
    def __init__(self, title):
        self.lines = [f"# {title}", ""]

    def h(self, t, level=2):
        self.lines += [f"{'#' * level} {t}", ""]
        return self

    def p(self, t):
        self.lines += [t, ""]
        return self

    def bullets(self, items):
        self.lines += [f"- {i}" for i in items] + [""]
        return self

    def t(self, df: pd.DataFrame, nd=3, index=False):
        if index:
            df = df.reset_index()
        cols = list(df.columns)
        self.lines += ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
        self.lines += ["| " + " | ".join(_fmt(v, nd) for v in row) + " |" for row in df.itertuples(index=False)]
        self.lines.append("")
        return self

    def img(self, rel):
        self.lines += [f"![]({rel})", ""]
        return self

    def write(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(self.lines), encoding="utf-8")


def scatter_actual_pred(y, p, unit, title, path, color_by=None, labels=None):
    fig, ax = plt.subplots(figsize=(6.4, 6))
    lo, hi = float(min(np.min(y), np.min(p))), float(max(np.max(y), np.max(p)))
    ax.plot([lo, hi], [lo, hi], color=ORANGE, linewidth=2, label="perfect prediction")
    if color_by is None:
        ax.scatter(y, p, s=10, color=BLUE, alpha=0.5, edgecolors="none", label="hold-out")
    else:
        for (lvl, col) in zip(labels, [BLUE, "#6250d6"]):
            m = color_by == lvl
            ax.scatter(np.asarray(y)[m], np.asarray(p)[m], s=10, color=col, alpha=0.55, edgecolors="none", label=lvl)
    ax.set(title=title, xlabel=f"actual ({unit})", ylabel=f"predicted ({unit})")
    ax.legend(frameon=False)
    save(fig, path)


def residual_plots(y, p, unit, title, path):
    r = np.asarray(y) - np.asarray(p)
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.3))
    ax[0].hist(r, bins=50, color=BLUE, edgecolor="white")
    ax[0].axvline(0, color=ORANGE, linewidth=2)
    ax[0].set(title=f"{title}: residuals (mean {r.mean():+.2f}, median {np.median(r):+.2f} {unit})",
              xlabel=f"actual - predicted ({unit})", ylabel="rows")
    ax[1].scatter(p, r, s=8, color=BLUE, alpha=0.45, edgecolors="none")
    ax[1].axhline(0, color=ORANGE, linewidth=2)
    ax[1].set(title=f"{title}: residual vs predicted", xlabel=f"predicted ({unit})", ylabel=f"actual - predicted ({unit})")
    save(fig, path)


def barh(series: pd.Series, title, xlabel, path, top=20):
    s = series.sort_values().tail(top)
    fig, ax = plt.subplots(figsize=(8.5, 0.3 * len(s) + 1.3))
    ax.barh([str(i)[:48] for i in s.index], s.values, color=BLUE, height=0.7)
    ax.set(title=title, xlabel=xlabel)
    ax.tick_params(axis="y", labelsize=7)
    ax.grid(False, axis="y")
    save(fig, path)


def versions() -> dict:
    import catboost, lightgbm, shap, sklearn, xgboost
    return {"sklearn": sklearn.__version__, "xgboost": xgboost.__version__, "lightgbm": lightgbm.__version__,
            "catboost": catboost.__version__, "shap": shap.__version__, "pandas": pd.__version__, "numpy": np.__version__}
