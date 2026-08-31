"""
network/plot_network.py
=======================
Draw the reduced German 380/220-kV model as a geographic single-line map,
optionally coloured by a solved power-flow result (bus voltage, line loading).

Usage:
    python -m python.network.plot_network            # topology only
    (or import make_map / make_result_map from a stage)
"""
from __future__ import annotations
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from network import network_data as nd            # noqa: E402
from network.build_network import build_network   # noqa: E402
from common.io_utils import save_fig              # noqa: E402


KIND_COLOR = {
    "hub": "#1f4e8c", "wind": "#2e8b57", "pv": "#d99a00", "load": "#a5342f",
    "gen": "#6b4fa5", "mixed": "#7a7a7a", "transit": "#9aa0a6",
}


def _bus_xy():
    return {b["name"]: (b["lon"], b["lat"]) for b in nd.BUSES}


def _bus_kind():
    return {b["name"]: b["kind"] for b in nd.BUSES}


def make_map(fname="01_network_map", title="Reduced German 380 / 220-kV transmission model"):
    xy = _bus_xy()
    kind = _bus_kind()
    fig, ax = plt.subplots(figsize=(8.2, 10.0))

    # lines
    for lid, f, t, length, par, prm, note in nd.LINES:
        x = [xy[f][0], xy[t][0]]
        y = [xy[f][1], xy[t][1]]
        is220 = prm is nd.L220
        ax.plot(x, y, "-", lw=0.8 + 0.5 * par,
                color=("#888888" if is220 else "#333333"),
                alpha=0.55, zorder=1)

    # transformers
    for tid, hv, lv, par, note in nd.TRANSFORMERS:
        x = [xy[hv][0], xy[lv][0]]
        y = [xy[hv][1], xy[lv][1]]
        ax.plot(x, y, "-", lw=2.2, color="#c46a00", alpha=0.8, zorder=2)

    # buses
    for name, (lon, lat) in xy.items():
        vn = nd.BUS_BY_NAME[name]["vn_kv"]
        ax.scatter([lon], [lat], s=(140 if vn == 380 else 70),
                   marker=("s" if vn == 220 else "o"),
                   color=KIND_COLOR.get(kind[name], "#555"),
                   edgecolor="white", linewidth=0.8, zorder=3)
        ax.annotate(name, (lon, lat), textcoords="offset points",
                    xytext=(6, 4), fontsize=7.5, zorder=4)

    ax.set_title(title, fontsize=12)
    ax.set_xlabel("longitude (deg E)")
    ax.set_ylabel("latitude (deg N)")
    ax.set_aspect(1.55)
    ax.grid(alpha=0.25)

    handles = [Line2D([0], [0], marker="o", color="w", markerfacecolor=c,
                      markeredgecolor="white", markersize=9, label=k)
               for k, c in KIND_COLOR.items()]
    handles += [
        Line2D([0], [0], color="#333333", lw=2, label="380 kV line"),
        Line2D([0], [0], color="#888888", lw=1.5, label="220 kV line"),
        Line2D([0], [0], color="#c46a00", lw=2.2, label="380/220 transformer"),
    ]
    ax.legend(handles=handles, fontsize=7, loc="lower left", ncol=2, framealpha=0.9)
    return save_fig(fig, fname)


def make_result_map(net, fname, title):
    """Colour buses by voltage and lines by loading from a solved net."""
    xy = _bus_xy()
    fig, ax = plt.subplots(figsize=(8.6, 10.4))

    # lines coloured by loading %
    lp = net.res_line["loading_percent"].to_numpy()
    cmap = plt.cm.turbo
    for k, (lid, f, t, length, par, prm, note) in enumerate(nd.LINES):
        load = lp[k] if k < len(lp) and np.isfinite(lp[k]) else 0.0
        col = cmap(min(load, 130.0) / 130.0)
        ax.plot([xy[f][0], xy[t][0]], [xy[f][1], xy[t][1]], "-",
                lw=1.2 + 0.5 * par, color=col, alpha=0.9, zorder=1,
                solid_capstyle="round")
        if load > 90:
            mx, my = (xy[f][0] + xy[t][0]) / 2, (xy[f][1] + xy[t][1]) / 2
            ax.annotate(f"{load:.0f}%", (mx, my), fontsize=6.5, color="black",
                        ha="center", zorder=5,
                        bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.7))

    for tid, hv, lv, par, note in nd.TRANSFORMERS:
        ax.plot([xy[hv][0], xy[lv][0]], [xy[hv][1], xy[lv][1]], "-",
                lw=2.4, color="#c46a00", alpha=0.85, zorder=2)

    # buses coloured by voltage
    vm = dict(zip(net.bus["name"], net.res_bus["vm_pu"]))
    vcmap = plt.cm.RdYlGn
    for name, (lon, lat) in xy.items():
        v = vm.get(name, 1.0)
        col = vcmap(np.clip((v - 0.90) / 0.20, 0, 1))
        vn = nd.BUS_BY_NAME[name]["vn_kv"]
        ax.scatter([lon], [lat], s=(170 if vn == 380 else 90),
                   marker=("s" if vn == 220 else "o"),
                   color=col, edgecolor="black", linewidth=0.7, zorder=3)
        ax.annotate(f"{name}\n{v:.3f}", (lon, lat), textcoords="offset points",
                    xytext=(6, 4), fontsize=6.8, zorder=4)

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(0, 130))
    sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, fraction=0.03, pad=0.02)
    cb.set_label("line loading  [%]")

    ax.set_title(title, fontsize=11)
    ax.set_xlabel("longitude (deg E)")
    ax.set_ylabel("latitude (deg N)")
    ax.set_aspect(1.55)
    ax.grid(alpha=0.2)
    return save_fig(fig, fname)


if __name__ == "__main__":
    print("topology map ->", make_map())
    net = build_network("high_wind")
    import pandapower as pp
    from common.config import PP_RUNPP
    pp.runpp(net, **PP_RUNPP)
    print("result  map ->", make_result_map(net, "01b_map_high_wind",
                                             "High-wind scenario - loading & voltage"))
