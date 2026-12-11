import { Field, Panel, Badge } from '../../components/ui';
import type { Complaint } from '../../domain/types';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { dateLabel, uid } from '../../lib/format';
import { downloadFile } from '../../services/files';
import { Link } from 'react-router-dom';
import { CommunicationTimeline } from './CommunicationTimeline';
import { ComplaintDetailsEditor } from './ComplaintDetailsEditor';
import { associationKey } from '../communications/customerConversations';

export function CaseOverview({
  c,
  update,
  editable,
}: {
  c: Complaint;
  update: (c: Complaint) => void;
  editable: boolean;
}) {
  const { data, notify } = useWorkspace();
  const customer = associationKey(c.customer);
  const batch = associationKey(c.batch);
  const available = data.emails.filter(
    (e) =>
      c.emailIds.includes(e.id) ||
      (editable &&
        e.reviewed &&
        e.plant === c.site &&
        Boolean(customer) &&
        associationKey(e.customer) === customer &&
        (!batch || !associationKey(e.batch) || associationKey(e.batch) === batch)),
  );
  return (
    <>
      <Panel
        title="Complaint understanding"
        description="Customer-reported observations are claims until verified."
      >
        <div className="detail-grid">
          {[
            ['Customer', c.customer],
            ['Product', c.product],
            ['Batch / lot', c.batch],
            ['Affected quantity', `${c.quantity || 'Not provided'} kg`],
            ['Received', dateLabel(c.date)],
            ['Category', c.category],
          ].map(([k, v]) => (
            <div key={k}>
              <span>{k}</span>
              <strong>{v || 'Not provided'}</strong>
            </div>
          ))}
        </div>
        <div className="statement">
          <Badge tone="amber">Customer claim</Badge>
          <p>{c.statement}</p>
        </div>
        {c.other && <p>{c.other}</p>}
        {editable && <ComplaintDetailsEditor c={c} update={update} />}
        <Field label="Investigator observations">
          <textarea
            rows={4}
            disabled={!editable}
            value={c.notes}
            onChange={(e) => update({ ...c, notes: e.target.value })}
          />
        </Field>
        {c.files.map((f) => (
          <button
            key={f.id}
            className="button compact"
            onClick={async () => {
              try {
                await downloadFile(f.id, f.name);
              } catch (e) {
                notify((e as Error).message);
              }
            }}
          >
            {f.name}
          </button>
        ))}
      </Panel>
      <Panel
        title="Linked communications"
        description="Customer correspondence in chronological order. Statements remain claims or responses until independently verified."
        actions={
          editable && (
            <Link to="/communications" className="text-link">
              Open library
            </Link>
          )
        }
      >
        {available.length ? (
          [...available]
            .sort((a, b) => (Date.parse(a.date) || Infinity) - (Date.parse(b.date) || Infinity))
            .map((email) => (
              <label className="linked-message" key={email.id}>
                <input
                  type="checkbox"
                  disabled={!editable}
                  checked={c.emailIds.includes(email.id)}
                  onChange={(e) =>
                    update({
                      ...c,
                      emailIds: e.target.checked
                        ? [...c.emailIds, email.id]
                        : c.emailIds.filter((id) => id !== email.id),
                      summaryReviewed: false,
                    })
                  }
                />
                <span>
                  <strong>{email.subject}</strong>
                  <span className="cell-sub">
                    {email.customer || email.from} · {dateLabel(email.date)}
                    {email.batch && ` · Batch ${email.batch}`}
                  </span>
                </span>
              </label>
            ))
        ) : (
          <p className="muted">
            No reviewed emails match this customer, plant, and batch. Import or assign them in
            Customer Communications.
          </p>
        )}
        <CommunicationTimeline emails={available.filter((e) => c.emailIds.includes(e.id))} />
      </Panel>
      <Panel
        title="Information requests"
        description="Track missing evidence without assuming a cause."
      >
        {c.requests.map((r, i) => (
          <div className="request-row" key={r.id}>
            <Field label="Information required">
              <input
                disabled={!editable}
                value={r.text}
                onChange={(e) =>
                  update({
                    ...c,
                    requests: c.requests.map((x, j) =>
                      j === i ? { ...x, text: e.target.value } : x,
                    ),
                  })
                }
              />
            </Field>
            <Field label="Owner">
              <input
                disabled={!editable}
                value={r.owner}
                onChange={(e) =>
                  update({
                    ...c,
                    requests: c.requests.map((x, j) =>
                      j === i ? { ...x, owner: e.target.value } : x,
                    ),
                  })
                }
              />
            </Field>
            <Field label="Status">
              <select
                disabled={!editable}
                value={r.status}
                onChange={(e) =>
                  update({
                    ...c,
                    requests: c.requests.map((x, j) =>
                      j === i ? { ...x, status: e.target.value as typeof r.status } : x,
                    ),
                  })
                }
              >
                {['Open', 'Received', 'Verified', 'Not applicable'].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </Field>
          </div>
        ))}
        {editable && (
          <button
            className="button"
            onClick={() =>
              update({
                ...c,
                requests: [...c.requests, { id: uid(), text: '', owner: '', status: 'Open' }],
              })
            }
          >
            Add information request
          </button>
        )}
      </Panel>
      <Panel title="Summary review">
        <p>
          Confirm your understanding of the complaint here, then save the summary. Further
          investigation edits do not clear this review. Changing complaint details or linked
          communications requires a new summary review.
        </p>
        <label className="check-field">
          <input
            disabled={!editable}
            type="checkbox"
            checked={c.summaryReviewed}
            onChange={(e) => update({ ...c, summaryReviewed: e.target.checked })}
          />
          I reviewed the complaint summary and its evidence gaps.
        </label>
      </Panel>
    </>
  );
}
