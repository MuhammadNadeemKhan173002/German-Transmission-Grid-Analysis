"""
Stage 5 - Renewable hosting capacity
===================================
For every candidate connection bus: how much *additional* renewable generation
can be connected there before a grid constraint is violated?

Method (stepwise search, then bisection refine):
  1. Start from a weather scenario (high_wind for northern buses, high_sun for
     southern PV buses - the binding case).
  2. Add a new renewable injection at the candidate bus, ramp it up in
     `step_mw` increments, re-solving the AC power flow each step.
  3. The hosting capacity is the largest injection for which:
        - the N-0 state has no voltage or thermal violation, AND
        - (if HOSTING['n1_constrained']) every single-circuit N-1 contingency
          also stays inside the N-1 limits.
  4. Record the binding constraint (which element, which contingency).

Outputs
-------
results/data/s05/hosting_capacity.csv
results/data/s05/hosting_binding_constraints.csv
results/figures/s05/*.png
results/reports/s05_hosting_capacity.md
"""
from __future__ import annotations
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import copy
import numpy as np
import pandas as pd

from network import network_data as nd
from network.build_network import build_network, add_new_res, set_new_res
from common import metrics as M
from common.io_utils import save_table, save_fig, new_fig, write_report, banner

SUB = "s05"
H = nd.HOSTING


# ---- a fast N-1 screen (single-circuit outages only) ------------------
N1_SCREEN_THRESHOLD = 62.0   # only screen branches loaded above this now


def _n1_secure_simple(net):
    """Screen single-circuit N-1 for lines+trafos that are already loaded above
    N1_SCREEN_THRESHOLD (the only ones that could plausibly be pushed into
    violation by one more circuit outage)."""
    worst = ""
    for i in net.line.index:
        if net.res_line.at[i, "loading_percent"] <= N1_SCREEN_THRESHOLD:
            continue
        n2 = copy.deepcopy(net)
        par = int(n2.line.at[i, "parallel"])
        if par > 1:
            n2.line.at[i, "parallel"] = par - 1
        else:
            n2.line.at[i, "in_service"] = False
        if not M.run_pf(n2) or M.severity_index(n2, "n1") > 1e-6:
            return False, f"L:{net.line.at[i,'name']}"
    for i in net.trafo.index:
        if net.res_trafo.at[i, "loading_percent"] <= N1_SCREEN_THRESHOLD:
            continue
        n2 = copy.deepcopy(net)
        par = int(n2.trafo.at[i, "parallel"])
        if par > 1:
            n2.trafo.at[i, "parallel"] = par - 1
        else:
            n2.trafo.at[i, "in_service"] = False
        if not M.run_pf(n2) or M.severity_index(n2, "n1") > 1e-6:
            return False, f"T:{net.trafo.at[i,'name']}"
    return True, worst


def _binding(net, state):
    v = M.check_violations(net, state)
    if v.empty:
        return "-"
    w = v.loc[v["margin"].idxmax()]
    return f"{w['type']}@{w['element']}"


def _hosting_at(bus, scenario, n1=True):
    net = build_network(scenario)
    if not M.run_pf(net):
        return dict(bus=bus, scenario=scenario, hosting_mw=np.nan, note="base diverges")
    sg = add_new_res(net, bus, 0.0, name=f"HC_{bus}")

    step = H["step_mw"]
    last_ok = 0.0
    binding_n0 = binding_n1 = "-"
    p = step
    while p <= H["max_probe_mw"]:
        set_new_res(net, sg, p)
        if not M.run_pf(net):
            binding_n0 = "non-convergence"
            break
        if M.severity_index(net, "normal") > 1e-6:
            binding_n0 = _binding(net, "normal")
            break
        if n1:
            sec, worst = _n1_secure_simple(net)
            if not sec:
                binding_n1 = worst
                break
        last_ok = p
        p += step

    # bisection refine between last_ok and last_ok+step
    lo, hi = last_ok, min(last_ok + step, H["max_probe_mw"])
    for _ in range(6):
        mid = 0.5 * (lo + hi)
        set_new_res(net, sg, mid)
        ok = M.run_pf(net) and M.severity_index(net, "normal") <= 1e-6
        if ok and n1:
            ok, worst = _n1_secure_simple(net)
        if ok:
            lo = mid
        else:
            hi = mid
    return dict(bus=bus, scenario=scenario, hosting_mw=lo,
                binding_n0=binding_n0, binding_n1=binding_n1,
                limited_by=("N-1" if binding_n1 != "-" else
                            ("N-0" if binding_n0 != "-" else "probe ceiling")))


