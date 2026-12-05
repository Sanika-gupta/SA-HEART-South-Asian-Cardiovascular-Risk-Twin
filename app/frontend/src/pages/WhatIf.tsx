import { useState } from 'react';
import { api, PatientInput } from '../api/client';

export default function WhatIf() {
  const [patient] = useState<PatientInput>({
    age: 55, sex: 1, sbp: 160, dbp: 95, bmi: 28,
    smoking: 1, diabetes: 0,
  });

  const [interventions, setInterventions] = useState({
    bp_reduction: false,
    smoking_cessation: false,
    exercise: false,
    weight_loss: false,
    statin: false,
  });

  const [bpReduction, setBpReduction] = useState(10);
  const [weightLoss, setWeightLoss] = useState(5);
  const [result, setResult] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(false);

  const run = async () => {
    setLoading(true);
    const active = Object.entries(interventions).filter(([, v]) => v).map(([k]) => k);
    try {
      const res = await api.whatif(patient, active, {
        bp_reduction_mmhg: interventions.bp_reduction ? bpReduction : undefined,
        weight_loss_kg: interventions.weight_loss ? weightLoss : undefined,
      } as any);
      setResult(res);
    } catch {
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  const toggle = (key: string) =>
    setInterventions(prev => ({ ...prev, [key]: !prev[key as keyof typeof prev] }));

  return (
    <div>
      <h1>What-If Simulation</h1>
      <p style={{ color: 'var(--muted)', marginBottom: 24 }}>
        Explore how lifestyle changes and medications reduce cardiovascular risk.
        Powered by two independent engines: WHO chart + published hazard ratios,
        and NHANES Cox model.
      </p>

      <div className="grid grid-2">
        <div className="card">
          <h3>Select Interventions</h3>
          {[
            { key: 'bp_reduction', label: 'Blood Pressure Reduction', cite: 'BPLTTC Lancet 2021' },
            { key: 'smoking_cessation', label: 'Smoking Cessation', cite: 'Duncan JAMA 2019' },
            { key: 'exercise', label: 'Regular Exercise', cite: 'Kelley & Kelley 2001' },
            { key: 'weight_loss', label: 'Weight Loss', cite: 'Neter et al. 2003' },
            { key: 'statin', label: 'Statin Therapy', cite: 'CTT Lancet 2010' },
          ].map(({ key, label, cite }) => (
            <label key={key} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '8px 0', cursor: 'pointer' }}>
              <input type="checkbox" checked={interventions[key as keyof typeof interventions]}
                onChange={() => toggle(key)} />
              <span>{label}</span>
              <span style={{ fontSize: 11, color: 'var(--muted)', marginLeft: 'auto' }}>{cite}</span>
            </label>
          ))}

          {interventions.bp_reduction && (
            <div className="form-group" style={{ marginTop: 12 }}>
              <label>BP Reduction (mmHg): {bpReduction}</label>
              <input type="range" min={5} max={40} step={5} value={bpReduction}
                onChange={e => setBpReduction(+e.target.value)} style={{ width: '100%' }} />
            </div>
          )}

          {interventions.weight_loss && (
            <div className="form-group" style={{ marginTop: 12 }}>
              <label>Weight Loss (kg): {weightLoss}</label>
              <input type="range" min={1} max={30} step={1} value={weightLoss}
                onChange={e => setWeightLoss(+e.target.value)} style={{ width: '100%' }} />
            </div>
          )}

          <button className="btn btn-primary" onClick={run} disabled={loading} style={{ marginTop: 16 }}>
            {loading ? 'Simulating...' : 'Run Simulation'}
          </button>
        </div>

        <div className="card">
          <h3>Results</h3>
          {!result ? (
            <p style={{ color: 'var(--muted)' }}>Select interventions and run the simulation.</p>
          ) : (
            <div>
              {result.who_hr_engine && !result.who_hr_engine.error && (
                <div style={{ marginBottom: 20 }}>
                  <h4 style={{ color: 'var(--muted)', fontSize: 13 }}>WHO + Hazard Ratio Engine</h4>
                  <div style={{ display: 'flex', gap: 24, margin: '8px 0' }}>
                    <div>
                      <div style={{ fontSize: 12, color: 'var(--muted)' }}>Baseline</div>
                      <div style={{ fontSize: 24, fontWeight: 700 }}>
                        {(result.who_hr_engine.baseline_risk * 100).toFixed(1)}%
                      </div>
                    </div>
                    <div style={{ fontSize: 24, alignSelf: 'center' }}>→</div>
                    <div>
                      <div style={{ fontSize: 12, color: 'var(--muted)' }}>Projected</div>
                      <div style={{ fontSize: 24, fontWeight: 700, color: 'var(--success)' }}>
                        {(result.who_hr_engine.projected_risk * 100).toFixed(1)}%
                      </div>
                    </div>
                  </div>
                  <p style={{ fontSize: 13, color: 'var(--success)' }}>
                    {result.who_hr_engine.risk_reduction_pct.toFixed(0)}% risk reduction
                  </p>
                  {result.who_hr_engine.ci_low != null && (
                    <p style={{ fontSize: 12, color: 'var(--muted)' }}>
                      95% CI: {(result.who_hr_engine.ci_low * 100).toFixed(1)}% –{' '}
                      {(result.who_hr_engine.ci_high * 100).toFixed(1)}%
                    </p>
                  )}
                </div>
              )}

              {result.nhanes_cox_engine && !result.nhanes_cox_engine.error && (
                <div>
                  <h4 style={{ color: 'var(--muted)', fontSize: 13 }}>NHANES Cox Engine</h4>
                  <div style={{ display: 'flex', gap: 24, margin: '8px 0' }}>
                    <div>
                      <div style={{ fontSize: 12, color: 'var(--muted)' }}>Baseline</div>
                      <div style={{ fontSize: 24, fontWeight: 700 }}>
                        {(result.nhanes_cox_engine.baseline_risk * 100).toFixed(1)}%
                      </div>
                    </div>
                    <div style={{ fontSize: 24, alignSelf: 'center' }}>→</div>
                    <div>
                      <div style={{ fontSize: 12, color: 'var(--muted)' }}>Projected</div>
                      <div style={{ fontSize: 24, fontWeight: 700, color: 'var(--success)' }}>
                        {(result.nhanes_cox_engine.projected_risk * 100).toFixed(1)}%
                      </div>
                    </div>
                  </div>
                  <p style={{ fontSize: 13, color: 'var(--success)' }}>
                    {result.nhanes_cox_engine.risk_reduction_pct.toFixed(0)}% risk reduction
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
