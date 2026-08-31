"""
network_data.py
===============
Every numeric parameter of the reduced German 380/220-kV transmission model,
in one place, each with a stated engineering reason. No number used anywhere
else in the project is hard-coded outside this file.

SCOPE AND HONESTY STATEMENT
--------------------------
This is a **stylised, reduced-order representative model** of the German
transmission system. It is NOT the real ENTSO-E / TSO network model, which is
not public at full detail. It is built to reproduce the *engineering behaviour*
that matters for this study:

  * a wind-rich north (onshore + large offshore infeed on the coast),
  * a load- and (former) nuclear-heavy south (Baden-Wuerttemberg, Bavaria),
  * lignite in the central-east (Saxony-Anhalt, Lausitz) and Rhineland,
  * hard coal in the Ruhr,
  * and therefore a structural **north -> south power-transfer problem** that is
    the defining feature of the real grid and the reason the SuedLink /
    SuedOstLink HVDC corridors are being built.

Bus locations are regional centroids (approximate). Line lengths are
order-of-magnitude realistic for the distances between those regions. Line and
transformer electrical parameters are typical published values for German
380 kV / 220 kV overhead equipment (see docs/data_sources.md). Generation and
load magnitudes are calibrated so the national totals are realistic
(peak load ~ 78 GW; installed wind ~ 60 GW; installed PV ~ 90 GW nationally,
of which a representative transmission-connected share is modelled here).

Where a real study would use TSO grid data + the Netzentwicklungsplan (NEP)
scenarios, this project uses this transparent stand-in. The *methods* (load
flow, N-1, hosting capacity, P-V, IEC 60909) are identical either way, which is
the point of the exercise.

Coordinate convention for plots: (x, y) = (longitude, latitude) in degrees.
"""

from __future__ import annotations
from dataclasses import dataclass, field


# ======================================================================
# 0. GLOBAL / PER-UNIT BASE
# ======================================================================
S_BASE_MVA = 1000.0        # standard transmission study base
F_HZ = 50.0               # Continental Europe synchronous area
VN_380 = 380.0            # kV, German extra-high-voltage backbone
VN_220 = 220.0            # kV, sub-transmission

# Voltage base per zone is the nominal kV of the bus (pandapower handles this).


