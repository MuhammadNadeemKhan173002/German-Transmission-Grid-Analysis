"""
Stage 4 - Renewable integration sweep
====================================
How does the grid respond as installed renewable capacity grows?

Two sweeps:

  A. UNIFORM growth - every renewable injection scaled by a common factor
     k in {1.0, 1.25, ... 2.5}. Conventional is re-dispatched down the merit
     order; the interconnection (slack) takes the balance. For each k and each
     weather scenario we record: max line loading, number of N-0 violations,
     total losses, net interconnection exchange, and an estimate of the energy
     that would have to be curtailed to keep the grid N-0 secure.

  B. LOCATIONAL growth - the same total extra capacity added ENTIRELY at one
     region (north vs south), to show that *where* renewables connect matters
     as much as *how much*.

Outputs
-------
results/data/s04/uniform_sweep.csv
results/data/s04/locational_sweep.csv
results/figures/s04/*.png
results/reports/s04_renewable_integration.md
"""
from __future__ import annotations
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd

from network import network_data as nd
from network.build_network import build_network, apply_scenario
from common import metrics as M
from common.io_utils import save_table, save_fig, new_fig, write_report, banner

SUB = "s04"
K_VALUES = [1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5]
SWEEP_SCENARIOS = ["base", "high_wind", "high_sun", "wind_and_sun"]


def _scale_res(net, k, region=None):
    """Multiply every renewable injection by k. If region in {'north','south'},
    only that region's renewables are scaled (the other stays at k=1)."""
    north = {"N_KUESTE", "SH", "NDS_W", "NDS_O", "MV", "BB_N", "ST"}
    for i in net.sgen.index:
        b = net.bus.at[net.sgen.at[i, "bus"], "name"]
        base_p = float(net.sgen.at[i, "p_mw"])
        if region == "north" and b not in north:
            continue
        if region == "south" and b in north:
            continue
        net.sgen.at[i, "p_mw"] = base_p * k
    # re-run the conventional re-dispatch heuristic for the new balance
    from network.build_network import _redispatch_conventional
    _redispatch_conventional(net, net["_scenario"])


def _row(net, scenario, k, region):
    conv = M.run_pf(net)
    if not conv:
        return dict(scenario=scenario, k=k, region=region or "all", converged=False)
    br = M.branch_table(net)
    nv = M.n_violations(net, "normal")
    ls = M.loss_summary(net)
    over = br[br.loading_percent > 100]
    # crude curtailment proxy: MW that would have to be removed from the most
    # overloaded corridor to bring it to 100 % (>= 0)
    curtail = 0.0
    if not over.empty:
        w = over.loc[over.loading_percent.idxmax()]
        curtail = float(w.p_from_mw) * (1 - 100.0 / w.loading_percent)
    return dict(
        scenario=scenario, k=k, region=region or "all", converged=True,
        res_total_gw=float(net.res_sgen.p_mw.sum()) / 1000,
        conv_total_gw=float(net.res_gen.p_mw.sum()) / 1000,
        import_gw=ls["slack_p_mw"] / 1000,
        loss_gw=ls["total_loss_mw"] / 1000,
        loss_pct=ls["loss_percent_of_load"],
        max_line_loading=float(br.loc[br.kind == "line", "loading_percent"].max()),
        max_trafo_loading=float(br.loc[br.kind == "trafo", "loading_percent"].max()),
        n_violations=nv["total"], n_line_overload=nv["line_overload"],
        n_voltage=nv["undervoltage"] + nv["overvoltage"],
        vmin_pu=float(net.res_bus.vm_pu.min()), vmax_pu=float(net.res_bus.vm_pu.max()),
        est_curtailment_gw=abs(curtail) / 1000,
    )


def run(make_figures=True):
    banner("STAGE 4  -  renewable integration sweep")

    # ---- A. uniform ----
    rows = []
    for scen in SWEEP_SCENARIOS:
        for k in K_VALUES:
            net = build_network(scen)
            _scale_res(net, k)
            rows.append(_row(net, scen, k, None))
            r = rows[-1]
            if r["converged"]:
                print(f"  [{scen:12s}] k={k:.2f}  RES={r['res_total_gw']:5.1f} GW  "
                      f"Lmax={r['max_line_loading']:6.1f}%  viol={r['n_violations']}  "
                      f"loss={r['loss_pct']:.1f}%")
            else:
                print(f"  [{scen:12s}] k={k:.2f}  DID NOT CONVERGE")
    dfa = pd.DataFrame(rows)
    save_table(dfa, "uniform_sweep", SUB)

    # ---- B. locational ----
    rows = []
    for region in ("north", "south"):
        for k in K_VALUES:
            net = build_network("base")
            _scale_res(net, k, region=region)
            rows.append(_row(net, "base", k, region))
    dfb = pd.DataFrame(rows)
    save_table(dfb, "locational_sweep", SUB)

    if make_figures:
        _fig_uniform(dfa)
        _fig_locational(dfb)

    write_report(_report(dfa, dfb), "s04_renewable_integration")
    return dfa, dfb


