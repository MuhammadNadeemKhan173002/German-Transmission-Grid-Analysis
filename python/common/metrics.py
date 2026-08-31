"""
common/metrics.py
=================
Turning a solved pandapower network into tidy result tables and into
violation / severity metrics used by every stage.

Key functions
-------------
run_pf(net)                     -> solves in place, returns True/False (converged)
bus_table(net)                  -> DataFrame of bus results (V, angle, P, Q)
branch_table(net)               -> DataFrame of line + transformer results
check_violations(net, state)    -> DataFrame of limit violations ('normal'|'n1')
severity_index(net, state)      -> single scalar summarising how bad a state is
line_name / bus_name helpers
"""
from __future__ import annotations
import numpy as np
import pandas as pd
import pandapower as pp

from common.config import PP_RUNPP
from network import network_data as nd


# ----------------------------------------------------------------------
# solve
# ----------------------------------------------------------------------
def run_pf(net, **overrides) -> bool:
    """Run AC power flow with the project-standard options. Returns the
    convergence flag; never raises on non-convergence."""
    opts = dict(PP_RUNPP)
    opts.update(overrides)
    try:
        pp.runpp(net, **opts)
        return bool(net.get("converged", False))
    except pp.LoadflowNotConverged:
        return False
    except Exception:
        # last-ditch: try a flat start with more iterations
        try:
            opts2 = dict(opts, init="flat", max_iteration=100)
            pp.runpp(net, **opts2)
            return bool(net.get("converged", False))
        except Exception:
            return False


# ----------------------------------------------------------------------
# name helpers
# ----------------------------------------------------------------------
def bus_name(net, idx):
    return net.bus.at[idx, "name"]


def line_name(net, idx):
    return net.line.at[idx, "name"]


# ----------------------------------------------------------------------
# result tables
# ----------------------------------------------------------------------
def bus_table(net) -> pd.DataFrame:
    b = net.bus[["name", "vn_kv", "zone"]].copy()
    b["label"] = net.bus.get("_label", "")
    b["kind"] = net.bus.get("_kind", "")
    r = net.res_bus
    b["vm_pu"] = r["vm_pu"].values
    b["va_degree"] = r["va_degree"].values
    b["p_mw"] = r["p_mw"].values          # net injection at the bus (load convention)
    b["q_mvar"] = r["q_mvar"].values
    b["vm_kv"] = b["vm_pu"] * b["vn_kv"]
    return b.reset_index(names="bus")


def branch_table(net) -> pd.DataFrame:
    rows = []
    for i in net.line.index:
        ln = net.line.loc[i]
        rr = net.res_line.loc[i]
        rows.append(dict(
            branch=f"L:{ln['name']}", kind="line", name=ln["name"],
            from_bus=bus_name(net, ln["from_bus"]), to_bus=bus_name(net, ln["to_bus"]),
            vn_kv=net.bus.at[ln["from_bus"], "vn_kv"],
            length_km=ln["length_km"], parallel=int(ln["parallel"]),
            p_from_mw=rr["p_from_mw"], q_from_mvar=rr["q_from_mvar"],
            i_ka=rr["i_ka"], loading_percent=rr["loading_percent"],
            pl_mw=rr["pl_mw"], ql_mvar=rr["ql_mvar"],
        ))
    for i in net.trafo.index:
        tr = net.trafo.loc[i]
        rr = net.res_trafo.loc[i]
        rows.append(dict(
            branch=f"T:{tr['name']}", kind="trafo", name=tr["name"],
            from_bus=bus_name(net, tr["hv_bus"]), to_bus=bus_name(net, tr["lv_bus"]),
            vn_kv=net.bus.at[tr["hv_bus"], "vn_kv"],
            length_km=0.0, parallel=int(tr["parallel"]),
            p_from_mw=rr["p_hv_mw"], q_from_mvar=rr["q_hv_mvar"],
            i_ka=rr["i_hv_ka"], loading_percent=rr["loading_percent"],
            pl_mw=rr["pl_mw"], ql_mvar=rr["ql_mvar"],
        ))
    return pd.DataFrame(rows)


def loss_summary(net) -> dict:
    line_loss = float(net.res_line.pl_mw.sum())
    trafo_loss = float(net.res_trafo.pl_mw.sum())
    load = float(net.load.p_mw.sum())
    return dict(
        line_loss_mw=line_loss,
        trafo_loss_mw=trafo_loss,
        total_loss_mw=line_loss + trafo_loss,
        total_load_mw=load,
        loss_percent_of_load=100.0 * (line_loss + trafo_loss) / max(load, 1e-9),
        slack_p_mw=float(net.res_ext_grid.p_mw.iloc[0]),
        slack_q_mvar=float(net.res_ext_grid.q_mvar.iloc[0]),
        gen_p_mw=float(net.res_gen.p_mw.sum()) if len(net.res_gen) else 0.0,
        sgen_p_mw=float(net.res_sgen.p_mw.sum()) if len(net.res_sgen) else 0.0,
    )