# ======================================================================
# 1. BUSES
# ======================================================================
# name       : short machine-readable id
# label      : human label (region)
# vn_kv      : nominal voltage
# lon, lat   : approximate regional centroid, for the network map
# tso        : responsible transmission system operator (context only)
# kind       : 'load', 'gen', 'wind', 'pv', 'mixed', 'hub', 'transit'
# ----------------------------------------------------------------------
BUSES = [
    # --- North / coast (wind + offshore infeed) --------------------------------
    dict(name="N_KUESTE",   label="North Sea coast / offshore hub", vn_kv=VN_380, lon=8.5,  lat=54.35, tso="TenneT",     kind="hub"),
    dict(name="SH",         label="Schleswig-Holstein",             vn_kv=VN_380, lon=9.7,  lat=54.30, tso="TenneT",     kind="wind"),
    dict(name="NDS_W",      label="Lower Saxony West (Emsland)",     vn_kv=VN_380, lon=7.3,  lat=52.90, tso="TenneT/Amprion", kind="mixed"),
    dict(name="NDS_O",      label="Lower Saxony East (Wolmirstedt)", vn_kv=VN_380, lon=10.8, lat=52.40, tso="TenneT/50Hertz", kind="transit"),
    dict(name="MV",         label="Mecklenburg-Vorpommern",         vn_kv=VN_380, lon=12.4, lat=53.70, tso="50Hertz",    kind="wind"),
    dict(name="BB_N",       label="Brandenburg North",              vn_kv=VN_380, lon=13.0, lat=52.90, tso="50Hertz",    kind="wind"),
    # --- East ---------------------------------------------------------------
    dict(name="BER",        label="Berlin (load centre)",           vn_kv=VN_380, lon=13.40, lat=52.52, tso="50Hertz",   kind="load"),
    dict(name="ST",         label="Saxony-Anhalt (lignite)",        vn_kv=VN_380, lon=11.90, lat=51.80, tso="50Hertz",   kind="mixed"),
    dict(name="SN_LAUSITZ", label="Saxony / Lausitz (lignite)",     vn_kv=VN_380, lon=14.30, lat=51.50, tso="50Hertz",   kind="gen"),
    # --- West / Ruhr (load + coal) ----------------------------------------
    dict(name="NRW_RUHR",   label="NRW Ruhr (load, hard coal)",     vn_kv=VN_380, lon=7.00, lat=51.50, tso="Amprion",    kind="load"),
    dict(name="NRW_RHLD",   label="NRW Rhineland (load, lignite)",  vn_kv=VN_380, lon=6.60, lat=50.90, tso="Amprion",    kind="mixed"),
    # --- Centre ----------------------------------------------------------
    dict(name="HE_RM",      label="Hesse / Rhein-Main (Frankfurt)", vn_kv=VN_380, lon=8.70, lat=50.10, tso="Amprion/TenneT", kind="load"),
    dict(name="TH",         label="Thuringia (transit, pumped hydro)", vn_kv=VN_380, lon=11.00, lat=50.90, tso="50Hertz/TenneT", kind="transit"),
    # --- Southwest -----------------------------------------------------
    dict(name="RLP_SL",     label="Rhineland-Palatinate / Saarland", vn_kv=VN_380, lon=7.00, lat=49.40, tso="Amprion",   kind="mixed"),
    dict(name="BW_N",       label="Baden-Wuerttemberg N (Stuttgart)", vn_kv=VN_380, lon=9.20, lat=48.90, tso="TransnetBW", kind="load"),
    dict(name="BW_S",       label="Baden-Wuerttemberg S (Black Forest)", vn_kv=VN_380, lon=8.00, lat=47.90, tso="TransnetBW", kind="gen"),
    # --- South (Bavaria: load, nuclear retired) ---------------------------
    dict(name="BY_N",       label="Bavaria North (Nuremberg)",      vn_kv=VN_380, lon=11.10, lat=49.50, tso="TenneT",    kind="load"),
    dict(name="BY_S",       label="Bavaria South (Munich)",         vn_kv=VN_380, lon=11.70, lat=48.20, tso="TenneT",    kind="load"),
    # --- 220 kV sub-transmission (to exercise transformer loading / N-1) ----
    dict(name="NRW_220",    label="NRW 220 kV sub-transmission",    vn_kv=VN_220, lon=7.20, lat=51.30, tso="Amprion",    kind="load"),
    dict(name="BY_220",     label="Bavaria 220 kV sub-transmission", vn_kv=VN_220, lon=11.50, lat=48.40, tso="TenneT",   kind="load"),
    dict(name="HE_220",     label="Hesse 220 kV sub-transmission",  vn_kv=VN_220, lon=8.60, lat=50.00, tso="Amprion",    kind="load"),
    dict(name="BW_220",     label="BW 220 kV sub-transmission",     vn_kv=VN_220, lon=9.10, lat=48.70, tso="TransnetBW", kind="load"),
    # --- Western interconnection landing point (SLACK) ---------------------
    dict(name="IC_WEST",    label="Western interconnection (FR/BE/NL tie)", vn_kv=VN_380, lon=6.15, lat=51.05, tso="Amprion", kind="hub"),
]

# The slack / external-grid bus: a dedicated western interconnection landing
# point, representing the strong synchronous coupling to the western
# Continental-European grid (France, Belgium, Netherlands). Its net injection
# is the aggregate cross-border exchange plus the balancing of losses.
SLACK_BUS = "IC_WEST"
EXT_GRID_VM_PU = 1.02          # voltage set-point at the interconnection
EXT_GRID_SC_MVA = 55000.0     # short-circuit power of the aggregate external grid
EXT_GRID_RX = 0.1             # R/X ratio of the external-grid equivalent


