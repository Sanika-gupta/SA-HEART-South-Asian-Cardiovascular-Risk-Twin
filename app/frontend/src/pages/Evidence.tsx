import IndiaNote from '../components/IndiaNote';
export default function Evidence() {
  const sources = [
    {
      category: 'Longitudinal Data (Primary Model)',
      items: [
        {
          name: 'NHANES III (1988–1994)', url: 'https://wwwn.cdc.gov/nchs/nhanes/nhanes3/',
          desc: 'National Health and Nutrition Examination Survey III (n = 9,673 adults aged 40+, 2,448 CVD deaths across 25+ years follow-up; diabetes defined by self-reported diagnosis HAD1 or HbA1c >= 6.5%). Baseline BP precedes mortality, avoiding reverse causation.',
        },
        {
          name: 'NHANES III Mortality Linkage', url: 'https://www.cdc.gov/nchs/data-linkage/mortality-public.htm',
          desc: 'CDC NCHS public-use linked mortality files through December 2019 (ICD-10 UCOD_LEADING cardiovascular deaths).',
        },
      ],
    },
    {
      category: 'Cross-Sectional Data (Prevalent Disease Check Only)',
      items: [
        {
          name: 'LASI Wave 1 (2017–2019)', url: 'https://iipsindia.ac.in/lasi',
          desc: 'Longitudinal Ageing Study in India (66,859 processed adults aged 45+; 2,265 prevalent chronic heart disease cases). Used solely as a single-visit cross-sectional check against prevalent heart disease—not a 10-year prospective validation.',
        },
      ],
    },
    {
      category: 'Risk Charts',
      items: [
        {
          name: 'WHO 2019 Non-Laboratory CVD Risk Chart (South Asia)', url: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC7025029/',
          desc: 'WHO CVD Risk Chart Working Group (Lancet Global Health 2019). Official 700-cell South Asia non-laboratory chart across 140 age/sex/smoking/BMI strata and 5 SBP bands. Inputs: age, sex, smoking, SBP, BMI.',
        },
      ],
    },
    {
      category: 'What-If Intervention Evidence',
      items: [
        { name: 'BPLTTC, Lancet 2021;398:1053-64', url: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC8473559/', desc: 'Blood Pressure Lowering Treatment Trialists (51 trials). HR 0.82 (under 55) or 0.91 (55–74) per 5 mmHg lower systolic BP.' },
        { name: 'Joshi et al., JAMA 2007 (INTERHEART South Asia)', url: 'https://pubmed.ncbi.nlm.nih.gov/17227980/', desc: 'The combined effect of the main risk factors on heart attack was similar in South Asians and in other countries; South Asians had heart attacks earlier mainly because they had more risk factors at younger ages.' },
        { name: 'Duncan et al., JAMA 2019', url: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC6704757/', desc: 'Smoking cessation reduces CVD risk by 39% (HR 0.61) in prospective cohort analysis.' },
        { name: 'Kelley & Kelley, 2001', desc: '47 RCTs: aerobic exercise reduces SBP by 6 mmHg (hypertensive) or 2 mmHg (normotensive).' },
        { name: 'Neter et al., 2003', desc: '25 RCTs: weight loss reduces SBP by 1.05 mmHg per kg lost.' },
        { name: 'CTT, Lancet 2010', url: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC2988224/', desc: 'Cholesterol Treatment Trialists. 22% CVD reduction per mmol/L LDL lowered with statins.' },
      ],
    },
    {
      category: 'Validation Methodology',
      items: [
        { name: 'Vickers & Elkin, 2006', desc: 'Decision Curve Analysis. Net benefit = TP/N - FP/N x t/(1-t).' },
        { name: 'Pencina et al., 2008', desc: 'Net Reclassification Index (event and non-event reclassification components).' },
      ],
    },
    {
      category: 'Genomics',
      items: [
        { name: '1000 Genomes Phase 3', url: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC4750478/', desc: '2,504 individuals across 5 superpopulations: SAS (489), EUR (503), EAS (504), AFR (661), AMR (347).' },
        { name: 'PGS002809 (PGS Catalog)', url: 'https://www.pgscatalog.org/score/PGS002809/', desc: '205-variant Coronary Artery Disease PRS (harmonized GRCh37; 203/205 variants matched via position-based scoring with PLINK2 using effect_weight column 5).' },
      ],
    },
  ];

  return (
    <div>
      <h1>Evidence Base</h1>
      <p style={{ color: 'var(--muted)', marginBottom: 24 }}>
        Every number in this tool traces back to a documented dataset or published source. Below is the complete
        evidence inventory.
      </p>
      <div style={{ marginBottom: 16 }}><IndiaNote /></div>

      {sources.map(section => (
        <div key={section.category} className="card" style={{ marginBottom: 16 }}>
          <h3>{section.category}</h3>
          {section.items.map(item => (
            <div key={item.name} style={{ padding: '8px 0', borderBottom: '1px solid var(--border)' }}>
              {(item as any).url ? <a href={(item as any).url} target="_blank" rel="noreferrer"><strong>{item.name}</strong></a> : <strong>{item.name}</strong>}
              <p style={{ fontSize: 13, color: 'var(--muted)', marginTop: 2 }}>{item.desc}</p>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
