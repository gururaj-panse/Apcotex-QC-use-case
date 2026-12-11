import { useState } from 'react';
import type { Complaint, Action } from '../../domain/types';
import { Field, Panel } from '../../components/ui';
import { uid } from '../../lib/format';
import { GenerationControls } from './GenerationControls';
import { missingCapaFields } from '../../domain/workflow';
export function CapaPanel({
  c,
  update,
  editable,
  hasUnsavedChanges = false,
  onBusyChange,
}: {
  c: Complaint;
  update: (c: Complaint) => void;
  editable: boolean;
  hasUnsavedChanges?: boolean;
  onBusyChange?: (busy: boolean) => void;
}) {
  const [feedback, setFeedback] = useState('');
  const [selectedCauseId, setSelectedCauseId] = useState('');
  const selectableCauses = c.causes.filter((cause) => cause.status !== 'Eliminated');
  const selectedCause =
    selectableCauses.length === 1
      ? selectableCauses[0]
      : selectableCauses.find((cause) => cause.id === selectedCauseId);
  const change = (i: number, patch: Partial<Action>) =>
    update({ ...c, actions: c.actions.map((x, j) => (i === j ? { ...x, ...patch } : x)) });
  const addAction = () => {
    const action: Action = {
      id: uid(),
      included: true,
      description: '',
      causeId: '',
      owner: '',
      due: '',
      verified: false,
      proof: '',
    };
    update({ ...c, actions: [...c.actions, action] });
    setFeedback('New action created.');
  };
  const setIncluded = (index: number, included: boolean) => {
    change(index, { included });
    setFeedback(included ? 'Action added to CAPA.' : 'The action has been removed from CAPA.');
  };
  return (
    <Panel
      title="CAPA & actions"
      description="Prepare the action plan alongside RCA, then submit both for one manager decision."
    >
      {editable && selectableCauses.length > 1 && (
        <Field label="Cause for CAPA">
          <select
            value={selectedCause?.id ?? ''}
            onChange={(event) => setSelectedCauseId(event.target.value)}
          >
            <option value="">Select an RCA cause</option>
            {selectableCauses.map((cause) => (
              <option key={cause.id} value={cause.id}>
                {cause.description} ({cause.status})
              </option>
            ))}
          </select>
        </Field>
      )}
      {editable && selectableCauses.length === 1 && (
        <p className="small muted">CAPA will address {selectedCause?.description}.</p>
      )}
      {editable && selectableCauses.length === 0 && (
        <p className="small muted">Save an RCA cause before generating CAPA.</p>
      )}
      <GenerationControls
        key={selectedCause?.id}
        c={c}
        task="capa"
        editable={editable}
        hasUnsavedChanges={hasUnsavedChanges}
        onBusyChange={onBusyChange}
        causeId={selectedCause?.id}
      />
      {editable && (
        <p className="small muted">
          Add Action includes this action in CAPA and the PDF. Delete action excludes it while
          keeping its fields here so you can add it again. Click Save CAPA to save your selections.
        </p>
      )}
      {feedback && <p role="status">{feedback}</p>}
      {editable && c.actions.every((action) => action.included === false) && (
        <p className="error">Include at least one action before sending the report.</p>
      )}
      {c.actions.map((a, i) => {
        const missing = editable && a.included !== false ? missingCapaFields(a, c.causes) : [];
        return (
          <div className="editor-card" key={a.id}>
            <div className="panel-heading">
              <h3>Action {i + 1}</h3>
              {editable && (
                <div className="button-row">
                  <button
                    type="button"
                    className="button"
                    aria-label={
                      a.included !== false ? `Action Added ${i + 1}` : `Add Action ${i + 1}`
                    }
                    disabled={a.included !== false}
                    onClick={() => setIncluded(i, true)}
                  >
                    {a.included !== false ? 'Action Added' : 'Add Action'}
                  </button>
                  <button
                    type="button"
                    className="text-link danger"
                    aria-label={`Delete action ${i + 1}`}
                    disabled={a.included === false}
                    onClick={() => setIncluded(i, false)}
                  >
                    Delete action
                  </button>
                </div>
              )}
            </div>
            <p className="small muted">
              {a.included === false
                ? 'The action has been removed from CAPA. Its details are retained and it will not appear in the PDF.'
                : 'Included in CAPA and the PDF.'}
            </p>
            {missing.length > 0 && (
              <p className="error">To send this action, complete {missing.join(', ')}.</p>
            )}
            <div className="form-grid two">
              <Field label="Corrective / preventive action" className="full">
                <textarea
                  disabled={!editable}
                  value={a.description}
                  onChange={(e) => change(i, { description: e.target.value })}
                />
              </Field>
              <Field label="Linked cause">
                <select
                  disabled={!editable}
                  value={a.causeId}
                  onChange={(e) => change(i, { causeId: e.target.value })}
                >
                  <option value="">Select a cause</option>
                  {c.causes.map((x, j) => (
                    <option value={x.id} key={x.id} disabled={x.status === 'Eliminated'}>
                      Cause {j + 1}: {x.description.slice(0, 70)}
                      {x.status === 'Eliminated' ? ' (eliminated)' : ''}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Responsible owner">
                <input
                  disabled={!editable}
                  value={a.owner}
                  onChange={(e) => change(i, { owner: e.target.value })}
                />
              </Field>
              <Field label="Target date">
                <input
                  type="date"
                  disabled={!editable}
                  value={a.due}
                  onChange={(e) => change(i, { due: e.target.value })}
                />
              </Field>
            </div>
          </div>
        );
      })}
      {editable && (
        <button type="button" className="button" onClick={addAction}>
          Create new action
        </button>
      )}
      <Field label="Preventive actions / horizontal deployment">
        <textarea
          disabled={!editable}
          value={c.preventive}
          onChange={(e) => update({ ...c, preventive: e.target.value })}
        />
      </Field>
      <Field label="Effectiveness criteria of corrective action (optional)">
        <textarea
          disabled={!editable}
          value={c.effectiveness}
          onChange={(e) => update({ ...c, effectiveness: e.target.value })}
          placeholder="Define what will be verified across three supplies."
        />
      </Field>
    </Panel>
  );
}
