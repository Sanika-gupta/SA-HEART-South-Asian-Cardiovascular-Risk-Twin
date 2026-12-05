import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, PatientInput } from '../api/client';

export default function RiskAssessment() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [form, setForm] = useState<PatientInput>({
    age: 55, sex: 1, sbp: 140, dbp: 85, bmi: 25,
    smoking: 0, diabetes: 0,
  });

  const update = (field: keyof PatientInput, value: number) =>
    setForm(prev => ({ ...prev, [field]: value }));

  const submit = async () => {
    setLoading(true);
    setError('');
    try {
      const result = await api.score(form);
      sessionStorage.setItem('lastResult', JSON.stringify(result));
      navigate('/result');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h1>Risk Assessment</h1>
      <p style={{ color: 'var(--muted)', marginBottom: 24 }}>
        Enter patient details to compute 10-year cardiovascular risk.
      </p>

      <div className="grid grid-2">
        <div className="card">
          <h3>Demographics</h3>
          <div className="form-group">
            <label>Age (40-90)</label>
            <input type="number" min={40} max={90} value={form.age}
              onChange={e => update('age', +e.target.value)} />
          </div>
          <div className="form-group">
            <label>Sex</label>
            <select value={form.sex} onChange={e => update('sex', +e.target.value)}>
              <option value={0}>Female</option>
              <option value={1}>Male</option>
            </select>
          </div>
          <div className="form-group">
            <label>BMI (kg/m&sup2;)</label>
            <input type="number" min={12} max={60} step={0.1} value={form.bmi}
              onChange={e => update('bmi', +e.target.value)} />
          </div>
        </div>

        <div className="card">
          <h3>Clinical Measurements</h3>
          <div className="form-group">
            <label>Systolic BP (mmHg)</label>
            <input type="number" min={70} max={250} value={form.sbp}
              onChange={e => update('sbp', +e.target.value)} />
          </div>
          <div className="form-group">
            <label>Diastolic BP (mmHg)</label>
            <input type="number" min={30} max={150} value={form.dbp}
              onChange={e => update('dbp', +e.target.value)} />
          </div>
        </div>

        <div className="card">
          <h3>Risk Factors</h3>
          <div className="form-group">
            <label>Current Smoker</label>
            <select value={form.smoking} onChange={e => update('smoking', +e.target.value)}>
              <option value={0}>No</option>
              <option value={1}>Yes</option>
            </select>
          </div>
          <div className="form-group">
            <label>Diabetes</label>
            <select value={form.diabetes} onChange={e => update('diabetes', +e.target.value)}>
              <option value={0}>No</option>
              <option value={1}>Yes</option>
            </select>
          </div>
        </div>

        <div className="card">
          <h3>Optional Labs</h3>
          <div className="form-group">
            <label>Total Cholesterol (mg/dL)</label>
            <input type="number" min={100} max={400}
              value={form.total_cholesterol ?? ''}
              onChange={e => update('total_cholesterol', +e.target.value || undefined as any)} />
          </div>
          <div className="form-group">
            <label>HDL Cholesterol (mg/dL)</label>
            <input type="number" min={20} max={120}
              value={form.hdl ?? ''}
              onChange={e => update('hdl', +e.target.value || undefined as any)} />
          </div>
        </div>
      </div>

      {error && <p style={{ color: 'var(--danger)', marginTop: 16 }}>{error}</p>}

      <div style={{ marginTop: 24 }}>
        <button className="btn btn-primary" onClick={submit} disabled={loading}>
          {loading ? 'Computing...' : 'Calculate Risk'}
        </button>
      </div>
    </div>
  );
}
