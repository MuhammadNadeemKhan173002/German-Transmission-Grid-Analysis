"""
Stage 8 - German grid-connection framework
=========================================
Bring in the standards *after* the engineering. For each requirement class we
state (a) what the standard asks for, and (b) how it is verified in a grid
study - then run the verifiable checks against every scenario.

Standards touched (see docs/08_grid_code_framework.md for the full mapping):
  * EU 2016/631  - Network Code "Requirements for Generators" (RfG)
  * VDE-AR-N 4110 (MV), 4120 (HV), 4130 (EHV) - German connection rules
  * FGW TR 3 (measurement), TR 4 (modelling & validation), TR 8 (certification)

Outputs
-------
results/data/s08/compliance_table.csv
results/reports/s08_grid_code_checks.md
"""
from __future__ import annotations
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import pandas as pd

from network import network_data as nd
from network.build_network import build_network
from common import metrics as M
from common.io_utils import save_table, write_report, banner


SUB = "s08"

# requirement -> (standard, what it asks, how this study verifies it)
FRAMEWORK = [
    ("Steady-state voltage band",
     "VDE-AR-N 4120/4130",
     "Connection-point voltage stays inside the agreed band in normal operation "
     "(EHV: ~ 0.9-1.1 pu, tighter in practice).",
     "Stage 2 load flow reports V at every bus for every scenario; Stage 5 "
     "hosting capacity is voltage-constrained."),
    ("Voltage band after a contingency (N-1)",
     "VDE-AR-N 4120/4130, TSO grid code",
     "The system stays inside a wider band after the loss of any single element.",
     "Stage 3 N-1 checks V against the N-1 band for every single-element outage."),
    ("Thermal loading / (n-1) security",
     "TSO planning code, ENTSO-E",
     "No transmission element exceeds its rating in normal operation; short-term "
     "ratings may be used post-contingency.",
     "Stage 2 (N-0) and Stage 3 (N-1) report line/transformer loading vs the "
     "continuous and short-term limits."),
    ("Reactive-power capability",
     "EU RfG Art. 21/25, VDE-AR-N 4120 Fig. (P-Q profile)",
     "A generating plant must be able to provide reactive power over a defined "
     "P-Q range at the connection point (e.g. cos phi 0.95 under/over-excited).",
     "Modelled: every conventional unit has +/- 0.55 P_rated reactive capability; "
     "Stage 6 Q-V curves quantify the reactive margin at weak buses. A full "
     "check compares the plant P-Q envelope to the required profile."),
    ("Fault ride-through (LVRT/HVRT)",
     "EU RfG Art. 14/16, VDE-AR-N 4120",
     "The plant stays connected through a defined voltage-time profile and "
     "injects reactive current proportional to the voltage deviation.",
     "Requires a dynamic (RMS/EMT) simulation of the plant converter - OUT OF "
     "SCOPE of this steady-state study; noted as the natural Stage-9 extension "
     "and covered by the companion converter project."),
    ("Frequency response (LFSM-O / FSM)",
     "EU RfG Art. 13/15",
     "Active power reduces on over-frequency (LFSM-O) and, for type C/D, follows "
     "a droop around nominal (FSM).",
     "Dynamic requirement - out of scope here. The generator governor droop is "
     "represented conceptually in the re-dispatch; a real check needs an RMS "
     "frequency simulation."),
    ("Short-circuit contribution",
     "VDE-AR-N 4120, IEC 60909",
     "The plant's fault-current contribution and the connection-point short-"
     "circuit level must be known (equipment rating, protection settings).",
     "Stage 7 computes Ik'' / Sk'' at every bus (IEC 60909, approximate) and the "
     "SCR at renewable connection buses."),
    ("Grid strength for converter stability",
     "VDE-AR-N 4120, FGW TR 4",
     "At low short-circuit ratio the plant model must be validated by EMT study "
     "for control interaction / sub-synchronous oscillation.",
     "Stage 7 flags buses with SCR < 3; the EMT study itself is the Stage-9 / "
     "companion-project extension."),
    ("Model & validation (the deliverable)",
     "FGW TR 4, IEC 61400-27",
     "The simulation model submitted for a connection study must be validated "
     "against measurement within stated tolerance bands.",
     "This study is transparent and reproducible (one command regenerates every "
     "result) but is NOT validated against measured data - stated plainly in "
     "docs/assumptions_and_limitations.md. TR 3 measurement + TR 4 validation is "
     "what turns a study like this into a certifiable one."),
    ("Certification chain",
     "FGW TR 8, VDE-AR-N 4120 App.",
     "Unit certificate -> plant/project certificate -> conformity confirmation, "
     "issued by an accredited body.",
     "Framework only - this project produces the *engineering evidence* that "
     "feeds a project certificate (load flow, N-1, short circuit), not the "
     "certificate."),
]


