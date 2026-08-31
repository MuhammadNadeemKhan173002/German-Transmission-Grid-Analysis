"""
Stage 3 - N-1 contingency analysis
================================
For a chosen scenario, take out one transmission element at a time (each line,
each transformer), re-solve the AC power flow, and record every voltage or
thermal-loading violation in the post-contingency state.

For every contingency we report:
  * did the power flow still converge?
  * bus voltage violations (against the wider N-1 band)
  * line / transformer overloads (against the N-1 short-term ceiling)
  * a scalar severity index
Then the contingencies are ranked: the "critical contingencies" are the ones
whose loss drives the system past its limits.

Outputs
-------
results/data/s03/n1_<scenario>.csv            one row per contingency
results/data/s03/n1_violations_<scenario>.csv  one row per (contingency, violation)
results/data/s03/n1_critical_<scenario>.csv    ranked critical contingencies
results/figures/s03/*.png
results/reports/s03_n1_<scenario>.md
"""
from __future__ import annotations
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import copy
import numpy as np
import pandas as pd
import pandapower as pp

from network import network_data as nd
from network.build_network import build_network
from common import metrics as M
from common.io_utils import save_table, save_fig, new_fig, write_report, banner


SUB = "s03"


def _contingency_list(net):
    """The credible single contingencies.

    A transmission *corridor* is modelled here as one branch element with
    ``parallel`` circuits. The realistic single contingency is the loss of
    **one circuit**, not the whole corridor:

      * parallel > 1  ->  contingency = 'lose one circuit'  (parallel -= 1)
      * parallel == 1 ->  contingency = 'lose the line'      (out of service)

    (Losing an entire double-circuit tower is a separate, more severe study
    and is noted as an extension in the report.)
    """
    items = []
    for i in net.line.index:
        par = int(net.line.at[i, "parallel"])
        mode = "circuit" if par > 1 else "full"
        items.append(("line", i, net.line.at[i, "name"], mode))
    for i in net.trafo.index:
        par = int(net.trafo.at[i, "parallel"])
        mode = "unit" if par > 1 else "full"
        items.append(("trafo", i, net.trafo.at[i, "name"], mode))
    return items


def _apply_outage(net, kind, idx, mode):
    tbl = net.line if kind == "line" else net.trafo
    if mode in ("circuit", "unit"):
        tbl.at[idx, "parallel"] = int(tbl.at[idx, "parallel"]) - 1
    else:
        tbl.at[idx, "in_service"] = False


