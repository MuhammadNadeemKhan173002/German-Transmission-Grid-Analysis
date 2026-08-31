"""
Stage 6 - Voltage stability  (P-V and Q-V)
========================================
Beyond "does the base case have a voltage violation?" - how much *margin* is
there before voltage collapse, and does renewable penetration change it?

P-V curves
----------
Stress the system by scaling **all load** by a factor lambda (>= 1) while
holding the dispatch of every generator except the slack fixed. Re-solve the
AC power flow at each lambda and record the voltage at the monitored (weak,
import-dependent) buses. The largest lambda that still converges is the "nose"
of the P-V curve; (lambda_nose - 1) x base_load is the active-power margin.

We trace the P-V curve for two cases:
  * the base scenario, and
  * the base scenario with northern renewables at 1.5x
to test whether more northern wind erodes the southern voltage-stability margin.

Q-V curves
----------
At a weak bus, add a fictitious variable reactive source and sweep its output
from strongly absorbing to strongly injecting, recording the bus voltage. The
minimum of the Q-V curve is the point of maximum reactive support usefulness;
the reactive distance from the operating point to that minimum is the reactive
margin (a negative minimum-Q means the bus can survive losing that much
reactive support).

Outputs
-------
results/data/s06/pv_curves.csv
results/data/s06/pv_margins.csv
results/data/s06/qv_curves.csv
results/figures/s06/*.png
results/reports/s06_voltage_stability.md
"""
from __future__ import annotations
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import copy
import numpy as np
import pandas as pd
import pandapower as pp

from network import network_data as nd
from network.build_network import build_network, _redispatch_conventional
from common import metrics as M
from common.io_utils import save_table, save_fig, new_fig, write_report, banner

SUB = "s06"
S = nd.PV_STUDY


def _pv_curve(net_builder, label):
    """Trace V(lambda) at the monitored buses until non-convergence."""
    base = net_builder()
    if not M.run_pf(base):
        return pd.DataFrame()
    load0 = base.load[["p_mw", "q_mvar"]].copy()
    rows = []
    lam = S["lambda_start"]
    while lam <= S["lambda_max"] + 1e-9:
        net = copy.deepcopy(base)
        net.load["p_mw"] = load0["p_mw"].values * lam
        net.load["q_mvar"] = load0["q_mvar"].values * lam
        ok = M.run_pf(net)
        if not ok:
            rows.append(dict(pv_case=label, lam=lam, converged=False,
                             total_load_mw=float(net.load.p_mw.sum())))
            break
        rec = dict(pv_case=label, lam=lam, converged=True,
                   total_load_mw=float(net.load.p_mw.sum()),
                   vmin_pu=float(net.res_bus.vm_pu.min()))
        for b in S["monitor_buses"]:
            bi = base["_maps"]["bus_idx"][b]
            rec[f"V_{b}"] = float(net.res_bus.at[bi, "vm_pu"])
        rows.append(rec)
        lam += S["lambda_step"]
    return pd.DataFrame(rows)


def _qv_curve(bus):
    """Sweep a variable Q source at `bus`; record V(Q)."""
    net = build_network("base")
    if not M.run_pf(net):
        return pd.DataFrame()
    bi = net["_maps"]["bus_idx"][bus]
    sg = pp.create_sgen(net, bus=bi, p_mw=0.0, q_mvar=0.0, name=f"QV_{bus}",
                        controllable=False)
    rows = []
    q = S["qv_q_min_mvar"]
    while q <= S["qv_q_max_mvar"] + 1e-9:
        net.sgen.at[sg, "q_mvar"] = q
        ok = M.run_pf(net)
        rows.append(dict(bus=bus, q_injected_mvar=q,
                         converged=ok,
                         vm_pu=(float(net.res_bus.at[bi, "vm_pu"]) if ok else np.nan)))
        q += S["qv_q_step_mvar"]
    return pd.DataFrame(rows)


