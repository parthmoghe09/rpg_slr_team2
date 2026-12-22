"""Small helpers for markdown/JSON reports and consistent chart styling (neutral ink, one blue mark colour,
orange for reference lines, recessive grid)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BLUE, ORANGE, AQUA, INK, MUTED, GRID = "#2a78d6", "#eb6834", "#1baf7a", "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({"figure.dpi": 120, "savefig.dpi": 130, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.titlecolor": INK, "axes.titlesize": 11,
                     "axes.titlelocation": "left", "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True,
                     "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})


def save(fig, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def dump(obj, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)), encoding="utf-8")


def fmt(v, nd=3):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ""
    if isinstance(v, (float, np.floating)):
        return f"{v:.{nd}f}"
    return str(v).replace("|", "/")


def table(df: pd.DataFrame, nd=3, index=False) -> str:
    if index:
        df = df.reset_index()
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(fmt(v, nd) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


class Md:
    def __init__(self, title: str):
        self.lines = [f"# {title}", ""]

    def h(self, text, level=2):
        self.lines += [f"{'#' * level} {text}", ""]
        return self

    def p(self, text):
        self.lines += [text, ""]
        return self

    def bullets(self, items):
        self.lines += [f"- {i}" for i in items] + [""]
        return self

    def t(self, df, nd=3, index=False):
        self.lines += [table(df, nd, index), ""]
        return self

    def img(self, rel, alt=""):
        self.lines += [f"![{alt}]({rel})", ""]
        return self

    def write(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(self.lines), encoding="utf-8")