# ----------------------------------------------------------------------
# violations & severity
# ----------------------------------------------------------------------
def _limits(state: str):
    L = nd.LIMITS
    if state == "n1":
        return dict(vmin=L["vm_pu_min_n1"], vmax=L["vm_pu_max_n1"],
                    line=L["line_loading_max_n1"], trafo=L["trafo_loading_max_n1"])
    return dict(vmin=L["vm_pu_min_normal"], vmax=L["vm_pu_max_normal"],
               line=L["line_loading_max_normal"], trafo=L["trafo_loading_max_normal"])


def check_violations(net, state: str = "normal") -> pd.DataFrame:
    """Return one row per limit violation. state in {'normal','n1'}."""
    lim = _limits(state)
    rows = []
    for i in net.bus.index:
        v = float(net.res_bus.at[i, "vm_pu"])
        if not np.isfinite(v):
            rows.append(dict(type="bus_nan", element=bus_name(net, i),
                             value=np.nan, limit=np.nan, margin=np.nan))
        elif v < lim["vmin"]:
            rows.append(dict(type="undervoltage", element=bus_name(net, i),
                             value=v, limit=lim["vmin"], margin=lim["vmin"] - v))
        elif v > lim["vmax"]:
            rows.append(dict(type="overvoltage", element=bus_name(net, i),
                             value=v, limit=lim["vmax"], margin=v - lim["vmax"]))
    for i in net.line.index:
        ld = float(net.res_line.at[i, "loading_percent"])
        if np.isfinite(ld) and ld > lim["line"]:
            rows.append(dict(type="line_overload", element=line_name(net, i),
                             value=ld, limit=lim["line"], margin=ld - lim["line"]))
    for i in net.trafo.index:
        ld = float(net.res_trafo.at[i, "loading_percent"])
        if np.isfinite(ld) and ld > lim["trafo"]:
            rows.append(dict(type="trafo_overload", element=net.trafo.at[i, "name"],
                             value=ld, limit=lim["trafo"], margin=ld - lim["trafo"]))
    return pd.DataFrame(rows, columns=["type", "element", "value", "limit", "margin"])


def severity_index(net, state: str = "normal") -> float:
    """A single number for how stressed a solved state is.

        SI = sum over lines/trafos of max(0, loading% - 100)          [thermal]
           + 100 * sum over buses of max(0, vmin - V) + max(0, V - vmax)  [voltage]

    Zero means no violation. Larger is worse. Used to rank N-1 contingencies.
    A non-converged state is assigned a large sentinel value.
    """
    if not net.get("converged", False):
        return 1e6
    lim = _limits(state)
    si = 0.0
    ld = net.res_line["loading_percent"].to_numpy()
    si += np.nansum(np.clip(ld - lim["line"], 0, None))
    td = net.res_trafo["loading_percent"].to_numpy()
    si += np.nansum(np.clip(td - lim["trafo"], 0, None))
    v = net.res_bus["vm_pu"].to_numpy()
    si += 100.0 * np.nansum(np.clip(lim["vmin"] - v, 0, None))
    si += 100.0 * np.nansum(np.clip(v - lim["vmax"], 0, None))
    # NaN voltages (islanded / collapsed) count as a hard violation
    si += 1000.0 * int(np.isnan(v).any())
    return float(si)


def reactive_adequacy(net, headroom_frac: float = 0.02) -> pd.DataFrame:
    """After a solve (run without strict Q-limits), flag every generator /
    synchronous condenser whose reactive output exceeds its stated capability.
    Returns one row per exceedance (empty => reactive resources are adequate)."""
    rows = []
    if not net.get("converged", False) or len(net.res_gen) == 0:
        return pd.DataFrame(rows, columns=["element", "bus", "q_mvar", "q_limit", "exceed_mvar"])
    for i in net.gen.index:
        q = float(net.res_gen.at[i, "q_mvar"])
        qmax = float(net.gen.at[i, "max_q_mvar"])
        qmin = float(net.gen.at[i, "min_q_mvar"])
        tol = headroom_frac * max(abs(qmax), abs(qmin), 1.0)
        if q > qmax + tol:
            rows.append(dict(element=net.gen.at[i, "name"],
                             bus=bus_name(net, net.gen.at[i, "bus"]),
                             q_mvar=q, q_limit=qmax, exceed_mvar=q - qmax))
        elif q < qmin - tol:
            rows.append(dict(element=net.gen.at[i, "name"],
                             bus=bus_name(net, net.gen.at[i, "bus"]),
                             q_mvar=q, q_limit=qmin, exceed_mvar=q - qmin))
    return pd.DataFrame(rows, columns=["element", "bus", "q_mvar", "q_limit", "exceed_mvar"])


def n_violations(net, state: str = "normal") -> dict:
    df = check_violations(net, state)
    return dict(
        total=len(df),
        undervoltage=int((df["type"] == "undervoltage").sum()),
        overvoltage=int((df["type"] == "overvoltage").sum()),
        line_overload=int((df["type"] == "line_overload").sum()),
        trafo_overload=int((df["type"] == "trafo_overload").sum()),
    )
