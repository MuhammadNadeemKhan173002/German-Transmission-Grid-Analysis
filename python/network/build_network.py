"""
build_network.py
================
Constructs the reduced German 380/220-kV transmission model as a pandapower
network, entirely from the parameters in ``network_data.py``.

Public API
----------
build_base_network()            -> pandapower.Network at the *base* scenario
build_network(scenario)         -> pandapower.Network at a named/dataclass scenario
apply_scenario(net, scenario)   -> mutate an existing net to a scenario's dispatch
add_new_res(net, bus, p_mw)     -> add a new renewable injection (hosting study)

The network is built once with a fixed topology; scenarios only change
load scaling and generator / sgen active power. This keeps the element
indices stable across the whole study (important for N-1 bookkeeping).
"""

from __future__ import annotations
import math
import re


def _bus_of(gen_name: str) -> str:
    """CONV_GEN entries may carry a trailing digit to denote an additional
    plant group at the same electrical bus ('NRW_RUHR2' -> bus 'NRW_RUHR')."""
    return re.sub(r"\d+$", "", gen_name)

try:
    import pandapower as pp
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "pandapower is required. Install with:  pip install -r requirements.txt"
    ) from exc

try:
    from . import network_data as nd
except ImportError:
    from network import network_data as nd


# ----------------------------------------------------------------------
# scenario resolution
# ----------------------------------------------------------------------
def _resolve_scenario(scenario):
    if isinstance(scenario, nd.Scenario):
        return scenario
    for s in nd.SCENARIOS:
        if s.name == scenario:
            return s
    raise KeyError(f"unknown scenario {scenario!r}; "
                   f"choose from {[s.name for s in nd.SCENARIOS]}")


def _cf_for(res_type: str, sc: nd.Scenario) -> float:
    return {
        "wind_offshore": sc.cf_wind_offshore,
        "wind_onshore": sc.cf_wind_onshore,
        "pv": sc.cf_pv,
    }[res_type]


