function S = sensitivity_analysis(R, doPlot)
%SENSITIVITY_ANALYSIS  Power Transfer Distribution Factors (PTDF) and
%                      generation-shift sensitivities from the DC model.
%
%   PTDF(e, k) = change in flow on branch e  per  1 MW injected at bus k
%               and withdrawn at the slack.
%
%   From these we answer the questions a planner asks:
%     * which corridors does an extra MW of *northern* generation load?
%     * which buses, if generation is added there, RELIEVE the binding corridor?
%   That ranking is the analytical backbone of the hosting-capacity result
%   and of any siting recommendation.
%
%   S = SENSITIVITY_ANALYSIS(R)          uses R from load_results()
%   S = SENSITIVITY_ANALYSIS(R, true)    also draws the PTDF heat map

    if nargin < 2, doPlot = true; end
    if nargin < 1 || isempty(R), R = load_results(); end

    bus = R.buses;  br = R.branches;
    nb = height(bus);  ne = height(br);
    name2idx = containers.Map(bus.bus, num2cell(1:nb));

    % incidence & susceptance
    A = zeros(ne, nb);  bdiag = zeros(ne,1);
    for e = 1:ne
        f = name2idx(br.from_bus{e});  t = name2idx(br.to_bus{e});
        A(e,f) = 1;  A(e,t) = -1;
        bdiag(e) = 1/br.x_pu(e);
    end
    Bf = diag(bdiag) * A;                 % branch flow = Bf * theta
    B  = A' * diag(bdiag) * A;            % nodal susceptance

    slack = find(bus.type==3, 1);
    keep  = setdiff(1:nb, slack);

    Bred = B(keep,keep);
    PTDF = zeros(ne, nb);
    PTDF(:,keep) = Bf(:,keep) / Bred;     % (theta_keep = Bred \ P_keep)
    % slack column is zero by definition

    S.PTDF     = PTDF;                     % ne x nb
    S.branches = br.name;
    S.buses    = bus.bus;

    % --- which corridor is binding in the base solution? ---
    if ~isempty(R.branch_solution)
        [tf,loc] = ismember(br.name, R.branch_solution.name);
        load0 = nan(ne,1);
        load0(tf) = R.branch_solution.loading_percent(loc(tf));
    else
        load0 = zeros(ne,1);
    end
    [~, bind] = max(load0);
    S.binding_branch = br.name{bind};
    S.binding_loading = load0(bind);

    % PTDF of every bus onto the binding branch (MW per MW injected)
    ptdf_bind = PTDF(bind,:)';
    S.ptdf_on_binding = table(bus.bus, ptdf_bind, ...
        'VariableNames', {'bus', sprintf('ptdf_on_%s', br.name{bind})});
    S.ptdf_on_binding = sortrows(S.ptdf_on_binding, 2, 'descend');

    fprintf('\nBinding corridor in the base case: %s  (%.0f%% loaded)\n', ...
            S.binding_branch, S.binding_loading);
    fprintf('Buses whose injection MOST loads it (worst for hosting):\n');
    disp(S.ptdf_on_binding(1:min(6,nb), :));
    fprintf('Buses whose injection RELIEVES it (best for hosting):\n');
    disp(S.ptdf_on_binding(end-min(5,nb)+1:end, :));

    % --- generation-shift: north -> south transfer sensitivity ---
    north = {'N_KUESTE','SH','NDS_W','NDS_O','MV','BB_N','ST'};
    isN = ismember(bus.bus, north);
    S.transfer_ptdf = mean(PTDF(:, isN), 2);   % avg over northern buses
    S.corridor_stress = table(br.name, S.transfer_ptdf, load0, ...
        'VariableNames', {'branch','ptdf_north_inj','base_loading_pct'});
    S.corridor_stress = sortrows(S.corridor_stress, 'ptdf_north_inj', 'descend');

    writetable(S.ptdf_on_binding, fullfile(datadir(),'matlab_ptdf_on_binding.csv'));
    writetable(S.corridor_stress, fullfile(datadir(),'matlab_corridor_stress.csv'));

    if doPlot
        figure('Name','PTDF heat map');
        imagesc(PTDF); colorbar; colormap(bluered());
        clim([-1 1]);
        set(gca,'XTick',1:nb,'XTickLabel',bus.bus,'XTickLabelRotation',90, ...
                'YTick',1:ne,'YTickLabel',br.name,'FontSize',6);
        xlabel('injection bus'); ylabel('branch');
        title('PTDF - branch flow change per MW injected (withdrawn at slack)');
        exportgraphics(gcf, fullfile(figdir(),'m02_ptdf_heatmap.png'), 'Resolution', 130);

        figure('Name','corridor stress from northern injection');
        barh(S.corridor_stress.ptdf_north_inj(1:min(12,ne)));
        set(gca,'YTick',1:min(12,ne), ...
                'YTickLabel', S.corridor_stress.branch(1:min(12,ne)));
        xlabel('flow increase per MW of northern generation  [MW/MW]');
        title('Which corridors carry new northern wind south'); grid on;
        exportgraphics(gcf, fullfile(figdir(),'m02_corridor_stress.png'), 'Resolution', 130);
    end
end

% ---- helpers ---------------------------------------------------------
function d = datadir()
    d = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'data');
end
function d = figdir()
    d = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'figures', 'matlab');
    if ~isfolder(d), mkdir(d); end
end
function c = bluered()
    % simple diverging blue-white-red colormap, toolbox-free
    n = 32; t = linspace(0,1,n)';
    blue2white = [t, t, ones(n,1)];
    white2red  = [ones(n,1), flipud(t), flipud(t)];
    c = [blue2white; white2red];
end
