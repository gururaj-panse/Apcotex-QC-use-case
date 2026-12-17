import { useState } from 'react';
import type { Complaint } from '../../domain/types';
import { useWorkspace } from '../../app/WorkspaceProvider';
import {
  runGeneration,
  type ContextCoverage,
  type HistoricalPlantScope,
} from '../../services/workspaceApi';
import { apiRequest } from '../../services/api/client';
import { Field } from '../../components/ui';
import { HistoricalEvidenceCard } from './HistoricalEvidenceCard';
import { SourceCoverage } from './SourceCoverage';

const plantScopes = { both: 'both plants', Valia: 'Valia', Taloja: 'Taloja' } as const;
const retrievalBases = {
  semantic: 'Semantic similarity',
  customer: 'Customer',
  product: 'Product',
  category: 'Complaint category',
} as const;
type RetrievalBasis = keyof typeof retrievalBases;

export function GenerationControls({
  c,
  task,
  editable,
  hasUnsavedChanges = false,
  onBusyChange,
  plantScope,
  onPlantScopeChange,
  causeId,
}: {
  c: Complaint;
  task: 'rca' | 'capa';
  editable: boolean;
  hasUnsavedChanges?: boolean;
  onBusyChange?: (busy: boolean) => void;
  plantScope?: HistoricalPlantScope;
  onPlantScopeChange?: (scope: HistoricalPlantScope) => void;
  causeId?: string;
}) {
  const { role, reload, flush, getVersion } = useWorkspace();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [sources, setSources] = useState<Record<string, unknown>[]>([]);
  const [coverage, setCoverage] = useState<ContextCoverage[]>([]);
  const [basis, setBasis] = useState<RetrievalBasis>('semantic');
  const [filters, setFilters] = useState({ customer: '', product: '', batch: '', status: '' });
  const scopeLabel = plantScope ? plantScopes[plantScope] : c.site;
  const canRetrieve = task === 'rca' && (editable || role === 'Quality Officer');

  async function run(generate: boolean, scope = plantScope) {
    onBusyChange?.(true);
    setBusy(true);
    setMessage('');
    setCoverage([]);
    setSources([]);
    try {
      await flush();
      if (generate) {
        const result = await runGeneration(c.id, task, getVersion(c.id), filters, scope, causeId);
        setSources(result.retrieved as Record<string, unknown>[]);
        setCoverage(result.context_coverage ?? []);
        await reload();
        const review =
          task === 'capa' ? 'Review the proposed actions.' : 'Review the RCA hypotheses.';
        setMessage(`OpenAI draft saved. Run ${result.run_id}. ${review}`);
      } else {
        const result = await apiRequest<Record<string, unknown>[]>(`/complaints/${c.id}/retrieve`, {
          method: 'POST',
          body: JSON.stringify({ filters, plant_scope: scope, basis }),
          signal: AbortSignal.timeout(120000),
        });
        setSources(result);
        setMessage(
          basis === 'semantic'
            ? `${result.length} approved historical excerpts retrieved from ${scope ? plantScopes[scope] : c.site}.`
            : result.length
              ? `Showing ${result.length} matching historical complaints for ${c[basis]}.`
              : `No eligible historical complaints found for ${c[basis] || retrievalBases[basis]} in ${scope ? plantScopes[scope] : c.site}.`,
        );
      }
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(false);
      onBusyChange?.(false);
    }
  }
  return (
    <div className="generation-controls">
      {task === 'rca' && (
        <details className="editor-card">
          <summary>Historical retrieval filters · {scopeLabel}</summary>
          <div className="form-grid two">
            {(['customer', 'product', 'batch'] as const).map((key) => (
              <Field key={key} label={`Exact ${key} filter`}>
                <input
                  disabled={busy || !canRetrieve}
                  value={filters[key]}
                  onChange={(e) => setFilters({ ...filters, [key]: e.target.value })}
                  placeholder="Any within selected plant scope"
                />
              </Field>
            ))}
            <Field label="Historical case status">
              <select
                disabled={busy || !canRetrieve}
                value={filters.status}
                onChange={(e) => setFilters({ ...filters, status: e.target.value })}
              >
                <option value="">Approved and closed</option>
                <option>Approved</option>
                <option>Closed</option>
              </select>
            </Field>
          </div>
        </details>
      )}
      <div className="button-row">
        <button
          className="button primary"
          disabled={
            busy ||
            !editable ||
            !c.summaryReviewed ||
            hasUnsavedChanges ||
            (task === 'capa' && !causeId)
          }
          onClick={() => void run(true)}
        >
          {busy
            ? 'Running backend pipeline…'
            : task === 'rca'
              ? 'Run RCA with LLM'
              : 'Generate CAPA'}
        </button>
        {task === 'rca' && (
          <select
            aria-label="Retrieve by"
            className="historical-retrieval-select"
            disabled={busy || !canRetrieve || hasUnsavedChanges}
            value={basis}
            onChange={(event) => {
              setBasis(event.target.value as RetrievalBasis);
              setMessage('');
              setSources([]);
              setCoverage([]);
            }}
          >
            {Object.entries(retrievalBases).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        )}
        {task === 'rca' && (
          <select
            aria-label="Retrieve historical evidence"
            className="historical-retrieval-select"
            disabled={busy || !canRetrieve || hasUnsavedChanges}
            value=""
            onChange={(event) => {
              const scope = event.target.value as HistoricalPlantScope;
              onPlantScopeChange?.(scope);
              void run(false, scope);
            }}
          >
            <option value="" disabled>
              Retrieve historical evidence
            </option>
            <option value="both">Retrieve from both plants</option>
            <option value="Valia">Retrieve from Valia</option>
            <option value="Taloja">Retrieve from Taloja</option>
          </select>
        )}
      </div>
      {task === 'rca' && editable && (
        <p className="small muted">Run RCA uses historical evidence from {scopeLabel}.</p>
      )}
      {canRetrieve && !editable && (
        <p className="small muted">Historical evidence is available to view. The RCA is locked.</p>
      )}
      {hasUnsavedChanges && (
        <p className="callout">
          {task === 'rca'
            ? 'Save this section before retrieving evidence or generating a new draft.'
            : 'Save CAPA before generating a new draft.'}
        </p>
      )}
      {task === 'rca' && (
        <p className="muted small">
          Uses the real backend OpenAI pipeline. API key and model must be configured. Generated
          findings remain drafts.
        </p>
      )}
      {editable && !c.summaryReviewed && (
        <p className="muted small">Review and save the complaint in Summary before generation.</p>
      )}
      {message && (
        <p className="callout" role="status">
          {message}
        </p>
      )}
      <SourceCoverage entries={coverage} />
      {sources.some((source) => typeof source.score === 'number') && (
        <p className="small muted">
          Semantic similarity compares each historical excerpt with this complaint. It does not
          measure RCA confidence or confirm the same root cause.
        </p>
      )}
      {sources.map((s) => (
        <HistoricalEvidenceCard key={String(s.id)} source={s} />
      ))}
    </div>
  );
}
