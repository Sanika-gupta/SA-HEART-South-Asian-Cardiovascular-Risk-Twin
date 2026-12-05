export default function About() {
  return (
    <div>
      <h1>About</h1>

      <div className="card" style={{ marginBottom: 24 }}>
        <h2>Project</h2>
        <p>
          <strong>CAD PulseDigitalTwin v2.0</strong> — Cardiovascular Risk Modeling &amp; Digital Twin Simulation
          with NHANES III Longitudinal Follow-up, Real LASI Wave 1 Prevalent Check, WHO 2019 Non-Lab Chart, and 1000 Genomes PRS Audit.
        </p>
        <p style={{ marginTop: 8 }}>
          B.Tech Capstone Project (PW26_SVM_06), Department of Computer Science &amp; Engineering,
          PES University, Bengaluru.
        </p>
      </div>

      <div className="card" style={{ marginBottom: 24 }}>
        <h2>Team</h2>
        <table>
          <thead><tr><th>Role</th><th>Name</th></tr></thead>
          <tbody>
            <tr><td>Guide</td><td>Dr. Sapna V. Mewundi</td></tr>
            <tr><td>Member</td><td>Karan Kumar Bhojwani</td></tr>
            <tr><td>Member</td><td>Saanvi Kakkar</td></tr>
            <tr><td>Member</td><td>Sanika Gupta</td></tr>
            <tr><td>Member</td><td>Shrest Kumar</td></tr>
          </tbody>
        </table>
      </div>

      <div className="card" style={{ marginBottom: 24 }}>
        <h2>Technical Architecture</h2>
        <ul style={{ paddingLeft: 20, lineHeight: 2 }}>
          <li><strong>Backend:</strong> Python 3.10+, FastAPI, lifelines (Cox PH), scikit-learn</li>
          <li><strong>Frontend:</strong> React 18, TypeScript, Vite</li>
          <li><strong>Data:</strong> NHANES III (CDC), LASI Wave 1 (IIPS), WHO 2019 Non-Lab South Asia Chart</li>
          <li><strong>Genomics:</strong> 1000 Genomes Phase 3, PGS002809 (PGS Catalog), PLINK2</li>
          <li><strong>Validation:</strong> 10-year AUC-ROC, calibration slope/E-O, DCA, NRI, fairness, automated pytest suite</li>
        </ul>
      </div>

      <div className="card" style={{ marginBottom: 24 }}>
        <h2>Novel Contributions</h2>
        <ol style={{ paddingLeft: 20, lineHeight: 2 }}>
          <li>NHANES III longitudinal survival modeling (avoids cross-sectional reverse causation)</li>
          <li>Decision Curve Analysis (clinical net benefit across thresholds)</li>
          <li>Net Reclassification Index with event/non-event decomposition</li>
          <li>Automated clinical monotonicity checks</li>
          <li>1000 Genomes Phase 3 multi-ancestry PRS audit (PGS002809, 203/205 variants)</li>
          <li>Subgroup fairness evaluation across sex, age bands, and diabetes</li>
          <li>Dual RCT + Cox what-if intervention engine</li>
          <li>Automated pytest regression suite</li>
          <li>Cross-calculator scoring alongside the 700-cell WHO 2019 non-lab South Asia chart</li>
        </ol>
      </div>

      <div className="card">
        <h2>Limitations</h2>
        <ul style={{ paddingLeft: 20, lineHeight: 2 }}>
          <li>NHANES III is a US cohort; absolute risk calibration to Indian populations requires local longitudinal cohorts</li>
          <li>LASI Wave 1 has a single cross-sectional visit, so it can only evaluate prevalent chronic heart disease rather than 10-year incident events</li>
          <li>LASI uses self-reported chronic heart disease diagnosis (subject to diagnosis and treatment-confounding bias)</li>
          <li>Multi-ancestry PRS portability still requires prospective Indian validation with clinical CAD endpoints</li>
          <li>This is a research and educational tool, not a certified clinical diagnostic system</li>
        </ul>
      </div>
    </div>
  );
}
