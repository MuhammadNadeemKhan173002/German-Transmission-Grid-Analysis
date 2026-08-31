function R = load_results()
%LOAD_RESULTS  Read every CSV the Python pipeline wrote into one struct.
%
%   R = LOAD_RESULTS() returns a struct with fields:
%     R.buses, R.branches, R.gens, R.loads          - network (per-unit)
%     R.base_solution, R.branch_solution            - base-case power flow
%     R.s02_summary, R.s02_balance                  - Stage 2
%     R.n1.<scenario>, R.n1_summary                 - Stage 3
%     R.s04_uniform, R.s04_locational               - Stage 4
%     R.hosting, R.hosting_by_bus                    - Stage 5 (if run)
%     R.pv_curves, R.pv_margins, R.qv_curves        - Stage 6
%     R.sc_3ph, R.sc_1ph, R.sc_2ph, R.scr           - Stage 7
%     R.compliance                                   - Stage 8
%
%   Requires only base MATLAB (readtable). No toolboxes.

    here = fileparts(mfilename('fullpath'));
    D = fullfile(here, '..', 'results', 'data');

    rd = @(varargin) safe_readtable(fullfile(D, varargin{:}));

    R = struct();
    R.buses          = rd('network', 'buses.csv');
    R.branches       = rd('network', 'branches.csv');
    R.gens           = rd('network', 'gens.csv');
    R.loads          = rd('network', 'loads.csv');
    R.base_solution  = rd('network', 'base_solution.csv');
    R.branch_solution= rd('network', 'branch_solution.csv');

    R.s02_summary = rd('s02', 'summary.csv');
    R.s02_balance = rd('s02', 'scenario_generation_balance.csv');

    R.n1 = struct();
    for s = ["base" "high_wind" "wind_and_sun" "dunkelflaute"]
        f = fullfile(D, 's03', sprintf('n1_%s.csv', s));
        if isfile(f), R.n1.(s) = readtable(f); end
    end
    R.n1_summary = rd('s03', 'n1_cross_scenario_summary.csv');

    R.s04_uniform    = rd('s04', 'uniform_sweep.csv');
    R.s04_locational = rd('s04', 'locational_sweep.csv');

    R.hosting        = rd('s05', 'hosting_capacity.csv');
    R.hosting_by_bus = rd('s05', 'hosting_capacity_by_bus.csv');

    R.pv_curves  = rd('s06', 'pv_curves.csv');
    R.pv_margins = rd('s06', 'pv_margins.csv');
    R.qv_curves  = rd('s06', 'qv_curves.csv');
    R.qv_margins = rd('s06', 'qv_margins.csv');

    R.sc_3ph = rd('s07', 'short_circuit_3ph.csv');
    R.sc_1ph = rd('s07', 'short_circuit_1ph.csv');
    R.sc_2ph = rd('s07', 'short_circuit_2ph.csv');
    R.scr    = rd('s07', 'scr_at_res_buses.csv');

    R.compliance = rd('s08', 'compliance_table.csv');

    fprintf('load_results: %d buses, %d branches loaded.\n', ...
            height(R.buses), height(R.branches));
end

function T = safe_readtable(f)
    if isfile(f)
        T = readtable(f);
    else
        warning('missing file: %s (run the corresponding Python stage)', f);
        T = table();
    end
end
