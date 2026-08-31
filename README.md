# German Transmission Grid Power-System Analysis — Project 1

**Steady-State Security and Renewable Hosting-Capacity Assessment of a German
380/220-kV Transmission Network**

---

> **Central question.** *How does increasing renewable generation affect voltage
> profiles, transmission-line loading, losses and N-1 security in a German
> transmission network, and where can additional renewable generation be
> connected without violating network constraints?*

This is **Project 1** of a staged progression (Beginner → Bachelor → Advanced
Bachelor → Master's). It deliberately contains **no converter design, no PWM, no
semiconductor physics** — it is a *power systems* study. The exact same network
model is intended to be extended into a Master's-level research project later.

---

## What is in this repository

| Part | Tool | What it does | Status |
|---|---|---|---|
| **`python/`** | pandapower + numpy/pandas/matplotlib | builds the network, runs load flow, N-1, the renewable sweep, hosting capacity, P-V/Q-V voltage stability, IEC 60909 short circuit, and the grid-code compliance checks | **complete, runnable** |
| **`matlab/`** | base MATLAB (no toolboxes) | independent DC-power-flow verification, PTDF sensitivity analysis, a toolbox-free hosting-capacity optimisation, N-1 statistics, and overview plots — all reading the Python CSVs | **complete, runnable** |
| **PowerFactory** | DIgSILENT PowerFactory | the primary engineering environment — network model, load flow, short circuit, contingency, selected dynamics | **you do this yourself** (see `docs/powerfactory_workplan.md`) |
| **`docs/`** | — | the methodology, the model description, every assumption and limitation, the data sources, the grid-code framework, and a per-stage guide | **complete** |
| **`results/`** | — | every figure, table and report — **regenerated, not versioned by hand** | generated |

## The eight analysis stages

| # | Stage | Script | Headline output |
|---|---|---|---|
| 1 | Network model | `python/network/build_network.py` | a 23-bus reduced DE 380/220-kV model, map |
| 2 | Base-case load flow | `analysis/s02_base_loadflow.py` | V, δ, flows, losses, generation balance for 5 weather scenarios |
| 3 | N-1 contingency | `analysis/s03_n1_contingency.py` | ranked critical contingencies per scenario |
| 4 | Renewable integration sweep | `analysis/s04_renewable_scenarios.py` | grid stress vs renewable penetration (uniform + locational) |
| 5 | Hosting capacity | `analysis/s05_hosting_capacity.py` | max additional MW per connection bus, N-1-constrained |
| 6 | Voltage stability | `analysis/s06_voltage_stability.py` | P-V / Q-V margins; does renewable growth erode them? |
| 7 | Short circuit (IEC 60909) | `analysis/s07_short_circuit.py` | Ik'' / Sk'' at every bus; SCR at renewable buses |
| 8 | Grid-connection framework | `analysis/s08_grid_code_checks.py` | requirement → verification mapping; compliance table |

## Quick start

```bash
# 1. environment
python -m venv .venv && . .venv/Scripts/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. run the whole Python study  (~3-6 minutes; --quick skips the slow hosting search)
python python/run_all.py
python python/network/export_for_matlab.py            # dump CSVs for MATLAB

# 3. run the MATLAB layer  (in MATLAB, from the repo root)
cd matlab
run_all_matlab
```

Everything under `results/` is then regenerated. A fresh clone + these commands
reproduces the entire study — nothing in `results/` is edited by hand.

## The engineering reasoning chain

The project is built so that the final story is a *chain*, not a number:

```
renewable deployment
   -> power-flow changes
      -> transmission loading  &  voltage profile
         -> N-1 security  ->  critical contingencies
            -> hosting capacity per location
               -> where reinforcement is needed
                  -> engineering recommendation
```

See `docs/00_project_overview.md` for the full narrative and `results/reports/`
for the auto-generated per-stage findings.

## Honesty statement — read `docs/TECHNICAL_AUDIT.md` first

This uses a **stylised, reduced-order representative model** of the German grid
— not the real (non-public) TSO network model.

**`docs/TECHNICAL_AUDIT.md`** is a severity-rated review of what in this project
is sound to learn from and what is not. In short:

* The **workflow and reasoning chain** are correct and worth learning.
* The network backbone was **over-built until it converged** (some corridors
  carry 4–7 circuits; real routes are double-circuit) — a **CRITICAL** flaw that
  makes all *absolute* numbers soft and makes **Stage 6 Q-V and Stage 7 short
  circuit unreliable even relatively**.
* The **structural findings** (north corridor-limited, south not; margin falls
  with northern wind; losses rise with transfer) survive because they don't
  depend on the numbers.
* The audit's Priority Fix Order (realistic corridors → DC-OPF re-dispatch →
  continuation power flow → real machine data) is also the **Master's-thesis
  upgrade path**.

The `docs/09_findings.md` table "Which reported numbers to trust" tells you,
per result, whether to believe the magnitude, the direction, or neither.

*Author: Muhammad Nadeem Khan. Educational power-systems study — not a
certification and not a claim of compliance with any grid code.*
