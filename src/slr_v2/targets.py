"""
Target normalisation wrapper. All transforms are affine in SLR for a fixed input and use only
input columns (OD, rim diameter), so nothing is learned from the target and inversion is exact.

T0: z = SLR                       -> SLR = z
T1: z = SLR / R0                  -> SLR = z * R0,       R0 = OD / 2
T2: z = (R0 - SLR) / H            -> SLR = R0 - z * H,   H = (OD - rim_dia_mm) / 2
"""

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin, clone


def r0_h(X):
    od = pd.to_numeric(X["outer_dia_(mm)"], errors="coerce").to_numpy(dtype=float)
    rim_mm = pd.to_numeric(X["rim_height"], errors="coerce").to_numpy(dtype=float) * 25.4
    return od / 2.0, (od - rim_mm) / 2.0


def affine(X, target):
    """Returns (a, b) with SLR = a + b * z for each row."""
    r0, h = r0_h(X)
    if target == "T0":
        return np.zeros_like(r0), np.ones_like(r0)
    if target == "T1":
        return np.zeros_like(r0), r0
    if target == "T2":
        return r0, -h
    raise ValueError(target)


def to_z(X, y, target):
    a, b = affine(X, target)
    return (np.asarray(y, dtype=float) - a) / b


class TargetTransformRegressor(BaseEstimator, RegressorMixin):
    def __init__(self, estimator, target="T0"):
        self.estimator = estimator
        self.target = target

    def fit(self, X, y, **fit_params):
        a, b = affine(X, self.target)
        if not (np.all(np.isfinite(b)) and np.all(np.abs(b) > 0)):
            raise ValueError(f"{self.target}: non-finite or zero scale in inputs (check OD / rim)")
        self.estimator_ = clone(self.estimator).fit(X, (np.asarray(y, float) - a) / b, **fit_params)
        return self

    def predict_z(self, X):
        return self.estimator_.predict(X)

    def predict(self, X):
        a, b = affine(X, self.target)
        return a + b * self.estimator_.predict(X)
