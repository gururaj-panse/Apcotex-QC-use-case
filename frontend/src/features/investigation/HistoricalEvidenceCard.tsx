const sectionNames: Record<string, string> = {
  complaint: 'Complaint',
  rca: 'RCA findings',
  causes: 'Investigated causes',
  capa: 'Corrective actions',
  reviewed_evidence: 'Supporting evidence',
  communication_context: 'Customer communication',
};
const matchLabels: Record<string, string> = {
  customer: 'Same customer',
  product: 'Same product',
  category: 'Same complaint category',
};

function label(value: unknown, fallback: string) {
  return typeof value === 'string' && value.trim() ? value.trim() : fallback;
}

export function HistoricalEvidenceCard({ source }: { source: Record<string, unknown> }) {
  // Qdrant uses cosine similarity. Keep its absolute score rather than rescaling
  // results against one another, which would make every top result look like 100%.
  const similarity =
    typeof source.score === 'number' && Number.isFinite(source.score)
      ? `${(Math.max(0, Math.min(1, source.score)) * 100).toFixed(1)}%`
      : null;
  const testApproval = source.historical_test_approval === true;
  const matchLabel = matchLabels[String(source.match_basis)];
  const originalText = label(source.text, 'No excerpt available.');
  // The prefix remains in retrieval/model context. Remove only our known annotation
  // from the reader-facing excerpt and show its provenance in Source details instead.
  const excerpt = testApproval
    ? originalText.replace(
        /^\[TEST-ONLY approval; technical findings not independently validated; original source status: [^\]\r\n]*\]\s*/,
        '',
      )
    : originalText;
  const refs = Array.isArray(source.source_refs)
    ? (source.source_refs as Record<string, unknown>[])
    : [];
  return (
    <article className="editor-card historical-evidence-card">
      <div className="historical-evidence-heading">
        <h3>{label(source.customer, 'Customer not recorded')}</h3>
        <span
          className="badge blue historical-similarity"
          title={
            matchLabel
              ? undefined
              : 'Cosine retrieval score × 100; negative scores display as 0%. Measures text similarity, not root-cause confidence or probability.'
          }
        >
          {matchLabel ??
            (similarity ? `Semantic similarity ${similarity}` : 'Similarity unavailable')}
        </span>
      </div>
      <p className="historical-evidence-batch">
        <strong>Batch / lot:</strong> {label(source.batch, 'Not recorded')}
      </p>
      <p className="small muted">
        {label(source.product, 'Product not recorded')} ·{' '}
        {label(source.plant, 'Plant not recorded')}
        {source.match_basis === 'category' && (
          <> · {label(source.category, 'Category not recorded')}</>
        )}
      </p>
      <h4>{sectionNames[String(source.section)] ?? 'Historical excerpt'}</h4>
      <p className="preserve-lines">{excerpt}</p>
      <details>
        <summary>Source details</summary>
        {testApproval && (
          <p className="small muted">
            Approved for retrieval testing only. Original source status:{' '}
            {label(source.legacy_status, 'Not recorded')}. Technical findings require verification.
          </p>
        )}
        <p className="small muted">Record version {String(source.version ?? 'Not recorded')}</p>
        {refs.map((ref, i) => (
          <p key={i} className="small">
            <strong>{label(ref.name, 'Source document')}</strong>
            <br />
            {ref.sheet
              ? `Sheet ${String(ref.sheet)}, row ${String(ref.row ?? 'Not recorded')}`
              : 'Source locations retained with the historical record'}
            <br />
            Source ID: {String(ref.id ?? 'Not recorded')}
            <br />
            SHA-256: {String(ref.sha256 ?? 'Not recorded')}
          </p>
        ))}
      </details>
    </article>
  );
}
