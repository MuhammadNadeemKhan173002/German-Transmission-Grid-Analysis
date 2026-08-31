"""
Stage 7 - Short-circuit analysis (IEC 60909, approximate)
=======================================================
Fault-current calculation at every bus, using pandapower's ``shortcircuit``
module, which implements the IEC 60909 method (equivalent voltage source at
the fault location, c-factor, superposition of the pre-fault state neglected).

Fault types:
  * 3ph  - symmetrical three-phase (Ik'' - the classic rating figure)
  * 2ph  - line-to-line
  * 1ph  - single-line-to-ground   (needs zero-sequence data)
  * 2ph_g via 'sgm' argument if supported

For each bus we report the initial symmetrical short-circuit current Ik'',
the peak current ip, the short-circuit power Sk'', and the resulting
short-circuit ratio at buses where renewable plant connects
(SCR = Sk'' / installed renewable MVA).

Outputs
-------
results/data/s07/short_circuit_<case>.csv
results/data/s07/scr_at_res_buses.csv
results/figures/s07/*.png
results/reports/s07_short_circuit.md
"""
from __future__ import annotations
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.shortcircuit as sc

from network import network_data as nd
from network.build_network import build_network
from common.io_utils import save_table, save_fig, new_fig, write_report, banner

SUB = "s07"
CFG = nd.SC_STUDY


def _add_sc_impedances(net):
    """Give the elements the sub-transient data IEC 60909 needs.

    * conventional generators: sub-transient reactance xdss and a machine
      rating; pandapower then treats them as synchronous machines.
    * renewable sgens: fault-current contribution capped at ~1.1-1.2 p.u. of
      rated current (grid-following converter behaviour), via the
      'k' / current-source model.
    """
    # synchronous machines - add the columns the IEC 60909 model needs
    for col, default in (("sn_mva", 100.0), ("xdss_pu", 0.20), ("rdss_ohm", 0.0),
                         ("cos_phi", 0.85), ("pg_percent", 0.0),
                         ("vn_kv", nd.VN_380), ("power_station_trafo", np.nan)):
        if col not in net.gen.columns:
            net.gen[col] = default
    for i in net.gen.index:
        p_max = float(net.gen.at[i, "max_p_mw"])
        if p_max <= 0:               # synchronous condenser: model as a machine
            sn = 1.25 * float(net.gen.at[i, "max_q_mvar"])
        else:
            sn = p_max / 0.85        # rough S rating from P at 0.85 pf
        net.gen.at[i, "sn_mva"] = max(sn, 50.0)
        net.gen.at[i, "xdss_pu"] = 0.25            # incl. unit-transformer, conservative
        net.gen.at[i, "rdss_ohm"] = 0.0
        net.gen.at[i, "cos_phi"] = 0.85
        net.gen.at[i, "pg_percent"] = 0.0
        net.gen.at[i, "vn_kv"] = float(net.bus.at[net.gen.at[i, "bus"], "vn_kv"])

    # Converter-interfaced generation (wind/PV/BESS): its fault-current
    # contribution is small (~1.1-1.3 x rated), controllable, and grid-code
    # dependent. For this orientation study it is CONSERVATIVELY NEGLECTED
    # (sgens taken out of service for the SC calculation), so the reported
    # Ik'' / Sk'' reflect the synchronous sources (machines, synchronous
    # condensers, external grid) only - which is exactly the "grid strength"
    # that matters for weak-grid / SCR screening. A full IEC 60909
    # equipment-rating study would add the converter term.
    net.sgen["in_service"] = False