# ======================================================================
# 2. LINES  (380 kV unless vn=220)
# ======================================================================
# Typical German overhead-line parameters (per circuit), see docs/data_sources.md:
#
#   380 kV, 4-bundle 4x265 mm2 Al/St:  r' = 0.020 ohm/km   x' = 0.25 ohm/km
#                                      c' = 13.0 nF/km      i_th ~ 2.55 kA/circ
#   220 kV, 2-bundle 2x265 mm2:        r' = 0.060 ohm/km   x' = 0.30 ohm/km
#                                      c' = 11.0 nF/km      i_th ~ 1.30 kA/circ
#
# 'parallel' = number of circuits on the corridor (double-circuit towers are
# the German norm; the heaviest corridors carry 3-4 circuits or use
# high-temperature conductors, modelled here as extra parallel circuits).
# ----------------------------------------------------------------------
L380 = dict(r_ohm_per_km=0.020, x_ohm_per_km=0.25, c_nf_per_km=13.0, max_i_ka=2.55)
L220 = dict(r_ohm_per_km=0.060, x_ohm_per_km=0.30, c_nf_per_km=11.0, max_i_ka=1.30)

LINES = [
    # id, from, to, length_km, parallel, param-set, note
    ("L01", "N_KUESTE", "SH",       120, 6, L380, "offshore infeed corridor (very heavy)"),
    ("L02", "SH",       "NDS_W",    260, 4, L380, "west coastal corridor (reinforced)"),
    ("L03", "SH",       "NDS_O",    180, 3, L380, "toward central-east (reinforced)"),
    ("L04", "NDS_W",    "NDS_O",    130, 2, L380, "Lower Saxony internal"),
    ("L05", "NDS_W",    "NRW_RUHR", 180, 5, L380, "north -> Ruhr (western N-S corridor, reinforced)"),
    ("L06", "NRW_RUHR", "NRW_RHLD",  90, 4, L380, "Ruhr <-> Rhineland (dense)"),
    ("L07", "NRW_RUHR", "HE_RM",    230, 3, L380, "Ruhr -> Rhein-Main"),
    ("L08", "NRW_RHLD", "RLP_SL",   160, 3, L380, "Rhineland -> Saarland"),
    ("L09", "NRW_RHLD", "HE_RM",    180, 3, L380, "Rhineland -> Rhein-Main"),
    ("L10", "NDS_O",    "ST",       120, 5, L380, "central corridor (SuedLink-route, AC here, reinforced)"),
    ("L11", "ST",       "TH",       150, 7, L380, "central corridor (reinforced)"),
    ("L12", "TH",       "HE_RM",    120, 4, L380, "central corridor -> Rhein-Main"),
    ("L13", "HE_RM",    "BY_N",     180, 3, L380, "Rhein-Main -> Bavaria North"),
    ("L14", "TH",       "BY_N",     160, 5, L380, "Thuringia -> Bavaria North (SuedOstLink route)"),
    ("L15", "BY_N",     "BY_S",     150, 5, L380, "Bavaria North -> South (Munich)"),
    ("L16", "MV",       "BB_N",     150, 2, L380, "coastal wind -> Brandenburg"),
    ("L17", "BB_N",     "BER",       70, 3, L380, "Brandenburg -> Berlin"),
    ("L18", "BB_N",     "ST",       170, 3, L380, "Brandenburg -> Saxony-Anhalt"),
    ("L19", "BER",      "ST",       130, 2, L380, "Berlin -> Saxony-Anhalt"),
    ("L20", "ST",       "SN_LAUSITZ", 140, 2, L380, "Saxony-Anhalt -> Lausitz"),
    ("L21", "SN_LAUSITZ", "TH",     200, 3, L380, "Lausitz -> Thuringia"),
    ("L22", "RLP_SL",   "BW_N",     180, 5, L380, "Saarland -> Stuttgart (reinforced)"),
    ("L23", "BW_N",     "BW_S",     110, 3, L380, "Stuttgart -> Black Forest"),
    ("L24", "BW_N",     "BY_N",     180, 5, L380, "Stuttgart -> Bavaria North"),
    ("L25", "BW_S",     "BY_S",     200, 3, L380, "Black Forest -> Munich"),
    ("L26", "RLP_SL",   "HE_RM",    150, 3, L380, "Saarland -> Rhein-Main"),
    ("L27", "SH",       "MV",       180, 2, L380, "coastal tie SH <-> MV"),
    ("L28", "NDS_O",    "BB_N",     160, 2, L380, "NDS East <-> Brandenburg"),
    ("L29", "NDS_W",    "RLP_SL",   320, 2, L380, "long western link"),
    ("L30", "HE_RM",    "BW_N",     200, 3, L380, "Rhein-Main -> Stuttgart"),
    # 220 kV
    ("L31", "HE_220",   "BW_220",   180, 2, L220, "220 kV Frankfurt <-> Stuttgart tie"),
    ("L32", "NRW_220",  "HE_220",   210, 2, L220, "220 kV NRW <-> Hesse tie"),
    # interconnection ties (strong; aggregate ~ 17 GW western NTC)
    ("L33", "IC_WEST",  "NRW_RHLD",  35, 6, L380, "western interconnection tie into the grid"),
    ("L34", "IC_WEST",  "NRW_RUHR",  60, 4, L380, "interconnection -> Ruhr"),
]


