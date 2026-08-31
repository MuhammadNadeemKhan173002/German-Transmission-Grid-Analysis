"""
network/export_for_matlab.py
============================
Dump the network topology + per-unit parameters + the base-case power-flow
solution to plain CSVs that the MATLAB scripts read. Run this once (it is part
of run_all indirectly via Stage 2, but can be run standalone):

    python python/network/export_for_matlab.py

Writes into results/data/network/:
    buses.csv      bus, vn_kv, type (1=PQ,2=PV,3=slack), zone
    branches.csv   name, from, to, r_pu, x_pu, b_pu, rate_mva, parallel, kind
    gens.csv       name, bus, p_mw, q_mvar, kind
    loads.csv      bus, p_mw, q_mvar
    base_solution.csv  bus, vm_pu, va_deg, p_inj_mw, q_inj_mvar
    branch_solution.csv name, p_from_mw, loading_percent
"""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

from network import network_data as nd
from network.build_network import build_network
from common import metrics as M
from common.config import DATA_DIR

OUT = DATA_DIR / "network"
OUT.mkdir(parents=True, exist_ok=True)


def export(scenario="base"):
    net = build_network(scenario)
    ok = M.run_pf(net)
    Sb = nd.S_BASE_MVA

    # --- buses ---
    bt = []
    for i in net.bus.index:
        name = net.bus.at[i, "name"]
        typ = 1
        if name == nd.SLACK_BUS:
            typ = 3
        elif name in [net.bus.at[net.gen.at[g, "bus"], "name"] for g in net.gen.index]:
            typ = 2
        bt.append(dict(idx=int(i), bus=name, vn_kv=float(net.bus.at[i, "vn_kv"]),
                       type=typ, zone=net.bus.at[i, "zone"]))
    pd.DataFrame(bt).to_csv(OUT / "buses.csv", index=False)

    # --- branches (converted to per-unit on the system base) ---
    br = []
    for i in net.line.index:
        ln = net.line.loc[i]
        vb = float(net.bus.at[ln["from_bus"], "vn_kv"])
        zbase = vb ** 2 / Sb
        par = int(ln["parallel"])
        r = ln["r_ohm_per_km"] * ln["length_km"] / par / zbase
        x = ln["x_ohm_per_km"] * ln["length_km"] / par / zbase
        b = (2 * np.pi * nd.F_HZ * ln["c_nf_per_km"] * 1e-9 *
             ln["length_km"] * par) * zbase
        rate = np.sqrt(3) * ln["max_i_ka"] * vb * par
        br.append(dict(name=ln["name"], from_bus=net.bus.at[ln["from_bus"], "name"],
                       to_bus=net.bus.at[ln["to_bus"], "name"],
                       r_pu=r, x_pu=x, b_pu=b, rate_mva=rate,
                       parallel=par, kind="line"))
    for i in net.trafo.index:
        tr = net.trafo.loc[i]
        par = int(tr["parallel"])
        sn = tr["sn_mva"] * par
        z = tr["vk_percent"] / 100 * Sb / sn
        r = tr["vkr_percent"] / 100 * Sb / sn
        x = np.sqrt(max(z ** 2 - r ** 2, 0.0))
        br.append(dict(name=tr["name"], from_bus=net.bus.at[tr["hv_bus"], "name"],
                       to_bus=net.bus.at[tr["lv_bus"], "name"],
                       r_pu=r, x_pu=x, b_pu=0.0, rate_mva=sn,
                       parallel=par, kind="trafo"))
    pd.DataFrame(br).to_csv(OUT / "branches.csv", index=False)

    # --- gens / loads ---
    g = []
    for i in net.gen.index:
        g.append(dict(name=net.gen.at[i, "name"],
                      bus=net.bus.at[net.gen.at[i, "bus"], "name"],
                      p_mw=float(net.gen.at[i, "p_mw"]),
                      p_max_mw=float(net.gen.at[i, "max_p_mw"]),
                      kind=net.gen.at[i, "_fuel"]))
    for i in net.sgen.index:
        g.append(dict(name=net.sgen.at[i, "name"],
                      bus=net.bus.at[net.sgen.at[i, "bus"], "name"],
                      p_mw=float(net.sgen.at[i, "p_mw"]),
                      p_max_mw=float(net.sgen.at[i, "p_mw"]),
                      kind=net.sgen.at[i, "type"]))
    if ok:
        g.append(dict(name="ext_grid", bus=nd.SLACK_BUS,
                      p_mw=float(net.res_ext_grid.p_mw.iloc[0]),
                      p_max_mw=np.nan, kind="ext_grid"))
    pd.DataFrame(g).to_csv(OUT / "gens.csv", index=False)

    ld = [dict(bus=net.bus.at[net.load.at[i, "bus"], "name"],
               p_mw=float(net.load.at[i, "p_mw"]),
               q_mvar=float(net.load.at[i, "q_mvar"])) for i in net.load.index]
    pd.DataFrame(ld).to_csv(OUT / "loads.csv", index=False)

    # --- base solution (for MATLAB to verify against) ---
    if ok:
        bs = M.bus_table(net)[["name", "vm_pu", "va_degree", "p_mw", "q_mvar"]]
        bs.columns = ["bus", "vm_pu", "va_deg", "p_inj_mw", "q_inj_mvar"]
        bs.to_csv(OUT / "base_solution.csv", index=False)
        brs = M.branch_table(net)[["name", "kind", "p_from_mw", "loading_percent"]]
        brs.to_csv(OUT / "branch_solution.csv", index=False)

    print(f"exported network + base solution to {OUT}")


if __name__ == "__main__":
    export()
