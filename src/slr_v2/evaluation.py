"""Metrics, group-wise errors and paired CV comparisons. All metrics are on SLR in mm."""

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def metrics(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return {
        "mape": float(np.mean(np.abs((y - p) / y)) * 100.0),
        "mae": float(mean_absolute_error(y, p)),
        "rmse": float(np.sqrt(mean_squared_error(y, p))),
        "r2": float(r2_score(y, p)) if len(y) > 1 else float("nan"),
        "n": int(len(y)),
    }


def group_mape(y, p, groups):
    ape = np.abs((np.asarray(y, float) - np.asarray(p, float)) / np.asarray(y, float)) * 100.0
    return pd.Series(ape).groupby(np.asarray(groups)).mean().sort_values(ascending=False)


def group_summary(y, p, groups, k=5):
    g = group_mape(y, p, groups)
    return {
        "group_mape_median": float(g.median()),
        "group_mape_p90": float(g.quantile(0.9)),
        "group_mape_max": float(g.max()),
        "worst_groups": [(str(i), round(float(v), 3)) for i, v in g.head(k).items()],
        "n_groups": int(len(g)),
    }


def summarise_folds(fold_records, prefix=""):
    """fold_records: list of metric dicts (one per fold x seed)."""
    df = pd.DataFrame(fold_records)
    out = {}
    for m in ("mape", "mae", "rmse", "r2"):
        if m in df:
            out[f"{prefix}{m}_mean"] = float(df[m].mean())
            out[f"{prefix}{m}_std"] = float(df[m].std(ddof=1)) if len(df) > 1 else 0.0
    return out


def paired_delta(a, b):
    """a, b: per-fold MAPE arrays on identical folds. Returns mean(a-b), sd, and #folds a<b."""
    d = np.asarray(a, float) - np.asarray(b, float)
    return {"delta_mean": float(d.mean()), "delta_std": float(d.std(ddof=1)),
            "n_better": int((d < 0).sum()), "n_folds": int(len(d))}