# ======================================================================
# 3. TRANSFORMERS  380/220 kV
# ======================================================================
# Typical large auto-transformer: 1000 MVA, uk ~ 13 %, ukr ~ 0.4 %,
# i0 ~ 0.05 %, pfe ~ 250 kW.  Two units per site (parallel=2).
# ----------------------------------------------------------------------
TRAFO = dict(sn_mva=1000.0, vk_percent=13.0, vkr_percent=0.35,
             pfe_kw=250.0, i0_percent=0.05)

TRANSFORMERS = [
    # id, hv_bus(380), lv_bus(220), parallel (x 1000 MVA), note
    ("T1", "NRW_RUHR", "NRW_220", 3, "Ruhr 380/220 (3 x 1000 MVA)"),
    ("T2", "BY_S",     "BY_220",  3, "Munich 380/220"),
    ("T3", "HE_RM",    "HE_220",  3, "Frankfurt 380/220"),
    ("T4", "BW_N",     "BW_220",  3, "Stuttgart 380/220"),
]


# ======================================================================
# 4. LOADS  (winter-evening peak reference; ~ 78 GW national)
# ======================================================================
# P in MW; Q taken at power factor 0.97 lagging (q = p * tan(acos(0.97)))
# unless overridden. Load is treated as constant-power for load flow and
# scaled by a per-scenario factor.
LOAD_PF = 0.97

LOADS = [
    # bus, p_mw, note
    ("SH",         1500, "Schleswig-Holstein demand"),
    ("NDS_W",      2500, "Lower Saxony West (industry)"),
    ("NDS_O",      1800, "Lower Saxony East"),
    ("MV",         1000, "Mecklenburg-Vorpommern"),
    ("BB_N",       1200, "Brandenburg North"),
    ("BER",        3200, "Berlin metropolitan"),
    ("ST",         2000, "Saxony-Anhalt"),
    ("SN_LAUSITZ", 2600, "Saxony (Dresden/Leipzig)"),
    ("NRW_RUHR",   9500, "Ruhr conurbation + heavy industry"),
    ("NRW_RHLD",   6500, "Cologne/Aachen + aluminium"),
    ("HE_RM",      6000, "Rhein-Main (Frankfurt, data centres)"),
    ("TH",         1500, "Thuringia"),
    ("RLP_SL",     3500, "Rhineland-Palatinate / Saarland (steel)"),
    ("BW_N",       6500, "Stuttgart region (automotive)"),
    ("BW_S",       3000, "southern Baden-Wuerttemberg"),
    ("BY_N",       4500, "Nuremberg / northern Bavaria"),
    ("BY_S",       6500, "Munich metropolitan"),
    ("NRW_220",    1800, "220 kV distribution offtake NRW"),
    ("BY_220",     1600, "220 kV distribution offtake Bavaria"),
    ("HE_220",     1500, "220 kV distribution offtake Hesse"),
    ("BW_220",     1500, "220 kV distribution offtake BW"),
]
NATIONAL_PEAK_LOAD_MW = sum(p for _, p, _ in LOADS)   # ~ 78 GW


