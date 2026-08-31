# Methodology

## Principles (shared with the companion projects)

1. **One source of truth for every number.** `python/network/network_data.py`
   holds every parameter with a stated engineering reason. Nothing numeric is
   hard-coded in an analysis script.
2. **Results are reproducible outputs, not source.** `results/` is regenerated
   by `python python/run_all.py` + `matlab/run_all_matlab.m`. A fresh clone
   reproduces every figure and table.
3. **Verify with a second, independent method.** The MATLAB DC power flow is
   built from separate code and cross-checked against the pandapower AC flows.
   Two methods that agree rule out a whole class of silent errors.
4. **State assumptions and limits explicitly.** `assumptions_and_limitations.md`
   lists every simplification with its cost. Where the reduced model distorts a
   result it is flagged in that stage's report.
5. **Measure, don't assert.** Every reported figure is read from a solved power
   flow, not estimated.

## Tools and why each one

| Tool | Role | Rationale |
|---|---|---|
| **PowerFactory** | primary engineering environment (you) | industry standard for German connection studies; RMS/EMT capable |
| **pandapower / Python** | automation, the eight stages, verification | free, scriptable, hundreds of scenario runs, transparent |
| **MATLAB (base)** | research/analysis layer | independent DC verification, PTDF sensitivity, optimisation, statistics, publication plots |

## Power-flow method

* **AC load flow:** Newton-Raphson, DC-initialised (`init="dc"`), which is
  robust for a stressed transmission grid. Tolerance 1e-6 MVA, ≤ 40 iterations.
* **Generator reactive limits** are *not* strictly enforced inside NR (see the
  note in `python/common/config.py`): enforcing them repeatedly diverges the
  solver over several hundred N-1 runs, and reactive adequacy is instead checked
  *after* the solve by `common.metrics.reactive_adequacy()`. This is standard
  practice for a stressed planning grid and is stated in the limitations.
* **DC load flow** (MATLAB) neglects losses and voltage magnitude:
  `P = B θ`, branch flow `(θ_k − θ_m)/x`. Used only for verification and for the
  linear PTDF sensitivities.

## Stage-by-stage method

### Stage 2 — base-case load flow
Solve each of the five scenarios. Report per bus: V, angle, net injection.
Per branch: P, Q, current, loading %. Per system: losses, interconnection
exchange, generation balance by fuel. Flag any N-0 violation.

### Stage 3 — N-1 contingency
The credible single contingency for a multi-circuit corridor is the **loss of
one circuit** (`parallel −= 1`), not the whole corridor; single-circuit lines
are taken fully out of service. For every contingency, re-solve and score:

```
SI = Σ max(0, line_loading% − 115)   +   Σ max(0, trafo_loading% − 120)
   + 100 · Σ [ max(0, 0.90 − V) + max(0, V − 1.10) ]
   + 1000  if any bus voltage is NaN (islanded / collapsed)
```

`SI = 0` ⇒ N-1 secure for that contingency. The contingencies with `SI > 0`
(or non-convergence) are the **critical contingencies**, ranked by `SI`.

### Stage 4 — renewable integration sweep
* **Uniform:** scale every renewable injection by `k ∈ {1.0 … 2.5}`,
  re-dispatch conventional down the merit order, re-solve. Track max loading,
  N-0 violations, losses, interconnection exchange, and a first-order
  curtailment proxy.
* **Locational:** the same `k` applied to *only* the northern renewables, then
  *only* the southern renewables — to show that *where* the capacity connects
  matters as much as *how much*.

### Stage 5 — hosting capacity
Per candidate bus, in the `base` (N-1-secure) scenario: add a new renewable
injection, ramp it up in 250 MW steps, re-solving each step, until the first
N-0 **or** single-circuit N-1 violation. Bisection-refine the last interval.
Record the binding constraint (which element, which contingency).
`high_sun` is evaluated additionally to stress southern PV buses.
The N-1 screen only tests branches already loaded above 62 % (the only ones
that could plausibly be pushed into violation) — a documented speed-up.

### Stage 6 — voltage stability
* **P-V:** scale *all* load by `λ ≥ 1` (dispatch fixed except slack), re-solve,
  record V at the weak import-dependent buses until the power flow no longer
  converges (the "nose"). `(λ_nose − 1) · base_load` is the active-power margin.
  Traced for `base` and for `base + 1.5× northern wind` to test margin erosion.
* **Q-V:** at a weak bus, sweep a fictitious reactive source; record V(Q).
  The most-absorbing Q that still converges is the reactive margin; `dV/dQ`
  near the operating point measures electrical weakness.

### Stage 7 — short circuit
pandapower `shortcircuit` (IEC 60909 equivalent-voltage-source method, `cmax`).
Synchronous machines: xd″ = 0.25 pu. Converter-interfaced generation
conservatively **neglected** (small, controllable, grid-code-dependent
contribution). Faults: 3ph, 2ph, 1ph (zero-sequence line data provided).
Report Ik″, ip, Sk″ per bus, and SCR = Sk″ / installed RES at renewable buses.

### Stage 8 — grid-connection framework
A `requirement → (standard, what it asks, how this study verifies it)` table
covering EU RfG, VDE-AR-N 4110/4120/4130 and FGW TR 3/4/8, plus a
per-scenario compliance table for the checks that *are* verifiable in a
steady-state study. Dynamic requirements (FRT, frequency response) are named
as the next-stage / companion-project extension.

## MATLAB layer

| script | method | output |
|---|---|---|
| `dc_powerflow_check.m` | independent DC PF, compared to pandapower AC | correlation, MAE, comparison plot |
| `sensitivity_analysis.m` | PTDF = Bf · Bred⁻¹; generation-shift factors | which buses load / relieve the binding corridor |
| `hosting_capacity_optimisation.m` | greedy water-filling on the linearised DC + N-1 corridor limits | optimal allocation of new capacity across buses |
| `statistics_n1.m` | distribution of post-N-1 loading; element frequency | box plots, security-by-scenario bars |
| `plot_pv_curves.m` / `plot_heatmaps.m` | replot Stage 6 / overview | publication figures |

## Measurement discipline

No performance figure appears in any report unless it was read from a solved
power flow. Where a quantity cannot be computed (a non-convergent scenario), the
report says so rather than estimating.
