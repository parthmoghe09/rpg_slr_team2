"""Shared helpers for the Deflection and Endurance training scripts.

Only generic ML plumbing lives here (reading, cleaning numerics, preprocessing, group-aware validation,
metrics, plots, SHAP). Each task script decides its own target, features and exclusions.
"""

from __future__ import annotations

import json
import platform
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT.parent / "data"
SEED = 42
TEST_FRACTION = 0.2
N_FOLDS = 5

# Chart colours: reference categorical slots 1-2 (blue marks, orange reference line), neutral ink and grid.
C_MARK, C_REF, C_INK, C_MUTED, C_GRID = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e4e3df"


# ----------------------------------------------------------------------------------------------- data
def read_source(name: str) -> pd.DataFrame:
    """Reads a source CSV read-only. The file itself is never written."""
    return pd.read_csv(DATA_DIR / name, low_memory=False)


def to_numeric(df: pd.DataFrame, cols: list[str], log: list[dict]) -> pd.DataFrame:
    """Parses text-typed numeric columns. Values that are not numbers become NaN (counted, never guessed)."""
    out = df.copy()
    for c in cols:
        raw = out[c]
        parsed = pd.to_numeric(raw, errors="coerce")
        bad = raw.notna() & parsed.isna()
        if bad.any():
            log.append({"column": c, "unparsed_values": int(bad.sum()),
                        "examples": sorted(map(str, raw[bad].unique()))[:5], "action": "set to NaN + indicator"})
        out[c] = parsed
    return out


def safe_name(s: str) -> str:
    return re.sub(r"[^0-9a-zA-Z]+", "_", s).strip("_").lower()


# ---------------------------------------------------------------------------------- data-quality report
def data_quality(df: pd.DataFrame, target: str, group_col: str, extra: dict) -> dict:
    y = df[target]
    miss = df.isna().mean().round(4)
    groups = df.groupby(group_col).size()
    return {
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "duplicate_rows": int(df.duplicated().sum()),
        "duplicate_rows_ignoring_row_id": int(df.drop(columns=[c for c in ["Row ID"] if c in df]).duplicated().sum()),
        "target": target,
        "target_missing": int(y.isna().sum()),
        "target_distribution": {k: round(float(v), 4) for k, v in y.describe(percentiles=[.05, .25, .5, .75, .95]).items()},
        "group_column": group_col,
        "n_groups": int(groups.size),
        "rows_per_group": {k: round(float(v), 2) for k, v in groups.describe().items()},
        "columns_with_missing": {k: float(v) for k, v in miss[miss > 0].sort_values(ascending=False).items()},
        **extra,
    }


def write_quality_md(q: dict, path: Path, title: str, notes: list[str]) -> None:
    lines = [f"# {title}: data-quality report", ""]
    for k in ["rows", "columns", "duplicate_rows", "duplicate_rows_ignoring_row_id", "target", "target_missing",
              "group_column", "n_groups"]:
        lines.append(f"- **{k}**: {q[k]}")
    lines += ["", "## Target distribution", "", "| stat | value |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in q["target_distribution"].items()]
    lines += ["", "## Rows per group", "", "| stat | value |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in q["rows_per_group"].items()]
    for key, val in q.items():
        if isinstance(val, list) and val and isinstance(val[0], dict):
            lines += ["", f"## {key.replace('_', ' ').capitalize()}", ""]
            cols = list(val[0].keys())
            lines += ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
            lines += ["| " + " | ".join(str(r.get(c, "")) for c in cols) + " |" for r in val]
        elif isinstance(val, dict) and key not in ("target_distribution", "rows_per_group", "columns_with_missing"):
            lines += ["", f"## {key.replace('_', ' ').capitalize()}", "", "| item | value |", "|---|---|"]
            lines += [f"| {k} | {v} |" for k, v in val.items()]
    lines += ["", "## Columns with missing values (fraction of rows)", "", "| column | missing |", "|---|---|"]
    lines += [f"| {k} | {v:.3f} |" for k, v in q["columns_with_missing"].items()]
    lines += ["", "## Notes", ""] + [f"- {n}" for n in notes]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_feature_table(rows: list[dict], path_stem: Path) -> pd.DataFrame:
    t = pd.DataFrame(rows, columns=["column", "decision", "role", "reason"])
    t.to_csv(path_stem.with_suffix(".csv"), index=False)
    md = ["| column | decision | role | reason |", "|---|---|---|---|"]
    md += [f"| {r.column} | {r.decision} | {r.role} | {r.reason} |" for r in t.itertuples()]
    path_stem.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return t


# -------------------------------------------------------------------------------------- preprocessing
def tree_preprocessor(num: list[str], cat: list[str]) -> ColumnTransformer:
    """Median imputation plus a missing-indicator per numeric column, so a construction-dependent blank
    (e.g. no third ply) stays visible to the model instead of being silently filled. Categories are
    ordinal-coded with an explicit MISSING level; unseen categories map to -1."""
    return ColumnTransformer([
        ("num", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True), num),
        ("cat", Pipeline([("fill", SimpleImputer(strategy="constant", fill_value="MISSING")),
                          ("enc", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1))]), cat),
    ], verbose_feature_names_out=False)