# ======================================================================
# 5. CONVENTIONAL (DISPATCHABLE) GENERATION
# ======================================================================
# Modelled as pandapower 'gen' (PV buses, voltage-controlled) with an
# active-power dispatch and a P range. Merit order for re-dispatch when
# renewables rise: 1 = reduced first (most expensive / most flexible).
#
# NOTE: German nuclear is fully shut (last units off April 2023) -> none here.
#       Lignite and hard coal are on the statutory phase-out path -> flagged.
CONV_GEN = [
    # bus,        p_mw, p_min, p_max, vm_pu, fuel,           merit, phase_out
    # merit: 0 pumped hydro (flex), 1 gas (marginal), 2 hard coal, 3 lignite,
    #        4 biomass (must-run baseload, reduced last)
    # --- gas CCGT / OCGT (the marginal, flexible fleet ~ 34 GW) -------------
    ("NDS_W",     2200,   600, 5000, 1.03, "gas CCGT",         1, False),
    ("NRW_RUHR",  1800,   500, 4000, 1.03, "gas CCGT",         1, False),
    ("NRW_RHLD",  1000,   300, 2500, 1.03, "gas CCGT",         1, False),
    ("HE_RM",     2200,   600, 5000, 1.03, "gas CCGT",         1, False),
    ("RLP_SL",    1400,   400, 3000, 1.02, "gas CCGT",         1, False),
    ("BB_N",      1200,   300, 3000, 1.02, "gas CCGT",         1, False),
    ("BY_N",      1800,   500, 4000, 1.03, "gas CCGT",         1, False),
    ("BY_S",      2600,   800, 6000, 1.03, "gas CCGT",         1, False),
    # --- hard coal (~ 13 GW, statutory phase-out) --------------------------
    ("NRW_RUHR2", 3200,  1200, 7000, 1.03, "hard coal",        2, True),  # note: 2nd unit-group at Ruhr
    ("NDS_O",     1000,   400, 2500, 1.02, "hard coal",        2, True),
    ("RLP_SL2",   1200,   500, 2500, 1.02, "hard coal",        2, True),
    # --- lignite (~ 15 GW, statutory phase-out) ---------------------------
    ("ST",        2400,  1000, 4000, 1.01, "lignite",          3, True),
    ("SN_LAUSITZ",3000,  1400, 5000, 1.01, "lignite",          3, True),
    ("NRW_RHLD2", 2600,  1200, 4500, 1.02, "lignite",          3, True),  # Rhineland lignite
    # --- pumped hydro (~ 9 GW, fully flexible) ---------------------------
    ("TH",           0, -3000, 3000, 1.02, "pumped hydro",     0, False),
    ("BW_S",         0, -3000, 3000, 1.02, "pumped hydro",     0, False),
    ("BY_S2",        0, -1800, 1800, 1.03, "pumped hydro",     0, False),
    # --- biomass (~ 6 GW, near-constant baseload) -----------------------
    ("NDS_W2",    1500,   800, 1800, 1.02, "biomass",          4, False),
    ("ST2",       1400,   700, 1600, 1.01, "biomass",          4, False),
    ("BY_N2",     1600,   800, 1800, 1.02, "biomass",          4, False),
    ("NRW_RUHR3", 1500,   800, 1700, 1.02, "biomass",          4, False),
]
# NOTE: names with a trailing digit are additional plant groups at the same
# electrical bus (the bus name is CONV_GEN[i][0] with the digit stripped).

