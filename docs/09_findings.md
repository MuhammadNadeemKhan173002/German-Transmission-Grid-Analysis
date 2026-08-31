# 09 — Findings (the engineering-reasoning chain)

This assembles the eight stages into one argument. Every number is read from a
solved power flow; the per-stage reports in `results/reports/` carry the full
tables.

---

## 1. The base case is secure — but only just, on one corridor

*(Stage 2, Stage 3)*

| | base | high_sun | dunkelflaute |
|---|---|---|---|
| bus voltage range | 0.99 – 1.03 pu | 1.00 – 1.03 | 0.99 – 1.03 |
| max line loading (N-0) | **82 %** (corridor L11, ST→TH) | 33 % | 56 % |
| total losses | 3.1 % of load | 0.4 % | 1.0 % |
| net interconnection import | +4.1 GW | +2.2 GW | +2.7 GW |
| N-1 secure? | **38 / 38** | (secure) | 38 / 38 |

The base, high-sun and dunkelflaute (dark-doldrums) operating points are all
**N-1 secure**. The tightest element is already the **central north→south
corridor** even at moderate wind.

## 2. In a high-wind hour the grid is not N-1 secure

*(Stage 3, scenario `high_wind`)*

* N-0: 2 corridors are already over their continuous rating (L11 at 107 %).
* N-1: **34 of 38** single contingencies are secure; **4 are critical** — the
  loss of one circuit on **L05** (NDS_W→Ruhr), **L11** (ST→TH), **L16**
  (MV→Brandenburg) or **L29** (NDS_W→Saarland) drives another corridor to
  116–126 % loading.
* Losses jump to **4.4 %** of load (vs 3.1 % base).

This is exactly the real situation that costs Germany billions per year in
redispatch, and it is the reason for the SuedLink / SuedOstLink HVDC corridors.

## 3. Renewable growth: the north runs out of wires, the south does not

*(Stage 4)*

Scaling every renewable injection by `k`:

| scenario | first N-0 violation at | grid collapses at |
|---|---|---|
| `base` | k ≈ 1.25 (RES ≈ 20 GW) | k ≈ 2.5 (RES ≈ 40 GW) |
| `high_wind` | k = 1.0 (already, RES ≈ 27.5 GW) | k ≈ 2.25 (RES ≈ 60 GW) |
| `wind_and_sun` | k ≈ 1.25 (RES ≈ 44 GW) | k ≈ 2.25 (RES ≈ 70 GW) |
| **`high_sun`** | **never** in the swept range | **never** (RES to 44.6 GW, max loading stays < 55 %) |

The **locational** sweep (Stage 4B) makes the mechanism explicit: adding
capacity in the **north** drives corridor loading up steeply; the same capacity
in the **south** barely moves it, because southern infeed offsets southern load
and *reduces* the north→south transfer.

## 4. Hosting capacity is 3–8× larger in the south

*(Stage 5 — N-1-constrained, `base` scenario, robust figure)*

| region | bus | additional hosting | limited by |
|---|---|---|---|
| **south / centre** | HE_RM | ≥ 14 GW (probe ceiling) | — |
| | BW_N | 12.4 GW | N-1 on L05 |
| | RLP_SL | 11.7 GW | — |
| | BY_S | 11.3 GW | N-1 on L05 |
| | BY_N | 11.1 GW | N-1 on L05 |
| **north** | NDS_O | 5.0 GW | N-0 on L11 |
| | SH | 4.6 GW | N-1 on L03 |
| | BB_N | 4.4 GW | N-0 on L11 |
| | ST | 3.9 GW | N-0 |
| | NDS_W | 3.5 GW | N-0 on L05 |
| | **MV** | **1.7 GW** | N-1 on **L16** |

Every northern bus is limited by the **N-1 rating of a north→south corridor**,
not by resource. **MV** is the worst — it hangs off the single weakest corridor
(L16). The southern buses are limited only by the probe ceiling or by a corridor
that their own injection would *relieve*.

## 5. The analytical backbone confirms it (MATLAB PTDF)

*(MATLAB `sensitivity_analysis.m`)*

| bus | PTDF onto the binding corridor L14 | effect of connecting here |
|---|---|---|
| TH, SN_LAUSITZ, ST, BER, BB_N | +0.20 … +0.27 | **worst** — loads the corridor |
| BY_N, BY_S, BY_220 | **−0.31 … −0.35** | **best** — relieves the corridor |

An optimised allocation of new capacity (`hosting_capacity_optimisation.m`)
therefore puts **all** of it in the centre/south (HE_RM 5.9 GW, BY_N 2.7 GW) and
**none** in the north.

The independent DC power flow (`dc_powerflow_check.m`) reproduces the
pandapower AC flow pattern with **ρ = 0.99** and identifies the same top
corridors — the study is internally consistent.

## 6. Northern wind erodes the southern voltage-stability margin

*(Stage 6)*

| P-V case | nose | active-power margin |
|---|---|---|
| `base` | λ = 1.50 | **50 %** (≈ 35 GW) |
| `base + 1.5× northern wind` | λ = 1.40 | **40 %** (≈ 28 GW) |

Adding 1.5× northern wind costs **10 percentage points** of active-power margin
at the weak southern buses — the extra north→south flow consumes reactive power
in the corridors and leaves the southern load pockets closer to collapse.

*(The Q-V curves are flat in this reduced model — a stated limitation — so the
reactive-margin numbers there are indicative only.)*

## 7. One renewable connection bus is already "weak grid"

*(Stage 7 — IEC 60909, read relatively; see the caveat in the report)*

SCR at renewable connection buses ranges from **2.7** (the weakest — an EMT
control-interaction study would be required under VDE-AR-N 4120 / FGW TR 4) up
to > 50 at strong buses. As synchronous plants close, Sk″ falls everywhere —
the argument for the synchronous condensers and grid-forming plant already in
the model.

## 8. Recommendation

The study **locates and quantifies** the reinforcement need:

1. **Reinforce the north→south corridors** — specifically the routes carrying
   L05, L11, L14, L16, L29 — or add an **HVDC overlay** on the SuedLink /
   SuedOstLink alignments. Without it, northern renewable growth beyond
   ~20–28 GW of simultaneous infeed is not N-1 secure.
2. **Strengthen L16** (MV corridor) first — it is the single element capping the
   most northern hosting capacity for the least investment.
3. **Steer new renewable capacity toward the centre and south** where the
   network can absorb 3–8× more per connection point and where the infeed
   *relieves* the binding corridors.
4. **Add dynamic reactive support in the south** (STATCOM / grid-forming
   storage) to hold the voltage-stability margin as conventional plants close.
5. **Escalate the weak-grid buses (SCR < 3) to an EMT study** before connecting
   large converter plant there.

## What this study does NOT establish

Fault ride-through, frequency response, converter control interaction, and
transient stability — all dynamic, all requiring RMS/EMT, all the **Stage 9 /
Master's extension**. And every absolute number carries the reduced-model caveat
in `docs/assumptions_and_limitations.md`: read the *patterns and comparisons*,
verify the specifics in PowerFactory against the real grid model.
