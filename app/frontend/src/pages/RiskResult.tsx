import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, type ScoreResult, type PatientInput } from '../api/client';
import IndiaNote from '../components/IndiaNote';

// ESC 2016 SCORE bands for 10-year risk of CVD death
function band(p: number): { label: string; cls: string; idx: number } {
  if (p < 1) return { label: 'Low risk', cls: 'risk-low', idx: 0 };
  if (p < 5) return { label: 'Moderate risk', cls: 'risk-moderate', idx: 1 };
  if (p < 10) return { label: 'High risk', cls: 'risk-high', idx: 2 };
  return { label: 'Very high risk', cls: 'risk-very-high', idx: 3 };
}

function Gauge({ value }: { value: number }) {
  const frac = Math.min(value, 40) / 40;
  return (
    <svg viewBox="0 0 300 165" width="100%" height="210">
      <defs>
        <linearGradient id="gauge"><stop offset="0" stopColor="#5eead4" /><stop offset="1" stopColor="#f0a3b8" /></linearGradient>
      </defs>
      <path d="M30 150 A120 120 0 0 1 270 150" stroke="#23282f" strokeWidth={18} fill="none" strokeLinecap="round" />
      <path d="M30 150 A120 120 0 0 1 270 150" stroke="url(#gauge)" strokeWidth={18} fill="none" strokeLinecap="round"
        strokeDasharray="377" strokeDashoffset={377 * (1 - frac)} />
      <text x="150" y="135" textAnchor="middle" fill="#fff" fontSize="52" fontWeight="800">{value.toFixed(1)}%</text>
    </svg>
  );
}

function Ladder({ points, you }: { points: [number, number][]; you: [number, number] }) {
  const W = 520, H = 210, x0 = 40, y0 = 10;
  const maxY = Math.max(30, Math.ceil(Math.max(...points.map(p => p[1]), you[1]) / 10) * 10);
  const X = (s: number) => x0 + (s - 100) / 110 * (W - x0 - 10);
  const Y = (v: number) => y0 + (1 - v / maxY) * (H - y0 - 30);
  const ticks = Array.from({ length: maxY / 10 + 1 }, (_, i) => i * 10);
  const lx = Math.max(x0 + 5, Math.min(X(Math.min(Math.max(you[0], 100), 210)) - 60, W - 150));
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%">
      {ticks.map(v => (
        <g key={v}><line x1={x0} x2={W - 10} y1={Y(v)} y2={Y(v)} stroke="#23282f" />
          <text x={x0 - 8} y={Y(v) + 4} fill="#6b7480" fontSize="11" textAnchor="end">{v}%</text></g>
      ))}
      {[100, 120, 140, 160, 180, 200].map(s => (
        <text key={s} x={X(s)} y={H - 8} fill="#6b7480" fontSize="11" textAnchor="middle">{s}</text>
      ))}
      <polyline points={points.map(([s, v]) => `${X(s)},${Y(v)}`).join(' ')} fill="none" stroke="#7dd3fc" strokeWidth={3} />
      {you[0] >= 100 && you[0] <= 210 && (
        <>
          <circle cx={X(you[0])} cy={Y(you[1])} r={7} fill="#fff" stroke="#5eead4" strokeWidth={3} />
          <text x={lx} y={Y(you[1]) - 16} fill="#fff" fontSize="12">You: {you[0]} → {you[1].toFixed(1)}%</text>
        </>
      )}
    </svg>
  );
}