# ----------------------------------------------------------------------
# build
# ----------------------------------------------------------------------
def build_network(scenario="base"):
    """Build the full network at the given scenario. Returns a pandapower net.

    The net carries convenience maps in ``net['_maps']``:
        bus_idx[name]   -> pandapower bus index
        line_idx[id]    -> pandapower line index
        trafo_idx[id]   -> pandapower transformer index
        res_sgen[(bus,type)] -> sgen index
        conv_gen[bus]   -> gen index
    """
    sc = _resolve_scenario(scenario)
    net = pp.create_empty_network(name=f"DE-380/220 reduced [{sc.name}]",
                                  sn_mva=nd.S_BASE_MVA, f_hz=nd.F_HZ)

    bus_idx, line_idx, trafo_idx = {}, {}, {}
    res_sgen, conv_gen = {}, {}

    # --- buses --------------------------------------------------------
    for b in nd.BUSES:
        i = pp.create_bus(net, vn_kv=b["vn_kv"], name=b["name"],
                          type="b", zone=b["tso"],
                          geodata=(b["lon"], b["lat"]))
        bus_idx[b["name"]] = i
        net.bus.loc[i, "_label"] = b["label"]
        net.bus.loc[i, "_kind"] = b["kind"]

    # --- external grid (slack) --------------------------------------
    sb = bus_idx[nd.SLACK_BUS]
    pp.create_ext_grid(net, bus=sb, vm_pu=nd.EXT_GRID_VM_PU, name="ext_grid_W_Europe",
                       s_sc_max_mva=nd.EXT_GRID_SC_MVA, rx_max=nd.EXT_GRID_RX,
                       s_sc_min_mva=0.6 * nd.EXT_GRID_SC_MVA, rx_min=nd.EXT_GRID_RX,
                       x0x_max=1.0, r0x0_max=nd.EXT_GRID_RX,
                       x0x_min=1.0, r0x0_min=nd.EXT_GRID_RX)

    # --- lines -----------------------------------------------------
    # zero-sequence data (for single-line-to-ground short circuits) uses the
    # typical overhead-line ratios r0 ~ 3 r1, x0 ~ 3 x1, c0 ~ 0.6 c1.
    for lid, f, t, length, par, prm, note in nd.LINES:
        i = pp.create_line_from_parameters(
            net, from_bus=bus_idx[f], to_bus=bus_idx[t], length_km=float(length),
            r_ohm_per_km=prm["r_ohm_per_km"], x_ohm_per_km=prm["x_ohm_per_km"],
            c_nf_per_km=prm["c_nf_per_km"], max_i_ka=prm["max_i_ka"],
            r0_ohm_per_km=3.0 * prm["r_ohm_per_km"],
            x0_ohm_per_km=3.0 * prm["x_ohm_per_km"],
            c0_nf_per_km=0.6 * prm["c_nf_per_km"],
            g0_us_per_km=0.0, endtemp_degree=80.0,
            parallel=int(par), name=lid, type="ol")
        line_idx[lid] = i
        net.line.loc[i, "_note"] = note

    # --- transformers 380/220 -----------------------------------
    T = nd.TRAFO
    for tid, hv, lv, par, note in nd.TRANSFORMERS:
        i = pp.create_transformer_from_parameters(
            net, hv_bus=bus_idx[hv], lv_bus=bus_idx[lv],
            sn_mva=T["sn_mva"], vn_hv_kv=nd.VN_380, vn_lv_kv=nd.VN_220,
            vk_percent=T["vk_percent"], vkr_percent=T["vkr_percent"],
            pfe_kw=T["pfe_kw"], i0_percent=T["i0_percent"],
            vk0_percent=T["vk_percent"], vkr0_percent=T["vkr_percent"],
            mag0_percent=100.0, mag0_rx=0.0, si0_hv_partial=0.9,
            vector_group="YNyn",
            parallel=int(par), name=tid, shift_degree=0.0)
        trafo_idx[tid] = i
        net.trafo.loc[i, "_note"] = note

    # --- loads (scaled) ------------------------------------------
    tanphi = math.tan(math.acos(nd.LOAD_PF))
    for bus, p_mw, note in nd.LOADS:
        p = p_mw * sc.load_scale
        pp.create_load(net, bus=bus_idx[bus], p_mw=p, q_mvar=p * tanphi,
                       name=f"load_{bus}")

    # --- conventional generation (PV buses) --------------------
    # Multiple plant groups may sit at one electrical bus. pandapower allows
    # several 'gen' at a bus only if they share the voltage set-point, so all
    # gens at a given bus are forced to the set-point of the first one listed.
    vm_at_bus = {}
    for gname, p_mw, p_min, p_max, vm, fuel, merit, phase_out in nd.CONV_GEN:
        b = _bus_of(gname)
        vm_at_bus.setdefault(b, float(vm))
    qf = nd.CONV_Q_FRACTION
    for gname, p_mw, p_min, p_max, vm, fuel, merit, phase_out in nd.CONV_GEN:
        b = _bus_of(gname)
        qmax = qf * max(abs(p_max), abs(p_min))
        i = pp.create_gen(net, bus=bus_idx[b], p_mw=float(p_mw),
                          vm_pu=vm_at_bus[b], min_p_mw=float(p_min),
                          max_p_mw=float(p_max),
                          max_q_mvar=float(qmax), min_q_mvar=float(-qmax),
                          name=f"gen_{gname}_{fuel}", controllable=True)
        conv_gen[gname] = i
        net.gen.loc[i, "_fuel"] = fuel
        net.gen.loc[i, "_merit"] = int(merit)
        net.gen.loc[i, "_phase_out"] = bool(phase_out)
        net.gen.loc[i, "_busname"] = b

    # --- synchronous condensers / STATCOMs (P=0, voltage-controlled) -------
    sc_at_bus = set(vm_at_bus)   # buses that already have a voltage-controlling gen
    for cbus, q_mvar, vm, note in nd.SYNC_COND:
        if cbus in sc_at_bus:
            # share the existing setpoint to avoid a controller clash
            vm_use = vm_at_bus[cbus]
        else:
            vm_use = float(vm)
        i = pp.create_gen(net, bus=bus_idx[cbus], p_mw=0.0, vm_pu=vm_use,
                          min_p_mw=0.0, max_p_mw=0.0,
                          max_q_mvar=float(q_mvar), min_q_mvar=float(-q_mvar),
                          name=f"synccond_{cbus}", controllable=True, type="SC")
        net.gen.loc[i, "_fuel"] = "sync_cond"
        net.gen.loc[i, "_note"] = note

    # --- switched shunt compensation --------------------------------------
    for sbus, q_mvar, note in nd.SHUNTS:
        i = pp.create_shunt(net, bus=bus_idx[sbus], q_mvar=float(q_mvar),
                            p_mw=0.0, name=f"shunt_{sbus}", step=1, max_step=1)
        net.shunt.loc[i, "_note"] = note

    # --- renewable generation (sgen, PQ) ----------------------
    for bus, p_inst, rtype, note in nd.RES_GEN:
        cf = _cf_for(rtype, sc)
        i = pp.create_sgen(net, bus=bus_idx[bus], p_mw=p_inst * cf, q_mvar=0.0,
                           name=f"res_{bus}_{rtype}", type=rtype,
                           max_p_mw=float(p_inst), min_p_mw=0.0, controllable=False)
        res_sgen[(bus, rtype)] = i
        net.sgen.loc[i, "_p_inst_mw"] = float(p_inst)
        net.sgen.loc[i, "_note"] = note

    net["_maps"] = dict(bus_idx=bus_idx, line_idx=line_idx, trafo_idx=trafo_idx,
                        res_sgen=res_sgen, conv_gen=conv_gen)
    net["_scenario"] = sc

    _redispatch_conventional(net, sc)
    return net


def build_base_network():
    return build_network("base")


