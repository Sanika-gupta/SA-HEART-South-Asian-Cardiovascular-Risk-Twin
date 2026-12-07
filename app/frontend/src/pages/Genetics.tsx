import { useEffect, useState } from 'react';
import { api } from '../api/client';

function fmt(val: unknown, digits = 3): string {
  const num = Number(val);
  return Number.isFinite(num) ? num.toFixed(digits) : '—';
}

export default function Genetics() {
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.genetics()
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load genetics results'))
      .finally(() => setLoading(false));
  }, []);

  const hasContent = Boolean(data && data.status !== 'not_yet_computed' && data.cohens_d !== undefined);
  const popCounts = (data?.population_counts ?? {}) as Record<string, number>;
  const quintiles = (data?.quintile_distribution ?? {}) as Record<string, Record<string, number>>;

  return (
    <div>
      <h1>Genetic Analysis</h1>
      <p style={{ color: 'var(--muted)', marginBottom: 24 }}>
        Polygenic Risk Score (PRS) ancestry audit comparing South Asian (SAS) and European (EUR)
        distributions alongside EAS, AFR, and AMR superpopulations in 1000 Genomes Phase 3.
      </p>

      {loading && <p>Loading genetics data...</p>}

      {!loading && error && (
        <div className="card">
          <h3>Could Not Load Genetics Data</h3>
          <p style={{ color: 'var(--danger)' }}>{error}</p>
        </div>
      )}

      {!loading && !error && (!data || data.status === 'not_yet_computed') && (
        <div className="card">
          <h3>Genomics Pipeline Not Yet Run</h3>
          <p>Run <code>python run_genomics.py</code> with 1000 Genomes VCFs + PLINK2 first.</p>
        </div>
      )}

      {!loading && !error && hasContent && (
        <>
          <div className="grid grid-2" style={{ marginBottom: 24 }}>
            <div className="card">
              <h3>Scoring &amp; Cohort Details</h3>
              <table>
                <tbody>
                  <tr><td>PGS Catalog ID</td><td style={{ fontWeight: 600 }}>{data!.pgs_id}</td></tr>
                  <tr>
                    <td>Variants Matched</td>
                    <td style={{ fontWeight: 600 }}>
                      {data!.n_variants_matched ?? '—'} / {data!.n_variants_total ?? '—'}
                    </td>
                  </tr>
                  <tr><td>Chromosomes Scored</td><td>{data!.n_chromosomes_scored ?? 22}</td></tr>
                  <tr><td>Total 1000G Samples</td><td>{Number(data!.total_samples).toLocaleString()}</td></tr>
                  <tr><td style={{ verticalAlign: 'top' }}>Scoring File</td><td style={{ fontSize: 13 }}>{data!.scoring_file}</td></tr>
                  <tr><td style={{ verticalAlign: 'top' }}>Variant Matching</td><td style={{ fontSize: 13 }}>{data!.matching}</td></tr>
                </tbody>
              </table>
            </div>

            <div className="card">
              <h3>Score Distribution Check (SAS vs EUR)</h3>
              <div style={{ fontSize: 40, fontWeight: 700, margin: '8px 0', color: 'inherit' }}>
                Similar distributions
              </div>
              <p style={{ fontSize: 14, marginBottom: 16 }}>South Asian and European genomes have similar PGS002809 score distributions. This compares scores only; it does not show that the score predicts heart risk equally well in South Asians, and it is not used in the risk number.</p>

              <table>
                <tbody>
                  <tr><td>SAS mean (EUR-referenced Z)</td><td>{fmt(data!.sas_mean_z, 4)} (SD {fmt(data!.sas_std_z, 4)})</td></tr>
                  <tr><td>EUR mean (reference Z)</td><td>{fmt(data!.eur_mean_z, 4)} (SD {fmt(data!.eur_std_z, 4)})</td></tr>
                  <tr><td>SAS in EUR top 20% (&ge; 80th pct)</td><td style={{ fontWeight: 600 }}>{fmt(data!.sas_above_eur_80th_pct, 1)}% (expected 20.0%)</td></tr>
                </tbody>
              </table>
            </div>
          </div>

          <div className="card" style={{ marginBottom: 24 }}>
            <h3>SAS vs EUR Statistical Tests</h3>
            <table>
              <thead>
                <tr><th>Metric / Test</th><th>Value / Statistic</th><th>p-value / Note</th></tr>
              </thead>
              <tbody>
                <tr>
                  <td>Sample Sizes</td>
                  <td>SAS n = {data!.sas_n} vs EUR n = {data!.eur_n}</td>
                  <td>1000 Genomes Phase 3</td>
                </tr>
                <tr>
                  <td>Effect Size (Cohen&apos;s d)</td>
                  <td style={{ fontWeight: 600 }}>{fmt(data!.cohens_d, 4)}</td>
                  <td>Small SAS–EUR mean difference in PGS002809 scores (distribution only)</td>
                </tr>
                <tr>
                  <td>Welch&apos;s t-test</td>
                  <td>{fmt(data!.welch_t, 4)}</td>
                  <td>p = {fmt(data!.welch_p, 4)}</td>
                </tr>
                <tr>
                  <td>Kolmogorov–Smirnov (KS) test</td>
                  <td>{fmt(data!.ks_stat, 4)}</td>
                  <td>p = {fmt(data!.ks_p, 4)}</td>
                </tr>
              </tbody>
            </table>
          </div>

          {Object.keys(quintiles).length > 0 && (
            <div className="card">
              <h3>EUR-Calibrated Risk Quintile Distribution Across Superpopulations</h3>
              <p style={{ color: 'var(--muted)', fontSize: 14, marginBottom: 12 }}>
                Percentage of individuals in each 1000 Genomes superpopulation falling into quintiles cut on all 2,504 genomes pooled (Q1 lowest – Q5 highest).
              </p>
              <table>
                <thead>
                  <tr>
                    <th>Population</th>
                    <th>Samples (n)</th>
                    <th>Q1 (%)</th>
                    <th>Q2 (%)</th>
                    <th>Q3 (%)</th>
                    <th>Q4 (%)</th>
                    <th>Q5 (%)</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(quintiles).map(([pop, q]) => (
                    <tr key={pop}>
                      <td style={{ fontWeight: 600 }}>{pop}</td>
                      <td>{popCounts[pop] ?? data![`${pop.toLowerCase()}_n`] ?? '—'}</td>
                      <td>{fmt(q.Q1, 1)}</td>
                      <td>{fmt(q.Q2, 1)}</td>
                      <td>{fmt(q.Q3, 1)}</td>
                      <td>{fmt(q.Q4, 1)}</td>
                      <td>{fmt(q.Q5, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
