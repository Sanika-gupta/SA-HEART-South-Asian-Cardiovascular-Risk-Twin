import { useEffect, useState } from 'react';
import { api } from '../api/client';

function fmt(val: unknown, digits = 4): string {
  const num = Number(val);
  return Number.isFinite(num) ? num.toFixed(digits) : '—';
}

function pct(val: unknown, digits = 1): string {
  const num = Number(val);
  return Number.isFinite(num) ? `${(num * 100).toFixed(digits)}%` : '—';
}

export default function ModelComparison() {
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.comparison()
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load model comparison data'))
      .finally(() => setLoading(false));
  }, []);

  const val = data?.validation_details;
  const valSummary = data?.validation;
  const disc = val?.discrimination;
  const cal = val?.calibration;
  const dca = val?.dca;
  const nri = val?.nri;
  const fairness = val?.fairness;
  const coxHr = data?.hazard_ratios as Record<string, number> | undefined;
  const nhanesCox = data?.nhanes_cox;
  const concordance = nhanesCox?.concordance ?? data?.concordance;
  const sbpHr = nhanesCox?.sbp_hr ?? coxHr?.sbp;
  const sbpCorrect =
    nhanesCox?.sbp_direction_correct ?? (typeof sbpHr === 'number' ? sbpHr > 1.0 : undefined);
  const lasiCheck = data?.lasi_prevalent_check;
  const hasContent = Boolean(data && data.status !== 'not_yet_computed');

  return (
    <div>
      <h1>Model Comparison</h1>
      <p style={{ color: 'var(--muted)', marginBottom: 24 }}>
        Head-to-head evaluation on NHANES III longitudinal follow-up (discrimination, calibration,
        Decision Curve Analysis, Net Reclassification Index, fairness) plus single-visit cross-sectional
        check on real LASI Wave 1 prevalent heart disease.
      </p>

      {loading && <p>Loading comparison data...</p>}

      {!loading && error && (
        <div className="card">
          <h3>Could Not Load Comparison Data</h3>
          <p style={{ color: 'var(--danger)' }}>{error}</p>
        </div>
      )}

      {!loading && !error && (!data || data.status === 'not_yet_computed') && (
        <div className="card">
          <h3>Validation Not Yet Run</h3>
          <p>Run <code>python run_validation.py</code> and <code>python run_pipeline.py</code> first.</p>
        </div>
      )}

      {!loading && !error && data && data.status !== 'not_yet_computed' && (
        <>
          <div className="grid grid-3" style={{ marginBottom: 24 }}>
            <div className="card">
              <h3>Cohort &amp; Events</h3>
              <p style={{ fontSize: 28, fontWeight: 700 }}>
                {val?.n_10yr_eval ? Number(val.n_10yr_eval).toLocaleString() : data.n_subjects?.toLocaleString() ?? '—'}
              </p>
              <p style={{ fontSize: 13, color: 'var(--muted)' }}>
                {val?.n_events_10yr != null
                  ? `${Number(val.n_events_10yr).toLocaleString()} 10-yr CVD deaths (${data.n_subjects?.toLocaleString() ?? '—'} full cohort, ${data.n_events?.toLocaleString() ?? '—'} total deaths)`
                  : `${data.n_events?.toLocaleString() ?? '—'} CVD deaths in follow-up`}
              </p>
            </div>

            <div className="card">
              <h3>NHANES Cox C-index</h3>
              <p style={{ fontSize: 28, fontWeight: 700 }}>{fmt(concordance, 4)}</p>
              <p style={{ fontSize: 13, color: sbpCorrect ? 'var(--success)' : 'var(--danger)' }}>
                SBP HR: {fmt(sbpHr, 4)} {sbpCorrect ? '(Correct positive direction)' : '(Inverted)'}
              </p>
            </div>

            <div className="card">
              <h3>Monotonicity &amp; Fairness</h3>
              <p style={{ fontSize: 28, fontWeight: 700 }}>
                {data.monotonicity
                  ? `${data.monotonicity.passed}/${data.monotonicity.total}`
                  : valSummary?.auc_cox != null
                    ? fmt(valSummary.auc_cox, 4)
                    : '—'}
              </p>
              <p style={{ fontSize: 13, color: 'var(--muted)' }}>
                {data.monotonicity ? 'Monotonicity checks passed' : '10-yr Cox AUC-ROC'}
                {fairness != null ? ` · ${fairness.n_flags} fairness flags` : ''}
              </p>
            </div>
          </div>

          {disc && (
            <div className="card" style={{ marginBottom: 24 }}>
              <h2>10-Year Discrimination (AUC-ROC)</h2>
              <table>
                <thead>
                  <tr><th>Model</th><th>AUC-ROC</th><th>95% Bootstrap CI</th><th>Evaluation Set</th></tr>
                </thead>
                <tbody>
                  {disc.cox_transfer && (
                    <tr>
                      <td>NHANES Cox PH (10-yr longitudinal)</td>
                      <td style={{ fontWeight: 600 }}>{fmt(disc.cox_transfer.auc, 4)}</td>
                      <td>{fmt(disc.cox_transfer.ci_low, 4)} – {fmt(disc.cox_transfer.ci_high, 4)}</td>
                      <td>
                        n = {(Number(disc.cox_transfer.n_pos || 0) + Number(disc.cox_transfer.n_neg || 0)).toLocaleString()}
                        {' '}({Number(disc.cox_transfer.n_pos || 0).toLocaleString()} events)
                      </td>
                    </tr>
                  )}
                  {disc.logistic_crosssectional && (
                    <tr>
                      <td>10-yr Logistic Baseline</td>
                      <td style={{ fontWeight: 600 }}>{fmt(disc.logistic_crosssectional.auc, 4)}</td>
                      <td>{fmt(disc.logistic_crosssectional.ci_low, 4)} – {fmt(disc.logistic_crosssectional.ci_high, 4)}</td>
                      <td>
                        n = {(Number(disc.logistic_crosssectional.n_pos || 0) + Number(disc.logistic_crosssectional.n_neg || 0)).toLocaleString()}
                      </td>
                    </tr>
                  )}
                  {disc.subgroup_auc_sex && Object.entries(disc.subgroup_auc_sex).map(([sex, v]: [string, any]) => (
                    <tr key={sex}>
                      <td style={{ paddingLeft: 24, color: 'var(--muted)' }}>Subgroup: {sex}</td>
                      <td>{fmt(v.auc, 4)}</td>
                      <td>{fmt(v.ci_low, 4)} – {fmt(v.ci_high, 4)}</td>
                      <td>Sex-stratified Cox AUC</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="grid grid-2" style={{ marginBottom: 24 }}>
            {cal?.cox_transfer && (
              <div className="card">
                <h2>Calibration &amp; Decision Curve</h2>
                <table>
                  <tbody>
                    <tr><td>E/O Ratio (Expected / Observed)</td><td style={{ fontWeight: 600 }}>{fmt(cal.cox_transfer.eo_ratio, 3)}</td></tr>
                    <tr><td>Calibration Slope</td><td>{fmt(cal.cox_transfer.slope, 3)}</td></tr>
                    <tr><td>Calibration Intercept</td><td>{fmt(cal.cox_transfer.intercept, 3)}</td></tr>
                    <tr>
                      <td>Hosmer–Lemeshow chi2</td>
                      <td>{fmt(cal.cox_transfer.hosmer_lemeshow_chi2, 2)} (p = {fmt(cal.cox_transfer.hosmer_lemeshow_p, 4)})</td>
                    </tr>
                    {dca?.cox_useful_range?.useful && (
                      <tr>
                        <td>DCA Useful Threshold Range</td>
                        <td style={{ fontWeight: 600 }}>
                          {pct(dca.cox_useful_range.range_low, 0)} – {pct(dca.cox_useful_range.range_high, 0)}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}

            {coxHr && (
              <div className="card">
                <h2>NHANES Cox Hazard Ratios</h2>
                <table>
                  <thead>
                    <tr><th>Feature</th><th>Hazard Ratio</th><th>Direction</th></tr>
                  </thead>
                  <tbody>
                    {Object.entries(coxHr).map(([feat, hr]) => (
                      <tr key={feat}>
                        <td><code>{feat}</code></td>
                        <td style={{ fontWeight: 600 }}>{fmt(hr, 4)}</td>
                        <td style={{ color: 'var(--muted)', fontSize: 13 }}>
                          {hr > 1 ? 'Increases risk' : hr < 1 ? 'Protective / adjusted' : 'Neutral'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {nri && (
            <div className="card" style={{ marginBottom: 24 }}>
              <h2>Net Reclassification Index (NRI)</h2>
              <p style={{ marginBottom: 12, color: 'var(--muted)', fontSize: 14 }}>
                WHO/NHANES Cox reclassification breakdown (Pencina et al., 2008). Event NRI shows correctly up-classified cases; negative total NRI stems from non-event migration across fixed 5%/10%/20% chart thresholds.
              </p>
              <table>
                <thead>
                  <tr><th>Metric</th><th>Total NRI</th><th>Event NRI</th><th>Non-Event NRI</th></tr>
                </thead>
                <tbody>
                  {nri.categorical && (
                    <tr>
                      <td>Categorical NRI (5%, 10%, 20% thresholds)</td>
                      <td style={{ fontWeight: 600 }}>{fmt(nri.categorical.total_nri, 4)}</td>
                      <td>{fmt(nri.categorical.event_nri, 4)}</td>
                      <td>{fmt(nri.categorical.nonevent_nri, 4)}</td>
                    </tr>
                  )}
                  {nri.continuous && (
                    <tr>
                      <td>Continuous NRI</td>
                      <td style={{ fontWeight: 600 }}>{fmt(nri.continuous.total_nri, 4)}</td>
                      <td>{fmt(nri.continuous.event_nri, 4)}</td>
                      <td>{fmt(nri.continuous.nonevent_nri, 4)}</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}

          {fairness?.subgroups && (
            <div className="card" style={{ marginBottom: 24 }}>
              <h2>Subgroup Fairness Audit</h2>
              <p style={{ marginBottom: 12, color: 'var(--muted)', fontSize: 14 }}>
                {fairness.n_flags === 0
                  ? 'Zero disparity flags triggered across evaluated sex, age band, and diabetes subgroups.'
                  : `${fairness.n_flags} disparity flag(s) detected.`}
              </p>
              <table>
                <thead>
                  <tr><th>Subgroup</th><th>Sample (n)</th><th>10-yr Events</th><th>AUC</th><th>E/O Ratio</th></tr>
                </thead>
                <tbody>
                  {Object.entries(fairness.subgroups).flatMap(([groupCol, groups]: [string, any]) =>
                    Object.entries(groups).map(([label, stats]: [string, any]) => (
                      <tr key={`${groupCol}-${label}`}>
                        <td><strong>{groupCol}:</strong> {label}</td>
                        <td>{Number(stats.n).toLocaleString()}</td>
                        <td>{Number(stats.n_events).toLocaleString()}</td>
                        <td>{stats.auc != null ? fmt(stats.auc, 4) : stats.skip || '—'}</td>
                        <td>{stats.eo_ratio != null ? fmt(stats.eo_ratio, 3) : '—'}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          )}

          {lasiCheck && (
            <div className="card">
              <h2>Real LASI Wave 1 Check (Single-Visit Prevalent Heart Disease)</h2>
              <p style={{ marginBottom: 12, color: 'var(--muted)', fontSize: 14 }}>
                {lasiCheck.note || 'Single-visit cross-sectional check against existing prevalent chronic heart disease (not a 10-year prospective validation).'}
              </p>
              <table>
                <tbody>
                  {lasiCheck.n_full != null && (
                    <tr><td>Processed LASI Wave 1 Cohort</td><td>{Number(lasiCheck.n_full).toLocaleString()} adults</td></tr>
                  )}
                  {lasiCheck.n_evaluated != null && (
                    <tr>
                      <td>Full-Cohort Complete-Case Check</td>
                      <td>
                        {Number(lasiCheck.n_evaluated).toLocaleString()} adults
                        {' '}({Number(lasiCheck.n_prevalent_cases ?? 0).toLocaleString()} prevalent cases)
                      </td>
                    </tr>
                  )}
                  {lasiCheck.auc_prevalent_hd != null && (
                    <tr>
                      <td>NHANES Cox Full-LASI Prevalent HD AUC</td>
                      <td style={{ fontWeight: 600 }}>{fmt(lasiCheck.auc_prevalent_hd, 4)}</td>
                    </tr>
                  )}
                  {lasiCheck.n_test_evaluated != null && (
                    <tr>
                      <td>Held-Out Test Split Evaluation</td>
                      <td>
                        {Number(lasiCheck.n_test_evaluated).toLocaleString()} adults
                        {' '}({Number(lasiCheck.n_events_test ?? 0).toLocaleString()} prevalent cases)
                      </td>
                    </tr>
                  )}
                  {lasiCheck.nhanes_transfer_auc != null && (
                    <tr>
                      <td>NHANES Cox Test Prevalent HD AUC</td>
                      <td style={{ fontWeight: 600 }}>
                        {fmt(lasiCheck.nhanes_transfer_auc?.auc ?? lasiCheck.nhanes_transfer_auc, 4)}
                      </td>
                    </tr>
                  )}
                  {lasiCheck.lasi_logistic_auc != null && (
                    <tr>
                      <td>LASI Held-Out Cross-Sectional Logistic AUC</td>
                      <td>{fmt(lasiCheck.lasi_logistic_auc?.auc ?? lasiCheck.lasi_logistic_auc, 4)}</td>
                    </tr>
                  )}
                  {lasiCheck.age_only_auc != null && (
                    <tr>
                      <td>Age-Only Baseline AUC (LASI Test)</td>
                      <td>{fmt(lasiCheck.age_only_auc?.auc ?? lasiCheck.age_only_auc, 4)}</td>
                    </tr>
                  )}
                  {lasiCheck.mean_risk_hd != null && lasiCheck.mean_risk_no_hd != null && (
                    <tr>
                      <td>Mean Predicted 10-yr Risk (Prevalent HD vs No HD)</td>
                      <td>{pct(lasiCheck.mean_risk_hd, 1)} vs {pct(lasiCheck.mean_risk_no_hd, 1)}</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
