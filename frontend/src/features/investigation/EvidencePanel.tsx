import { useState } from 'react';
import type { Complaint } from '../../domain/types';
import { Badge, Field, Panel, UploadBox } from '../../components/ui';
import { downloadFile, storeFile } from '../../services/files';
import { uid } from '../../lib/format';
export function EvidencePanel({
  c,
  update,
  attachWorkbook,
  removeWorkbook,
  resetEvidence,
  editable,
  onBusyChange,
}: {
  c: Complaint;
  update: (c: Complaint) => void;
  attachWorkbook: (workbook: Complaint['evidence'][number]) => Promise<void>;
  removeWorkbook: (id: string) => Promise<void>;
  resetEvidence: () => Promise<void>;
  editable: boolean;
  onBusyChange?: (busy: boolean) => void;
}) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [removing, setRemoving] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);
  async function reset() {
    setBusy(true);
    onBusyChange?.(true);
    setError('');
    try {
      await resetEvidence();
      setConfirmReset(false);
      setRemoving(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      onBusyChange?.(false);
    }
  }
  async function remove(id: string) {
    setBusy(true);
    onBusyChange?.(true);
    setError('');
    try {
      await removeWorkbook(id);
      setRemoving(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      onBusyChange?.(false);
    }
  }
  async function upload(files: File[]) {
    const [file] = files;
    if (!file) return;
    onBusyChange?.(true);
    setBusy(true);
    setError('');
    try {
      if (!/\.xlsx?$/i.test(file.name)) throw new Error('Choose a complaint Excel workbook.');
      if (file.size > 20 * 1024 * 1024) throw new Error('Maximum file size is 20 MB.');
      const id = uid();
      await storeFile(id, file, c.site);
      await attachWorkbook({
        id,
        name: file.name,
        size: file.size,
        finding: '',
        kind: 'Customer claim',
        reviewed: false,
      });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      onBusyChange?.(false);
    }
  }
  return (
    <Panel
      title="Complaint workbook"
      description="Upload the complete Excel workbook to start the comparison."
    >
      {editable && (
        <div className="evidence-upload-controls">
          <UploadBox
            accept=".xlsx,.xls"
            title={busy ? 'Uploading workbook…' : 'Choose complaint workbook'}
            onFiles={upload}
            disabled={busy}
            description="Excel workbook · up to 20 MB"
          />
          <button
            type="button"
            className="button"
            disabled={busy || !c.evidence.length}
            onClick={() => setConfirmReset(true)}
          >
            Reset evidence
          </button>
        </div>
      )}
      {editable && confirmReset && (
        <div role="group" aria-label="Reset evidence confirmation">
          <p>
            Clear all uploaded evidence, additional information and review selections from this
            complaint?
          </p>
          <button type="button" className="button" disabled={busy} onClick={() => void reset()}>
            {busy ? 'Resetting…' : 'Confirm reset'}
          </button>
          <button
            type="button"
            className="button"
            disabled={busy}
            onClick={() => setConfirmReset(false)}
          >
            Cancel
          </button>
        </div>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {c.evidence.map((e, i) => (
        <div className="editor-card" key={e.id}>
          <div className="panel-heading">
            <strong>{e.name}</strong>
            <Badge tone={e.reviewed ? 'teal' : 'amber'}>
              {e.reviewed ? 'Reviewed' : 'Pending review'}
            </Badge>
          </div>
          <span className="muted small">Evidence ID: {e.id}</span>
          <Field label="Additional information">
            <textarea
              disabled={!editable || busy}
              value={e.finding}
              onChange={(event) =>
                update({
                  ...c,
                  evidence: c.evidence.map((x, j) =>
                    i === j ? { ...x, finding: event.target.value, reviewed: false } : x,
                  ),
                })
              }
            />
          </Field>
          <label className="check-field">
            <input
              type="checkbox"
              disabled={!editable || busy}
              checked={e.reviewed}
              onChange={(event) =>
                update({
                  ...c,
                  evidence: c.evidence.map((x, j) =>
                    i === j
                      ? {
                          ...x,
                          kind: 'Calculated finding',
                          reviewed: event.target.checked,
                        }
                      : x,
                  ),
                })
              }
            />
            QC comparison reviewed
          </label>
          <button
            type="button"
            className="button compact"
            onClick={async () => {
              try {
                await downloadFile(e.id, e.name);
              } catch (err) {
                setError((err as Error).message);
              }
            }}
          >
            Download original
          </button>
          {editable &&
            (removing === e.id ? (
              <div role="group" aria-label={`Remove ${e.name}`}>
                <p>Remove this file and its current comparisons from this complaint?</p>
                <button
                  type="button"
                  className="button compact"
                  disabled={busy}
                  onClick={() => void remove(e.id)}
                >
                  {busy ? 'Removing…' : 'Confirm removal'}
                </button>
                <button
                  type="button"
                  className="button compact"
                  disabled={busy}
                  onClick={() => setRemoving(null)}
                >
                  Cancel
                </button>
              </div>
            ) : (
              <button
                type="button"
                className="button compact"
                disabled={busy}
                onClick={() => setRemoving(e.id)}
              >
                Remove file
              </button>
            ))}
        </div>
      ))}
    </Panel>
  );
}