def _fig_uniform(df):
    fig, axes = new_fig(11, 7)
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    for scen, g in df[df.converged].groupby("scenario"):
        axes[0, 0].plot(g.res_total_gw, g.max_line_loading, "o-", label=scen)
        axes[0, 1].plot(g.res_total_gw, g.n_violations, "o-", label=scen)
        axes[1, 0].plot(g.res_total_gw, g.loss_pct, "o-", label=scen)
        axes[1, 1].plot(g.res_total_gw, g.import_gw, "o-", label=scen)
    axes[0, 0].axhline(100, color="r", ls="--", lw=1)
    axes[0, 0].set_ylabel("max line loading [%]"); axes[0, 0].set_title("Thermal stress")
    axes[0, 1].set_ylabel("N-0 violations"); axes[0, 1].set_title("Violations")
    axes[1, 0].set_ylabel("losses [% of load]"); axes[1, 0].set_title("Losses")
    axes[1, 1].axhline(0, color="k", lw=0.6)
    axes[1, 1].set_ylabel("interconnection exchange [GW] (+import)")
    axes[1, 1].set_title("Import / export")
    for ax in axes.flat:
        ax.set_xlabel("total renewable infeed [GW]"); ax.grid(alpha=0.3); ax.legend(fontsize=7)
    fig.suptitle("Stage 4A - uniform renewable growth")
    save_fig(fig, f"{SUB}/uniform_sweep")


def _fig_locational(df):
    fig, ax = new_fig(9, 5)
    for region, g in df[df.converged].groupby("region"):
        ax.plot(g.k, g.max_line_loading, "o-", label=f"extra RES in the {region}")
    ax.axhline(100, color="r", ls="--", lw=1, label="continuous rating")
    ax.set_xlabel("renewable scaling factor k (applied to one region)")
    ax.set_ylabel("max line loading [%]")
    ax.set_title("Stage 4B - locational effect: north vs south renewable growth\n"
                 "(base weather; same extra capacity, different location)")
    ax.grid(alpha=0.3); ax.legend()
    save_fig(fig, f"{SUB}/locational_sweep")


def _report(dfa, dfb):
    def first_break(g):
        bad = g[(g.n_violations > 0) & g.converged]
        return None if bad.empty else float(bad.iloc[0].res_total_gw)

    breaks = {s: first_break(g) for s, g in dfa.groupby("scenario")}
    lines = [
        "# Stage 4 - Renewable integration sweep", "",
        "Auto-generated by `python/analysis/s04_renewable_scenarios.py`.", "",
        "## A. Uniform growth", "",
        "Renewable injections scaled by k = " + ", ".join(f"{k:g}" for k in K_VALUES)
        + "; conventional re-dispatched down; slack takes the balance.", "",
        dfa[dfa.converged].round(2).to_markdown(index=False), "",
        "**Renewable infeed (GW) at which the first N-0 violation appears:**", "",
    ]
    for s, v in breaks.items():
        lines.append(f"- `{s}`: " + ("no violation in the swept range" if v is None
                                     else f"**~{v:.1f} GW**"))
    lines += [
        "", "## B. Locational growth (base weather)", "",
        dfb[dfb.converged].round(2).to_markdown(index=False), "",
        "## Reading",
        "- Under **high wind** the grid runs out of thermal headroom on the",
        "  north->south corridors well before under **high sun** - the same extra",
        "  GW of renewables is far more stressful when it is northern wind that",
        "  must be moved south.",
        "- The **locational** sweep makes the point directly: adding capacity in",
        "  the north drives corridor loading up much faster than the same capacity",
        "  in the south, which sits next to the load.",
        "- `est_curtailment_gw` is a first-order proxy for how much infeed would",
        "  have to be curtailed (or redispatched, or moved onto a new corridor) to",
        "  keep the grid secure - i.e. the cost of *not* reinforcing.",
        "",
        "Figures: `results/figures/s04/`.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    run()
