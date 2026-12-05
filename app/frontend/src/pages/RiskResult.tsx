import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import type { ScoreResult } from '../api/client';

function bandClass(band: string) {
  switch (band) {
    case 'Low': return 'risk-band risk-low';
    case 'Moderate': return 'risk-band risk-moderate';
    case 'High': return 'risk-band risk-high';
    case 'Very High': return 'risk-band risk-very-high';
    default: return 'risk-band';
  }
}

export default function RiskResult() {
  const [result, setResult] = useState<ScoreResult | null>(null);

  useEffect(() => {
    const stored = sessionStorage.getItem('lastResult');
    if (stored) setResult(JSON.parse(stored));
  }, []);

  if (!result) {
    return (
      <div>
        <h1>No Result</h1>
        <p>Please <Link to="/assess">assess a patient</Link> first.</p>
      </div>
    );
  }

  const models = Object.entries(result.models);

  return (
    <div>
      <h1>Risk Assessment Results</h1>

      <div className="card" style={{ marginBottom: 24, borderLeft: '4px solid var(--primary)' }}>
        <h2>Primary Risk: {(result.primary_risk * 100).toFixed(1)}%</h2>
        <span className={bandClass(result.primary_band)}>{result.primary_band}</span>
        <p style={{ marginTop: 8, fontSize: 14, color: 'var(--muted)' }}>
          10-year cardiovascular risk ({result.primary_model === 'nhanes_transfer'
            ? 'NHANES longitudinal transfer — no reverse causation'
            : 'WHO 2019 chart'})
        </p>
      </div>

      <h2>All Models</h2>
      <div className="grid grid-3">
        {models.map(([name, m]) => (
          <div key={name} className="card">
            <h3 style={{ fontSize: 14, textTransform: 'uppercase', color: 'var(--muted)', letterSpacing: '0.05em' }}>
              {name.replace(/_/g, ' ')}
            </h3>
            <div style={{ fontSize: 32, fontWeight: 700, margin: '8px 0' }}>
              {m.risk_percent}
            </div>
            <span className={bandClass(m.risk_band)}>{m.risk_band}</span>
            <p style={{ marginTop: 12, fontSize: 13, color: 'var(--muted)' }}>
              {m.description}
            </p>
            {m.reverse_causation && (
              <p style={{ marginTop: 8, fontSize: 12, color: 'var(--danger)', fontWeight: 500 }}>
                Has reverse causation (for comparison only)
              </p>
            )}
          </div>
        ))}
      </div>

      <div style={{ marginTop: 24, display: 'flex', gap: 12 }}>
        <Link to="/assess" className="btn btn-primary">New Assessment</Link>
        <Link to="/whatif" className="btn" style={{ background: 'var(--border)', color: 'var(--fg)' }}>
          What-If Simulation
        </Link>
      </div>
    </div>
  );
}
