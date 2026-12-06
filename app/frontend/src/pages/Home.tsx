import { Link } from 'react-router-dom';

export default function Home() {
  return (
    <div className="hero">
      <span className="badge">● NHANES III · adults followed for about 20 years</span>
      <h1>Heart risk,<br /><span className="g">the right way round.</span></h1>
      <p className="lead" style={{ maxWidth: 720 }}>
        One-visit surveys make high blood pressure look "safe", because people already on BP pills look healthy.
        We learn from people followed forward in time, so higher BP means higher risk, every time.
      </p>
      <div style={{ display: 'flex', gap: 14, margin: '30px 0 36px', flexWrap: 'wrap' }}>
        <Link to="/assess" className="btn btn-primary">Start a risk check →</Link>
        <Link to="/evidence" className="btn">How it works</Link>
      </div>

      <div className="grid grid-3">
        <Link to="/assess" className="card feat">
          <div className="ic">❤</div><b>Risk check</b>
          <div className="small">Seven everyday answers give a 10-year risk, explained in plain words, next to the official WHO chart.</div>
        </Link>
        <Link to="/whatif" className="card feat">
          <div className="ic">↘</div><b>What-if</b>
          <div className="small">See how lowering BP, quitting smoking or losing weight changes the risk. Every effect is backed by published studies.</div>
        </Link>
        <Link to="/genetics" className="card feat">
          <div className="ic">⧉</div><b>Genetics</b>
          <div className="small">Does a European-built heart-risk gene score behave the same for South Asians? We check it on 1000 Genomes.</div>
        </Link>
      </div>

      <div className="card exp" style={{ marginTop: 20 }}>
        <h3>What changed since last time</h3>
        <p>
          The earlier model learned from a one-visit survey (LASI), so it really answered "who already has heart disease?".
          People on BP pills had low BP, which made high BP look safe. This model follows people forward in time and predicts
          what happens next, so blood pressure now pushes risk the right way.
        </p>
      </div>
    </div>
  );
}
