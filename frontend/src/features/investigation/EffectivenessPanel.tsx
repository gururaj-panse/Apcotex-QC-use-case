import { useState } from 'react';
import type { Action, Complaint, FileRecord, Supply } from '../../domain/types';
import { Field, Panel, Badge, UploadBox } from '../../components/ui';
import { closureErrors, isApproved } from '../../domain/workflow';
import { downloadFile, storeFile } from '../../services/files';
import { uid } from '../../lib/format';
export function EffectivenessPanel({
  c,
  update,
  editable,
  onBusyChange,
}: {
  c: Complaint;
  update: (c: Complaint) => void;
  editable: boolean;
  onBusyChange?: (busy: boolean) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const changeAction = (id: string, patch: Partial<Action>) =>
    update({ ...c, actions: c.actions.map((a) => (a.id === id ? { ...a, ...patch } : a)) });
  const changeSupply = (index: number, patch: Partial<Supply>) =>
    update({ ...c, supplies: c.supplies.map((s, i) => (i === index ? { ...s, ...patch } : s)) });
  async function uploadFiles(files: File[], onUploaded: (files: FileRecord[]) => void) {
    if (!editable || busy || !files.length) return;
    setError('');
    if (files.some((file) => file.size > 20 * 1024 * 1024)) {
      setError('Maximum file size is 20 MB.');
      return;
    }
    setBusy(true);
    onBusyChange?.(true);
    const additions: FileRecord[] = [];
    try {
      for (const file of files) {
        const id = uid();
        await storeFile(id, file, c.site);
        additions.push({ id, name: file.name, size: file.size });
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      if (additions.length) {
        onUploaded(additions);
      }
      setBusy(false);
      onBusyChange?.(false);
    }
  }
  const errors = closureErrors(c);
  return (
    <>
      <Panel
        title="Implementation verification"
        description="Record completion evidence for each corrective action, attach supporting files, and mark the action verified when ready."
      >
        {editable && !isApproved(c) && (
          <div className="callout">
            You can submit the report before plant verification and record the results here when
            they are available.
          </div>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {busy && <p role="status">Uploading evidence...</p>}
        {c.actions
          .filter((a) => a.included !== false)
          .map((a) => (
            <div className="editor-card" key={a.id}>
              <h3>{a.description}</h3>
              <p className="muted">Responsible: {a.owner}</p>
              <Field label="Implementation / verification evidence">
                <textarea
                  disabled={!editable || busy}
                  value={a.proof}
                  placeholder="Describe what was completed and how it was checked, or attach supporting evidence below."
                  onChange={(e) =>
                    update({
                      ...c,
                      actions: c.actions.map((x) =>
                        a.id === x.id ? { ...x, proof: e.target.value, verified: false } : x,
                      ),
                    })
                  }
                />
              </Field>
              {editable && (
                <UploadBox
                  accept=""
                  multiple
                  title="Upload implementation evidence"
                  description="Photographs, PDFs and other supporting files; up to 20 MB per file. Click Save effectiveness to save the attachments."
                  disabled={busy}
                  onFiles={(files) =>
                    void uploadFiles(files, (additions) =>
                      changeAction(a.id, {
                        implementationFiles: [...(a.implementationFiles ?? []), ...additions],
                        verified: false,
                      }),
                    )
                  }
                />
              )}
              {(a.implementationFiles ?? []).map((file) => (
                <div className="file-actions" key={file.id}>
                  <span>{file.name}</span>
                  <button
                    type="button"
                    className="button compact"
                    disabled={busy}
                    onClick={async () => {
                      try {
                        await downloadFile(file.id, file.name);
                      } catch (err) {
                        setError((err as Error).message);
                      }
                    }}
                  >
                    Download evidence
                  </button>
                  {editable && (
                    <button
                      type="button"
                      className="text-link danger"
                      disabled={busy}
                      onClick={() =>
                        changeAction(a.id, {
                          implementationFiles: a.implementationFiles?.filter(
                            (f) => f.id !== file.id,
                          ),
                          verified: false,
                        })
                      }
                    >
                      Remove attachment
                    </button>
                  )}
                </div>
              ))}
              <label className="check-field">
                <input
                  type="checkbox"
                  disabled={
                    !editable || busy || (!a.proof.trim() && !a.implementationFiles?.length)
                  }
                  checked={a.verified}
                  onChange={(e) =>
                    update({
                      ...c,
                      actions: c.actions.map((x) =>
                        a.id === x.id ? { ...x, verified: e.target.checked } : x,
                      ),
                    })
                  }
                />
                Action implemented and verified
              </label>
            </div>
          ))}
      </Panel>
      <Panel
        title="Three-supply effectiveness verification"
        description="All three supplies must be satisfactory and include references and verification evidence."
      >
        {editable ? (
          <Field label="Effectiveness criteria (optional)">
            <textarea
              disabled={busy}
              value={c.effectiveness}
              onChange={(event) => update({ ...c, effectiveness: event.target.value })}
            />
          </Field>
        ) : (
          <p>{c.effectiveness || 'Effectiveness criteria have not been defined.'}</p>
        )}
        <p className="small muted">
          Enter each supply reference and your observations, select the verification result, then
          attach photographs, PDFs or other evidence. Click Save effectiveness to save your entries.
          Manager approval is still required before closure.
        </p>
        {c.supplies.map((s, i) => (
          <div className="editor-card" key={i}>
            <h3>Supply {i + 1}</h3>
            <div className="form-grid two">
              <Field label="Supply / dispatch reference">
                <input
                  disabled={!editable || busy}
                  value={s.reference}
                  onChange={(e) =>
                    update({
                      ...c,
                      supplies: c.supplies.map((x, j) =>
                        i === j ? { ...x, reference: e.target.value } : x,
                      ),
                    })
                  }
                />
              </Field>
              <Field label="Verification result">
                <select
                  disabled={!editable || busy}
                  value={s.result}
                  onChange={(e) =>
                    update({
                      ...c,
                      supplies: c.supplies.map((x, j) =>
                        i === j ? { ...x, result: e.target.value as Supply['result'] } : x,
                      ),
                    })
                  }
                >
                  <option>Pending</option>
                  <option>Satisfactory</option>
                  <option>Unsatisfactory</option>
                </select>
              </Field>
              <Field label="Verification evidence / observations" className="full">
                <textarea
                  disabled={!editable || busy}
                  value={s.evidence}
                  placeholder="Record the checks, measured results and observations, or attach supporting files below."
                  onChange={(e) =>
                    update({
                      ...c,
                      supplies: c.supplies.map((x, j) =>
                        i === j ? { ...x, evidence: e.target.value } : x,
                      ),
                    })
                  }
                />
              </Field>
            </div>
            {editable && (
              <UploadBox
                accept=""
                multiple
                title={`Upload verification evidence for Supply ${i + 1}`}
                description={
                  s.result === 'Pending'
                    ? 'Select Satisfactory or Unsatisfactory after checking the supply to attach evidence.'
                    : 'Photographs, PDFs and other supporting files; up to 20 MB per file.'
                }
                disabled={busy || s.result === 'Pending'}
                onFiles={(files) =>
                  void uploadFiles(files, (additions) =>
                    changeSupply(i, {
                      evidenceFiles: [...(s.evidenceFiles ?? []), ...additions],
                    }),
                  )
                }
              />
            )}
            {(s.evidenceFiles ?? []).map((file) => (
              <div className="file-actions" key={file.id}>
                <span>{file.name}</span>
                <button
                  type="button"
                  className="button compact"
                  disabled={busy}
                  onClick={async () => {
                    try {
                      await downloadFile(file.id, file.name);
                    } catch (err) {
                      setError((err as Error).message);
                    }
                  }}
                >
                  Download evidence
                </button>
                {editable && (
                  <button
                    type="button"
                    className="text-link danger"
                    disabled={busy}
                    onClick={() =>
                      changeSupply(i, {
                        evidenceFiles: s.evidenceFiles?.filter((f) => f.id !== file.id),
                      })
                    }
                  >
                    Remove attachment
                  </button>
                )}
              </div>
            ))}
          </div>
        ))}
        <Field label="Customer feedback (optional; requirement TBD)">
          <textarea
            disabled={!editable || busy}
            value={c.feedback}
            onChange={(e) => update({ ...c, feedback: e.target.value })}
          />
        </Field>
        <Badge tone={errors.length ? 'amber' : 'teal'}>
          {errors.length ? 'Closure requirements pending' : 'Ready for manager closure review'}
        </Badge>
        {errors.length > 0 && (
          <ul className="validation-list">
            {errors.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        )}
      </Panel>
    </>
  );
}
