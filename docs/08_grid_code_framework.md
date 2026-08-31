# Stage 8 - German grid-connection framework

The point of this stage is **not** to memorise standards. For each
requirement the standards impose, we ask two questions:

1. *What engineering quantity does it constrain?*
2. *How would I verify it in a grid study?*

That mapping is what a grid-connection / certification engineer actually
uses. The dynamic requirements (FRT, frequency response) need an
RMS/EMT simulation and are the natural next stage - they are covered in
depth by the companion converter-control project.

## Standards in play

| Level | Document | Scope |
|---|---|---|
| EU | Reg. (EU) 2016/631 - **NC RfG** | requirements for generators, type A-D |
| DE MV | **VDE-AR-N 4110** | connection to the medium-voltage network |
| DE HV | **VDE-AR-N 4120** | connection to the high-voltage network (110 kV) |
| DE EHV | **VDE-AR-N 4130** | connection to the extra-high-voltage network (220/380 kV) |
| DE | **FGW TR 3** | measurement of electrical characteristics |
| DE | **FGW TR 4** | modelling and model validation |
| DE | **FGW TR 8** | certification of electrical characteristics |
| int'l | **IEC 60909** | short-circuit current calculation |
| int'l | **IEC 61400-21 / -27** | wind-turbine PQ measurement / electrical simulation models |

## Requirement -> verification mapping

| Requirement | Standard | What it asks | How this study verifies it |
|---|---|---|---|
| Steady-state voltage band | VDE-AR-N 4120/4130 | Connection-point voltage stays inside the agreed band in normal operation (EHV: ~ 0.9-1.1 pu, tighter in practice). | Stage 2 load flow reports V at every bus for every scenario; Stage 5 hosting capacity is voltage-constrained. |
| Voltage band after a contingency (N-1) | VDE-AR-N 4120/4130, TSO grid code | The system stays inside a wider band after the loss of any single element. | Stage 3 N-1 checks V against the N-1 band for every single-element outage. |
| Thermal loading / (n-1) security | TSO planning code, ENTSO-E | No transmission element exceeds its rating in normal operation; short-term ratings may be used post-contingency. | Stage 2 (N-0) and Stage 3 (N-1) report line/transformer loading vs the continuous and short-term limits. |
| Reactive-power capability | EU RfG Art. 21/25, VDE-AR-N 4120 Fig. (P-Q profile) | A generating plant must be able to provide reactive power over a defined P-Q range at the connection point (e.g. cos phi 0.95 under/over-excited). | Modelled: every conventional unit has +/- 0.55 P_rated reactive capability; Stage 6 Q-V curves quantify the reactive margin at weak buses. A full check compares the plant P-Q envelope to the required profile. |
| Fault ride-through (LVRT/HVRT) | EU RfG Art. 14/16, VDE-AR-N 4120 | The plant stays connected through a defined voltage-time profile and injects reactive current proportional to the voltage deviation. | Requires a dynamic (RMS/EMT) simulation of the plant converter - OUT OF SCOPE of this steady-state study; noted as the natural Stage-9 extension and covered by the companion converter project. |
| Frequency response (LFSM-O / FSM) | EU RfG Art. 13/15 | Active power reduces on over-frequency (LFSM-O) and, for type C/D, follows a droop around nominal (FSM). | Dynamic requirement - out of scope here. The generator governor droop is represented conceptually in the re-dispatch; a real check needs an RMS frequency simulation. |
| Short-circuit contribution | VDE-AR-N 4120, IEC 60909 | The plant's fault-current contribution and the connection-point short-circuit level must be known (equipment rating, protection settings). | Stage 7 computes Ik'' / Sk'' at every bus (IEC 60909, approximate) and the SCR at renewable connection buses. |
| Grid strength for converter stability | VDE-AR-N 4120, FGW TR 4 | At low short-circuit ratio the plant model must be validated by EMT study for control interaction / sub-synchronous oscillation. | Stage 7 flags buses with SCR < 3; the EMT study itself is the Stage-9 / companion-project extension. |
| Model & validation (the deliverable) | FGW TR 4, IEC 61400-27 | The simulation model submitted for a connection study must be validated against measurement within stated tolerance bands. | This study is transparent and reproducible (one command regenerates every result) but is NOT validated against measured data - stated plainly in docs/assumptions_and_limitations.md. TR 3 measurement + TR 4 validation is what turns a study like this into a certifiable one. |
| Certification chain | FGW TR 8, VDE-AR-N 4120 App. | Unit certificate -> plant/project certificate -> conformity confirmation, issued by an accredited body. | Framework only - this project produces the *engineering evidence* that feeds a project certificate (load flow, N-1, short circuit), not the certificate. |

## Where this study sits

This project produces the **steady-state engineering evidence** that a
project (plant) certificate needs: load flow, N-1 security, losses,
hosting capacity, voltage stability, and an approximate short-circuit
level. It does **not** produce the dynamic evidence (FRT, frequency
response, converter control interaction) or a validated model - those
require the RMS/EMT work and a measurement campaign, which is the
boundary between an engineering study and a certifiable one.