# ----------------------------------------------------------------------
# scenario dispatch / re-dispatch
# ----------------------------------------------------------------------
def apply_scenario(net, scenario):
    """Re-apply a scenario's load scaling and RES capacity factors to an
    existing net (topology unchanged). Also re-runs the conventional
    re-dispatch heuristic."""
    sc = _resolve_scenario(scenario)
    m = net["_maps"]
    tanphi = math.tan(math.acos(nd.LOAD_PF))

    # loads
    for (bus, p_mw, _note), li in zip(nd.LOADS, net.load.index):
        p = p_mw * sc.load_scale
        net.load.loc[li, "p_mw"] = p
        net.load.loc[li, "q_mvar"] = p * tanphi

    # renewables
    for (bus, p_inst, rtype, _n) in nd.RES_GEN:
        si = m["res_sgen"][(bus, rtype)]
        net.sgen.loc[si, "p_mw"] = p_inst * _cf_for(rtype, sc)

    # conventional back to nominal, then re-dispatch
    for (gname, p_mw, *_rest) in nd.CONV_GEN:
        net.gen.loc[m["conv_gen"][gname], "p_mw"] = float(p_mw)

    net["_scenario"] = sc
    _redispatch_conventional(net, sc)
    return net


def _redispatch_conventional(net, sc):
    """Simple merit-order re-dispatch so that
        sum(gen) + sum(sgen) + slack ~= sum(load) + losses,
    with the slack (external interconnection) held inside a plausible band.

    Heuristic (not an OPF):
      1. total residual = load - RES - (sum of conv at nominal dispatch)
      2. if residual < 0 (too much generation): reduce conventional in
         merit order 1->2->3->4 down to p_min.
      3. if residual > 0 (not enough): raise conventional in reverse merit
         order up to p_max.
      4. whatever remains is left to the slack / external grid; a warning
         flag is set if |slack estimate| exceeds the interconnection band.
    """
    m = net["_maps"]
    total_load = float(net.load.p_mw.sum())
    total_res = float(net.sgen.p_mw.sum())

    gens = []
    for (gname, p0, p_min, p_max, vm, fuel, merit, phase_out) in nd.CONV_GEN:
        gi = m["conv_gen"][gname]
        gens.append(dict(gi=gi, p=float(net.gen.loc[gi, "p_mw"]),
                         p_min=p_min, p_max=p_max, merit=merit))

    # residual that conventional + slack must jointly cover
    residual = total_load - total_res - sum(g["p"] for g in gens)
    # target net interconnection exchange (import positive). Small structural
    # import; the slack takes only what conventional cannot.
    target_import = 2000.0
    band = 18000.0
    delta = residual - target_import        # >0 raise conv, <0 lower conv

    if delta > 0:
        # need more conventional; raise cheapest fuel first
        #   biomass(4) -> lignite(3) -> hard coal(2) -> gas(1) -> pumped(0)
        for g in sorted(gens, key=lambda g: g["merit"], reverse=True):
            room = g["p_max"] - g["p"]
            add = max(0.0, min(room, delta))
            g["p"] += add
            delta -= add
            if delta <= 1e-6:
                break
    elif delta < 0:
        # too much generation; reduce most expensive first, pumped-hydro
        # pumps (goes negative) last-but-one, biomass never reduced below p_min
        #   pumped(0) pump -> gas(1) -> hard coal(2) -> lignite(3) -> biomass(4)
        for g in sorted(gens, key=lambda g: g["merit"]):
            room = g["p"] - g["p_min"]
            take = max(0.0, min(room, -delta))
            g["p"] -= take
            delta += take
            if delta >= -1e-6:
                break

    for g in gens:
        net.gen.loc[g["gi"], "p_mw"] = g["p"]

    slack = total_load - total_res - sum(g["p"] for g in gens)   # +ve = import
    net["_slack_estimate_mw"] = slack
    net["_slack_outside_band"] = abs(slack) > band
    net["_conv_dispatch_mw"] = sum(g["p"] for g in gens)


# ----------------------------------------------------------------------
# hosting-capacity helper
# ----------------------------------------------------------------------
def add_new_res(net, bus_name, p_mw, name="NEW_RES", pf=None):
    """Add a new renewable injection at a bus (for hosting-capacity probing)."""
    pf = nd.HOSTING["new_res_pf"] if pf is None else pf
    q = 0.0 if pf >= 0.999 else p_mw * math.tan(math.acos(pf))
    m = net["_maps"]
    i = pp.create_sgen(net, bus=m["bus_idx"][bus_name], p_mw=float(p_mw),
                       q_mvar=q, name=name, type="new_res", controllable=False)
    return i


def set_new_res(net, sgen_idx, p_mw, pf=None):
    pf = nd.HOSTING["new_res_pf"] if pf is None else pf
    net.sgen.loc[sgen_idx, "p_mw"] = float(p_mw)
    if pf < 0.999:
        net.sgen.loc[sgen_idx, "q_mvar"] = p_mw * math.tan(math.acos(pf))


if __name__ == "__main__":
    net = build_base_network()
    print(net)
    print("slack estimate (MW, +import):", round(net["_slack_estimate_mw"], 1))
