export default function Evidence() {
  const sources = [
    {
      category: 'Longitudinal Data (The Fix)',
      items: [
        { name: 'NHANES III', desc: 'National Health and Nutrition Examination Survey 1988-1994, with mortality follow-up through 2019 (25+ years). BP measured BEFORE outcomes — fixes reverse causation.' },
        { name: 'NHANES III Mortality Linkage', desc: 'CDC public-use mortality files. ICD-10 coded cause of death linked to exam data.' },
      ],
    },
    {
      category: 'Cross-Sectional Data (Comparison)',
      items: [
        { name: 'LASI Wave 1', desc: 'Longitudinal Ageing Study in India (2017-2019). 72,000+ adults aged 45+. Cross-sectional design means reverse causation is present.' },
      ],
    },
    {
      category: 'Risk Charts',
      items: [
        { name: 'WHO 2019 CVD Risk Chart', desc: 'Lancet Global Health 2019. 700-cell lookup for South Asia (SEA-D region). Inputs: age, sex, smoking, SBP, diabetes.' },
      ],
    },
    {
      category: 'What-If Intervention Evidence',
      items: [
        { name: 'BPLTTC, Lancet 2021', desc: 'Blood Pressure Lowering Treatment Trialists. HR 0.82 (age 40-54) or 0.91 (age 55-74) per 5 mmHg SBP reduction.' },
        { name: 'Duncan et al., JAMA 2019', desc: 'Smoking cessation reduces CVD risk by 39% (HR 0.61). Prospective cohort meta-analysis.' },
        { name: 'Kelley & Kelley, 2001', desc: '47 RCTs: exercise reduces SBP by 6 mmHg (hypertensive) or 2 mmHg (normotensive).' },
        { name: 'Neter et al., 2003', desc: '25 RCTs: weight loss reduces SBP by 1.05 mmHg per kg lost.' },
        { name: 'CTT, Lancet 2010', desc: 'Cholesterol Treatment Trialists. 22% CVD reduction per mmol/L LDL lowered with statins.' },
      ],
    },
    {
      category: 'Validation Methodology',
      items: [
        { name: 'Vickers & Elkin, 2006', desc: 'Decision Curve Analysis. Net benefit = TP/N - FP/N x t/(1-t).' },
        { name: 'Pencina et al., 2008', desc: 'Net Reclassification Index. Quantifies improvement in risk category assignment.' },
      ],
    },
    {
      category: 'Genomics',
      items: [
        { name: '1000 Genomes Phase 3', desc: '2,504 individuals from 26 populations. SAS (489) and EUR (503) used for PRS comparison.' },
        { name: 'PGS000296 (Khera 2018)', desc: '6.6M variant genome-wide PRS for CAD. LDpred-derived.' },
        { name: 'PGS002809', desc: '181-variant simplified CAD PRS for comparison.' },
      ],
    },
  ];

  return (
    <div>
      <h1>Evidence Base</h1>
      <p style={{ color: 'var(--muted)', marginBottom: 24 }}>
        Every number in this tool traces back to a published source. Below is the complete
        evidence inventory.
      </p>

      {sources.map(section => (
        <div key={section.category} className="card" style={{ marginBottom: 16 }}>
          <h3>{section.category}</h3>
          {section.items.map(item => (
            <div key={item.name} style={{ padding: '8px 0', borderBottom: '1px solid var(--border)' }}>
              <strong>{item.name}</strong>
              <p style={{ fontSize: 13, color: 'var(--muted)', marginTop: 2 }}>{item.desc}</p>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
