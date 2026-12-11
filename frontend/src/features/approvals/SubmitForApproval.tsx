import { useState } from 'react';
import { Send } from 'lucide-react';
import type { Complaint } from '../../domain/types';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { canEdit, submissionErrors } from '../../domain/workflow';

export function SubmitForApproval({
  c,
  showSubmissionDetails = false,
}: {
  c: Complaint;
  showSubmissionDetails?: boolean;
}) {
  const { role, saveComplaint, notify } = useWorkspace();
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const canSubmit = canEdit(role, c);
  const missing = canSubmit ? submissionErrors(c) : [];

  async function submit() {
    setSending(true);
    setError('');
    try {
      await saveComplaint({ ...c, status: 'Awaiting approval', reviewComment: '' }, undefined, {
        optimistic: false,
      });
      notify('Complaint and RCA/CAPA report sent to the QC Manager’s approval queue.');
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSending(false);
    }
  }

  return (
    <div>
      <button
        type="button"
        className="button primary"
        disabled={!canSubmit || sending || missing.length > 0}
        onClick={() => void submit()}
      >
        <Send size={17} />
        {showSubmissionDetails
          ? 'Send to QC Manager'
          : sending
            ? 'Sending…'
            : 'Submit RCA & CAPA for approval'}
      </button>
      {showSubmissionDetails && sending && <p role="status">Sending to QC Manager…</p>}
      {showSubmissionDetails && missing.length > 0 && (
        <ul className="validation-list">
          {missing.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
