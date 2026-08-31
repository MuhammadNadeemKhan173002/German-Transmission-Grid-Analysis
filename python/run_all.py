"""
run_all.py
==========
Regenerate the entire Python side of the study from scratch:

    python python/run_all.py            # all stages
    python python/run_all.py 2 3 7      # only stages 2, 3, 7
    python python/run_all.py --quick    # skip the slow hosting-capacity search

Every result under results/ is a reproducible *output* - nothing there is
edited by hand. A fresh clone plus this command reproduces the study.
"""
from __future__ import annotations
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")           # pandapower / pandas future warnings
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python/ on path

from common.io_utils import banner          # noqa: E402


STAGES = {
    2: ("Base-case load flow",          "analysis.s02_base_loadflow",    "run"),
    3: ("N-1 contingency analysis",     "analysis.s03_n1_contingency",   "run_all_scenarios"),
    4: ("Renewable integration sweep",  "analysis.s04_renewable_scenarios", "run"),
    5: ("Renewable hosting capacity",   "analysis.s05_hosting_capacity", "run"),
    6: ("Voltage stability (P-V/Q-V)",  "analysis.s06_voltage_stability", "run"),
    7: ("Short-circuit (IEC 60909)",    "analysis.s07_short_circuit",    "run"),
    8: ("Grid-connection framework",    "analysis.s08_grid_code_checks", "run"),
}


def _run_stage(n, quick=False):
    label, mod_name, fn_name = STAGES[n]
    banner(f"RUN-ALL  ::  Stage {n}  -  {label}")
    mod = __import__(mod_name, fromlist=[fn_name])
    t0 = time.time()
    if n == 5 and quick:
        print("  (--quick) skipping the hosting-capacity search")
        return
    getattr(mod, fn_name)()
    print(f"  Stage {n} done in {time.time() - t0:.1f} s")


def main(argv):
    quick = "--quick" in argv
    argv = [a for a in argv if not a.startswith("--")]
    stages = [int(a) for a in argv] if argv else sorted(STAGES)
    t0 = time.time()
    for n in stages:
        if n not in STAGES:
            print(f"  (no stage {n})"); continue
        _run_stage(n, quick=quick)
    banner(f"RUN-ALL complete  -  {len(stages)} stage(s)  -  {time.time() - t0:.0f} s total")
    print("  results/  data + figures + reports regenerated.")


if __name__ == "__main__":
    main(sys.argv[1:])
