import type { Complaint, Cause } from '../../domain/types';
import { Badge, Field, Panel } from '../../components/ui';
import { uid } from '../../lib/format';
import { Fishbone } from './Fishbone';
import { GenerationControls } from './GenerationControls';
import type { HistoricalPlantScope } from '../../services/workspaceApi';
export function RcaPanel({
  c,
  update,
  editable,
  hasUnsavedChanges = false,
  onBusyChange,
  plantScope,
  onPlantScopeChange,
}: {
  c: Complaint;
  update: (c: Complaint) => void;
  editable: boolean;
  hasUnsavedChanges?: boolean;
  onBusyChange?: (busy: boolean) => void;
  plantScope?: HistoricalPlantScope;
  onPlantScopeChange: (scope: HistoricalPlantScope) => void;
}) {
  const change = (i: number, patch: Partial<Cause>) =>
    update({ ...c, causes: c.causes.map((a, j) => (i === j ? { ...a, ...patch } : a)) });
  return (
    <>
      <Panel
        title="RCA workbench"
        description="Develop competing causes and distinguish occurrence from escape / outflow."
      >
        <GenerationControls
          c={c}
          task="rca"
          editable={editable}
          hasUnsavedChanges={hasUnsavedChanges}
          onBusyChange={onBusyChange}
          plantScope={plantScope}
          onPlantScopeChange={onPlantScopeChange}
        />
        {c.rcaAssessment && (
          <section className="editor-card" aria-label="Generated RCA assessment">
            <div className="panel-heading">
              <h3>Generated RCA assessment</h3>
              <Badge tone="amber">{c.rcaAssessment.status}</Badge>
            </div>
            <p>
              <strong>Leading explanation:</strong> {c.rcaAssessment.probable_cause}
            </p>
            <p>
              <strong>Evidence confidence: {c.rcaAssessment.confidence}.</strong>{' '}
              {c.rcaAssessment.confidence_basis}
            </p>
            <ul>
              {c.rcaAssessment.supporting_findings.map((finding, i) => (
                <li key={i}>{finding}</li>
              ))}
            </ul>
            {c.rcaAssessment.missing_evidence.length > 0 && (
              <>
                <h4>Missing evidence / verification</h4>
                <ul>
                  {c.rcaAssessment.missing_evidence.map((gap, i) => (
                    <li key={i}>{gap}</li>
                  ))}
                </ul>
              </>
            )}
            <p className="small muted">
              AI draft assessment from the generation run. Review and edit the conclusions below;
              confidence does not validate a cause or approve the case.
            </p>
            <p className="small">
              Sources: {c.rcaAssessment.evidence_refs.join(', ') || 'No source references supplied'}
            </p>
          </section>
        )}
        <Fishbone causes={c.causes} />
        {c.causes.map((a, i) => (
          <div className="editor-card" key={a.id}>
            <div className="panel-heading">
              <h3>Cause {i + 1}</h3>
              {editable && (
                <button
                  className="text-link danger"
                  onClick={() =>
                    update({
                      ...c,
                      causes: c.causes.filter((x) => x.id !== a.id),
                      actions: c.actions.map((x) =>
                        x.causeId === a.id ? { ...x, causeId: '' } : x,
                      ),
                    })
                  }
                >
                  Remove
                </button>
              )}
            </div>
            <div className="form-grid two">
              <Field label="Cause of defect">
                <textarea
                  disabled={!editable}
                  value={a.description}
                  onChange={(e) => change(i, { description: e.target.value, status: 'Hypothesis' })}
                />
              </Field>
              <Field label="Outflow cause">
                <textarea
                  disabled={!editable}
                  value={a.outflow}
                  onChange={(e) => change(i, { outflow: e.target.value, status: 'Hypothesis' })}
                />
              </Field>
              <Field label="Current-case evidence IDs / verification result">
                <textarea
                  disabled={!editable}
                  value={a.evidence}
                  onChange={(e) => change(i, { evidence: e.target.value, status: 'Hypothesis' })}
                />
              </Field>
              <Field label="Cause assessment">
                <select
                  disabled={!editable}
                  value={a.status}
                  onChange={(e) => change(i, { status: e.target.value as Cause['status'] })}
                >
                  <option>Hypothesis</option>
                  <option disabled={!a.evidence.trim()}>Validated</option>
                  <option>Eliminated</option>
                </select>
              </Field>
            </div>
          </div>
        ))}
        {editable && (
          <button
            className="button"
            onClick={() =>
              update({
                ...c,
                causes: [
                  ...c.causes,
                  { id: uid(), description: '', outflow: '', evidence: '', status: 'Hypothesis' },
                ],
              })
            }
          >
            Add cause / hypothesis
          </button>
        )}
      </Panel>
      <Panel
        title="Five Whys"
        description="An editable investigation chain. Each answer should reference its supporting evidence."
      >
        <div className="why-list">
          {c.whys.map((why, i) => (
            <Field key={i} label={`Why ${i + 1} — answer and evidence`}>
              <textarea
                disabled={!editable}
                value={why}
                onChange={(e) =>
                  update({ ...c, whys: c.whys.map((x, j) => (i === j ? e.target.value : x)) })
                }
              />
            </Field>
          ))}
        </div>
      </Panel>
      <Panel title="RCA conclusions">
        <div className="form-grid two">
          <Field label="Occurrence conclusion">
            <textarea
              disabled={!editable}
              value={c.occurrence}
              onChange={(e) => update({ ...c, occurrence: e.target.value })}
            />
          </Field>
          <Field label="Escape / outflow conclusion">
            <textarea
              disabled={!editable}
              value={c.escape}
              onChange={(e) => update({ ...c, escape: e.target.value })}
            />
          </Field>
        </div>
      </Panel>
    </>
  );
}
