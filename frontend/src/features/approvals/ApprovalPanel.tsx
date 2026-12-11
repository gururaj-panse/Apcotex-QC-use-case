import { useAuth } from '../auth/AuthProvider';
import { useState } from 'react';
import { CheckCircle2, RotateCcw } from 'lucide-react';
import type { Complaint } from '../../domain/types';
import { Badge, Field, Panel } from '../../components/ui';
import { closureErrors, isApproved, submissionErrors } from '../../domain/workflow';
import { dateLabel } from '../../lib/format';
import { SubmitForApproval } from './SubmitForApproval';

export function ApprovalPanel({
  c,
  update,
}: {
  c: Complaint;
  update: (c: Complaint, event?: string) => void;
}) {
  const { can } = useAuth();
  const [comment, setComment] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState('');
  const missing = submissionErrors(c);
  const closure = closureErrors(c);
  function approve() {
    if (!confirmed) {
      setError('Confirm review of both RCA and CAPA.');
      return;
    }
    if (missing.length) {
      setError(missing.join(' '));
      return;
    }
    update(
      {
        ...c,
        status: 'Approved',
        approvedAt: new Date().toISOString(),
        approvedRevision: c.revision,
        reviewComment: '',
      },
      `Combined RCA/CAPA revision ${c.revision} approved. Historical eligibility established; effectiveness pending.`,
    );
  }
  return (
    <>
      <Panel
        title={can('approve') ? 'Combined RCA & CAPA review' : 'Submit RCA & CAPA'}
        description={`One manager decision covers the complete package · Revision ${c.revision}`}
      >
        <div className="review-summary">
          <div>
            <span>RCA causes</span>
            <strong>{c.causes.length}</strong>
          </div>
          <div>
            <span>Validated causes</span>
            <strong>{c.causes.filter((x) => x.status === 'Validated').length}</strong>
          </div>
          <div>
            <span>CAPA actions</span>
            <strong>{c.actions.filter((a) => a.included !== false).length}</strong>
          </div>
        </div>
        {c.reviewComment && (
          <div className="callout warning">
            <strong>Manager comments</strong>
            <p>{c.reviewComment}</p>
          </div>
        )}
        {isApproved(c) && (
          <div className="callout success">
            <strong>
              Revision {c.approvedRevision} approved on {dateLabel(c.approvedAt!)}
            </strong>
            <p>
              Eligible for future historical retrieval. Effectiveness status remains separate; no
              RAG pipeline runs in this frontend.
            </p>
          </div>
        )}
        {missing.length > 0 && !isApproved(c) && (
          <div className="callout">
            <strong>Before submission</strong>
            <ul>
              {missing.map((x) => (
                <li key={x}>{x}</li>
              ))}
            </ul>
            <span className="small">
              These are proposed prototype checks; final business validation rules will be reviewed
              later.
            </span>
          </div>
        )}
        {can('investigations') && ['Investigation', 'Returned'].includes(c.status) && (
          <SubmitForApproval c={c} />
        )}
        {can('approve') && c.status === 'Awaiting approval' && (
          <>
            <label className="check-field">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => setConfirmed(e.target.checked)}
              />
              I reviewed the RCA findings, supporting evidence, and CAPA plan.
            </label>
            <Field label="Review comments (required when returning)">
              <textarea value={comment} onChange={(e) => setComment(e.target.value)} />
            </Field>
            <div className="button-row">
              <button className="button primary" onClick={approve}>
                <CheckCircle2 size={17} />
                Approve RCA & CAPA
              </button>
              <button
                className="button"
                onClick={() => {
                  if (!comment.trim()) {
                    setError('Add comments explaining the correction required.');
                    return;
                  }
                  update(
                    { ...c, status: 'Returned', reviewComment: comment },
                    `Package returned: ${comment}`,
                  );
                }}
              >
                <RotateCcw size={17} />
                Return for correction
              </button>
            </div>
          </>
        )}
        {can('investigations') && c.status === 'Approved' && (
          <div className="callout">
            To revise approved RCA/CAPA content, start a new revision. This removes current
            eligibility and requires combined manager approval again.
            <div>
              <button
                className="button compact"
                onClick={() =>
                  update(
                    {
                      ...c,
                      status: 'Investigation',
                      revision: c.revision + 1,
                      approvedAt: undefined,
                      approvedRevision: undefined,
                      summaryReviewed: false,
                      actions: c.actions.map((a) => ({ ...a, verified: false, proof: '' })),
                      supplies: c.supplies.map(() => ({
                        reference: '',
                        result: 'Pending',
                        evidence: '',
                      })),
                      feedback: '',
                    },
                    'New revision started; previous approval retained in activity history. Implementation and supply verification must be recorded again.',
                  )
                }
              >
                Start a new revision
              </button>
            </div>
          </div>
        )}
        {c.status === 'Awaiting approval' && !can('approvals') && (
          <p className="muted">
            You can record plant verification in Effectiveness while the Quality Manager reviews the
            submitted RCA and CAPA.
          </p>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </Panel>
      {can('approve') && (
        <Panel
          title="Manager closure"
          description="Closure follows verified CAPA implementation and three satisfactory supplies."
        >
          <Badge tone={closure.length ? 'amber' : 'teal'}>
            {c.status === 'Closed'
              ? 'Closed'
              : closure.length
                ? 'Verification pending'
                : 'Ready for closure'}
          </Badge>
          <p className="muted">
            Customer feedback requirement remains TBD and does not block closure.
          </p>
          {can('approve') && c.status === 'Approved' && (
            <>
              <button
                className="button primary"
                disabled={closure.length > 0}
                onClick={() =>
                  update(
                    { ...c, status: 'Closed', closedAt: new Date().toISOString() },
                    'Complaint closed by Quality Manager after effectiveness verification.',
                  )
                }
              >
                Close complaint
              </button>
              {closure.length > 0 && (
                <ul className="validation-list">
                  {closure.map((x) => (
                    <li key={x}>{x}</li>
                  ))}
                </ul>
              )}
            </>
          )}
        </Panel>
      )}
    </>
  );
}
