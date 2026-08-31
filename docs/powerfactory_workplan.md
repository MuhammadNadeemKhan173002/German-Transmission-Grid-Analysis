# PowerFactory work plan (you do this part)

The Python + MATLAB layers give you a **verified reference**. Your PowerFactory
task is to rebuild the same network and reproduce Stages 1–3 (and optionally 6–7),
then compare — any disagreement is a finding to chase down.

## Phase 0 — you have already done

* PowerFactory "Hello World": External Grid → Bus → Load, P/Q, slack bus,
  110 kV, load flow, reading basic results.

## Phase 1 — transmission-line laboratory

Before the big model, build **Grid → Bus 1 → Line → Bus 2 → Load** and confirm
you can read and reason about:

* `V_s, I_s, V_r, I_r` — sending/receiving voltage and current;
* the voltage drop `ΔV ≈ (R·P + X·Q)/V`;
* the line losses `P_loss = 3·I²·R`;
* the line charging (Ferranti effect) at light load.

Cross-check one case against `matlab/dc_powerflow_check.m` output for a
two-bus cut of this repo's model.

## Phase 2 — load-flow theory

Make sure you can *derive*, not just run:

* per-unit (base power, base voltage per zone, changing base);
* phasors and complex power `S = V·I*`;
* the Y-bus;
* PQ / PV / slack bus types;
* Newton-Raphson (the Jacobian, the mismatch, convergence), and why
  Gauss-Seidel and fast-decoupled are the alternatives.

`docs/methodology.md` and the companion AEEE theory track cover this.

## Phase 3 — rebuild this model in PowerFactory

1. **Buses.** 23 terminals: 19 at 380 kV, 4 at 220 kV. Coordinates from
   `results/data/network/buses.csv` (`vn_kv`, `zone`).
2. **Lines.** 34 lines from `python/network/network_data.py` `LINES`
   (from, to, length, parallel, and the `L380`/`L220` per-km parameters). Use
   PowerFactory's line type editor; set the number of parallel lines.
3. **Transformers.** 4 × (3 units) 380/220 kV, u_k 13 %, YNyn0.
4. **Loads.** From `LOADS` (P) at pf 0.97, scaled per scenario.
5. **Generators.** Conventional units from `CONV_GEN` as synchronous machines
   (PV buses, ± 0.55·P_max reactive). Renewables from `RES_GEN` as static
   generators (PQ). Synchronous condensers from `SYNC_COND`. Shunts from
   `SHUNTS`.
6. **External grid** at `IC_WEST` (slack, V = 1.02 pu, S_sc ≈ 55 GVA).

## Phase 3 checks — compare against this repo

| Check | This repo says | Your PowerFactory result |
|---|---|---|
| Base-case slack (import) | ≈ +4 GW | ? |
| Base-case total losses | ≈ 3 % of load | ? |
| Base-case V range | ≈ 0.99–1.03 pu | ? |
| Base-case max line loading | ≈ 82 % (corridor L11) | ? |
| N-1 base: how many secure? | 38 / 38 | ? |
| N-1 high_wind: critical contingencies | loss of a circuit on L05, L11, L16, L29 | ? |

Values in `results/reports/s02_base_case.md` and `s03_n1_*.md`.

If PowerFactory disagrees by more than a few percent on the base case, check
(in order): per-unit base, line-parameter entry (per-km vs total, parallel
count), transformer impedance, the slack setpoint, and whether Q-limits are
enforced.

## Phase 4 — extend

* **N-1 automation:** PowerFactory's Contingency Analysis command, or a DPL /
  Python script that mirrors `s03_n1_contingency.py`.
* **Renewable scenarios:** operation scenarios / study cases per weather case.
* **Hosting capacity:** a DPL loop that ramps a generator at a candidate bus
  and runs load flow + contingency until a limit — mirrors `s05`.
* **Short circuit:** PowerFactory's IEC 60909 command; compare to
  `results/data/s07/`.

## Phase 5 — the Master's extension

Add **RMS/EMT dynamics**: a converter plant model with fault ride-through and
Q(U) control at one connection point, and study its behaviour under the
critical contingencies this project identified. That is where this project and
the companion converter-control project meet.