# Reactive-power capability of a conventional unit, as a fraction of its
# active-power rating (a typical machine capability curve is roughly
# +-0.5 * P_rated at the terminals). Applied to every 'gen' in build_network.
CONV_Q_FRACTION = 0.55


# ======================================================================
# 5b. REACTIVE SUPPORT  (synchronous condensers + switched shunts)
# ======================================================================
# Germany is installing rotating synchronous condensers (often on the sites
# of retired thermal / nuclear power stations) and STATCOMs to replace the
# voltage support and short-circuit strength lost as those plants close.
# Modelled here as zero-active-power voltage-controlled machines.
SYNC_COND = [
    # bus,      q_mvar (+/- range), vm_pu, note
    ("BW_N",     2200, 1.00, "Stuttgart area - converted plant site / STATCOM"),
    ("BER",      1000, 1.00, "Berlin reactive support"),
    ("N_KUESTE", 1600, 1.01, "offshore hub - dynamic voltage support"),
    ("SH",       1400, 1.00, "Schleswig-Holstein - SC (wind-export voltage support)"),
    ("MV",       1000, 1.00, "Mecklenburg-Vorpommern - SC"),
    ("BY_N",     1000, 1.00, "Nuremberg - SC / STATCOM"),
    ("ST",       1400, 1.00, "Saxony-Anhalt - SC (central-corridor voltage support)"),
    ("TH",       1200, 1.00, "Thuringia - SC (central-corridor voltage support)"),
]

# Switched shunt compensation (steady-state). Negative q_mvar = capacitive
# (voltage-raising, for load pockets); positive = inductive (voltage-lowering,
# for lightly-loaded cable/line-charging-rich buses in high-RES hours).
# 'q_mvar' is the value in the base case; scenarios may rescale (see build).
SHUNTS = [
    # bus,          q_mvar,  note
    ("BY_S",        -1400, "Munich load pocket - capacitor banks"),
    ("BW_S",        -1000, "southern BW - capacitor banks"),
    ("BY_N",         -700, "Nuremberg - capacitor banks"),
    ("SN_LAUSITZ",   -600, "Lausitz - capacitor banks"),
    ("HE_RM",        -500, "Rhein-Main - capacitor banks"),
    ("BW_220",       -400, "220 kV BW - capacitor bank"),
    ("BY_220",       -400, "220 kV Bavaria - capacitor bank"),
    ("N_KUESTE",     +300, "offshore hub - small reactor (cable/line charging)"),
]


# ======================================================================
# 6. RENEWABLE GENERATION  (as pandapower 'sgen': PQ, no voltage control)
# ======================================================================
# 'p_inst_mw' is the installed capacity connected at this transmission bus
# (a representative transmission-visible share of the national fleet).
# The per-scenario capacity factor multiplies it.
#
#   type: 'wind_offshore' | 'wind_onshore' | 'pv'
#
# National installed (2024-ish, transmission-visible share modelled here):
#   wind offshore  ~ 9 GW  (all coastal)
#   wind onshore   ~ 62 GW (north-weighted)
#   PV             ~ 90 GW (south/east-weighted; only ~35 GW is transmission-
#                          visible, the rest sits in distribution -> modelled
#                          as a reduced transmission-connected equivalent)
RES_GEN = [
    # bus,        p_inst_mw, type,            note
    ("N_KUESTE",  9000,  "wind_offshore", "aggregate North Sea + Baltic offshore infeed"),
    ("SH",        4500,  "wind_onshore",  "Schleswig-Holstein onshore wind"),
    ("NDS_W",     6000,  "wind_onshore",  "Lower Saxony onshore wind (largest onshore region)"),
    ("MV",        3500,  "wind_onshore",  "Mecklenburg-Vorpommern onshore wind"),
    ("BB_N",      4000,  "wind_onshore",  "Brandenburg onshore wind"),
    ("ST",        3000,  "wind_onshore",  "Saxony-Anhalt onshore wind"),
    ("NDS_O",     2000,  "wind_onshore",  "Lower Saxony East onshore wind"),
    ("HE_RM",     1500,  "pv",            "Hesse PV (transmission-visible share)"),
    ("RLP_SL",    2000,  "pv",            "Rhineland-Palatinate PV"),
    ("BW_N",      3500,  "pv",            "Baden-Wuerttemberg PV"),
    ("BW_S",      1500,  "pv",            "southern BW PV"),
    ("BY_N",      4500,  "pv",            "northern Bavaria PV (very high density)"),
    ("BY_S",      3000,  "pv",            "southern Bavaria PV"),
    ("ST",        1500,  "pv",            "Saxony-Anhalt PV (large open-field parks)"),
]