def linear_preprocessor(num: list[str], cat: list[str]) -> ColumnTransformer:
    return ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
                          ("sc", StandardScaler())]), num),
        ("cat", Pipeline([("fill", SimpleImputer(strategy="constant", fill_value="MISSING")),
                          ("oh", OneHotEncoder(handle_unknown="ignore", min_frequency=5))]), cat),
    ], verbose_feature_names_out=False)


def base_feature(name: str, features: list[str]) -> str:
    """Maps a transformed column (e.g. 'missingindicator_X') back to its source feature."""
    if name.startswith("missingindicator_"):
        name = name[len("missingindicator_"):]
    if name in features:
        return name
    return next((f for f in sorted(features, key=len, reverse=True) if name.startswith(f)), name)


# --------------------------------------------------------------------------------------- validation
def group_holdout(groups: pd.Series):
    gss = GroupShuffleSplit(n_splits=1, test_size=TEST_FRACTION, random_state=SEED)
    tr, te = next(gss.split(np.zeros(len(groups)), groups=groups))
    assert not set(groups.iloc[tr]) & set(groups.iloc[te])
    return tr, te


def group_folds(groups: pd.Series):
    return list(GroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=SEED).split(np.zeros(len(groups)), groups=groups))


def reg_metrics(y, p, mape_valid: bool = True) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    out = {"MAE": mean_absolute_error(y, p), "RMSE": float(np.sqrt(mean_squared_error(y, p))), "R2": r2_score(y, p)}
    out["MAPE_%"] = float(np.mean(np.abs((y - p) / y)) * 100) if mape_valid and np.all(y > 0) else None
    return {k: (round(float(v), 4) if v is not None else None) for k, v in out.items()}


def cross_validate(model_factory, X: pd.DataFrame, y: pd.Series, folds, mape_valid=True):
    """Each fold fits a fresh pipeline (preprocessing included) on the fold's training rows only."""
    per_fold, oof = [], np.full(len(y), np.nan)
    for tr, va in folds:
        m = model_factory()
        m.fit(X.iloc[tr], y.iloc[tr])
        p = m.predict(X.iloc[va])
        oof[va] = p
        per_fold.append(reg_metrics(y.iloc[va], p, mape_valid))
    agg = {}
    for k in per_fold[0]:
        vals = [f[k] for f in per_fold if f[k] is not None]
        agg[f"cv_{k}_mean"] = round(float(np.mean(vals)), 4) if vals else None
        agg[f"cv_{k}_std"] = round(float(np.std(vals)), 4) if vals else None
    return agg, per_fold, oof


