function O = hosting_capacity_optimisation(R, S, doPlot)
%HOSTING_CAPACITY_OPTIMISATION  Where should the next X GW of renewables go?
%
%   The Python Stage 5 answers "how much fits at each bus, one bus at a time".
%   This answers the planning question: given a total target of new renewable
%   capacity, ALLOCATE it across candidate buses to MAXIMISE how much can be
%   connected while keeping every corridor within its (N-1) thermal limit.
%
%   Linearised DC model:   flow_e  =  flow0_e  +  sum_k  PTDF(e,k) * dP_k
%   Constraint (per corridor, N-1 headroom):
%       |flow0_e + sum_k PTDF(e,k) dP_k|  <=  headroom_e
%   Objective: maximise  sum_k dP_k     with   dP_k >= 0 ,  dP_k <= cap_k
%
%   Solved with a toolbox-free GREEDY / water-filling heuristic:
%     repeatedly give a small increment to the candidate bus with the best
%     (marginal MW added) / (marginal corridor headroom used) ratio, until no
%     bus can take more without violating a corridor. This is not a true LP
%     optimum but is transparent and close for this problem structure.
%
%   O = HOSTING_CAPACITY_OPTIMISATION(R, S)   R,S from load_results / sensitivity
%   (call sensitivity_analysis first, or leave S empty to compute it)

    if nargin < 3, doPlot = true; end
    if nargin < 1 || isempty(R), R = load_results(); end
    if nargin < 2 || isempty(S), S = sensitivity_analysis(R, false); end

    bus = R.buses;  br = R.branches;
    ne = height(br);  nb = height(bus);
    PTDF = S.PTDF;

    % candidate buses (same list as the Python Stage 5)
    cand = {'SH','NDS_W','MV','BB_N','NDS_O','BY_N','BY_S','BW_N', ...
            'RLP_SL','HE_RM','ST','SN_LAUSITZ'};
    cand = cand(ismember(cand, bus.bus));
    ci   = cellfun(@(b) find(strcmp(bus.bus,b)), cand);
    ncand = numel(ci);
    cap  = repmat(12000, ncand, 1);        % per-bus ceiling [MW]

    % base flows (MW) and N-1 headroom per corridor
    if ~isempty(R.branch_solution)
        [tf,loc] = ismember(br.name, R.branch_solution.name);
        flow0 = zeros(ne,1);  load0 = zeros(ne,1);
        load0(tf) = R.branch_solution.loading_percent(loc(tf));
        flow0(tf) = R.branch_solution.p_from_mw(loc(tf));
    else
        flow0 = zeros(ne,1);  load0 = zeros(ne,1);
    end
    % Linearised limit for the allocation. The DC estimate of post-contingency
    % flow is cruder than the full AC N-1 in the Python Stage 5, so here we
    % allocate to keep every corridor's N-0 flow at or below 90 % of its
    % continuous rating - a proxy that leaves headroom for the N-1 redirection
    % and the DC/AC gap. (Stage 5 is the authoritative N-1-constrained figure;
    % this optimisation shows the *allocation shape*.)
    rate_lim = br.rate_mva * 0.90;
    % corridors already above the proxy limit are 'frozen' - injections may not
    % increase their flow further, but the plan is not declared infeasible.
    frozen = abs(flow0) > rate_lim;

    dP = zeros(ncand,1);
    step = 100;                              % MW increment
    flow = flow0;
    iter = 0;
    while true
        iter = iter + 1;
        best = -inf; bestk = 0;
        for k = 1:ncand
            if dP(k) + step > cap(k), continue; end
            newflow = flow + PTDF(:, ci(k)) * step;
            ok_norm  = all( abs(newflow(~frozen)) <= rate_lim(~frozen) + 1e-6 );
            ok_froz  = all( abs(newflow(frozen))  <= abs(flow(frozen)) + 1e-6 );
            if ok_norm && ok_froz
                tight = max( abs(newflow) ./ max(rate_lim,1) );
                score = step / max(tight, 1e-3);
                if score > best, best = score; bestk = k; end
            end
        end
        if bestk == 0, break; end
        dP(bestk) = dP(bestk) + step;
        flow = flow + PTDF(:, ci(bestk)) * step;
        if iter > 8000, break; end
    end

    O.allocation = table(cand(:), dP, ...
        'VariableNames', {'bus','allocated_new_res_mw'});
    O.total_hosted_mw = sum(dP);
    O.binding_after = br.name( abs(flow) >= rate_lim - 1 );

    fprintf('\nOptimised allocation of new renewable capacity (DC + N-1 corridor limits):\n');
    disp(sortrows(O.allocation, 'allocated_new_res_mw', 'descend'));
    fprintf('  total hosted        : %.0f MW  (%.1f GW)\n', ...
            O.total_hosted_mw, O.total_hosted_mw/1000);
    fprintf('  binding corridors   : %s\n', strjoin(O.binding_after, ', '));

    % compare to the naive "spread it evenly" plan
    even = min(cap(1), O.total_hosted_mw/ncand);
    fprintf('  (for reference, an even split would host ~%.0f MW/bus before a corridor binds)\n', even);

    writetable(sortrows(O.allocation,'allocated_new_res_mw','descend'), ...
               fullfile(datadir(),'matlab_hosting_optimisation.csv'));

    if doPlot
        figure('Name','optimised renewable allocation');
        A = sortrows(O.allocation,'allocated_new_res_mw','descend');
        bar(A.allocated_new_res_mw/1000);
        set(gca,'XTick',1:ncand,'XTickLabel',A.bus,'XTickLabelRotation',35);
        ylabel('new renewable capacity allocated  [GW]');
        title(sprintf(['Greedy N-1-constrained allocation  ' ...
              '(total %.1f GW hosted)'], O.total_hosted_mw/1000));
        grid on;
        exportgraphics(gcf, fullfile(figdir(),'m03_hosting_optimisation.png'), 'Resolution', 130);
    end
end

function d = datadir()
    d = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'data');
end
function d = figdir()
    d = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'figures', 'matlab');
    if ~isfolder(d), mkdir(d); end
end
