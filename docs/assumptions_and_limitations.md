# Assumptions and limitations

Every simplification below is deliberate and has a stated cost. Listing them is
what keeps a result from being read as more than it can support.

## The big three

### 1. Stylised, reduced-order network — not the real TSO model
The real ENTSO-E / TSO grid model is not public at full detail. This model has
**23 buses** representing regional aggregates, versus thousands in reality.

* **What it buys:** every parameter is visible and justified; the structural
  north→south transfer problem, the generation mix, and the national totals are
  realistic; the *methods* are exactly those a real study uses.
* **What it costs:** absolute numbers for a *specific* substation or line are
  not meaningful. Read the results as *patterns* and *comparisons* (which
  corridors bind, how hosting capacity differs north vs south, how margins move
  with penetration), not as design figures.

### 2. Reinforced backbone → optimistic short-circuit levels and Q-V stiffness
To make a 70 GW national load flow converge with a 23-bus model, the main
corridors carry **5–8 parallel circuits** — a stand-in for the reinforced
(post-Netzentwicklungsplan) grid. This makes the network impedance between buses
small, so:

* **Stage 7 short-circuit currents are higher** than a real German 380 kV bus
  (which is 20–63 kA). Read them **relatively** — which buses are strong vs
  weak, and how the SCR at renewable buses compares.
* **Stage 6 Q-V curves are stiff** (dV/dQ ≈ 0 at strong buses). The P-V margin
  and its *erosion* with northern wind is still a valid finding; the absolute
  Q-V numbers are not.

A real study replaces the backbone with the TSO grid data and validated machine
data, and both distortions disappear.

### 3. Steady-state only — no dynamics
Load flow, N-1, hosting capacity, P-V (via successive load flows), and IEC 60909
are all **steady-state**. This project does **not** cover:

* **fault ride-through** (LVRT/HVRT) — needs an RMS/EMT plant model;
* **frequency response** (LFSM-O / FSM) — needs an RMS frequency simulation;
* **converter control interaction / sub-synchronous oscillation** — needs an EMT
  study with the converter impedance model;
* **transient (first-swing) rotor-angle stability**.

These are the natural **Stage 9 / Master's extension** and are covered in depth
by the companion converter-control project.

## Modelling assumptions

| Assumption | Rationale | Cost |
|---|---|---|
| Constant-power loads | standard for planning load flow | no voltage-dependent load relief; P-V nose is conservative |
| One aggregated offshore infeed node | keeps the model small | no offshore-network detail, no HVDC converter station modelling |
| The interconnection is one slack bus at unity | Germany is strongly coupled to the west | cross-border flows are lumped into one number, not resolved per border |
| Merit-order re-dispatch heuristic (not an OPF) | transparent, fast, good enough for the transfer pattern | not cost-optimal; a real study uses SCOPF |
| Generator Q-limits checked *after* the solve, not enforced in NR | keeps 100s of N-1 runs robust | a bus at its Q-limit is flagged, not re-solved as PQ; slightly optimistic voltages |
| Symmetric study voltage band (0.95–1.05 / 0.90–1.10) | clarity | real EHV bands are asymmetric and route-specific |
| N-1 = loss of one circuit (not a whole double-circuit tower) | the standard credible single contingency | a tower-collapse contingency (both circuits) is more severe and is noted as an extension |
| N-1 screen in Stage 5 only tests branches > 62 % loaded | speed (hundreds of nested solves) | **a lightly loaded branch with a large PTDF onto it could be overloaded by the injection and is not screened — this was asserted, not verified. See `docs/TECHNICAL_AUDIT.md` § H-1. The hosting numbers may be optimistic.** |
| Converter fault contribution neglected (Stage 7) | small, controllable, grid-code-dependent | Ik″ is a lower bound w.r.t. converters; conservative for grid-strength screening |
| PV / wind capacity factors are single representative values | scenario clarity | no time-series / no correlation between weather and load beyond the scenario definition |
| No on-load tap changers modelled as controls | keeps the load flow deterministic | voltage control by taps (a real lever) is not exercised |
| No HVDC links | the study is about the AC grid's limits | the SuedLink/SuedOstLink relief is *implied* by the hosting-capacity gap, not simulated |

## What the numbers are, and are not

Every parameter in `network_data.py` is a **plausible engineering value derived
from a stated rule or a typical published figure** — not a measurement from the
real grid and not TSO data. The study is **transparent and reproducible** but
**not validated against measurement**. Turning a study like this into a
certifiable one requires the TSO grid model, validated equipment data, and the
dynamic stages — that is the boundary between an engineering study and a
grid-connection certificate (FGW TR 4 / TR 8).

## Standing rule on results

No performance figure appears in any document unless it was read from a solved
power flow. Non-convergent scenarios are reported as non-convergent, not
estimated.