# ------------------------------------------------------------------------------------------- plots
def _style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", fontsize=11, color=C_INK)
    ax.set_xlabel(xlabel, color=C_MUTED)
    ax.set_ylabel(ylabel, color=C_MUTED)
    ax.grid(True, color=C_GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(C_GRID)
    ax.tick_params(colors=C_MUTED)


def plot_actual_vs_pred(y, p, unit, title, path):
    fig, ax = plt.subplots(figsize=(6, 5.5), dpi=130)
    lo, hi = float(min(np.min(y), np.min(p))), float(max(np.max(y), np.max(p)))
    ax.plot([lo, hi], [lo, hi], color=C_REF, linewidth=2, label="perfect prediction")
    ax.scatter(y, p, s=14, color=C_MARK, alpha=0.55, edgecolors="none", label="test row")
    _style(ax, title, f"Actual ({unit})", f"Predicted ({unit})")
    ax.legend(frameon=False, labelcolor=C_INK)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def plot_residuals(y, p, unit, title, path):
    r = np.asarray(y) - np.asarray(p)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), dpi=130)
    axes[0].axhline(0, color=C_REF, linewidth=2)
    axes[0].scatter(p, r, s=14, color=C_MARK, alpha=0.55, edgecolors="none")
    _style(axes[0], f"{title}: residual vs predicted", f"Predicted ({unit})", f"Actual - predicted ({unit})")
    axes[1].hist(r, bins=40, color=C_MARK, edgecolor="white", linewidth=1)
    axes[1].axvline(0, color=C_REF, linewidth=2)
    _style(axes[1], f"{title}: residual distribution", f"Actual - predicted ({unit})", "Rows")
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def plot_importance(imp: pd.Series, title, xlabel, path, top=20):
    s = imp.sort_values(ascending=True).tail(top)
    fig, ax = plt.subplots(figsize=(8, 0.32 * len(s) + 1.2), dpi=130)
    ax.barh(s.index, s.values, color=C_MARK, height=0.7)
    _style(ax, title, xlabel, "")
    ax.grid(True, axis="x", color=C_GRID); ax.grid(False, axis="y")
    ax.tick_params(axis="y", labelsize=8)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


# ------------------------------------------------------------------------------------- explainability
def shap_importance(fitted_pipeline, X_sample: pd.DataFrame, features: list[str]):
    """TreeSHAP on the fitted model, aggregated back to source features (a value column and its missing
    indicator count as one feature). Returns mean |SHAP| per feature, in target units."""
    import shap

    pre, model = fitted_pipeline.named_steps["pre"], fitted_pipeline.named_steps["model"]
    Xt = pre.transform(X_sample)
    names = list(pre.get_feature_names_out())
    if model.__class__.__name__ == "XGBRegressor":
        # shap 0.49 cannot parse xgboost 3.x's base_score; xgboost's own pred_contribs is the same exact TreeSHAP.
        import xgboost
        sv = model.get_booster().predict(xgboost.DMatrix(Xt), pred_contribs=True)[:, :-1]
    else:
        sv = shap.TreeExplainer(model).shap_values(Xt, check_additivity=False)
    frame = pd.DataFrame(np.abs(sv), columns=names)
    frame.columns = [base_feature(n, features) for n in names]
    return frame.T.groupby(level=0).sum().T.mean().sort_values(ascending=False)


# --------------------------------------------------------------------------------------------- misc
def environment() -> dict:
    import shap
    import xgboost
    return {"python": platform.python_version(), "sklearn": sklearn.__version__, "pandas": pd.__version__,
            "numpy": np.__version__, "xgboost": xgboost.__version__, "shap": shap.__version__}


def dump_json(obj, path: Path):
    path.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")


def md_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(out)


# ------------------------------------------------------------------------------- regression experiment
from sklearn.base import BaseEstimator, RegressorMixin


class BinnedMedianBaseline(BaseEstimator, RegressorMixin):
    """Domain baseline: median target per binned value of one column (e.g. the stage-1 load step), falling back
    to the overall median for unseen bins. Learned on the training rows only."""

    def __init__(self, column: str, step: float = 5.0):
        self.column, self.step = column, step

    def _key(self, X):
        return (pd.to_numeric(X[self.column], errors="coerce") / self.step).round()

    def fit(self, X, y):
        y = pd.Series(np.asarray(y, float), index=X.index)
        self.medians_ = y.groupby(self._key(X)).median().to_dict()
        self.overall_ = float(y.median())
        return self

    def predict(self, X):
        return self._key(X).map(self.medians_).fillna(self.overall_).to_numpy(float)