def run(make_figures=True):
    banner("STAGE 7  -  short-circuit analysis (IEC 60909)")
    frames = {}
    for fault in CFG["faults"]:
        net = build_network("base")
        _add_sc_impedances(net)
        try:
            sc.calc_sc(net, fault=fault, case=CFG["case"],
                       ip=True, branch_results=False, return_all_currents=False)
        except Exception as e:
            print(f"  [{fault}] not computed: {type(e).__name__}: {e}")
            continue
        r = net.res_bus_sc.copy()
        r["bus"] = net.bus["name"].values
        r["vn_kv"] = net.bus["vn_kv"].values
        r["sk_mva"] = np.sqrt(3) * r["ikss_ka"] * r["vn_kv"]
        keep = ["bus", "vn_kv", "ikss_ka", "sk_mva"]
        for c in ("ip_ka", "ith_ka", "rk_ohm", "xk_ohm"):
            if c in r.columns:
                keep.append(c)
        frames[fault] = r[keep].sort_values("ikss_ka", ascending=False)
        save_table(frames[fault], f"short_circuit_{fault}", SUB)
        print(f"  [{fault:4s}] Ik'' range {r['ikss_ka'].min():.1f} - "
              f"{r['ikss_ka'].max():.1f} kA   "
              f"Sk'' range {r['sk_mva'].min()/1000:.1f} - "
              f"{r['sk_mva'].max()/1000:.1f} GVA")

    # SCR at renewable connection buses (3ph case)
    scr_rows = []
    if "3ph" in frames:
        f3 = frames["3ph"].set_index("bus")
        res_by_bus = {}
        for bus, p_inst, rtype, note in nd.RES_GEN:
            res_by_bus[bus] = res_by_bus.get(bus, 0.0) + p_inst
        for bus, p_inst in res_by_bus.items():
            if bus in f3.index:
                sk = float(f3.at[bus, "sk_mva"])
                scr_rows.append(dict(bus=bus, installed_res_mva=p_inst,
                                     sk_mva=sk, scr=sk / max(p_inst, 1.0)))
        scr = pd.DataFrame(scr_rows).sort_values("scr")
        save_table(scr, "scr_at_res_buses", SUB)
        weak = scr[scr.scr < 5.0]
        print(f"  SCR at renewable buses: {scr.scr.min():.1f} - {scr.scr.max():.1f}   "
              f"({len(weak)} buses below SCR 5 -> weak-grid connection)")
    else:
        scr = pd.DataFrame()

    if make_figures and "3ph" in frames:
        _fig(frames["3ph"], scr)

    write_report(_report(frames, scr), "s07_short_circuit")
    return frames, scr


def _fig(f3, scr):
    fig, ax = new_fig(10, 5)
    d = f3.sort_values("ikss_ka", ascending=False)
    colors = ["#1f4e8c" if v == 380 else "#c46a00" for v in d["vn_kv"]]
    ax.bar(range(len(d)), d["ikss_ka"], color=colors)
    ax.set_xticks(range(len(d))); ax.set_xticklabels(d["bus"], rotation=90, fontsize=6)
    ax.set_ylabel("Ik''  [kA]  (3-phase, cmax)")
    ax.set_title("Stage 7 - initial symmetrical short-circuit current by bus")
    ax.grid(alpha=0.3, axis="y")
    save_fig(fig, f"{SUB}/ikss_by_bus")

    if not scr.empty:
        fig, ax = new_fig(9, 4.5)
        ax.bar(scr["bus"], scr["scr"], color="#2e8b57")
        ax.axhline(3, color="r", ls="--", lw=1, label="SCR = 3 (weak-grid threshold)")
        ax.set_ylabel("short-circuit ratio  Sk'' / installed RES")
        ax.set_title("Stage 7 - grid strength at renewable connection buses")
        ax.set_xticklabels(scr["bus"], rotation=35, ha="right")
        ax.grid(alpha=0.3, axis="y"); ax.legend()
        save_fig(fig, f"{SUB}/scr_at_res_buses")


def _report(frames, scr):
    lines = [
        "# Stage 7 - Short-circuit analysis (IEC 60909, approximate)", "",
        "Auto-generated by `python/analysis/s07_short_circuit.py`.", "",
        "## Method",
        "pandapower `shortcircuit` module (IEC 60909 equivalent-voltage-source",
        "method, cmax). Synchronous machines use xd'' = 0.25 pu (incl. unit",
        "transformer). Converter-interfaced generation is conservatively",
        "**neglected** (its contribution is small and grid-code dependent), so",
        "the figures reflect synchronous grid strength.", "",
        "> **CAVEAT - absolute magnitudes.** This reduced model uses a strongly",
        "> meshed, reinforced backbone (many parallel circuits) so that the load",
        "> flow converges at national scale. That makes the network impedance",
        "> between buses small and the **short-circuit currents higher than a real",
        "> German 380 kV bus** (which is typically 20-63 kA). Read the results",
        "> **relatively** - which buses are electrically strong vs weak, and how",
        "> the SCR at renewable buses compares - not as absolute equipment-rating",
        "> figures. A real study uses the TSO grid model and validated machine data.",
        "",
    ]
    for fault, df in frames.items():
        lines += [f"## {fault} fault - top buses by Ik''", "",
                  df.head(10).round(2).to_markdown(index=False), ""]
    if not scr.empty:
        lines += [
            "## Grid strength (SCR) at renewable connection buses", "",
            scr.round(2).to_markdown(index=False), "",
            "## Reading",
            "- Buses with **SCR < 3** are 'weak-grid' connections: converter",
            "  controls that are stable on a stiff grid can interact and oscillate",
            "  here, and grid codes require an EMT study (FGW TR 4, VDE-AR-N 4120).",
            "- As synchronous plants close, **Ik'' and Sk'' fall** - the grid gets",
            "  electrically weaker even where the wires are unchanged. This is why",
            "  synchronous condensers and grid-forming converters are being added:",
            "  they restore short-circuit strength, not just voltage support.",
        ]
    return "\n".join(lines)


if __name__ == "__main__":
    run()
