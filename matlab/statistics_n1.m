function st = statistics_n1(R, doPlot)
%STATISTICS_N1  Statistical view of the N-1 contingency results.
%
%   For each scenario the Python Stage 3 produced one row per contingency
%   (severity, max line loading, min voltage, ...). This script summarises
%   the *distribution*: how many contingencies are secure, how the
%   post-contingency loading is spread, and which elements dominate the risk.
%
%   st = STATISTICS_N1(R)         R from load_results()
%   st = STATISTICS_N1(R, true)   also draw the box / bar plots

    if nargin < 2, doPlot = true; end
    if nargin < 1 || isempty(R), R = load_results(); end

    scen = fieldnames(R.n1);
    st = struct(); rows = {};
    allLoad = {}; labels = {};

    for i = 1:numel(scen)
        T = R.n1.(scen{i});
        conv = T(istrue(T.converged), :);
        nviol = sum(conv.severity > 1e-6);
        ndiv  = height(T) - height(conv);
        rows(end+1,:) = {scen{i}, height(T), height(T)-nviol-ndiv, nviol, ndiv, ...
                         max(conv.max_line_loading), median(conv.max_line_loading), ...
                         min(conv.min_vm_pu)}; %#ok<AGROW>
        allLoad{end+1} = conv.max_line_loading;   %#ok<AGROW>
        labels{end+1}  = scen{i};                 %#ok<AGROW>
    end

    st.summary = cell2table(rows, 'VariableNames', ...
        {'scenario','n_contingencies','n_secure','n_violation','n_divergent', ...
         'max_postN1_loading','median_postN1_loading','min_postN1_voltage'});
    disp(st.summary);
    writetable(st.summary, fullfile(datadir(),'matlab_n1_statistics.csv'));

    % element that appears most often as the worst branch in a violation
    if isfield(R.n1,'high_wind')
        T = R.n1.high_wind;
        bad = T(T.severity > 1e-6, :);
        st.high_wind_worst_elements = groupcounts_(bad.element);
        fprintf('\nElements involved in the most N-1 violations (high_wind):\n');
        disp(st.high_wind_worst_elements(1:min(8,height(st.high_wind_worst_elements)),:));
    end

    if doPlot
        figure('Name','N-1 post-contingency loading distribution');
        % toolbox-free "box"-style plot: min / quartiles / max as bars+lines
        hold on;
        for i = 1:numel(allLoad)
            x = allLoad{i};
            q = quantile_(x, [0 .25 .5 .75 1]);
            fill([i-.3 i+.3 i+.3 i-.3], [q(2) q(2) q(4) q(4)], [.8 .85 .95], ...
                 'EdgeColor',[.3 .3 .5]);
            plot([i-.3 i+.3], [q(3) q(3)], 'k-', 'LineWidth', 2);
            plot([i i], [q(1) q(2)], 'k-'); plot([i i], [q(4) q(5)], 'k-');
        end
        yline(100,'r--','continuous rating');
        yline(115,'r:','N-1 short-term ceiling');
        set(gca,'XTick',1:numel(labels),'XTickLabel',labels,'XTickLabelRotation',20);
        ylabel('max line loading after the contingency  [%]');
        title('Distribution of post-N-1 loading by scenario'); grid on;
        exportgraphics(gcf, fullfile(figdir(),'m04_n1_loading_distribution.png'), 'Resolution', 130);

        figure('Name','N-1 security by scenario');
        bar(categorical(st.summary.scenario), ...
            [st.summary.n_secure, st.summary.n_violation, st.summary.n_divergent], ...
            'stacked');
        legend('secure','violation','divergent','Location','northwest');
        ylabel('number of single contingencies'); title('N-1 security by scenario'); grid on;
        exportgraphics(gcf, fullfile(figdir(),'m04_n1_security_by_scenario.png'), 'Resolution', 130);
    end
end

% ---- toolbox-free helpers -------------------------------------------
function q = quantile_(x, p)
    x = sort(x(~isnan(x))); n = numel(x);
    if n==0, q = nan(size(p)); return; end
    h = (n-1)*p + 1;
    lo = floor(h); hi = ceil(h);
    lo = min(max(lo,1),n); hi = min(max(hi,1),n);
    q = x(lo) + (h - lo).*(x(hi) - x(lo));
end
function G = groupcounts_(c)
    u = unique(c);
    n = zeros(numel(u),1);
    for i=1:numel(u), n(i) = sum(strcmp(c,u{i})); end
    G = sortrows(table(u, n, 'VariableNames', {'element','count'}), 'count', 'descend');
end
function d = datadir()
    d = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'data');
end
function d = figdir()
    d = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'figures', 'matlab');
    if ~isfolder(d), mkdir(d); end
end
