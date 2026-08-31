"""
Stage 2 - Base-case AC load flow
===============================
Solves every operating scenario and produces the base-case grid assessment:

  * bus voltages V_i and angles delta_i
  * line and transformer active/reactive flows and loading
  * total active-power losses
  * lowest-voltage buses, highest-loaded branches
  * the interconnection (slack) exchange and the generation balance

Outputs
-------
results/data/s02/bus_<scenario>.csv
results/data/s02/branch_<scenario>.csv
results/data/s02/summary.csv
results/data/s02/scenario_generation_balance.csv
results/figures/s02/*.png
results/reports/s02_base_case.md
"""
from __future__ import annotations
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd

from network import network_data as nd
from network.build_network import build_network
from network.plot_network import make_map, make_result_map
from common import metrics as M
from common.io_utils import save_table, save_json, save_fig, new_fig, write_report, banner


SUB = "s02"


def _generation_balance(net, sc) -> dict:
    by_fuel = {}
    for i in net.gen.index:
        f = net.gen.at[i, "_fuel"]
        by_fuel[f] = by_fuel.get(f, 0.0) + float(net.res_gen.at[i, "p_mw"])
    by_res = {}
    for i in net.sgen.index:
        t = net.sgen.at[i, "type"]
        by_res[t] = by_res.get(t, 0.0) + float(net.res_sgen.at[i, "p_mw"])
    ls = M.loss_summary(net)
    row = dict(scenario=sc.name, label=sc.label,
               load_mw=float(net.load.p_mw.sum()),
               import_mw=ls["slack_p_mw"],
               loss_mw=ls["total_loss_mw"],
               loss_pct=ls["loss_percent_of_load"])
    row.update({f"gen_{k}_mw": v for k, v in by_fuel.items()})
    row.update({f"res_{k}_mw": v for k, v in by_res.items()})
    row["conv_total_mw"] = sum(by_fuel.values())
    row["res_total_mw"] = sum(by_res.values())
    return row


def run(make_figures=True) -> pd.DataFrame:
    banner("STAGE 2  -  base-case load flow (all scenarios)")
    if make_figures:
        make_map()

    summary_rows, balance_rows = [], []
    for sc in nd.SCENARIOS:
        net = build_network(sc.name)
        ok = M.run_pf(net)
        if not ok:
            print(f"  [{sc.name:14s}] DID NOT CONVERGE")
            summary_rows.append(dict(scenario=sc.name, converged=False))
            continue

        bt = M.bus_table(net)
        br = M.branch_table(net)
        save_table(bt, f"bus_{sc.name}", SUB)
        save_table(br, f"branch_{sc.name}", SUB)

        ls = M.loss_summary(net)
        nvi = M.n_violations(net, "normal")
        worst_v = bt.nsmallest(3, "vm_pu")[["name", "vm_pu"]].to_dict("records")
        worst_l = br.nlargest(3, "loading_percent")[["name", "loading_percent"]].to_dict("records")

        summary_rows.append(dict(
            scenario=sc.name, label=sc.label, converged=True,
            vmin_pu=float(bt.vm_pu.min()), vmax_pu=float(bt.vm_pu.max()),
            vmin_bus=bt.loc[bt.vm_pu.idxmin(), "name"],
            max_line_loading=float(br.loc[br.kind == "line", "loading_percent"].max()),
            max_line=br.loc[br.loc[br.kind == "line", "loading_percent"].idxmax(), "name"],
            max_trafo_loading=float(br.loc[br.kind == "trafo", "loading_percent"].max()),
            total_loss_mw=ls["total_loss_mw"], loss_pct=ls["loss_percent_of_load"],
            import_mw=ls["slack_p_mw"],
            n_violations=nvi["total"], n_undervoltage=nvi["undervoltage"],
            n_overvoltage=nvi["overvoltage"], n_line_overload=nvi["line_overload"],
        ))
        balance_rows.append(_generation_balance(net, sc))

        print(f"  [{sc.name:14s}] V {bt.vm_pu.min():.3f}-{bt.vm_pu.max():.3f}  "
              f"Lmax {br.loc[br.kind=='line','loading_percent'].max():5.1f}%  "
              f"loss {ls['total_loss_mw']:5.0f} MW  "
              f"import {ls['slack_p_mw']:+6.0f} MW  "
              f"viol {nvi['total']}")

        if make_figures:
            make_result_map(net, f"{SUB}/map_{sc.name}",
                            f"{sc.label}\nline loading / bus voltage")

    summ = pd.DataFrame(summary_rows)
    bal = pd.DataFrame(balance_rows)
    save_table(summ, "summary", SUB)
    save_table(bal, "scenario_generation_balance", SUB)

    if make_figures and not bal.empty:
        _fig_generation_stack(bal)
        _fig_loading_by_scenario()

    write_report(_report(summ, bal), "s02_base_case")
    return summ


