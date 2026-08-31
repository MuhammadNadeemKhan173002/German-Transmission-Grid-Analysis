"""
common/config.py
================
Paths and run-wide settings. Import this everywhere instead of hard-coding
directories.
"""
from __future__ import annotations
from pathlib import Path

# project root = two levels up from this file (python/common/ -> project/)
ROOT = Path(__file__).resolve().parents[2]

PY_DIR = ROOT / "python"
RESULTS = ROOT / "results"
DATA_DIR = RESULTS / "data"
FIG_DIR = RESULTS / "figures"
REPORT_DIR = RESULTS / "reports"

for _d in (DATA_DIR, FIG_DIR, REPORT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------
# power-flow solver options (kept in one place so every stage is identical)
# ----------------------------------------------------------------------
PP_RUNPP = dict(
    algorithm="nr",              # Newton-Raphson
    calculate_voltage_angles=True,
    init="dc",                    # DC-initialised NR: robust for a stressed grid
    numba=True,
    max_iteration=40,
    tolerance_mva=1e-6,
    enforce_q_lims=False,         # see NOTE below
    voltage_depend_loads=False,
)
# NOTE on enforce_q_lims:
#   The main load flow is run with generator reactive limits *not* strictly
#   enforced inside Newton-Raphson. This is standard practice for a stressed
#   transmission planning grid where enforcing Q-limits repeatedly diverges the
#   solver, and it keeps the several hundred N-1 solves robust and comparable.
#   Reactive adequacy is instead checked *after* the solve by
#   common.metrics.reactive_adequacy(), which flags any bus where a generator
#   or synchronous condenser would exceed its stated Q capability. See
#   docs/methodology.md and docs/assumptions_and_limitations.md.
PP_RUNPP_QLIM = dict(PP_RUNPP, enforce_q_lims=True, max_iteration=60)

# matplotlib: use a non-interactive backend so figures save headless
MPL_BACKEND = "Agg"
FIG_DPI = 130
FIG_FMT = "png"

# floating-point rounding for CSV output
ROUND = 4