def run_n1(scenario="high_wind", make_figures=True) -> pd.DataFrame:
    banner(f"STAGE 3  -  N-1 contingency analysis  [scenario: {scenario}]")
    base = build_network(scenario)
    ok0 = M.run_pf(base)
    if not ok0:
        raise RuntimeError(f"base scenario {scenario} does not converge; fix Stage 2 first")

    base_si = M.severity_index(base, "normal")
    n_pre = M.n_violations(base, "normal")
    print(f"  pre-contingency: SI={base_si:.1f}  violations={n_pre['total']}")

    rows, viol_rows = [], []
    for kind, idx, name, mode in _contingency_list(base):
        net = copy.deepcopy(base)
        _apply_outage(net, kind, idx, mode)

        conv = M.run_pf(net)
        if not conv:
            rows.append(dict(contingency=f"{kind}:{name}", kind=kind, element=name,
                             mode=mode,
                             converged=False, severity=1e6, n_violations=np.nan,
                             n_undervoltage=np.nan, n_overvoltage=np.nan,
                             n_line_overload=np.nan, n_trafo_overload=np.nan,
                             max_line_loading=np.nan, min_vm_pu=np.nan, max_vm_pu=np.nan))
            viol_rows.append(dict(contingency=f"{kind}:{name}", type="non_convergence",
                                  element="-", value=np.nan, limit=np.nan, margin=np.nan))
            continue

        si = M.severity_index(net, "n1")
        nv = M.n_violations(net, "n1")
        vdf = M.check_violations(net, "n1")
        for _, r in vdf.iterrows():
            viol_rows.append(dict(contingency=f"{kind}:{name}", **r.to_dict()))

        rows.append(dict(
            contingency=f"{kind}:{name}", kind=kind, element=name, mode=mode,
            converged=True,
            severity=si, n_violations=nv["total"],
            n_undervoltage=nv["undervoltage"], n_overvoltage=nv["overvoltage"],
            n_line_overload=nv["line_overload"], n_trafo_overload=nv["trafo_overload"],
            max_line_loading=float(net.res_line.loading_percent.max()),
            min_vm_pu=float(net.res_bus.vm_pu.min()),
            max_vm_pu=float(net.res_bus.vm_pu.max()),
        ))

    df = pd.DataFrame(rows).sort_values("severity", ascending=False).reset_index(drop=True)
    vdf = pd.DataFrame(viol_rows)
    save_table(df, f"n1_{scenario}", SUB)
    if not vdf.empty:
        save_table(vdf, f"n1_violations_{scenario}", SUB)

    critical = df[(df["severity"] > 1e-6) | (~df["converged"])].copy()
    critical["rank"] = np.arange(1, len(critical) + 1)
    save_table(critical, f"n1_critical_{scenario}", SUB)

    n_secure = int((df["severity"] <= 1e-6).sum())
    n_div = int((~df["converged"]).sum())
    print(f"  {len(df)} contingencies:  {n_secure} secure  |  "
          f"{len(critical) - n_div} with violations  |  {n_div} non-convergent")
    if len(critical):
        print("  most critical:")
        for _, r in critical.head(6).iterrows():
            tag = "DIVERGED" if not r["converged"] else f"SI={r['severity']:.0f}"
            print(f"    {r['contingency']:16s}  {tag:12s}  "
                  f"Lmax={r['max_line_loading']:.0f}%  Vmin={r['min_vm_pu']:.3f}")

    if make_figures:
        _fig_severity(df, scenario)
        _fig_worst_contingency(base, critical, scenario)

    write_report(_report(df, critical, vdf, scenario, base_si, n_pre), f"s03_n1_{scenario}")
    return df


# ----------------------------------------------------------------------
def _fig_severity(df: pd.DataFrame, scenario: str):
    d = df[df["converged"]].sort_values("severity", ascending=False)
    fig, ax = new_fig(10, 5)
    colors = ["#a5342f" if s > 1e-6 else "#4a7a4a" for s in d["severity"]]
    ax.bar(range(len(d)), d["severity"], color=colors)
    ax.set_xticks(range(len(d)))
    ax.set_xticklabels(d["element"], rotation=90, fontsize=6)
    ax.set_ylabel("severity index  (0 = secure)")
    ax.set_title(f"N-1 contingency severity - scenario '{scenario}'  "
                 f"({(d['severity']>1e-6).sum()} critical of {len(df)})")
    ax.grid(alpha=0.3, axis="y")
    save_fig(fig, f"{SUB}/severity_{scenario}")


def _fig_worst_contingency(base, critical: pd.DataFrame, scenario: str):
    if critical.empty:
        return
    worst = critical.iloc[0]
    net = copy.deepcopy(base)
    kind, name, mode = worst["kind"], worst["element"], worst.get("mode", "full")
    tbl = net.line if kind == "line" else net.trafo
    idx = tbl.index[tbl["name"] == name][0]
    _apply_outage(net, kind, idx, mode)
    if not M.run_pf(net):
        return
    from network.plot_network import make_result_map
    make_result_map(net, f"{SUB}/worst_{scenario}",
                    f"Scenario '{scenario}' - worst N-1: loss of {kind} {name}")


