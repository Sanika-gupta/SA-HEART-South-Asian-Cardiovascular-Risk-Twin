import { useEffect, useState } from 'react';
import { api } from '../api/client';

export default function Genetics() {
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.genetics().then(setData).catch(() => setData(null)).finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1>Genetic Analysis</h1>
      <p style={{ color: 'var(--muted)', marginBottom: 24 }}>
        Polygenic Risk Score (PRS) ancestry bias audit comparing South Asian (SAS)
        and European (EUR) populations from 1000 Genomes Phase 3.
      </p>

      {loading && <p>Loading genetics data...</p>}

      {!loading && data?.status === 'not_yet_computed' && (
        <div className="card">
          <h3>Genomics Pipeline Not Yet Run</h3>
          <p>This requires 1000 Genomes VCFs + PLINK2. Run the genomics pipeline first.</p>
        </div>
      )}

      {!loading && data?.distribution && (
        <>
          <div className="grid grid-2" style={{ marginBottom: 24 }}>
            <div className="card">
              <h3>Distribution Comparison</h3>
              <table>
                <tbody>
                  <tr><td>SAS samples</td><td>{data.n_sas}</td></tr>
                  <tr><td>EUR samples</td><td>{data.n_eur}</td></tr>
                  <tr><td>SAS mean (Z)</td><td>{parseFloat(data.distribution.sas_mean_z).toFixed(3)}</td></tr>
                  <tr><td>EUR mean (Z)</td><td>{parseFloat(data.distribution.eur_mean_z).toFixed(3)}</td></tr>
                  <tr>
                    <td>Cohen's d (shift)</td>
                    <td style={{ fontWeight: 600 }}>{parseFloat(data.distribution.shift_cohens_d).toFixed(3)}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="card">
              <h3>Bias Assessment</h3>
              <div style={{ fontSize: 48, fontWeight: 700, margin: '8px 0', color: 'var(--warning)' }}>
                {data.bias_severity}
              </div>
              <p style={{ fontSize: 14 }}>{data.recommendation}</p>

              <div style={{ marginTop: 16 }}>
                <h4 style={{ fontSize: 13, color: 'var(--muted)' }}>SAS Above EUR Percentiles</h4>
                <table>
                  <tbody>
                    {data.percentile_comparison && Object.entries(data.percentile_comparison).map(([k, v]: [string, any]) => (
                      <tr key={k}>
                        <td>{k.replace('sas_above_eur_', 'EUR ')}</td>
                        <td>{parseFloat(v).toFixed(1)}%</td>
                        <td style={{ fontSize: 12, color: 'var(--muted)' }}>(expected 20% if unbiased)</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <div className="card">
            <h3>Statistical Tests</h3>
            <table>
              <thead><tr><th>Test</th><th>Statistic</th><th>p-value</th></tr></thead>
              <tbody>
                <tr>
                  <td>Welch's t-test</td>
                  <td>{parseFloat(data.tests.welch_t).toFixed(3)}</td>
                  <td>{parseFloat(data.tests.welch_p).toExponential(2)}</td>
                </tr>
                <tr>
                  <td>KS test</td>
                  <td>{parseFloat(data.tests.ks_d).toFixed(3)}</td>
                  <td>{parseFloat(data.tests.ks_p).toExponential(2)}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
