# Technical audit — engineering depth and correctness

**Purpose.** This project is a *learning* artefact. A learning artefact that
teaches the wrong lesson is worse than none. This document is an honest,
severity-rated review of where the model and methods are sound, where they are
shortcuts you should understand before trusting, and where a result is **not
reliable** and should not be learned from as-is.

**Headline.** The *workflow* and the *reasoning chain* are correct and worth
learning. But the network model was **tuned until it converged and looked
clean** rather than built to a physical spec and left to show real congestion —
and that choice propagates. Stages 2–5 are **directionally right** with the
caveats below. **Stage 6 (Q-V) and Stage 7 (short circuit) are not reliable**,
even relatively.

---

## Severity key

| | meaning |
|---|---|
| **CRITICAL** | invalidates a stated result |
| **MAJOR** | distorts a result or teaches a wrong lesson |
| **MODERATE** | a defensible shortcut you must understand |
| **MINOR** | polish / would improve rigour |

---

## A — CRITICAL — the backbone is over-built until it converges

`python/network/network_data.py`, `LINES`: **13 of 34 corridors carry 4–7
parallel circuits** (ST→TH has 7). Real German 380-kV routes are almost always
**double-circuit** (2), occasionally 3–4 where a second route runs alongside.
Five, six, seven circuits on one corridor **does not exist**.

**How it happened.** During the build the load flow would not converge at
national scale, so `parallel` was raised on the stressed corridors until it did
and until the "base" scenario had zero violations. That is backwards. The
correct procedure is: fix the per-circuit rating and the realistic circuit count
(2, occasionally 3), run the study, and **report the violations** — because a
real 380-kV grid at 70 GW load *is* congested, and quantifying that congestion
is the entire point of the study.

**What it distorts:**

1. **Transfer-capability-to-load ratio is wrong.** The grid looks stronger than
   Germany's. A learner would conclude N-1 security is easier to achieve than it
   is, and that the north→south problem is milder than it is.
2. **Line charging is inflated ~1.5×** (≈ 10 400 Mvar vs a realistic
   5 000–8 000 Mvar), because charging scales with circuit count. This, plus
   item A-3, is why the voltages sit rigidly at 0.99–1.03 and never misbehave.
3. **Network impedance between buses is far too small.** This is the root cause
   of the Stage-7 short-circuit levels being 3–4× reality (§ G) and the Stage-6
   Q-V curves being flat (§ F).
4. **The "critical contingencies" are artificially few.** With realistic
   double-circuit corridors, the loss of one circuit halves a route's capacity;
   many more contingencies would bind.

**Verdict.** Every *absolute* number in the study inherits this. The *patterns*
(north corridor-limited, south not; margin falls with northern wind; losses rise
with transfer) survive because they are structural, not numerical.

**Fix.** Rebuild with `parallel = 2` (a few 3), realistic per-circuit ratings,
and accept that `base` will show a handful of violations and the stressed
scenarios will show many — then the study *measures* the reinforcement need
instead of assuming it away. This is the single most important change.

---

## B — MAJOR — the re-dispatch is national merit-order, not locational; congestion is partly a dispatch artefact

`build_network.py :: _redispatch_conventional`. When renewables rise the code
reduces conventional generation **in national merit order** with **no locational
awareness**. In `high_wind` it leaves northern lignite (ST, SN_LAUSITZ) near
maximum while the corridors south of them are jammed.

A real TSO response to that situation is **re-dispatch**: pay the northern
plants *down* and southern gas *up* to relieve the corridor (this is literally
what German re-dispatch is, ~€3–4 bn/yr). The study's `high_wind` congestion
therefore mixes two things:

* the genuine **network** limit (what remains congested *after* optimal
  re-dispatch — the true reinforcement need), and
* the **dispatch** artefact (congestion a smarter dispatch would remove).

**Wrong lesson risk:** "the grid is N-1 insecure in high wind" — true in reality,
but this study cannot separate how much is wires vs how much is a naive
dispatch. A proper study runs a **security-constrained OPF** (or an explicit
re-dispatch step) and reports the *residual*.

**Fix.** Add a locational re-dispatch step, or a small DC-OPF, before the AC
load flow. Free tools: `pandapower.runopp`, or Pyomo/`linopy` + HiGHS.

---

## C — MAJOR — Stage 6 P-V is an NR-convergence proxy, not a real voltage-collapse margin

`s06_voltage_stability.py :: _pv_curve`. The method scales all load by λ and
calls the "nose" the largest λ that still converges in Newton-Raphson.

**Newton-Raphson non-convergence ≠ the saddle-node bifurcation.** NR can diverge
*before* the true nose (bad Jacobian conditioning near the tip) or a poor
initial guess can make it fail early. The proper tool is a **continuation power
flow** (predictor–corrector with the loading factor as a continuation
parameter), which traces around the nose and gives the true margin.

**Consequence.** The reported margins (base 50 %, +northern-wind 40 %) are a
*convergence* proxy. The **direction** (northern wind erodes the margin) is
physically sound; the **magnitude** ("10 percentage points") is not defensible.