export default function RiskResult() {
  const [result, setResult] = useState<ScoreResult | null>(null);
  const [ladder, setLadder] = useState<[number, number][]>([]);
  const [healthy, setHealthy] = useState<number | null>(null);

  useEffect(() => {
    const stored = sessionStorage.getItem('lastResult');
    if (!stored) return;
    const r: ScoreResult = JSON.parse(stored);
    setResult(r);
    const p = r.patient;
    const sbps = Array.from({ length: 12 }, (_, i) => 100 + i * 10);
    Promise.all(sbps.map(s => api.score({ ...p, sbp: s, dbp: Math.min(p.dbp, s - 10) })))
      .then(rs => setLadder(rs.map((x, i) => [sbps[i], x.primary_risk * 100])))
      .catch(() => setLadder([]));
    const h: PatientInput = { age: p.age, sex: p.sex, sbp: 115, dbp: 75, bmi: 22, smoking: 0, diabetes: 0 };
    api.score(h).then(x => setHealthy(x.primary_risk * 100)).catch(() => setHealthy(null));
  }, []);

  if (!result) {
    return (<div><h1>No result yet</h1><p>Please <Link to="/assess">do a risk check</Link> first.</p></div>);
  }

  const p = result.patient;
  const risk = result.primary_risk * 100;
  const b = band(risk);
  const per100 = Math.round(risk);
  const who = result.models['who_chart'];
  const man = p.sex === 1 ? 'man' : 'woman';
  const mult = healthy ? risk / healthy : null;
  const bpUrgent = p.sbp >= 180 || p.dbp >= 120;
  const bpHigh = p.sbp >= 140 || p.dbp >= 90;

  return (
    <div>
      {bpUrgent ? (
        <div className="alert urgent">⚠ <b>Very high blood pressure ({p.sbp}/{p.dbp}).</b> 180/120 or above needs urgent medical attention. (<a href="https://doi.org/10.1016/j.jacc.2017.11.006" target="_blank" rel="noreferrer">ACC/AHA 2017</a>)</div>
      ) : bpHigh ? (
        <div className="alert">⚠ <b>High blood pressure ({p.sbp}/{p.dbp}).</b> 140/90 or above should be checked by a doctor. 180/120 or above is urgent. (<a href="https://doi.org/10.1016/j.jacc.2017.11.006" target="_blank" rel="noreferrer">ACC/AHA 2017</a>)</div>
      ) : (
        <div className="alert ok">Blood pressure {p.sbp}/{p.dbp} is below 140/90.</div>
      )}

      <div className="grid grid-2">
        <div className="card">
          <div className="small">
            {p.sex === 1 ? 'Man' : 'Woman'}, {p.age} · BP {p.sbp}/{p.dbp} · {p.diabetes ? 'diabetic' : 'no diabetes'} · {p.smoking ? 'smoker' : 'non-smoker'} · BMI {p.bmi}
          </div>
          <Gauge value={risk} />
          <div style={{ textAlign: 'center' }}>
            <span className={`risk-band ${b.cls}`}>{b.label.toUpperCase()}</span>
            <div className="small" style={{ marginTop: 6 }}>chance of dying from heart disease or stroke in the next 10 years</div>
          </div>
          <div className="scale">
            {[['<1% low', '#6ee7b7'], ['1–5% moderate', '#fde68a'], ['5–10% high', '#fdba74'], ['≥10% very high', '#fca5a5']].map(([t, c], i) => (
              <div key={t} className={i === b.idx ? 'on' : ''} style={{ background: c }}>{t}</div>
            ))}
          </div>
        </div>

        <div className="card">
          <h3>Higher BP → higher risk (same person, only BP changes)</h3>
          {ladder.length ? (
            <>
              <Ladder points={ladder} you={[p.sbp, risk]} />
              <div className="small">
                BP 100 → {ladder[0][1].toFixed(1)}% · BP 210 → {ladder[ladder.length - 1][1].toFixed(1)}%. Risk rises with every step.
              </div>
            </>
          ) : <div className="small">Loading…</div>}
        </div>

        <div className="card">
          <div className="small">
            Compared with a healthy {man} aged {p.age} (BP 115/75, no diabetes, non-smoker, BMI 22)
            {healthy != null && <>: {healthy.toFixed(1)}%</>}
          </div>
          {mult != null && (
            <b className="g" style={{ fontSize: 46, fontWeight: 800, display: 'block', margin: '6px 0' }}>
              {mult < 1.15 ? 'About the same as a healthy person' : `${mult.toFixed(1)}× the risk`}
            </b>
          )}
          {who && (
            <div className="small" style={{ marginTop: 14 }}>
              Official <a href="https://pmc.ncbi.nlm.nih.gov/articles/PMC7025029/" target="_blank" rel="noreferrer">WHO South Asia chart</a>: <span className="pill">{who.risk_percent}</span>{' '}
              The WHO chart uses BMI instead of diabetes and also counts heart attacks and strokes that people survive,
              so the two numbers can differ.
            </div>
          )}
        </div>

        <div className="card exp">
          <h3>How serious is {risk.toFixed(1)}%?</h3>
          <p>
            Out of 100 people like you, about <b>{per100} would die</b> of heart disease or stroke in the next 10 years.
            The other {100 - per100} survive the 10 years, so even serious risk rarely shows as 80–90%.
          </p>
          <p>
            European heart guidelines (<a href="https://pmc.ncbi.nlm.nih.gov/articles/PMC4986030/" target="_blank" rel="noreferrer">ESC 2016</a>) use a score that also predicts 10-year death. They call <b>5–10% high</b> and{' '}
            <b>10% or more very high</b>. So {risk.toFixed(1)}% counts as <b>{b.label.toLowerCase()}</b>.
          </p>
          <p>It reaches 80–90% only when many risks stack up, for example an 80-year-old smoker with diabetes and BP 220.</p>
        </div>
      </div>

      <div className="grid grid-2" style={{ marginTop: 20 }}>
        <div className="card exp">
          <h3>What changed since last time</h3>
          <p>
            The earlier model learned from a one-visit survey (LASI), so it answered "who already has heart disease?".
            People on BP pills had low BP, which made high BP look safe. This model follows people forward in time and
            predicts what happens next, so higher BP always raises risk.
          </p>
        </div>
        <IndiaNote compact />
      </div>

      <div style={{ marginTop: 24, display: 'flex', gap: 12 }}>
        <Link to="/assess" className="btn">New check</Link>
        <Link to="/whatif" className="btn btn-primary">What if I change something? →</Link>
      </div>
    </div>
  );
}
