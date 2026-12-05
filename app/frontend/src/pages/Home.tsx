import { Link } from 'react-router-dom';

const cards = [
  { to: '/assess', title: 'Risk Assessment', desc: 'Enter patient details to get 10-year CVD risk from multiple models' },
  { to: '/whatif', title: 'What-If Simulation', desc: 'Explore how lifestyle changes reduce cardiovascular risk' },
  { to: '/comparison', title: 'Model Comparison', desc: 'AUC, calibration, DCA, and NRI across all models' },
  { to: '/genetics', title: 'Genetic Analysis', desc: 'PRS ancestry bias audit: SAS vs EUR distributions' },
  { to: '/evidence', title: 'Evidence Base', desc: 'Data sources, methodology, and literature citations' },
  { to: '/about', title: 'About', desc: 'Team, limitations, and technical details' },
];

export default function Home() {
  return (
    <div>
      <h1>Heart Disease Risk Prediction for Indian Populations</h1>
      <p style={{ color: 'var(--muted)', marginBottom: 24, maxWidth: 700 }}>
        A research-grade cardiovascular risk prediction system using NHANES III longitudinal
        data to fix reverse causation in cross-sectional LASI models. Features dual what-if
        engines, PRS ancestry bias auditing, and comprehensive clinical validation.
      </p>

      <div style={{ background: 'var(--primary-light)', borderRadius: 'var(--radius)', padding: 20, marginBottom: 32 }}>
        <h3 style={{ color: 'var(--primary)', marginBottom: 8 }}>Key Innovation</h3>
        <p style={{ fontSize: 14 }}>
          Cross-sectional data (LASI) captures medicated patients — higher BP paradoxically
          predicts <em>lower</em> risk (reverse causation). We fix this by training a Cox
          proportional hazards model on NHANES III longitudinal data (25-year follow-up)
          where BP was measured <strong>before</strong> outcomes, then transferring those
          coefficients to Indian populations.
        </p>
      </div>

      <div className="grid grid-3">
        {cards.map(c => (
          <Link key={c.to} to={c.to} style={{ textDecoration: 'none' }}>
            <div className="card" style={{ height: '100%', cursor: 'pointer', transition: 'border-color 0.15s' }}>
              <h3>{c.title}</h3>
              <p style={{ fontSize: 14, color: 'var(--muted)' }}>{c.desc}</p>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