**Fix.** Implement a continuation power flow (a few dozen lines) or use
pandapower's `pandapower.pf.runpp` in a homotopy loop with the tangent
predictor.

---

## D — MAJOR — Stage 6 Q-V produces no usable result

The Q-V curves are essentially flat (`dV/dQ ≈ 0.0000 pu/Gvar`) because the
backbone is over-strong (§ A). The "reactive margin = 4000 Mvar" is just the
edge of the sweep range, not a physical limit. **Stage 6's Q-V half currently
tells you nothing.** It becomes meaningful only after § A is fixed.

---

## E — MAJOR — Stage 7 short-circuit magnitudes and SCR are unreliable

`s07_short_circuit.py`. Reported Ik″ up to **199 kA** at 380 kV; real German
380-kV busbars are **40–63 kA** (63 kA is the top switchgear rating). Causes:

* the over-meshed backbone (§ A) → tiny inter-bus impedance;
* a flat xd″ = 0.25 pu for **every** machine, including biomass and pumped
  hydro, which have different sub-transient behaviour;
* synchronous condensers modelled via their Mvar rating as a proxy machine.

The report already carries a "read relatively" caveat — **but even the relative
reading is shaky**, because the reinforcement in § A is not uniform across
buses. "SCR 2.7 at the weakest renewable bus" could be "SCR < 1" (absurd) or the
bus could actually be fine. **Do not learn a grid-strength conclusion from
Stage 7 as it stands.**

**Fix.** Follows from § A. With realistic impedances, add proper per-machine
sub-transient data and the ext-grid Sk″ split across the real borders.

---

## F — MODERATE — the reactive-power model is too generous; the base case is not a relaxed operating point

* `CONV_Q_FRACTION = 0.55` → every unit has ±0.55·P_max reactive capability,
  applied to P_max not the current dispatch. Real machine capability curves are
  ≈ ±0.4–0.5·P_rated **at the operating point**, shrinking at high P.
* In the **base case** the generators already produce ≈ 30 GVAr — about **75 %
  of the modelled reactive capability**. A real base case leaves generators near
  unity power factor with large reactive reserves for contingencies. This model
  starts reactive-tight.
* This is why `enforce_q_lims` had to be turned off (the solver hits the limits
  and diverges) — a symptom, documented in `config.py`, but a symptom of an
  under-resourced reactive model, not just solver fragility.
* Synchronous condensers placed at buses that already have a voltage-controlling
  generator (BY_N, ST, TH) are **redundant there** — their Q just adds to the
  gen's. Of the "8 synchronous condensers", ≈ 4 do independent work. Voltage
  stability is partly attributable to generous gen-Q, not to the SCs.

**Wrong lesson risk:** over-attributing voltage support to synchronous
condensers, and thinking a base case normally runs reactive-tight.

---

## G — MODERATE — N-1 scope is incomplete

`s03_n1_contingency.py`. Correctly models the credible single contingency as
**loss of one circuit** of a corridor (good). But it omits:

* **generator / infeed N-1** — loss of the largest infeed (the 9 GW offshore
  hub, or a large conventional block). For a *renewable-integration* study this
  is a real gap; loss of a big infeed stresses the grid very differently from
  loss of a line.
* **busbar contingencies** and **common-mode (double-circuit tower) outages**.
* The `severity_index` weights (voltage 100×/pu, thermal 1×/%) are **arbitrary
  and undocumented** — two contingencies with equal SI can be very different.

**Also:** the "N-1 critical" count depends on the arbitrary N-1 limits
(115 % line, 120 % transformer). Real short-term ratings are seasonal and
route-specific (130–150 % for 20 min on a winter line). Change 115 → 125 and
some "critical" contingencies vanish. The number is **soft**.

---

## H — MODERATE — hosting-capacity method: shortcuts that affect the number

`s05_hosting_capacity.py`.

1. **The N-1 screen only tests branches already loaded > 62 %.** A lightly
   loaded branch *can* be overloaded by an injection with a large PTDF onto it.
   `assumptions_and_limitations.md` claims this was "checked to be non-binding
   here" — **it was asserted, not verified**. This can give a hosting number
   that is too high.
2. **One bus at a time.** Real hosting capacity is coupled — 5 GW at SH changes
   what fits at NDS_W. The per-bus figures **cannot be summed**; the true joint
   capacity is lower. (The MATLAB optimiser addresses this, but only in the
   linear DC approximation.)
3. **New plant at unity power factor.** Grid codes *require* ± 0.33 pu reactive
   capability; a plant could use Q to help itself connect. Conservative for
   voltage, but the effect is unexplored.

---

## I — MODERATE — the single-slack interconnection distorts flows

`SLACK_BUS = "IC_WEST"` — one western bus carries **all** of Germany's ~20 GW of
cross-border exchange, spread in reality over ~10 borders. Consequences:

* all import/export loads the **western** corridors;
* **Bavaria's real relief from Austrian imports does not exist** in the model —
  the model forces that power to come from the west across the whole country,
  which **overstates** the north→south / west→south transfer.

