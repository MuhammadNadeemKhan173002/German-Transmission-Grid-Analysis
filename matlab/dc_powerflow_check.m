function out = dc_powerflow_check(R, doPlot)
%DC_POWERFLOW_CHECK  Independent DC power flow, cross-checked against pandapower.
%
%   An independent implementation is the single most valuable verification
%   step in a power-system study: if two methods built from different code
%   agree, a whole class of silent errors is ruled out (this is exactly the
%   check that caught a sign error in the companion wind-farm project).
%
%   DC model:   P = B * theta        (B = imag nodal admittance, r neglected)
%   Branch flow: P_km = (theta_k - theta_m) / x_km
%
%   Compares the MATLAB DC branch flows against the pandapower AC branch
%   flows (results/data/network/branch_solution.csv). They will not match
%   exactly - DC neglects losses and voltage magnitude - but the pattern and
%   the heavily-loaded corridors must line up.
%
%   out = DC_POWERFLOW_CHECK(R)         R from load_results()
%   out = DC_POWERFLOW_CHECK(R, true)   also draw the comparison plot

    if nargin < 2, doPlot = true; end
    if nargin < 1 || isempty(R), R = load_results(); end

    bus = R.buses;   br = R.branches;   gen = R.gens;   ld = R.loads;
    nb  = height(bus);
    name2idx = containers.Map(bus.bus, num2cell(1:nb));

    % --- nodal power injection (per unit, system base 1000 MVA) ---
    Sbase = 1000;
    Pinj = zeros(nb,1);
    for i = 1:height(gen)
        if ~isKey(name2idx, gen.bus{i}), continue; end
        k = name2idx(gen.bus{i});
        Pinj(k) = Pinj(k) + gen.p_mw(i)/Sbase;
    end
    for i = 1:height(ld)
        k = name2idx(ld.bus{i});
        Pinj(k) = Pinj(k) - ld.p_mw(i)/Sbase;
    end

    % --- build B (susceptance) matrix ---
    B = zeros(nb,nb);
    fk = zeros(height(br),1); tk = zeros(height(br),1); bser = zeros(height(br),1);
    for e = 1:height(br)
        f = name2idx(br.from_bus{e});  t = name2idx(br.to_bus{e});
        b = 1/br.x_pu(e);
        fk(e)=f; tk(e)=t; bser(e)=b;
        B(f,f)=B(f,f)+b;  B(t,t)=B(t,t)+b;
        B(f,t)=B(f,t)-b;  B(t,f)=B(t,f)-b;
    end

    % --- solve with the slack angle fixed at 0 ---
    slack = find(bus.type==3, 1);
    keep  = setdiff(1:nb, slack);
    theta = zeros(nb,1);
    theta(keep) = B(keep,keep) \ Pinj(keep);

    % --- branch flows (MW) ---
    Pflow_pu = bser .* (theta(fk) - theta(tk));
    Pflow_mw = Pflow_pu * Sbase;
    loading  = 100 * abs(Pflow_mw) ./ br.rate_mva;

    out = table(br.name, br.from_bus, br.to_bus, Pflow_mw, loading, ...
        'VariableNames', {'name','from','to','dc_p_mw','dc_loading_pct'});

    % --- cross-check against pandapower AC flows ---
    if ~isempty(R.branch_solution)
        S = R.branch_solution;
        [tf,loc] = ismember(out.name, S.name);
        ac_p = nan(height(out),1);  ac_load = nan(height(out),1);
        ac_p(tf)    = S.p_from_mw(loc(tf));
        ac_load(tf) = S.loading_percent(loc(tf));
        out.ac_p_mw = ac_p;
        out.ac_loading_pct = ac_load;
        out.abs_flow_err_mw = abs(abs(out.dc_p_mw) - abs(ac_p));

        good = ~isnan(ac_p);
        rho  = corr_(abs(out.dc_p_mw(good)), abs(ac_p(good)));
        mae  = mean(out.abs_flow_err_mw(good), 'omitnan');
        fprintf('\nDC vs AC branch flow:\n');
        fprintf('  correlation |P|            : %.4f\n', rho);
        fprintf('  mean abs flow difference   : %.0f MW  (%.1f%% of mean AC flow)\n', ...
                mae, 100*mae/mean(abs(ac_p(good))));
        fprintf('  most-loaded 5 (DC):\n');
        srt = sortrows(out, 'dc_loading_pct', 'descend');
        disp(srt(1:min(5,height(srt)), {'name','from','to','dc_loading_pct','ac_loading_pct'}));

        if doPlot
            figure('Name','DC vs AC power flow');
            subplot(1,2,1);
            plot(abs(ac_p(good)), abs(out.dc_p_mw(good)), 'o'); hold on;
            mx = max([abs(ac_p(good)); abs(out.dc_p_mw(good))]);
            plot([0 mx],[0 mx],'k--');
            xlabel('|P_{from}|  pandapower AC  [MW]');
            ylabel('|P_{from}|  MATLAB DC  [MW]');
            title(sprintf('branch flow agreement  (\\rho = %.3f)', rho));
            grid on; axis square;
            subplot(1,2,2);
            [~,ix] = sort(out.dc_loading_pct,'descend');
            bar([out.dc_loading_pct(ix), out.ac_loading_pct(ix)]);
            legend('DC','AC (pandapower)','Location','northeast');
            xlabel('branch (sorted by DC loading)'); ylabel('loading [%]');
            title('loading comparison'); grid on;
            exportgraphics(gcf, fullfile(figdir(), 'm01_dc_vs_ac_powerflow.png'), 'Resolution', 130);
        end
    end

    writetable(out, fullfile(datadir(), 'matlab_dc_powerflow.csv'));
    fprintf('wrote results/data/matlab_dc_powerflow.csv\n');
end

% ---- small helpers (toolbox-free) --------------------------------------
function r = corr_(a,b)
    a = a - mean(a); b = b - mean(b);
    r = (a'*b) / (norm(a)*norm(b) + eps);
end
function d = datadir()
    d = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'data');
end
function d = figdir()
    d = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'figures', 'matlab');
    if ~isfolder(d), mkdir(d); end
end