def run(make_figures=True):
    banner("STAGE 6  -  voltage stability (P-V / Q-V)")

    # --- P-V ---
    def _base():
        return build_network("base")

    def _base_north15():
        net = build_network("base")
        north = {"N_KUESTE", "SH", "NDS_W", "NDS_O", "MV", "BB_N", "ST"}
        for i in net.sgen.index:
            if net.bus.at[net.sgen.at[i, "bus"], "name"] in north:
                net.sgen.at[i, "p_mw"] *= 1.5
        _redispatch_conventional(net, net["_scenario"])
        return net

    pv = pd.concat([
        _pv_curve(_base, "base"),
        _pv_curve(_base_north15, "base + 1.5x northern wind"),
    ], ignore_index=True)
    save_table(pv, "pv_curves", SUB)

    margins = []
    for case, g in pv.groupby("pv_case"):
        conv = g[g.converged]
        if conv.empty:
            continue
        lam_nose = float(conv.lam.max())
        load_nose = float(conv.total_load_mw.max())
        load_base = float(conv.total_load_mw.min())
        margins.append(dict(case=case, lambda_nose=lam_nose,
                            load_nose_mw=load_nose,
                            active_power_margin_mw=load_nose - load_base,
                            active_power_margin_pct=100 * (lam_nose - 1)))
    md = pd.DataFrame(margins)
    save_table(md, "pv_margins", SUB)
    for _, r in md.iterrows():
        print(f"  P-V [{r['case']:26s}]  nose at lambda={r['lambda_nose']:.2f}  "
              f"-> margin {r['active_power_margin_mw']:.0f} MW "
              f"({r['active_power_margin_pct']:.0f}%)")

    # --- Q-V ---
    qv = pd.concat([_qv_curve(b) for b in S["qv_bus"]], ignore_index=True)
    save_table(qv, "qv_curves", SUB)
    qmins = []
    for bus, g in qv.groupby("bus"):
        c = g[g.converged]
        if c.empty:
            continue
        q_absorb_limit = float(c.q_injected_mvar.min())   # most it can absorb
        v_at_absorb = float(c.loc[c.q_injected_mvar.idxmin(), "vm_pu"])
        # slope dV/dQ near the operating point (Q ~ 0) - low slope = weak bus
        near = c[c.q_injected_mvar.abs() <= 600].sort_values("q_injected_mvar")
        slope = (float(near.vm_pu.iloc[-1] - near.vm_pu.iloc[0]) /
                 max(float(near.q_injected_mvar.iloc[-1] - near.q_injected_mvar.iloc[0]), 1e-6)
                 ) if len(near) >= 2 else float("nan")
        qmins.append(dict(bus=bus,
                          q_absorb_limit_mvar=q_absorb_limit,
                          v_at_absorb_limit_pu=v_at_absorb,
                          dvdq_pu_per_gvar=slope * 1000.0,
                          reactive_margin_mvar=abs(q_absorb_limit)))
    qm = pd.DataFrame(qmins)
    save_table(qm, "qv_margins", SUB)
    for _, r in qm.iterrows():
        print(f"  Q-V [{r['bus']:8s}]  can absorb down to Q={r['q_absorb_limit_mvar']:+.0f} Mvar "
              f"(V={r['v_at_absorb_limit_pu']:.3f})  |  sensitivity dV/dQ = "
              f"{r['dvdq_pu_per_gvar']:.4f} pu/Gvar")

    if make_figures:
        _fig_pv(pv)
        _fig_qv(qv)

    write_report(_report(pv, md, qv, qm), "s06_voltage_stability")
    return pv, md, qv, qm


def _fig_pv(pv):
    fig, ax = new_fig(9, 5.5)
    for case, g in pv[pv.converged].groupby("pv_case"):
        for b in S["monitor_buses"]:
            col = f"V_{b}"
            if col in g:
                ax.plot(g.total_load_mw / 1000, g[col], "-o", ms=3,
                        label=f"{b}  [{case}]")
    ax.set_xlabel("total system load  [GW]")
    ax.set_ylabel("bus voltage  [pu]")
    ax.set_title("Stage 6 - P-V curves at import-dependent buses\n"
                 "(load scaled up uniformly until voltage collapse)")
    ax.grid(alpha=0.3); ax.legend(fontsize=7)
    save_fig(fig, f"{SUB}/pv_curves")


def _fig_qv(qv):
    fig, ax = new_fig(9, 5.5)
    for bus, g in qv[qv.converged].groupby("bus"):
        ax.plot(g.q_injected_mvar / 1000, g.vm_pu, "-o", ms=3, label=bus)
    ax.axvline(0, color="k", lw=0.6)
    ax.set_xlabel("reactive power injected at the bus  [Gvar]  (+ = capacitive)")
    ax.set_ylabel("bus voltage  [pu]")
    ax.set_title("Stage 6 - Q-V curves\n(the minimum is the reactive stability limit)")
    ax.grid(alpha=0.3); ax.legend()
    save_fig(fig, f"{SUB}/qv_curves")


def _report(pv, md, qv, qm):
    lines = [
        "# Stage 6 - Voltage stability", "",
        "Auto-generated by `python/analysis/s06_voltage_stability.py`.", "",
        "## P-V (active-power margin)", "",
        md.round(2).to_markdown(index=False), "",
        "The **active-power margin** is how much more load the system can serve",
        "before the power flow no longer has a solution (voltage collapse). A",
        "healthy transmission system keeps this comfortably above the largest",
        "credible demand forecast + contingency.",
        "",
        "## Q-V at the weakest buses", "",
        qm.round(4).to_markdown(index=False), "",
        "- **q_absorb_limit_mvar** - the most reactive power the bus can absorb",
        "  before the power flow stops converging (the left edge of the Q-V",
        "  curve). Its magnitude is the reactive margin against loss of local",
        "  support.",
        "- **dV/dQ** - how much the bus voltage moves per Gvar injected near the",
        "  operating point. A *small* slope means the bus is electrically strong;",
        "  a *large* slope means it is weak and voltage-sensitive to reactive",
        "  balance.",
        "",
        "## Reading",
        "- Compare the two P-V cases: if **`base + 1.5x northern wind`** has a",
        "  *smaller* margin than `base`, then adding northern wind erodes the",
        "  southern voltage-stability margin - because the extra north->south flow",
        "  consumes reactive power in the corridors and leaves the southern load",
        "  pockets weaker. If the margins are similar, the synchronous condensers",
        "  and shunt compensation are doing their job.",
        "- A shrinking reactive margin is the argument for **more dynamic reactive",
        "  support in the south** (STATCOMs, grid-forming storage, retained",
        "  synchronous machines) as conventional plants there close.",
        "",
        "Figures: `results/figures/s06/pv_curves.png`, `qv_curves.png`.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    run()
