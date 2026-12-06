const L = ({ href, children }: { href: string; children: React.ReactNode }) => (
  <a href={href} target="_blank" rel="noreferrer">{children}</a>
);

export default function IndiaNote({ compact = false }: { compact?: boolean }) {
  return (
    <div className="card exp note-lg">
      <h3>About the data</h3>
      <p>
        <b>Follow-up data.</b> The model learns from NHANES III, where the same adults were followed for about 20 years
        (<L href="https://www.cdc.gov/nchs/data-linkage/mortality-public.htm">CDC linked mortality files</L>).
        This shows how risk factors measured today relate to what happens later.
      </p>
      <p>
        <b>Same risk factors in South Asians.</b> The INTERHEART study found that the main risk factors (blood pressure,
        smoking, diabetes and others) had a similar combined effect on heart attack in South Asians and in other countries.
        Heart attacks came earlier in South Asians mainly because these risk factors were more common at younger ages
        (<L href="https://pubmed.ncbi.nlm.nih.gov/17227980/">Joshi et al., JAMA 2007</L>).
      </p>
      <p>
        <b>Regional comparison.</b> Every result is shown next to the official WHO chart for South Asia
        (<L href="https://pmc.ncbi.nlm.nih.gov/articles/PMC7025029/">WHO CVD Risk Chart Working Group, Lancet Global Health 2019</L>).
      </p>
      {!compact && (
        <p>
          <b>Next step.</b> Long-term follow-up from India, such as later waves of{' '}
          <L href="https://iipsindia.ac.in/lasi">LASI</L>, will allow the model to be tuned to Indian risk levels.
        </p>
      )}
    </div>
  );
}