# ----------------------------------------------------------------------
def _report(df, critical, vdf, scenario, base_si, n_pre) -> str:
    L = nd.LIMITS
    lines = [
        f"# Stage 3 - N-1 contingency analysis  ('{scenario}')",
        "",
        "Auto-generated by `python/analysis/s03_n1_contingency.py`.",
        "",
        "## Method",
        "Each line and each transformer is taken out of service in turn; the AC",
        "power flow is re-solved and the post-contingency state is checked against",
        "the wider N-1 limits:",
        f"- voltage {L['vm_pu_min_n1']} - {L['vm_pu_max_n1']} pu",
        f"- line loading up to {L['line_loading_max_n1']}% (short-term rating)",
        f"- transformer loading up to {L['trafo_loading_max_n1']}%",
        "",
        f"Pre-contingency (N-0) severity index: **{base_si:.1f}**  "
        f"({n_pre['total']} violations).",
        "",
        "## Summary",
        "",
        f"- Contingencies tested: **{len(df)}**",
        f"- Secure (no violation): **{int((df['severity'] <= 1e-6).sum())}**",
        f"- With violations: **{int(((df['severity'] > 1e-6) & df['converged']).sum())}**",
        f"- Non-convergent (voltage collapse / islanding): **{int((~df['converged']).sum())}**",
        "",
        "## Critical contingencies (ranked by severity)",
        "",
        (critical[["rank", "contingency", "converged", "severity",
                   "max_line_loading", "min_vm_pu", "n_line_overload",
                   "n_undervoltage"]].round(2).to_markdown(index=False)
         if not critical.empty else "_none - the grid is N-1 secure in this scenario._"),
        "",
    ]
    if not vdf.empty and "type" in vdf.columns:
        top_elem = (vdf[vdf["type"].isin(["line_overload", "undervoltage",
                                          "overvoltage", "trafo_overload"])]
                    .groupby("element").size().sort_values(ascending=False).head(10))
        lines += ["## Elements most often driven into violation", "",
                  top_elem.to_frame("count").to_markdown(), ""]
    lines += [
        "## Interpretation",
        "- A **line** whose own outage overloads a *parallel* corridor is a classic",
        "  N-1 weak point - the remaining circuits cannot carry the redirected flow.",
        "- **Non-convergent** contingencies usually mean the outage islands part of",
        "  the grid or removes the last voltage-support path to a load pocket.",
        "- The critical set is where **grid reinforcement** (a new circuit, a series",
        "  device, or an HVDC overlay) would be targeted - and it is exactly the set",
        "  that **limits renewable hosting capacity** in Stage 5.",
        "",
        f"Figures: `results/figures/{SUB}/severity_{scenario}.png`, "
        f"`worst_{scenario}.png`.",
    ]
    return "\n".join(lines)


def run_all_scenarios(scenarios=("base", "high_wind", "wind_and_sun", "dunkelflaute")):
    """Run the N-1 study for several scenarios and write a cross-scenario
    summary of how many contingencies are critical in each."""
    summ = []
    for scn in scenarios:
        try:
            df = run_n1(scn)
        except RuntimeError as e:
            print(f"  [{scn}] skipped: {e}")
            continue
        n_crit = int(((df["severity"] > 1e-6) & df["converged"]).sum())
        n_div = int((~df["converged"]).sum())
        summ.append(dict(scenario=scn, n_contingencies=len(df),
                         n_secure=int((df["severity"] <= 1e-6).sum()),
                         n_critical=n_crit, n_nonconvergent=n_div,
                         worst=df.iloc[0]["contingency"],
                         worst_severity=float(df.iloc[0]["severity"])))
    s = pd.DataFrame(summ)
    save_table(s, "n1_cross_scenario_summary", SUB)
    banner("N-1 cross-scenario summary")
    print(s.to_string(index=False))
    return s


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "all":
        run_all_scenarios()
    else:
        run_n1(sys.argv[1] if len(sys.argv) > 1 else "high_wind")