def candidate_models(num: list[str], cat: list[str], n_rows: int, extra_baselines: dict | None = None) -> dict:
    """Two baselines plus four tree ensembles. Hyperparameters are fixed, conservative defaults (no tuning on
    the hold-out set). Leaf sizes grow for the small endurance set so single tests are not memorised."""
    from sklearn.dummy import DummyRegressor
    from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
    from sklearn.linear_model import RidgeCV
    from xgboost import XGBRegressor

    leaf = 2 if n_rows > 3000 else 5
    lin = lambda: linear_preprocessor(num, cat)
    tree = lambda: tree_preprocessor(num, cat)
    specs = {
        "Baseline: mean (DummyRegressor)": (lin, DummyRegressor, {"strategy": "mean"}),
        "Baseline: ridge regression": (lin, RidgeCV, {"alphas": [0.1, 1.0, 10.0, 100.0, 1000.0]}),
        "Random forest": (tree, RandomForestRegressor, {"n_estimators": 400, "min_samples_leaf": leaf,
                                                         "max_features": 0.5, "random_state": SEED, "n_jobs": 8}),
        "Extra trees": (tree, ExtraTreesRegressor, {"n_estimators": 500, "min_samples_leaf": leaf,
                                                     "max_features": 0.5, "random_state": SEED, "n_jobs": 8}),
        "Hist gradient boosting": (tree, HistGradientBoostingRegressor, {
            "max_iter": 500, "learning_rate": 0.05, "min_samples_leaf": max(leaf * 5, 10),
            "l2_regularization": 1.0, "early_stopping": False, "random_state": SEED}),
        "XGBoost": (tree, XGBRegressor, {
            "n_estimators": 600, "learning_rate": 0.03, "max_depth": 6 if n_rows > 3000 else 4, "subsample": 0.8,
            "colsample_bytree": 0.7, "min_child_weight": leaf, "reg_lambda": 1.0, "random_state": SEED, "n_jobs": 8}),
    }
    for name, (cls, params) in (extra_baselines or {}).items():
        specs[name] = (lambda: "passthrough", cls, params)
    return {name: ((lambda p=p, c=c, k=k: Pipeline([("pre", p()), ("model", c(**k))])), c.__name__, k)
            for name, (p, c, k) in specs.items()}


TREE_ESTIMATORS = ("RandomForestRegressor", "ExtraTreesRegressor", "HistGradientBoostingRegressor", "XGBRegressor")


