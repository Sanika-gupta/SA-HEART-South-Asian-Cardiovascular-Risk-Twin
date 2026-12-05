export default function About() {
  return (
    <div>
      <h1>About</h1>

      <div className="card" style={{ marginBottom: 24 }}>
        <h2>Project</h2>
        <p>
          <strong>CAD PulseDigitalTwin v2.0</strong> — Heart Disease Risk Prediction for
          Indian/South Asian Populations with Polygenic Risk Score Integration.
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
          <li><strong>Frontend:</strong> React 18, TypeScript, Vite, Plotly.js</li>
          <li><strong>Data:</strong> NHANES III (CDC), LASI Wave 1 (IIPS), WHO 2019 CVD Chart</li>
          <li><strong>Genomics:</strong> 1000 Genomes Phase 3, PGS Catalog, PLINK2</li>
          <li><strong>Validation:</strong> AUC, DCA, NRI, calibration, fairness (80+ tests)</li>
        </ul>
      </div>

      <div className="card" style={{ marginBottom: 24 }}>
        <h2>Novel Contributions</h2>
        <ol style={{ paddingLeft: 20, lineHeight: 2 }}>
          <li>NHANES longitudinal transfer (fixes reverse causation)</li>
          <li>Decision Curve Analysis (clinical utility)</li>
          <li>Net Reclassification Index</li>
          <li>Automated monotonicity enforcement</li>
          <li>Multi-PGS ancestry bias comparison</li>
          <li>Fairness/equity analysis across demographics</li>
          <li>NHANES-validated dual what-if engine</li>
          <li>80+ automated tests with CI-ready config</li>
          <li>Cross-calculator comparison (5 models)</li>
          <li>Real 1000 Genomes PRS processing</li>
        </ol>
      </div>

      <div className="card">
        <h2>Limitations</h2>
        <ul style={{ paddingLeft: 20, lineHeight: 2 }}>
          <li>NHANES III is a US cohort; transfer to Indian populations requires recalibration</li>
          <li>PRS derived from European GWAS have reduced predictive power in South Asians</li>
          <li>LASI uses self-reported heart disease diagnosis (possible misclassification)</li>
          <li>Cross-sectional LASI data cannot establish causal relationships</li>
          <li>Synthetic LASI data is used when real data is unavailable</li>
          <li>This is a research tool, not a clinical diagnostic system</li>
        </ul>
      </div>
    </div>
  );
}
