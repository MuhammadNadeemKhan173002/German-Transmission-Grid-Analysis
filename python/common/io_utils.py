"""
common/io_utils.py
==================
Small helpers for writing result tables and figures to results/ in a
consistent, git-friendly, MATLAB-readable form.
"""
from __future__ import annotations
import json
import numpy as np
import pandas as pd
import matplotlib

from common.config import DATA_DIR, FIG_DIR, REPORT_DIR, FIG_DPI, FIG_FMT, MPL_BACKEND, ROUND

matplotlib.use(MPL_BACKEND)
import matplotlib.pyplot as plt   # noqa: E402


def save_table(df: pd.DataFrame, name: str, subdir: str | None = None) -> str:
    """Write a DataFrame to results/data[/subdir]/<name>.csv (rounded)."""
    out = DATA_DIR / subdir if subdir else DATA_DIR
    path = out / f"{name}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df2 = df.copy()
    for c in df2.select_dtypes(include=[float]).columns:
        df2[c] = df2[c].round(ROUND)
    # write booleans as 0/1 so MATLAB readtable gets a numeric column
    for c in df2.columns:
        if df2[c].dtype == bool:
            df2[c] = df2[c].astype(int)
        elif df2[c].dtype == object:
            vals = df2[c].dropna().unique().tolist()
            if vals and all(isinstance(v, bool) for v in vals):
                df2[c] = df2[c].map({True: 1, False: 0})
    df2.to_csv(path, index=False)
    return str(path.relative_to(DATA_DIR.parent.parent))


def save_json(obj, name: str, subdir: str | None = None) -> str:
    out = DATA_DIR / subdir if subdir else DATA_DIR
    path = out / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)

    def _default(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.ndarray,)):
            return o.tolist()
        return str(o)

    path.write_text(json.dumps(obj, indent=2, default=_default))
    return str(path.relative_to(DATA_DIR.parent.parent))


def new_fig(w=9.0, h=5.5):
    fig, ax = plt.subplots(figsize=(w, h))
    return fig, ax


def save_fig(fig, name: str, subdir: str | None = None) -> str:
    out = FIG_DIR / subdir if subdir else FIG_DIR
    path = out / f"{name}.{FIG_FMT}"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=FIG_DPI, bbox_inches="tight")
    plt.close(fig)
    return str(path.relative_to(FIG_DIR.parent.parent))


def write_report(text: str, name: str) -> str:
    path = REPORT_DIR / f"{name}.md"
    path.write_text(text)
    return str(path.relative_to(REPORT_DIR.parent.parent))


def banner(msg: str):
    print("\n" + "=" * 74 + f"\n  {msg}\n" + "=" * 74)
