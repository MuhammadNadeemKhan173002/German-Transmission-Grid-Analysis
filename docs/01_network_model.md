# 01 — The network model

Everything here is generated from `python/network/network_data.py` — the single
source of truth. `python python/network/network_data.py` prints the headline
totals.

## Scope: what this model is

A **stylised, reduced-order representative model** of the German 380/220-kV
transmission system. It is **not** the ENTSO-E / TSO network model (not public
at full detail). It is built to reproduce the *engineering behaviour* that the
study depends on:

* a **wind-rich north** — onshore wind in SH / Lower Saxony / MV / Brandenburg,
  plus a large aggregated **offshore infeed** node on the coast;
* a **load- and (former nuclear-) heavy south** — Baden-Württemberg, Bavaria;
* **lignite** in the central-east (Saxony-Anhalt, Lausitz) and the Rhineland,
  **hard coal** in the Ruhr, **gas** spread nationally, **no nuclear**
  (all units shut April 2023);
* and therefore the structural **north → south transfer problem**.

## Size

| Element | Count |
|---|---|
| Buses | 23 (19 at 380 kV, 4 at 220 kV) |
| Lines (corridors) | 34 |
| 380/220 kV transformers | 4 (3 × 1000 MVA each) |
| Conventional units | 21 (gas, hard coal, lignite, biomass, pumped hydro) |
| Synchronous condensers | 8 (voltage & short-circuit support) |
| Switched shunts | 9 |
| Renewable injections | 14 (wind onshore/offshore, PV) |
| External grid (slack) | 1 (western interconnection landing point) |

## Bus regions

| id | region | kind | notes |
|---|---|---|---|
| N_KUESTE | North Sea coast / offshore hub | hub | aggregated offshore + coastal infeed |
| SH | Schleswig-Holstein | wind | onshore wind heavy |
| NDS_W | Lower Saxony West (Emsland) | mixed | largest onshore-wind region + gas |
| NDS_O | Lower Saxony East (Wolmirstedt) | transit | central-corridor node |
| MV | Mecklenburg-Vorpommern | wind | onshore wind, weakly connected |
| BB_N | Brandenburg North | wind | onshore wind |
| BER | Berlin | load | metropolitan load pocket |
| ST | Saxony-Anhalt | mixed | lignite + wind + PV |
| SN_LAUSITZ | Saxony / Lausitz | gen | lignite (phase-out) |
| NRW_RUHR | NRW Ruhr | load | largest load; hard coal |
| NRW_RHLD | NRW Rhineland | mixed | load + Rhineland lignite |
| HE_RM | Hesse / Rhein-Main | load | Frankfurt, data centres |
| TH | Thuringia | transit | pumped hydro; central corridor |
| RLP_SL | Rhineland-Palatinate / Saarland | mixed | steel load + gas |
| BW_N | Baden-Württemberg North | load | Stuttgart, automotive; STATCOM |
| BW_S | Baden-Württemberg South | gen | Black Forest pumped hydro |
| BY_N | Bavaria North | load | Nuremberg; PV dense |
| BY_S | Bavaria South | load | Munich; lost nuclear (Isar) |
| NRW_220 / BY_220 / HE_220 / BW_220 | 220 kV offtakes | load | sub-transmission demand |
| IC_WEST | western interconnection | hub | **slack** — FR/BE/NL synchronous coupling |

## Line & transformer parameters

Per-circuit values, typical for German equipment (see `docs/data_sources.md`):

| | 380 kV OHL (quad bundle) | 220 kV OHL (twin bundle) |
|---|---|---|
| r′ | 0.020 Ω/km | 0.060 Ω/km |
| x′ | 0.25 Ω/km | 0.30 Ω/km |
| c′ | 13.0 nF/km | 11.0 nF/km |
| thermal | ≈ 2.55 kA/circuit → ≈ 1.68 GVA | ≈ 1.30 kA/circuit → ≈ 0.50 GVA |

`parallel` = number of circuits on the corridor. Double-circuit towers are the
German norm; the busiest north→south corridors carry 5–8 circuits here,
representing the reinforced (post-Netzentwicklungsplan) backbone — see the
limitation note in `docs/assumptions_and_limitations.md`.

Zero-sequence data for the single-line-to-ground short circuit uses the standard
overhead-line ratios r₀ ≈ 3 r₁, x₀ ≈ 3 x₁, c₀ ≈ 0.6 c₁.

Transformers: 1000 MVA units, u_k = 13 %, u_kr = 0.35 %, vector group YNyn0.

## Load

Winter-evening peak reference, ≈ 70 GW total (national peak ≈ 78 GW), constant
power at power factor 0.97, scaled per scenario. Distribution roughly follows
regional demand (Ruhr 9.5 GW, Munich 6.5 GW, Stuttgart 6.5 GW, Berlin 3.2 GW …).

## Generation

**Conventional** (`gen`, voltage-controlled): gas ≈ 30 GW, hard coal ≈ 13 GW,
lignite ≈ 13 GW, biomass ≈ 6 GW (must-run baseload), pumped hydro ≈ ±8 GW.
Each unit has ± 0.55 · P_rated reactive capability. Dispatched by a merit-order
re-dispatch heuristic so that the interconnection (slack) exchange stays modest.

**Renewable** (`sgen`, PQ, no voltage control): installed capacities are a
representative *transmission-visible* share of the national fleet — offshore
9 GW (coast), onshore ≈ 23 GW (north-weighted), PV ≈ 17.5 GW (south/east). The
per-scenario capacity factor multiplies these.

## The five operating scenarios

| scenario | load | offshore CF | onshore CF | PV CF | what it stresses |
|---|---|---|---|---|---|
| `base` | 1.00 | 0.65 | 0.45 | 0.00 | reference — moderate wind, net import |
| `high_wind` | 0.95 | 0.92 | 0.82 | 0.02 | **max north→south transfer** |
| `high_sun` | 0.72 | 0.20 | 0.15 | 0.72 | southern surplus, high voltages |
| `wind_and_sun` | 0.78 | 0.85 | 0.70 | 0.65 | extreme renewable surplus |
| `dunkelflaute` | 1.02 | 0.06 | 0.04 | 0.00 | **adequacy** (import + conventional) |

## Operating limits (study thresholds)

| | normal (N-0) | post-contingency (N-1) |
|---|---|---|
| voltage | 0.95 – 1.05 pu | 0.90 – 1.10 pu |
| line loading | ≤ 100 % (continuous) | ≤ 115 % (short-term) |
| transformer loading | ≤ 100 % | ≤ 120 % |

These are **study** thresholds chosen for clarity. A real study uses the exact
figures from the applicable grid code — see `docs/08_grid_code_framework.md`.