# ======================================================================
# 7. OPERATING SCENARIOS  (representative hours)
# ======================================================================
# Each scenario sets: load scaling, and a capacity factor per RES type.
# The base case is the reference for Stages 2-3.
@dataclass
class Scenario:
    name: str
    label: str
    load_scale: float
    cf_wind_offshore: float
    cf_wind_onshore: float
    cf_pv: float
    note: str = ""


SCENARIOS = [
    Scenario("base",       "Base case - winter evening, moderate wind, no sun",
             load_scale=1.00, cf_wind_offshore=0.65, cf_wind_onshore=0.45, cf_pv=0.00,
             note="Reference operating point for Stages 2 and 3. Net import hour."),
    Scenario("high_wind",  "High wind - winter storm, minimal sun",
             load_scale=0.95, cf_wind_offshore=0.92, cf_wind_onshore=0.82, cf_pv=0.02,
             note="Maximum north-to-south transfer stress."),
    Scenario("high_sun",   "High sun - summer midday, low wind, low load",
             load_scale=0.72, cf_wind_offshore=0.20, cf_wind_onshore=0.15, cf_pv=0.72,
             note="South/east surplus; possible reverse flows and high voltages."),
    Scenario("wind_and_sun", "High wind AND high sun - spring midday",
             load_scale=0.78, cf_wind_offshore=0.85, cf_wind_onshore=0.70, cf_pv=0.65,
             note="Extreme renewable surplus, large export / curtailment pressure."),
    Scenario("dunkelflaute", "Dunkelflaute - winter peak, no wind, no sun",
             load_scale=1.02, cf_wind_offshore=0.06, cf_wind_onshore=0.04, cf_pv=0.00,
             note="Maximum import and conventional dispatch; adequacy stress."),
]


# ======================================================================
# 8. OPERATING LIMITS  (thresholds against which violations are judged)
# ======================================================================
# These are STUDY thresholds. Where a real study would cite the exact grid
# code figure, the reasoning is given. See docs/08_grid_code_framework.md.
LIMITS = dict(
    # Steady-state voltage band at EHV. VDE-AR-N 4130 / TSO practice keeps
    # 380 kV within roughly 380-420 kV (1.00-1.105 pu) normal, and a wider
    # 350-440 kV (0.92-1.16 pu) is tolerated briefly. We use a symmetric
    # study band for clarity.
    vm_pu_min_normal=0.95,
    vm_pu_max_normal=1.05,
    vm_pu_min_n1=0.90,        # wider band accepted in the N-1 (post-fault) state
    vm_pu_max_n1=1.10,
    # Thermal loading. Continuous rating = 100 %. In the N-1 state a short-term
    # overload (up to the 20-minute / seasonal rating) is often accepted; we
    # use 100 % for the normal state and a 115 % ceiling for N-1 screening.
    line_loading_max_normal=100.0,
    line_loading_max_n1=115.0,
    trafo_loading_max_normal=100.0,
    trafo_loading_max_n1=120.0,
)


