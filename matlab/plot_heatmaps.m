function plot_heatmaps(R)
%PLOT_HEATMAPS  Two overview heat maps that a report needs on the first page.
%
%   1. bus voltage  x  scenario        (from the Stage 2 bus_<scenario>.csv)
%   2. renewable sweep: max line loading  vs  (scenario, k)   (Stage 4)
%
%   plot_heatmaps(R)   R from load_results()

    if nargin < 1 || isempty(R), R = load_results(); end
    D = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'data');

    % ---------- 1. voltage heat map ----------
    scen = {'base','high_wind','high_sun','wind_and_sun','dunkelflaute'};
    B0 = readtable(fullfile(D,'s02','bus_base.csv'));
    busNames = B0.name;
    V = nan(numel(busNames), numel(scen));
    for s = 1:numel(scen)
        f = fullfile(D,'s02',sprintf('bus_%s.csv',scen{s}));
        if ~isfile(f), continue; end
        T = readtable(f);
        [tf,loc] = ismember(busNames, T.name);
        V(tf,s) = T.vm_pu(loc(tf));
    end

    figure('Name','bus voltage x scenario');
    imagesc(V, [0.94 1.06]); colorbar; colormap(rdylgn());
    set(gca,'XTick',1:numel(scen),'XTickLabel',scen,'XTickLabelRotation',20, ...
            'YTick',1:numel(busNames),'YTickLabel',busNames,'FontSize',7);
    title('Bus voltage [pu] by scenario'); xlabel('scenario'); ylabel('bus');
    exportgraphics(gcf, fullfile(figdir(),'m06_voltage_heatmap.png'), 'Resolution', 130);

    % ---------- 2. renewable-sweep loading heat map ----------
    if ~isempty(R.s04_uniform)
        U = R.s04_uniform;
        U = U(istrue(U.converged), :);
        sc = unique(U.scenario); kk = unique(U.k);
        M = nan(numel(sc), numel(kk));
        for a = 1:numel(sc)
            for b = 1:numel(kk)
                r = U(strcmp(U.scenario,sc{a}) & U.k==kk(b), :);
                if ~isempty(r), M(a,b) = r.max_line_loading(1); end
            end
        end
        figure('Name','renewable sweep - max line loading');
        imagesc(M, [50 200]); colorbar; colormap(hot);
        set(gca,'XTick',1:numel(kk),'XTickLabel',compose('%.2f',kk), ...
                'YTick',1:numel(sc),'YTickLabel',sc);
        xlabel('renewable scaling factor k'); ylabel('weather scenario');
        title('Max line loading [%] as renewables grow  (white = >200%, NaN = collapse)');
        exportgraphics(gcf, fullfile(figdir(),'m06_renewable_sweep_heatmap.png'), 'Resolution', 130);
    end
end

% ---- toolbox-free colormaps ----------------------------------------
function c = rdylgn()
    n = 32; t = linspace(0,1,n)';
    red2yellow = [ones(n,1), t, zeros(n,1)];
    yellow2green = [flipud(t), ones(n,1), zeros(n,1)];
    c = [red2yellow; yellow2green];
end
function d = figdir()
    d = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'figures', 'matlab');
    if ~isfolder(d), mkdir(d); end
end