def run(make_figures=True):
    banner("STAGE 5  -  renewable hosting capacity")
    rows = []
    for bus in H["candidate_buses"]:
        for scen in H["eval_scenarios"]:
            r = _hosting_at(bus, scen, n1=H["n1_constrained"])
            rows.append(r)
            print(f"  {bus:12s} [{scen:9s}]  hosting = "
                  f"{r.get('hosting_mw', float('nan')):7.0f} MW   "
                  f"limited by {r.get('limited_by','?')}  "
                  f"{r.get('binding_n1','') or r.get('binding_n0','')}")
    df = pd.DataFrame(rows)
    save_table(df, "hosting_capacity", SUB)

    # best (max over eval scenarios is optimistic; min is the robust figure)
    piv = df.pivot_table(index="bus", columns="scenario", values="hosting_mw")
    piv["robust_min_mw"] = piv.min(axis=1)
    piv = piv.sort_values("robust_min_mw", ascending=False)
    save_table(piv.reset_index(), "hosting_capacity_by_bus", SUB)

    bind = df[["bus", "scenario", "limited_by", "binding_n0", "binding_n1"]]
    save_table(bind, "hosting_binding_constraints", SUB)

    if make_figures:
        _fig(piv)

    write_report(_report(df, piv), "s05_hosting_capacity")
    return df


def _fig(piv):
    fig, ax = new_fig(10, 5.5)
    b = piv.drop(columns=[c for c in piv.columns if c == "robust_min_mw"])
    x = np.arange(len(b))
    w = 0.8 / max(len(b.columns), 1)
    for j, c in enumerate(b.columns):
        ax.bar(x + j * w, b[c].to_numpy() / 1000, w, label=str(c))
    ax.set_xticks(x + 0.4 - w / 2)
    ax.set_xticklabels(b.index, rotation=35, ha="right")
    ax.set_ylabel("additional hosting capacity  [GW]")
    ax.set_title("Stage 5 - N-1-constrained renewable hosting capacity by connection bus")
    ax.legend(); ax.grid(alpha=0.3, axis="y")
    save_fig(fig, f"{SUB}/hosting_capacity")


def _report(df, piv):
    north = {"SH", "NDS_W", "MV", "BB_N", "NDS_O", "ST", "SN_LAUSITZ"}
    piv2 = piv.copy()
    piv2["region"] = ["north" if b in north else "south/centre" for b in piv2.index]
    lines = [
        "# Stage 5 - Renewable hosting capacity", "",
        "Auto-generated by `python/analysis/s05_hosting_capacity.py`.", "",
        "## Method",
        f"- Increment {H['step_mw']:.0f} MW at a time, then bisection-refine.",
        f"- Constraint: N-0 secure **and** "
        + ("N-1 secure (single-circuit outages)." if H["n1_constrained"]
           else "N-0 secure only."),
        f"- Evaluated in scenarios: {', '.join(H['eval_scenarios'])}. "
        "The robust figure is the *minimum* across them.",
        "",
        "## Hosting capacity by bus (MW)", "",
        piv.round(0).reset_index().to_markdown(index=False), "",
        "## Binding constraints", "",
        df[["bus", "scenario", "limited_by", "binding_n1", "binding_n0"]]
        .to_markdown(index=False), "",
        "## Reading",
        "- **Northern buses** are limited by the **N-1 rating of the north->south",
        "  corridors** (the redirected flow after one circuit trips overloads the",
        "  parallel circuits). Their hosting capacity is small and it is a",
        "  *network* limit, not a resource limit.",
        "- **Southern / central buses** host far more: the new infeed offsets",
        "  local load and reduces the corridor transfer, so it *relieves* the",
        "  binding constraint instead of worsening it.",
        "- This is the quantitative case for the SuedLink / SuedOstLink HVDC",
        "  corridors and for siting incentives that value southern connection.",
        "",
        "Figure: `results/figures/s05/hosting_capacity.png`.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    run()