def run_regression(*, task: str, df: pd.DataFrame, target: str, unit: str, num: list[str], cat: list[str],
                   group_col: str, out: Path, mape_valid: bool = True, slices: tuple = (),
                   min_skill: float = 0.1, extra_baselines: dict | None = None) -> dict:
    """Group hold-out + group k-fold CV over the candidates; refits the CV winner on the training groups and
    evaluates it once on the untouched hold-out groups. Writes comparison, metrics, plots, SHAP and the model."""
    import joblib

    (out / "plots").mkdir(parents=True, exist_ok=True)
    features = num + cat
    df = df.reset_index(drop=True)
    X, y, g = df[features], df[target].astype(float), df[group_col]
    tr, te = group_holdout(g)
    Xtr, ytr, gtr, Xte, yte = X.iloc[tr], y.iloc[tr], g.iloc[tr], X.iloc[te], y.iloc[te]
    folds = group_folds(gtr)
    split = {"seed": SEED, "holdout": f"GroupShuffleSplit(test_size={TEST_FRACTION}) on '{group_col}'",
             "cv": f"GroupKFold(n_splits={N_FOLDS}, shuffle=True) on '{group_col}' within the training groups",
             "train_rows": int(len(tr)), "test_rows": int(len(te)),
             "train_groups": int(gtr.nunique()), "test_groups": int(g.iloc[te].nunique()),
             "groups_in_both_train_and_test": len(set(gtr) & set(g.iloc[te])),
             "folds": [{"fold": i + 1, "train_rows": len(a), "val_rows": len(b), "val_groups": int(gtr.iloc[b].nunique())}
                       for i, (a, b) in enumerate(folds)]}

    cands = candidate_models(num, cat, len(df), extra_baselines)
    rows, fold_rows, fitted = [], [], {}
    for name, (factory, _, _) in cands.items():
        agg, per_fold, _ = cross_validate(factory, Xtr, ytr, folds, mape_valid)
        m = factory().fit(Xtr, ytr)  # hold-out scores of every candidate are reported; selection uses CV only
        fitted[name] = m
        rows.append({"model": name, **agg, **{f"test_{k}": v for k, v in reg_metrics(yte, m.predict(Xte), mape_valid).items()}})
        fold_rows += [{"model": name, "fold": i + 1, **f} for i, f in enumerate(per_fold)]
        print(f"  [{task}] {name:32s} CV MAE {agg['cv_MAE_mean']:.3f} +/- {agg['cv_MAE_std']:.3f}  CV R2 {agg['cv_R2_mean']:.3f}")
    comp = pd.DataFrame(rows).sort_values("cv_MAE_mean").reset_index(drop=True)
    comp.to_csv(out / "model_comparison.csv", index=False)
    (out / "model_comparison.md").write_text(md_table(comp) + "\n", encoding="utf-8")
    pd.DataFrame(fold_rows).to_csv(out / "cv_folds.csv", index=False)

    best = comp.iloc[0]["model"]
    is_base = comp.model.str.startswith("Baseline")
    baselines = dict(zip(comp.model[is_base], comp.cv_MAE_mean[is_base].round(4)))
    best_base = min(baselines, key=baselines.get)
    skill = 1 - float(comp.iloc[0]["cv_MAE_mean"]) / baselines[best_base]
    model = fitted[best]
    p = model.predict(Xte)
    test = reg_metrics(yte, p, mape_valid)

    plot_actual_vs_pred(yte, p, unit, f"{task}: {best}, hold-out groups", out / "plots" / "actual_vs_predicted.png")
    plot_residuals(yte, p, unit, task, out / "plots" / "residuals.png")
    resid = pd.DataFrame({"source_row": df["_source_row"].iloc[te].values, group_col: g.iloc[te].values,
                          "actual": yte.values, "predicted": p, "residual": yte.values - p,
                          **{s: df[s].iloc[te].values for s in slices}})
    resid.to_csv(out / "holdout_predictions.csv", index=False)
    slice_tables = {}
    for s in slices:
        col = resid[s]
        if pd.api.types.is_numeric_dtype(col) and col.nunique() > 8:
            col = pd.qcut(col, 4, duplicates="drop").astype(str)
        key = col.astype(object).where(col.notna(), "MISSING")
        t = resid.assign(_k=key).groupby("_k").residual.agg(rows="size", MAE=lambda r: r.abs().mean(), mean_residual="mean")
        slice_tables[s] = t.round(3).reset_index().rename(columns={"_k": "slice"}).to_dict("records")
    resid.groupby(group_col).residual.agg(rows="size", MAE=lambda r: r.abs().mean(), mean_residual="mean") \
        .sort_values("MAE", ascending=False).round(3).to_csv(out / "holdout_error_by_group.csv")

    est = model.named_steps["model"]
    imp = None
    if est.__class__.__name__ in TREE_ESTIMATORS:
        imp = shap_importance(model, Xte.sample(min(len(Xte), 800), random_state=SEED), features)
        imp.rename("mean_abs_shap").to_csv(out / "feature_importance_shap.csv", header=True)
        plot_importance(imp, f"{task}: feature impact on hold-out rows", f"Mean |SHAP| ({unit})",
                        out / "plots" / "shap_importance.png")
    if hasattr(est, "feature_importances_"):
        names = model.named_steps["pre"].get_feature_names_out()
        fi = pd.Series(est.feature_importances_, index=[base_feature(n, features) for n in names])
        fi.groupby(level=0).sum().sort_values(ascending=False).rename("impurity_importance") \
            .to_csv(out / "feature_importance_model.csv", header=True)

    joblib.dump(model, out / "model.joblib")
    _, cls, params = cands[best]
    return {"task": task, "target": target, "unit": unit, "selected_model": best, "estimator": cls,
            "hyperparameters": params, "selection_rule": "lowest mean group-CV MAE on the training groups",
            "features_numeric": num, "features_categorical": cat, "n_features": len(features), "split": split,
            "cv_selected": {k: v for k, v in comp.iloc[0].items() if k.startswith("cv_")}, "test": test,
            "baselines_cv_MAE": baselines, "best_baseline": best_base,
            "skill_vs_best_baseline": round(skill, 4),
            "reliable": bool(not best.startswith("Baseline") and skill >= min_skill and test["R2"] > 0),
            "reliability_rule": f"a non-baseline model wins CV, its CV MAE is at least {min_skill:.0%} below the best "
                                f"baseline's, and hold-out R2 > 0",
            "holdout_slices": slice_tables,
            "importance_method": "mean |SHAP| (TreeSHAP) on hold-out rows" if imp is not None else "none",
            "top_features": imp.head(15).round(4).to_dict() if imp is not None else {},
            "environment": environment()}
