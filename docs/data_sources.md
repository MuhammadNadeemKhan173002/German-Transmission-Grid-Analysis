# Data sources

This model uses **typical published values**, not proprietary TSO data. Nothing
here requires a licence or an NDA. Where a real study would use the TSO grid
model + the Netzentwicklungsplan (NEP) scenarios, this project uses the
transparent stand-in described below.

## Line and transformer electrical parameters

Typical German 380 kV / 220 kV overhead-line values, of the kind published in:

* **DIN VDE / CIGRE** overhead-line reference data;
* university power-systems textbooks (e.g. Oeding/Oswald *Elektrische
  Kraftwerke und Netze*; Heuck/Dettmann/Schulz *Elektrische Energieversorgung*);
* manufacturer conductor catalogues (Al/St bundle conductors).

| Quantity | 380 kV (quad bundle) | 220 kV (twin bundle) | source basis |
|---|---|---|---|
| r′ | 0.020 Ω/km | 0.060 Ω/km | 4 × 265 mm² / 2 × 265 mm² Al/St |
| x′ | 0.25 Ω/km | 0.30 Ω/km | typical geometric mean distance |
| c′ | 13.0 nF/km | 11.0 nF/km | typical for the tower geometry |
| thermal | ≈ 2.55 kA/circuit | ≈ 1.30 kA/circuit | conductor + seasonal rating |
| zero-seq | r₀ ≈ 3r₁, x₀ ≈ 3x₁, c₀ ≈ 0.6c₁ | same | standard OHL ratios |

Transformers: 1000 MVA, u_k ≈ 13 %, u_kr ≈ 0.35 %, typical for a large 380/220 kV
auto-transformer.

## National-scale calibration figures (order of magnitude, ~2023–2024)

| Quantity | Value used | Public reference basis |
|---|---|---|
| Peak load | ≈ 78 GW (model total ≈ 70 GW at the reference hour) | ENTSO-E / Bundesnetzagentur SMARD |
| Installed onshore wind | ≈ 62 GW nationally (≈ 23 GW transmission-visible modelled) | Deutsche WindGuard / BNetzA MaStR |
| Installed offshore wind | ≈ 9 GW (all coastal) | BSH / BNetzA |
| Installed PV | ≈ 90 GW nationally (≈ 17.5 GW transmission-visible modelled) | BSW-Solar / BNetzA MaStR |
| Lignite fleet | ≈ 15 GW (statutory phase-out) | BNetzA Kraftwerksliste |
| Hard coal fleet | ≈ 13 GW (statutory phase-out) | BNetzA Kraftwerksliste |
| Natural gas fleet | ≈ 34 GW | BNetzA Kraftwerksliste |
| Nuclear | 0 GW (last units off April 2023) | BMWK |
| Pumped storage | ≈ 10 GW | BNetzA |
| Net electricity imports (2023–24) | ~10–20 GW in low-renewable hours | ENTSO-E Transparency / SMARD |
| Redispatch volume | multi-TWh/yr, cost ~€3–4 bn/yr | BNetzA Monitoringbericht |

## Regional weighting

* **Wind → north:** SH, Lower Saxony, MV, Brandenburg carry the bulk of onshore
  wind; offshore lands on the SH / Lower Saxony coast (TenneT) and the MV coast
  (50Hertz). — BNetzA MaStR regional statistics.
* **PV → south/east:** Bavaria has the highest installed density; strong in
  Baden-Württemberg and the eastern Länder. — BSW-Solar regional data.
* **Load → south/west:** Ruhr, Rhein-Main, Stuttgart, Munich, Berlin. — SMARD /
  regional GDP proxies.
* **TSO zones:** TenneT (north-south strip), 50Hertz (east/northeast),
  Amprion (west), TransnetBW (southwest). — the four German TSOs.

## Corridors and the north→south problem

The routing of the model's corridors follows the real 380 kV backbone and the
NEP corridor projects at a schematic level:

* western corridor (coast → Ruhr → Rhineland → Saarland → Stuttgart);
* central corridor (Lower Saxony East → Saxony-Anhalt → Thuringia → Rhein-Main
  / Bavaria) — the **SuedLink** route, modelled here as AC;
* eastern corridor (MV → Brandenburg → Saxony-Anhalt → Lausitz → Thuringia /
  Bavaria) — the **SuedOstLink** route.

## Grid-code documents (referenced, not reproduced)

* Regulation (EU) 2016/631 — Network Code "Requirements for Generators" (RfG)
* VDE-AR-N 4110 (MV), 4120 (HV), 4130 (EHV)
* FGW TR 3 (measurement), TR 4 (modelling & validation), TR 8 (certification)
* IEC 60909 (short-circuit currents)
* IEC 61400-21 / -27 (wind-turbine PQ measurement / electrical simulation models)

These define *what* must be shown; this study shows *how* the corresponding
engineering quantities are computed. See `docs/08_grid_code_framework.md`.

## For a real study — where to get the actual data

* **ENTSO-E Transparency Platform** — load, generation, cross-border flows.
* **Bundesnetzagentur SMARD.de** — German market & grid data.
* **Netzentwicklungsplan Strom (netzentwicklungsplan.de)** — the TSOs' grid
  development plan, scenarios, and corridor projects.
* **BNetzA Marktstammdatenregister (MaStR)** — every installed unit.
* **The four TSOs** — grid data and connection-study inputs are provided under
  the connection process (not public).
* **SciGRID / oemof / open-source grid models** — public approximate
  transmission models if you want a larger test network than this one.
