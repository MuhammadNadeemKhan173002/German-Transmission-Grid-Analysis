# 00 — Project overview

## The question

> How does increasing renewable generation affect voltage profiles,
> transmission-line loading, losses and N-1 security in a German transmission
> network, and where can additional renewable generation be connected without
> violating network constraints?

## Why this is a real power-systems question

Germany's generation is moving from a small number of large synchronous plants
(coal, lignite, and — until April 2023 — nuclear) near the load centres, to a
large number of converter-interfaced wind and PV plants whose *location* is
fixed by resource, not by demand:

* **wind** is overwhelmingly in the **north** (Schleswig-Holstein, Lower Saxony,
  Mecklenburg-Vorpommern, Brandenburg) plus large **offshore** infeed on the
  coast;
* **PV** is spread but weighted **south and east** (Bavaria has the highest
  density);
* the **load** and the closing conventional plants are **south and west**
  (Ruhr, Rhein-Main, Stuttgart, Munich).

The result is a structural **north → south power-transfer problem**: in windy
hours the northern surplus has to cross the country through a limited number of
380 kV corridors. This is exactly why the **SuedLink** and **SuedOstLink** HVDC
links are being built, and why Germany spends billions per year on *redispatch*
(paying northern plants down and southern plants up to relieve the corridors).

This project reproduces that behaviour in a transparent reduced model and
quantifies it.

## The eight stages and how they connect

```
 Stage 1  Network model          the 380/220-kV backbone, 5 weather scenarios
    |
 Stage 2  Base-case load flow    V, angle, flows, losses, generation balance
    |                            -> is the reference operating point secure?
 Stage 3  N-1 contingency        lose one circuit / transformer at a time
    |                            -> which single failures break the grid?
    |                               (the "critical contingencies")
 Stage 4  Renewable sweep        scale renewables up 1.0x -> 2.5x
    |                            -> at what penetration does the grid run out
    |                               of thermal headroom, and where?
 Stage 5  Hosting capacity       per connection bus: how much more fits?
    |                            -> north = small (corridor-limited),
    |                               south = large (relieves the corridor)
 Stage 6  Voltage stability      P-V / Q-V margins
    |                            -> does northern wind erode the southern
    |                               voltage-stability margin?  (yes)
 Stage 7  Short circuit          IEC 60909 Ik'' / Sk'' / SCR
    |                            -> which renewable buses are "weak grid"
    |                               and need an EMT study?
 Stage 8  Grid-code framework    EU RfG, VDE-AR-N 4110/4120/4130, FGW TR 3/4/8
                                 -> for each requirement: what does it ask,
                                    and how did we verify it here?
```

## The engineering-reasoning chain (the point of the project)

The deliverable is not "Bus X sits at 0.97 pu". It is a chain:

1. **More renewables connect** in the north.
2. **Power flows change** — the north→south transfer grows.
3. **Corridor loading rises**; the **voltage profile** shifts.
4. Under **N-1**, the loss of one corridor circuit overloads the parallel
   circuits — the grid is **N-1 insecure** in high-wind hours.
5. The **critical contingencies** are identified (loss of a circuit on L05,
   L11, L14, L16 …).
6. This caps the **hosting capacity** in the north at a few GW per bus, while
   the south hosts ten times more.
7. Therefore **reinforcement** (a new corridor / an HVDC overlay) is needed
   *on the specific routes the study identifies*, or renewable growth must be
   steered south.
8. **Recommendation**: quantified, located, and traceable to the model.

## Where PowerFactory fits

PowerFactory is the primary engineering environment for a professional study.
This repository gives you:

* a **validated reference** — every PowerFactory result can be checked against
  the pandapower + MATLAB results here;
* the **automation** — the hundreds of scenario / N-1 / hosting runs that would
  be tedious to click through;
* the **method** — each stage's script is a worked template you can port.

Build the same network in PowerFactory, reproduce Stage 2 and Stage 3, and
compare. `docs/powerfactory_workplan.md` is the step list.
