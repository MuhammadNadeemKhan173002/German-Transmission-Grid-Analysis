# MATLAB analysis layer

Base MATLAB only — **no toolboxes** (tested against the pattern used in
R2026a with just MATLAB + Simulink installed). Every function reads the CSVs
the Python pipeline writes and produces its own tables and figures.

## Prerequisite

Run the Python pipeline first so `results/data/` is populated:

```bash
python python/run_all.py
python python/network/export_for_matlab.py
```

## Run everything

From MATLAB, with the repository root as the current folder:

```matlab
cd matlab
run_all_matlab
```

Outputs:

* figures  → `results/figures/matlab/m0*.png`
* tables   → `results/data/matlab_*.csv`
* a short combined note → `results/reports/matlab_findings.md`

## The scripts

| script | what it does | why it matters |
|---|---|---|
| `load_results.m` | reads every Python CSV into one struct `R` | one call, everything available |
| `dc_powerflow_check.m` | **independent** DC power flow (`P = Bθ`), compared to the pandapower AC flows | verification — two methods that agree rule out silent errors |
| `sensitivity_analysis.m` | PTDF matrix `Bf·Bred⁻¹`; generation-shift factors | tells you *which* buses load the binding corridor and which relieve it — the analytical backbone of the hosting result |
| `hosting_capacity_optimisation.m` | greedy water-filling on the DC model with N-1 corridor limits | answers "given X GW of new renewables, where should they go?" — an optimisation, toolbox-free |
| `statistics_n1.m` | distribution of post-N-1 loading; which elements dominate | the statistical view of Stage 3 |
| `plot_pv_curves.m` | redraws the Stage 6 P-V / Q-V curves; reports the margin change | publication figures + the margin-erosion number |
| `plot_heatmaps.m` | bus-voltage × scenario heat map; renewable-sweep loading heat map | the two overview figures a report needs on page 1 |
| `run_all_matlab.m` | driver — runs all of the above | one command |

## Design notes

* All helpers (`quantile_`, `groupcounts_`, `corr_`, colormaps) are implemented
  inline so nothing needs Statistics/Optimization/Signal toolboxes.
* The DC model is rebuilt from `results/data/network/branches.csv`, which the
  Python export converts to per-unit on the 1000 MVA system base.
* `hosting_capacity_optimisation.m` uses a greedy heuristic, not `linprog`
  (which would need the Optimization Toolbox). The structure of this problem
  (a small number of near-independent corridor constraints) makes the greedy
  allocation close to the LP optimum; the script prints how far it is from an
  even split for reference.