# ----------------------------------------------------------------------
# figures
# ----------------------------------------------------------------------
def _fig_generation_stack(bal: pd.DataFrame):
    fuels = [c for c in bal.columns if c.startswith("gen_")] + \
            [c for c in bal.columns if c.startswith("res_") and c.endswith("_mw")]
    fuels = [c for c in fuels if c not in ("res_total_mw",)]
    fig, ax = new_fig(9.5, 5.0)
    x = np.arange(len(bal))
    bottom = np.zeros(len(bal))
    for c in fuels:
        vals = bal[c].fillna(0).to_numpy() / 1000.0
        ax.bar(x, vals, bottom=bottom, label=c.replace("gen_", "").replace("res_", "RES:").replace("_mw", ""))
        bottom += vals
    ax.plot(x, bal["load_mw"].to_numpy() / 1000.0, "k_", ms=30, mew=2.5, label="load")
    ax.set_xticks(x); ax.set_xticklabels(bal["scenario"], rotation=20, ha="right")
    ax.set_ylabel("GW"); ax.set_title("Generation mix and load by scenario")
    ax.legend(fontsize=7, ncol=2, loc="upper right")
    ax.grid(alpha=0.3, axis="y")
    save_fig(fig, f"{SUB}/generation_mix")


def _fig_loading_by_scenario():
    fig, ax = new_fig(9.5, 5.0)
    for sc in nd.SCENARIOS:
        net = build_network(sc.name)
        if not M.run_pf(net):
            continue
        ld = np.sort(net.res_line["loading_percent"].to_numpy())[::-1]
        ax.plot(np.arange(1, len(ld) + 1), ld, marker="o", ms=3, label=sc.name)
    ax.axhline(100, color="r", ls="--", lw=1, label="continuous rating")
    ax.set_xlabel("line rank (most to least loaded)")
    ax.set_ylabel("loading  [%]")
    ax.set_title("Line loading profile - base case vs scenarios (N-0)")
    ax.legend(fontsize=8); ax.grid(alpha=0.3)
    save_fig(fig, f"{SUB}/line_loading_profile")


# ----------------------------------------------------------------------
# report
# ----------------------------------------------------------------------
def _report(summ: pd.DataFrame, bal: pd.DataFrame) -> str:
    s = nd.summary()
    L = nd.LIMITS
    lines = [
        "# Stage 2 - Base-case load flow",
        "",
        "Auto-generated by `python/analysis/s02_base_loadflow.py`.",
        "",
        "## Model",
        f"- Buses: {s['n_bus']}  ({s['n_bus_380']} at 380 kV, {s['n_bus_220']} at 220 kV)",
        f"- Lines: {s['n_line']}  |  Transformers: {s['n_trafo']}",
        f"- Conventional units: {s['n_conv_gen']}  |  Renewable injections: {s['n_res_gen']}",
        f"- Peak load: {s['peak_load_gw']} GW  |  Conventional P_max: {s['conv_pmax_gw']} GW",
        f"- Installed wind (modelled): {s['wind_installed_gw']} GW  |  PV: {s['pv_installed_gw']} GW",
        "",
        "## Limits used",
        f"- Voltage (normal): {L['vm_pu_min_normal']} - {L['vm_pu_max_normal']} pu",
        f"- Line / transformer loading (normal): {L['line_loading_max_normal']}% / {L['trafo_loading_max_normal']}%",
        "",
        "## Results by scenario",
        "",
        summ.to_markdown(index=False) if not summ.empty else "_(no converged scenarios)_",
        "",
        "## Generation balance (MW)",
        "",
        bal.round(0).to_markdown(index=False) if not bal.empty else "",
        "",
        "## Reading",
        "- The **base** case is the reference operating point (Stages 2-3).",
        "- **high_wind** is expected to show north->south corridor stress:",
        "  the wind-rich north exports through a limited number of 380 kV corridors",
        "  toward the load-heavy south. This is the defining constraint of the real grid.",
        "- **high_sun** relaxes the grid (southern PV supplies southern load locally).",
        "- **dunkelflaute** stresses *adequacy* (conventional + import), not the wires.",
        "",
        "See `results/figures/s02/` for the coloured network maps and the loading profiles.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    run()
