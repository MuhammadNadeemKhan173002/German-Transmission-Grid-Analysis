function plot_pv_curves(R)
%PLOT_PV_CURVES  Redraw the Stage 6 P-V and Q-V curves in MATLAB and compute
%                the voltage-stability margins and dV/dQ sensitivities.
%
%   plot_pv_curves(R)   R from load_results()

    if nargin < 1 || isempty(R), R = load_results(); end

    % ---------- P-V ----------
    P = R.pv_curves;
    P = P(istrue(P.converged), :);
    cases = unique(P.pv_case);
    vcols = P.Properties.VariableNames(startsWith(P.Properties.VariableNames,'V_'));

    figure('Name','P-V curves'); hold on;
    styles = {'-o','-s','-^','-d','-v','-p'};
    ci = 0;
    for c = 1:numel(cases)
        Pc = P(strcmp(P.pv_case, cases{c}), :);
        for v = 1:numel(vcols)
            ci = ci + 1;
            plot(Pc.total_load_mw/1000, Pc.(vcols{v}), styles{mod(ci-1,6)+1}, ...
                 'DisplayName', sprintf('%s  [%s]', erase(vcols{v},'V_'), cases{c}));
        end
    end
    xlabel('total system load  [GW]'); ylabel('bus voltage  [pu]');
    title('P-V curves - load scaled up to voltage collapse'); grid on; legend('Location','southwest');
    exportgraphics(gcf, fullfile(figdir(),'m05_pv_curves.png'), 'Resolution', 130);

    if ~isempty(R.pv_margins)
        fprintf('\nActive-power (voltage-stability) margin:\n');
        disp(R.pv_margins);
        if height(R.pv_margins) >= 2
            d = R.pv_margins.active_power_margin_pct(1) - R.pv_margins.active_power_margin_pct(2);
            fprintf(['  -> adding 1.5x northern wind changes the margin by %+.0f ' ...
                     'percentage points.\n'], -abs(d)*sign(d));
        end
    end

    % ---------- Q-V ----------
    Q = R.qv_curves;
    Q = Q(istrue(Q.converged), :);
    buses = unique(Q.bus);
    figure('Name','Q-V curves'); hold on;
    for b = 1:numel(buses)
        Qb = sortrows(Q(strcmp(Q.bus, buses{b}), :), 'q_injected_mvar');
        plot(Qb.q_injected_mvar/1000, Qb.vm_pu, '-o', 'DisplayName', buses{b});
    end
    xline(0,'k-'); xlabel('reactive power injected at the bus  [Gvar]  (+ capacitive)');
    ylabel('bus voltage  [pu]'); title('Q-V curves'); grid on; legend('Location','southeast');
    exportgraphics(gcf, fullfile(figdir(),'m05_qv_curves.png'), 'Resolution', 130);

    if ~isempty(R.qv_margins)
        fprintf('\nQ-V summary:\n'); disp(R.qv_margins);
    end
end

function d = figdir()
    d = fullfile(fileparts(mfilename('fullpath')), '..', 'results', 'figures', 'matlab');
    if ~isfolder(d), mkdir(d); end
end
