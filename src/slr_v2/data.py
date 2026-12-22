"""
Data loading, validity filter, tyre-size/reference-tyre components and offline load-QA flags.

Force is read here ONLY to compute offline QA diagnostics (qa_* columns). Neither force nor any
qa_* column may enter a predictor path; `assert_no_forbidden` enforces this.
"""

import hashlib
import json
import platform
import re
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_CSV = PROJECT_ROOT / "data" / "intermediate" / "CEAT_Tyre_Data_raw.csv"
CLEANED_CSV = PROJECT_ROOT / "data" / "processed" / "slr_cleaned.csv"
FE_CSV = PROJECT_ROOT / "data" / "processed" / "slr_feature_engineered.csv"
ADDITIONAL_XLSX = PROJECT_ROOT / "data" / "additional" / "ADDITIONAL PARAMETERS.xlsx"
REPORTS_DIR = PROJECT_ROOT / "reports" / "v2"
PRIVATE_DIR = REPORTS_DIR / "private"
CANDIDATES_DIR = PROJECT_ROOT / "models" / "v2_candidates"
QA_RULE_PATH = REPORTS_DIR / "qa_rule.json"
SPLITS_PATH = PRIVATE_DIR / "splits.json"

TARGET = "slr_mm"
GROUP = "tyre_size"
COMPONENT = "component_id"

# Exact column names that may never be predictors.
FORBIDDEN_COLUMNS = {
    "force_kgf", "deflection", "deflection_test_pressure_psi", "radial_stiffness",
    "match", "tyre", "slr_mm", "ply_epi_original",
}
# Name tokens (split on non-alphanumerics) that flag aliases / derived fields of forbidden quantities.
# Token matching avoids false positives such as "ply_reinforcement_index".
FORBIDDEN_TOKENS = {"force", "kgf", "deflection", "deflect", "defl", "stiffness", "stiff", "slr", "match",
                    "qa", "implied"}

# Frozen QA rule parameters (see training/slr/02_load_reference_audit.py).
QA_REL_TOL = 0.02
QA_MIN_LOAD_LEVELS = 2


def assert_no_forbidden(columns):
    bad = [c for c in columns
           if c in FORBIDDEN_COLUMNS or set(re.split(r"[^a-z0-9]+", str(c).lower())) & FORBIDDEN_TOKENS]
    if bad:
        raise AssertionError(f"LEAKAGE: forbidden predictor columns present: {bad}")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_json(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode("utf-8")).hexdigest()


def git_state():
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, text=True).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=PROJECT_ROOT, text=True).strip())
    except Exception:
        head, dirty = None, None
    return {"git_head": head, "git_dirty": dirty}


def environment_info():
    import sklearn, xgboost, catboost, lightgbm, shap
    return {
        "python": platform.python_version(),
        "pandas": pd.__version__, "numpy": np.__version__, "sklearn": sklearn.__version__,
        "xgboost": xgboost.__version__, "catboost": catboost.__version__,
        "lightgbm": lightgbm.__version__, "shap": shap.__version__,
    }


def clean_raw_with_row_index():
    """Replicates src/data_cleaning.py exactly, but keeps the raw-sheet row index (raw_row)."""
    df = pd.read_csv(RAW_CSV)
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
    for c in df.select_dtypes(include="object").columns:
        df[c] = df[c].str.strip()
    df.columns = (df.columns.str.strip().str.replace("\n", "_", regex=False)
                  .str.replace(" ", "_", regex=False))
    df = df.rename(columns={
        "defl._test_pressures_(psi)": "deflection_test_pressure_psi",
        "load_%": "load_percent",
        "pressure_(psi)": "pressure_psi",
        "force_(kgf)": "force_kgf",
        "s.l.r_(mm)": "slr_mm",
    })
    df = df.drop(columns=["match"]).drop_duplicates().dropna()
    return df.reset_index().rename(columns={"index": "raw_row"})


def _components(sizes, tyres):
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in zip(sizes, tyres):
        parent[find("S:" + a)] = find("T:" + b)
    roots = [find("S:" + a) for a in sizes]
    # stable, readable id: smallest tyre size in the component
    comp_sizes = pd.Series(sizes).groupby(pd.Series(roots)).agg(lambda s: sorted(set(s))[0])
    return [comp_sizes[r] for r in roots]


def load_base():
    """Cleaned dataset (verified identical to slr_cleaned.csv) + validity filter + components."""
    df = clean_raw_with_row_index()
    ref = pd.read_csv(CLEANED_CSV)
    assert len(df) == len(ref), "cleaning replication mismatch (row count)"
    for c in ref.columns:
        a, b = df[c], ref[c]
        if pd.api.types.is_numeric_dtype(b):
            assert np.allclose(pd.to_numeric(a), b, equal_nan=True), f"cleaning mismatch in {c}"
        else:
            assert (a.astype(str).values == b.astype(str).values).all(), f"cleaning mismatch in {c}"
    # Same validity filter as notebooks 04/05 (removes SLR=0 and the 4622 mm footer row).
    valid = (df[TARGET] > 0) & (df[TARGET] < 1500) & (df["outer_dia_(mm)"] > 0)
    df = df[valid].reset_index(drop=True)
    df[COMPONENT] = _components(df[GROUP].astype(str).tolist(), df["tyre"].astype(str).tolist())
    return df


def compute_load_qa(df, rel_tol=QA_REL_TOL, min_levels=QA_MIN_LOAD_LEVELS):
    """
    Campaign-aware load-reference QA (offline only; never a predictor).

    implied reference load = force_kgf / load_percent * 100.
    Within each tyre size, implied references are clustered (consecutive sorted values within rel_tol).
    A cluster is a legitimate campaign regime if it is observed at >= min_levels distinct load% levels
    (i.e. it is supported by a load sweep). A row is flagged qa_load_inconsistent if its implied
    reference matches no legitimate regime of its size. SLR is not used.
    """
    out = pd.DataFrame(index=df.index)
    ref = df["force_kgf"] / df["load_percent"] * 100.0
    flag = pd.Series(False, index=df.index)
    regime_ref = pd.Series(np.nan, index=df.index)
    n_regimes = pd.Series(0, index=df.index)
    for size, idx in df.groupby(GROUP).groups.items():
        r = ref.loc[idx]
        vals = np.sort(r.unique())
        clusters = []
        for v in vals:
            if clusters and v / clusters[-1][0] - 1 <= rel_tol:
                clusters[-1].append(v)
            else:
                clusters.append([v])
        legit = []
        for c in clusters:
            m = r.between(min(c), max(c))
            if df.loc[r[m].index, "load_percent"].nunique() >= min_levels:
                legit.append(float(np.median(c)))
        n_regimes.loc[idx] = len(legit)
        for i in idx:
            matches = [g for g in legit if abs(r.loc[i] / g - 1) <= rel_tol]
            if matches:
                regime_ref.loc[i] = min(matches, key=lambda g: abs(r.loc[i] / g - 1))
            else:
                flag.loc[i] = True
    out["qa_load_inconsistent"] = flag
    out["qa_campaign_ref"] = regime_ref
    out["qa_n_campaigns_in_size"] = n_regimes
    out["qa_campaign_id"] = np.where(flag, "inconsistent",
                                     df[GROUP].astype(str) + "@" + regime_ref.round(0).astype("Int64").astype(str))
    return out


def load_with_qa():
    df = load_base()
    qa = compute_load_qa(df)
    return pd.concat([df, qa], axis=1)
