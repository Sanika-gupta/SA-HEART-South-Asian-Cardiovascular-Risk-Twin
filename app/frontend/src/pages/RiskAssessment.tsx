import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, PatientInput } from '../api/client';
import IndiaNote from '../components/IndiaNote';

type NumField = 'age' | 'sbp' | 'dbp' | 'bmi';
const RANGES: Record<NumField, [number, number, string, string]> = {
  age: [40, 90, 'years', 'Age'],
  sbp: [70, 250, 'mmHg', 'Systolic BP (top number)'],
  dbp: [30, 150, 'mmHg', 'Diastolic BP (bottom number)'],
  bmi: [12, 60, 'kg/m²', 'BMI'],
};
const EXAMPLE: PatientInput = { age: 63, sex: 1, sbp: 180, dbp: 110, bmi: 25, smoking: 0, diabetes: 1 };

export default function RiskAssessment() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [form, setForm] = useState<PatientInput>({ age: 55, sex: 1, sbp: 140, dbp: 85, bmi: 25, smoking: 0, diabetes: 0 });

  const update = (field: keyof PatientInput, value: number) => setForm(prev => ({ ...prev, [field]: value }));
  const outOfRange = (f: NumField) => {
    const v = form[f] as number; const [lo, hi] = RANGES[f];
    return Number.isNaN(v) || v < lo || v > hi;
  };
  const anyBad = (Object.keys(RANGES) as NumField[]).some(outOfRange) || form.dbp >= form.sbp;

  const submit = async () => {
    if (anyBad) { setError('Please fix the highlighted values first.'); return; }
    setLoading(true); setError('');
    try {
      const result = await api.score(form);
      sessionStorage.setItem('lastResult', JSON.stringify(result));
      navigate('/result');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Unknown error');
    } finally { setLoading(false); }
  };

  const num = (f: NumField, step = 1) => {
    const [lo, hi, unit, label] = RANGES[f];
    return (
      <div className="form-group">
        <label>{label} <span className="range-hint">{lo}–{hi} {unit}</span></label>
        <input type="number" min={lo} max={hi} step={step} value={Number.isNaN(form[f]) ? '' : form[f]}
          style={outOfRange(f) ? { borderColor: '#f87171' } : undefined}
          onChange={e => update(f, e.target.value === '' ? NaN : +e.target.value)} />
        {outOfRange(f) && <div className="field-err">Please enter a value between {lo} and {hi} {unit}.</div>}
      </div>
    );
  };
  const seg = (f: 'sex' | 'smoking' | 'diabetes', label: string, opts: [string, number][]) => (
    <div className="form-group">
      <label>{label}</label>
      <div className="seg">
        {opts.map(([t, v]) => (
          <button key={t} type="button" className={form[f] === v ? 'on' : ''} onClick={() => update(f, v)}>{t}</button>
        ))}
      </div>
    </div>
  );

  return (
    <div>
      <h1>Risk check</h1>
      <p className="small" style={{ marginBottom: 20 }}>
        Seven answers. The allowed range is shown next to each box. Values outside it get a clear message instead of a wrong answer.
      </p>
      <div className="grid grid-2">
        <div className="card">
          {num('age')}
          {seg('sex', 'Sex', [['Male', 1], ['Female', 0]])}
          {num('sbp')}
          {num('dbp')}
          {form.dbp >= form.sbp && <div className="field-err">The bottom number should be lower than the top number.</div>}
        </div>
        <div className="card">
          {num('bmi', 0.1)}
          {seg('smoking', 'Smokes now?', [['Yes', 1], ['No', 0]])}
          {seg('diabetes', 'Diabetes?', [['Yes', 1], ['No', 0]])}
          <div style={{ display: 'flex', gap: 12, marginTop: 24, flexWrap: 'wrap' }}>
            <button className="btn btn-primary" onClick={submit} disabled={loading}>
              {loading ? 'Working…' : 'See my risk →'}
            </button>
            <button className="btn" type="button" onClick={() => setForm(EXAMPLE)}>
              Load an example (63, diabetic, BP 180/110)
            </button>
          </div>
          {error && <p className="field-err" style={{ marginTop: 12, fontSize: 14 }}>{error}</p>}
        </div>
      </div>

      <div className="card exp" style={{ marginTop: 20 }}>
        <h3>What this gives you</h3>
        <p>
          Your chance of <b>dying from heart disease or stroke in the next 10 years</b>. The model learned how risk unfolds by
          following thousands of adults for about 20 years. The official WHO South Asia chart is always shown next to it.
        </p>
      </div>
      <div style={{ marginTop: 20 }}><IndiaNote compact /></div>
    </div>
  );
}