# ======================================================================
# 9. HOSTING-CAPACITY STUDY SETTINGS
# ======================================================================
HOSTING = dict(
    # Buses at which additional renewable generation is a candidate.
    # (Real siting is driven by resource + land + queue; here we test the
    # electrically interesting locations.)
    candidate_buses=["SH", "NDS_W", "MV", "BB_N", "NDS_O",
                     "BY_N", "BY_S", "BW_N", "RLP_SL", "HE_RM",
                     "ST", "SN_LAUSITZ"],
    step_mw=250.0,          # increment when searching for the limit
    max_probe_mw=14000.0,   # stop probing beyond this (sanity ceiling)
    new_res_pf=1.00,        # new plant assumed at unity PF (grid-code Q available
                            # but not dispatched in the base hosting test)
    # Hosting capacity is the additional infeed that can connect while the grid
    # stays N-0 and N-1 secure. It is evaluated in the 'base' scenario, which is
    # itself N-1 secure, so the result is genuine spare headroom. (In a
    # high-wind hour that headroom is already consumed - see Stage 3 - which is
    # itself a finding.) 'high_sun' additionally stresses southern PV buses.
    eval_scenarios=["base", "high_sun"],
    n1_constrained=True,    # capacity must respect N-1, not just N-0
)


# ======================================================================
# 10. VOLTAGE-STABILITY (P-V / Q-V) SETTINGS
# ======================================================================
PV_STUDY = dict(
    # Buses whose P-V curve we trace (weak / import-dependent buses).
    monitor_buses=["BY_S", "BW_S", "BY_N", "BW_N"],
    # We stress the system by scaling ALL load by lambda while holding
    # generation dispatch (except slack) fixed, and record voltages until
    # the power flow no longer converges (the "nose").
    lambda_start=1.00,
    lambda_step=0.02,
    lambda_max=1.80,
    # Q-V: at each monitor bus, inject/absorb reactive power in steps and
    # record the resulting voltage; the minimum of the Q-V curve is the
    # reactive margin.
    qv_bus=["BY_S", "BW_S"],
    qv_q_min_mvar=-4000.0,
    qv_q_max_mvar=+4000.0,
    qv_q_step_mvar=100.0,
)


# ======================================================================
# 11. SHORT-CIRCUIT (IEC 60909) SETTINGS
# ======================================================================
SC_STUDY = dict(
    faults=["3ph", "1ph", "2ph"],   # pandapower supports 3ph, 2ph, 1ph, 2ph-ground via 'sgm'
    case="max",                      # cmax -> maximum short-circuit current
    monitor_buses="all",
    # Generator and grid sub-transient data for SC are taken from typical
    # values (see build_network.py); this is an approximate IEC 60909
    # calculation, not a validated protection study.
)


# ======================================================================
# helper: quick lookup dicts
# ======================================================================
BUS_BY_NAME = {b["name"]: b for b in BUSES}


def summary() -> dict:
    """Return headline totals for the model, for the docs / sanity checks."""
    load_mw = NATIONAL_PEAK_LOAD_MW
    conv_mw = sum(g[1] for g in CONV_GEN)
    conv_pmax = sum(g[3] for g in CONV_GEN)
    wind_inst = sum(r[1] for r in RES_GEN if r[2].startswith("wind"))
    pv_inst = sum(r[1] for r in RES_GEN if r[2] == "pv")
    return dict(
        n_bus=len(BUSES),
        n_bus_380=sum(1 for b in BUSES if b["vn_kv"] == VN_380),
        n_bus_220=sum(1 for b in BUSES if b["vn_kv"] == VN_220),
        n_line=len(LINES),
        n_trafo=len(TRANSFORMERS),
        n_conv_gen=len(CONV_GEN),
        n_res_gen=len(RES_GEN),
        peak_load_gw=round(load_mw / 1000, 1),
        conv_dispatch_gw=round(conv_mw / 1000, 1),
        conv_pmax_gw=round(conv_pmax / 1000, 1),
        wind_installed_gw=round(wind_inst / 1000, 1),
        pv_installed_gw=round(pv_inst / 1000, 1),
    )


if __name__ == "__main__":
    import json
    print(json.dumps(summary(), indent=2))