def run():
    banner("STAGE 8  -  German grid-connection framework")

    rows = []
    for sc in nd.SCENARIOS:
        net = build_network(sc.name)
        if not M.run_pf(net):
            rows.append(dict(scenario=sc.name, converged=False))
            continue
        v = M.check_violations(net, "normal")
        nvi = M.n_violations(net, "normal")
        radq = M.reactive_adequacy(net)
        rows.append(dict(
            scenario=sc.name, converged=True,
            steady_voltage_ok=bool(nvi["undervoltage"] + nvi["overvoltage"] == 0),
            vmin_pu=round(float(net.res_bus.vm_pu.min()), 3),
            vmax_pu=round(float(net.res_bus.vm_pu.max()), 3),
            thermal_n0_ok=bool(nvi["line_overload"] + nvi["trafo_overload"] == 0),
            max_line_loading=round(float(net.res_line.loading_percent.max()), 1),
            reactive_capability_ok=bool(radq.empty),
            reactive_exceed_buses=";".join(sorted(set(radq["bus"]))) if not radq.empty else "",
        ))
        print(f"  [{sc.name:14s}] V-band {'OK' if rows[-1]['steady_voltage_ok'] else 'FAIL':4s}  "
              f"thermal {'OK' if rows[-1]['thermal_n0_ok'] else 'FAIL':4s}  "
              f"reactive {'OK' if rows[-1]['reactive_capability_ok'] else 'CHECK'}")

    df = pd.DataFrame(rows)
    save_table(df, "compliance_table", SUB)
    write_report(_report(df), "s08_grid_code_checks")
    _write_framework_doc()
    return df


def _report(df):
    lines = [
        "# Stage 8 - Grid-connection framework and compliance checks", "",
        "Auto-generated by `python/analysis/s08_grid_code_checks.py`.", "",
        "## Verifiable checks by scenario", "",
        df.to_markdown(index=False), "",
        "## What each column means",
        "- **steady_voltage_ok** - every bus inside the normal voltage band "
        f"({nd.LIMITS['vm_pu_min_normal']}-{nd.LIMITS['vm_pu_max_normal']} pu).",
        "- **thermal_n0_ok** - no line or transformer over its continuous rating "
        "in normal operation.",
        "- **reactive_capability_ok** - no generator / synchronous condenser "
        "asked to exceed its stated +/- 0.55 P_rated reactive capability.",
        "",
        "N-1 compliance is in the Stage 3 report; short-circuit / SCR compliance "
        "is in the Stage 7 report.",
        "",
        "## Full requirement -> verification mapping",
        "",
        "See `docs/08_grid_code_framework.md`.",
    ]
    return "\n".join(lines)


def _write_framework_doc():
    from common.config import ROOT
    p = ROOT / "docs" / "08_grid_code_framework.md"
    rows = ["| Requirement | Standard | What it asks | How this study verifies it |",
            "|---|---|---|---|"]
    for req, std, ask, how in FRAMEWORK:
        rows.append(f"| {req} | {std} | {ask} | {how} |")
    text = "\n".join([
        "# Stage 8 - German grid-connection framework",
        "",
        "The point of this stage is **not** to memorise standards. For each",
        "requirement the standards impose, we ask two questions:",
        "",
        "1. *What engineering quantity does it constrain?*",
        "2. *How would I verify it in a grid study?*",
        "",
        "That mapping is what a grid-connection / certification engineer actually",
        "uses. The dynamic requirements (FRT, frequency response) need an",
        "RMS/EMT simulation and are the natural next stage - they are covered in",
        "depth by the companion converter-control project.",
        "",
        "## Standards in play",
        "",
        "| Level | Document | Scope |",
        "|---|---|---|",
        "| EU | Reg. (EU) 2016/631 - **NC RfG** | requirements for generators, type A-D |",
        "| DE MV | **VDE-AR-N 4110** | connection to the medium-voltage network |",
        "| DE HV | **VDE-AR-N 4120** | connection to the high-voltage network (110 kV) |",
        "| DE EHV | **VDE-AR-N 4130** | connection to the extra-high-voltage network (220/380 kV) |",
        "| DE | **FGW TR 3** | measurement of electrical characteristics |",
        "| DE | **FGW TR 4** | modelling and model validation |",
        "| DE | **FGW TR 8** | certification of electrical characteristics |",
        "| int'l | **IEC 60909** | short-circuit current calculation |",
        "| int'l | **IEC 61400-21 / -27** | wind-turbine PQ measurement / electrical simulation models |",
        "",
        "## Requirement -> verification mapping",
        "",
        *rows,
        "",
        "## Where this study sits",
        "",
        "This project produces the **steady-state engineering evidence** that a",
        "project (plant) certificate needs: load flow, N-1 security, losses,",
        "hosting capacity, voltage stability, and an approximate short-circuit",
        "level. It does **not** produce the dynamic evidence (FRT, frequency",
        "response, converter control interaction) or a validated model - those",
        "require the RMS/EMT work and a measurement campaign, which is the",
        "boundary between an engineering study and a certifiable one.",
    ])
    p.write_text(text)
    print(f"  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    run()