Direction of the lesson is right; the magnitude of the southern deficit is
inflated.

---

## J — MODERATE — verification ≠ validation (be precise about what the DC check proves)

`matlab/dc_powerflow_check.m` reports ρ = 0.99 between the independent MATLAB DC
flows and the pandapower AC flows. **This is a genuine and valuable check** — it
rules out coding errors in the flow calculation. But it is **verification, not
validation**: it proves the two codes solve *the same network* consistently. It
says **nothing** about whether that network is physically right (§ A). This is
exactly the "verification vs validation" distinction from your own wind-farm
project — the audit there makes the same point.

---

## K — MODERATE — the high-`k` renewable-sweep rows are unreliable operating points

`s04`, `base` scenario at k ≥ 1.75: losses reach **6–11 %** of load (real
transmission losses are 1.5–2.5 %, maybe 4–5 % in extreme transfer). Those rows
are the solver finding *a* solution in a stressed, near-collapse, high-loss
branch — not a plausible operating point. The sweep table reports them without
flagging that **k ≳ 1.5 should be read as "the grid is already broken here",
not as a smooth trend**.

---

## L — MINOR

* **Zero-sequence data is approximate** — `x0 = 3·x1`, `c0 = 0.6·c1` for lines
  (fine), and `vk0 = vk` for transformers (rough; real YNyn `x0 ≈ 0.8–1.0·x1`).
  The 1-phase short-circuit numbers inherit this.
* **Scenario capacity factors are hand-set** (onshore CF 0.82 in `high_wind`),
  chosen partly to make the scenario bind — not derived from weather data.
* **`branches.csv` exports total line charging `b_pu`** without documenting that
  it must be split half-at-each-end for a π-model.
* **Stage 8 compliance checks are shallow** — they mostly re-report Stages 2–3;
  the reactive-capability check uses the made-up ± 0.55 limit.
* **No convergence/robustness study** — solver tolerance, algorithm, and
  init were fixed once and never varied.

---

## What is actually sound and worth learning

* The **eight-stage workflow** and the **reasoning chain** (`docs/09_findings.md`)
  — this is genuinely how a steady-state transmission assessment is structured.
* **N-1 as loss-of-one-circuit** of a multi-circuit corridor — the correct
  credible-contingency definition.
* **The independent DC verification approach** (as a consistency check — § J).
* **PTDF sensitivity** (`matlab/sensitivity_analysis.m`) — correct method,
  correct interpretation (which buses load vs relieve the binding corridor).
* **The documentation discipline** — one source of truth, reproducible outputs,
  stated assumptions.
* The **structural findings**, which do not depend on the numbers:
  * northern renewable growth is **network-limited**, southern is not;
  * the limit is **N-1 on the north→south corridors**, not resource;
  * more northern transfer **erodes** the southern voltage-stability margin;
  * losses **rise steeply** with transfer.

---

## Which reported numbers to trust

| Result | Trust as-is? | Why |
|---|---|---|
| Base-case V, flows, losses | **direction yes, magnitude soft** | § A inflates capacity; losses ~3 % is plausible |
| N-1 secure/insecure classification | **qualitatively yes** | but § A → too few criticals; § B → dispatch artefact; § G → soft limits |
| Critical contingency *identities* (L05, L11, L14, L16) | **yes** | these are the real N→S corridors; PTDF (§ sound) confirms |
| Renewable sweep: south >> north tolerance | **yes (structural)** | k ≳ 1.5 rows unreliable (§ K) |
| Hosting capacity: north ~2–5 GW, south ~11–14 GW *ratio* | **yes** | absolute numbers affected by § A, § H |
| Hosting capacity absolute MW | **no** | § A, § H-1 (screen), § H-2 (not summable) |
| P-V margin direction (falls with northern wind) | **yes** | § C |
| P-V margin magnitude (50 % → 40 %) | **no** | § C — NR proxy, not continuation |
| Q-V reactive margins | **no** | § D — flat curves, no information |
| Short-circuit Ik″ / Sk″ | **no** | § E — 3–4× reality |
| SCR at renewable buses | **no** | § E — even relatively |
| Grid-code framework table (§ 8, the mapping) | **yes** | it is a documentation deliverable, not a computed result |

---

## Priority fix order (turns it from "workflow demo" into "trustworthy study")

1. **§ A** — rebuild with realistic `parallel = 2` corridors; accept the
   violations. *Everything else depends on this.*
2. **§ B** — add a DC-OPF / re-dispatch step so congestion is the residual, not
   the dispatch.
3. **§ C** — continuation power flow for the real P-V nose.
4. **§ F** — realistic machine capability curves; re-enable `enforce_q_lims`.
5. **§ E** — with § A fixed, proper sub-transient data + multi-border ext-grid.
6. **§ H-1** — screen *all* branches in the hosting N-1 (or prove non-binding).
7. **§ G** — add generator N-1 and document the severity weights.

Items 1–4 are a few days of work each and are also the **Master's-thesis
upgrade path** — real network model, OPF, continuation, dynamics.
