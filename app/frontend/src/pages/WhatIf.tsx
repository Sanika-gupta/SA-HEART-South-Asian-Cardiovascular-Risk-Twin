import { useEffect, useState } from 'react';
import { api, type PatientInput, type WhatIfEngineResult, type WhatIfResult } from '../api/client';

const DEFAULT_PATIENT: PatientInput = {
  age: 55,
  sex: 1,
  sbp: 160,
  dbp: 95,
  bmi: 28,
  smoking: 1,
  diabetes: 0,
};

function renderEngineCard(title: string, engine?: WhatIfEngineResult) {
  if (!engine) return null;

  return (
    <div style={{ marginBottom: 20, paddingBottom: 16, borderBottom: '1px solid var(--border)' }}>
      <h4 style={{ color: 'var(--muted)', fontSize: 13, marginBottom: 8 }}>{title}</h4>

      {engine.error ? (
        <p style={{ color: 'var(--danger)', fontSize: 13 }}>{engine.error}</p>
      ) : (
        <>
          <div style={{ display: 'flex', gap: 24, margin: '8px 0', alignItems: 'center' }}>
            <div>
              <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                Baseline ({engine.baseline_band})
              </div>
              <div style={{ fontSize: 24, fontWeight: 700 }}>
                {(engine.baseline_risk * 100).toFixed(1)}%
              </div>
            </div>
            <div style={{ fontSize: 24 }}>→</div>
            <div>
              <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                Projected ({engine.projected_band})
              </div>
              <div style={{ fontSize: 24, fontWeight: 700, color: 'var(--success)' }}>
                {(engine.projected_risk * 100).toFixed(1)}%
              </div>
            </div>
          </div>

          <p style={{ fontSize: 13, color: 'var(--success)', fontWeight: 600 }}>
            {engine.risk_reduction_pct.toFixed(1)}% relative risk reduction
          </p>

          {engine.ci_low != null && engine.ci_high != null && (
            <p style={{ fontSize: 12, color: 'var(--muted)', marginTop: 4 }}>
              95% CI: {(engine.ci_low * 100).toFixed(1)}% – {(engine.ci_high * 100).toFixed(1)}%
            </p>
          )}

          {engine.interventions && engine.interventions.length > 0 && (
            <ul style={{ paddingLeft: 18, marginTop: 10, fontSize: 12, color: 'var(--muted)' }}>
              {engine.interventions.map((item) => (
                <li key={item.name} style={{ marginBottom: 4 }}>
                  <strong style={{ color: 'var(--fg)' }}>{item.description}:</strong> {item.detail}
                  {item.reference ? ` (${item.reference})` : ''}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

export default function WhatIf() {
  const [patient, setPatient] = useState<PatientInput>(DEFAULT_PATIENT);
  const [loadedFromAssessment, setLoadedFromAssessment] = useState(false);

  const [interventions, setInterventions] = useState({
    reduce_bp: false,
    quit_smoking: false,
    exercise: false,
    weight_loss: false,
    statin: false,
  });

  const [bpReduction, setBpReduction] = useState(10);
  const [weightLoss, setWeightLoss] = useState(5);
  const [result, setResult] = useState<WhatIfResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const stored = sessionStorage.getItem('lastResult');
    if (stored) {
      try {
        const parsed = JSON.parse(stored);
        if (parsed?.patient && typeof parsed.patient.age === 'number') {
          setPatient(parsed.patient);
          setLoadedFromAssessment(true);
        }
      } catch {
        // Ignore malformed sessionStorage data and retain default profile.
      }
    }
  }, []);

  const updateField = (key: keyof PatientInput, value: number) =>
    setPatient((prev) => ({ ...prev, [key]: value }));

  const toggle = (key: keyof typeof interventions) =>
    setInterventions((prev) => ({ ...prev, [key]: !prev[key] }));

  const run = async () => {
    setLoading(true);
    setError(null);
    const active = Object.entries(interventions)
      .filter(([, enabled]) => enabled)
      .map(([name]) => name);
    try {
      const params: Record<string, number> = {};
      if (interventions.reduce_bp) params.bp_reduction_mmhg = bpReduction;
      if (interventions.weight_loss) params.weight_loss_kg = weightLoss;
      const res = await api.whatif(patient, active, params);
      setResult(res);
    } catch (err) {
      setResult(null);
      setError(err instanceof Error ? err.message : 'Simulation failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h1>What-If Simulation</h1>
      <p style={{ color: 'var(--muted)', marginBottom: 24 }}>
        Explore how lifestyle changes and medications reduce cardiovascular risk.
        Powered by two independent engines: WHO 2019 non-laboratory chart + published RCT hazard ratios,
        and NHANES III longitudinal Cox model coefficients.
      </p>

      <div className="card" style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
          <h3 style={{ marginBottom: 0 }}>Baseline Patient Profile</h3>
          {loadedFromAssessment && (
            <span style={{ fontSize: 12, color: 'var(--primary)' }}>
              Loaded from your latest Risk Assessment
            </span>
          )}
        </div>
        <div className="grid grid-3" style={{ gap: 16 }}>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label>Age (years)</label>
            <input type="number" min={18} max={90} value={patient.age}
              onChange={(e) => updateField('age', +e.target.value)} />
          </div>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label>Sex</label>
            <select value={patient.sex} onChange={(e) => updateField('sex', +e.target.value)}>
              <option value={1}>Male</option>
              <option value={0}>Female</option>
            </select>
          </div>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label>Systolic BP (mmHg)</label>
            <input type="number" min={70} max={250} value={patient.sbp}
              onChange={(e) => updateField('sbp', +e.target.value)} />
          </div>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label>BMI (kg/m&sup2;)</label>
            <input type="number" min={12} max={60} step={0.5} value={patient.bmi}
              onChange={(e) => updateField('bmi', +e.target.value)} />
          </div>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label>Current Smoker</label>
            <select value={patient.smoking} onChange={(e) => updateField('smoking', +e.target.value)}>
              <option value={0}>No</option>
              <option value={1}>Yes</option>
            </select>
          </div>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label>Diabetes</label>
            <select value={patient.diabetes} onChange={(e) => updateField('diabetes', +e.target.value)}>
              <option value={0}>No</option>
              <option value={1}>Yes</option>
            </select>
          </div>
        </div>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <h3>Select Interventions</h3>
          {[
            { key: 'reduce_bp', label: 'Blood Pressure Reduction', cite: 'BPLTTC Lancet 2021' },
            { key: 'quit_smoking', label: 'Smoking Cessation', cite: 'Duncan JAMA 2019' },
            { key: 'exercise', label: 'Regular Exercise', cite: 'Kelley & Kelley 2001' },
            { key: 'weight_loss', label: 'Weight Loss', cite: 'Neter et al. 2003' },
            { key: 'statin', label: 'Statin Therapy', cite: 'CTT Lancet 2010' },
          ].map(({ key, label, cite }) => (
            <label key={key} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '8px 0', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={interventions[key as keyof typeof interventions]}
                onChange={() => toggle(key as keyof typeof interventions)}
              />
              <span>{label}</span>
              <span style={{ fontSize: 11, color: 'var(--muted)', marginLeft: 'auto' }}>{cite}</span>
            </label>
          ))}

          {interventions.reduce_bp && (
            <div className="form-group" style={{ marginTop: 12 }}>
              <label>BP Reduction (mmHg): {bpReduction}</label>
              <input type="range" min={5} max={40} step={5} value={bpReduction}
                onChange={(e) => setBpReduction(+e.target.value)} style={{ width: '100%' }} />
            </div>
          )}

          {interventions.weight_loss && (
            <div className="form-group" style={{ marginTop: 12 }}>
              <label>Weight Loss (kg): {weightLoss}</label>
              <input type="range" min={1} max={30} step={1} value={weightLoss}
                onChange={(e) => setWeightLoss(+e.target.value)} style={{ width: '100%' }} />
            </div>
          )}

          <button className="btn btn-primary" onClick={run} disabled={loading} style={{ marginTop: 16 }}>
            {loading ? 'Simulating...' : 'Run Simulation'}
          </button>

          {error && <p style={{ color: 'var(--danger)', marginTop: 12, fontSize: 13 }}>{error}</p>}
        </div>

        <div className="card">
          <h3>Results</h3>
          {!result ? (
            <p style={{ color: 'var(--muted)' }}>Select interventions and run the simulation.</p>
          ) : (
            <div>
              {renderEngineCard('WHO 2019 Non-Lab + Hazard Ratio Engine', result.who_hr_engine)}
              {renderEngineCard('NHANES III Cox Model Engine', result.nhanes_cox_engine)}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
