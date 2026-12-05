import { useEffect, useState } from 'react';
import { api } from '../api/client';

export default function ModelComparison() {
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.comparison().then(setData).catch(() => setData(null)).finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1>Model Comparison</h1>
      <p style={{ color: 'var(--muted)', marginBottom: 24 }}>
        Head-to-head evaluation of all risk models on discrimination (AUC),
        calibration, Decision Curve Analysis, and Net Reclassification Index.
      </p>

      {loading && <p>Loading comparison data...</p>}

      {!loading && data?.status === 'not_yet_computed' && (
        <div className="card">
          <h3>Validation Not Yet Run</h3>
          <p>Run the pipeline first: <code>python run_pipeline.py</code></p>
        </div>
      )}

      {!loading && data?.discrimination && (
        <>
          <div className="card" style={{ marginBottom: 24 }}>
            <h2>Discrimination (AUC-ROC)</h2>
            <table>
              <thead>
                <tr><th>Model</th><th>AUC</th><th>95% CI</th></tr>
              </thead>
              <tbody>
                {Object.entries(data.discrimination).map(([name, v]: [string, any]) => (
                  <tr key={name}>
                    <td>{name.replace(/_/g, ' ')}</td>
                    <td style={{ fontWeight: 600 }}>{parseFloat(v.auc).toFixed(4)}</td>
                    <td>{parseFloat(v.ci_low).toFixed(4)} – {parseFloat(v.ci_high).toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid grid-2">
            <div className="card">
              <h2>NHANES Cox Model</h2>
              <table>
                <tbody>
                  <tr><td>Concordance</td><td>{parseFloat(data.nhanes_cox.concordance).toFixed(4)}</td></tr>
                  <tr><td>SBP Hazard Ratio</td><td>{parseFloat(data.nhanes_cox.sbp_hr).toFixed(4)}</td></tr>
                  <tr>
                    <td>SBP Direction Correct</td>
                    <td style={{ color: data.nhanes_cox.sbp_direction_correct ? 'var(--success)' : 'var(--danger)' }}>
                      {data.nhanes_cox.sbp_direction_correct ? 'Yes (HR > 1)' : 'No (reverse causation!)'}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="card">
              <h2>Monotonicity</h2>
              <p style={{ fontSize: 48, fontWeight: 700 }}>
                {data.monotonicity.passed}/{data.monotonicity.total}
              </p>
              <p style={{ color: 'var(--muted)' }}>checks passed</p>
            </div>
          </div>

          {data.nri && (
            <div className="card" style={{ marginTop: 24 }}>
              <h2>Net Reclassification Index (NRI)</h2>
              <p style={{ marginBottom: 12, color: 'var(--muted)', fontSize: 14 }}>
                NHANES transfer vs age-only model (Pencina 2008)
              </p>
              <table>
                <tbody>
                  <tr><td>Total NRI</td><td style={{ fontWeight: 600 }}>{parseFloat(data.nri.categorical.total_nri).toFixed(4)}</td></tr>
                  <tr><td>Event NRI</td><td>{parseFloat(data.nri.categorical.event_nri).toFixed(4)}</td></tr>
                  <tr><td>Non-event NRI</td><td>{parseFloat(data.nri.categorical.nonevent_nri).toFixed(4)}</td></tr>
                  <tr><td>Continuous NRI</td><td>{parseFloat(data.nri.continuous.total_nri).toFixed(4)}</td></tr>
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
