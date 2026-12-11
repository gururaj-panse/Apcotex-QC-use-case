import { useState } from 'react';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { Field, Panel, Badge } from '../../components/ui';
import type { Complaint } from '../../domain/types';
import { apiRequest } from '../../services/api/client';
import { downloadFile } from '../../services/files';
import { complaintLabel } from '../../lib/format';

export function HistoricalReview() {
  const { data } = useWorkspace();
  const [query, setQuery] = useState('');
  const rows = data.complaints.filter(
    (c) =>
      c.id.startsWith('HIST-') &&
      !c.approvedAt &&
      [c.customer, c.product, c.site].join(' ').toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <Panel
      title="Historical records awaiting validation"
      description="Imported status and documented RCA are source claims. Explicit manager validation is required before indexing."
    >
      <input
        aria-label="Search historical review"
        placeholder="Search customer, product or plant"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <p className="muted small">
        {rows.length} records · showing first 15; narrow your search to review others.
      </p>
      {rows.slice(0, 15).map((c) => (
        <HistoricalItem c={c} key={c.id} />
      ))}
    </Panel>
  );
}
function HistoricalItem({ c }: { c: Complaint }) {
  const { reload } = useWorkspace();
  const [comment, setComment] = useState('');
  const [attest, setAttest] = useState(false);
  const [source, setSource] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function validate() {
    setBusy(true);
    try {
      await apiRequest(`/complaints/${c.id}/review`, {
        method: 'POST',
        body: JSON.stringify({
          expected_version: c.version,
          action: 'validate_history',
          comment,
          attest,
          chosen_source_id: source || null,
        }),
      });
      await reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="editor-card">
      <summary>
        {complaintLabel(c)} · {c.site} <Badge>{c.legacyStatus || 'Status missing'}</Badge>
      </summary>
      <p>{c.statement}</p>
      <p>
        <strong>Source RCA (unverified):</strong> {c.occurrence || 'Missing'}
      </p>
      {c.sourceRefs?.map((r, i) => (
        <div className="file-row" key={`${r.id}-${i}`}>
          <button
            className="button compact"
            onClick={() => void downloadFile(r.id, r.name).catch((e) => setError(e.message))}
          >
            {r.name}
          </button>
          <span className="small">
            {r.sheet} · row {r.row}
          </span>
        </div>
      ))}
      {Boolean(c.conflicts?.length) && (
        <Field label="Resolve conflicting versions: reviewed authoritative source">
          <select value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="">Choose source after review</option>
            {c.sourceRefs?.map((r, i) => (
              <option key={`${r.id}-${i}`} value={r.id}>
                {r.name} / {r.sheet} / row {r.row}
              </option>
            ))}
          </select>
        </Field>
      )}
      <Field label="Validation rationale / source checks">
        <textarea value={comment} onChange={(e) => setComment(e.target.value)} />
      </Field>
      <label className="check-field">
        <input type="checkbox" checked={attest} onChange={(e) => setAttest(e.target.checked)} />I
        reviewed the original sources and validated this resolved complaint's RCA.
      </label>
      <button
        className="button primary"
        disabled={busy || !attest || !comment.trim()}
        onClick={() => void validate()}
      >
        Validate historical RCA & queue indexing
      </button>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </details>
  );
}
