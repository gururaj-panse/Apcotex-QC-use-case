import { Link, useParams } from 'react-router-dom';
import { importEmailFiles } from '../../services/emailApi';
import { useAuth } from '../auth/AuthProvider';
import { useState } from 'react';
import { Download, Mail, Paperclip, Search, ShieldCheck } from 'lucide-react';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { Badge, EmptyState, Field, PageHeader, Panel, UploadBox } from '../../components/ui';
import { visibleBody } from './emailParser';
import { associationKey, customerConversations } from './customerConversations';
import { downloadFile } from '../../services/files';
import { dateLabel } from '../../lib/format';
import type { EmailMessage } from '../../domain/types';

export function CommunicationsPage() {
  const { can } = useAuth();
  const { data, commit, reload, saveComplaint, notify } = useWorkspace();
  const { id } = useParams();
  const complaint = data.complaints.find((c) => c.id === id);
  const [selectedPlant, setPlant] = useState('');
  const [selectedCustomer, setCustomer] = useState('');
  const [selectedBatch, setBatch] = useState('');
  const plant = complaint?.site ?? selectedPlant;
  const customer = complaint?.customer ?? selectedCustomer;
  const batch = complaint?.batch || selectedBatch;
  const [query, setQuery] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const emails = complaint
    ? data.emails.filter((e) => complaint.emailIds.includes(e.id))
    : data.emails;
  const customers = customerConversations(emails, data.complaints, query);
  const canEdit = can('communications');
  async function upload(files: File[]) {
    setBusy(true);
    setMessage('');
    try {
      const result = await importEmailFiles(files, plant, {
        customer: customer.trim(),
        batch: batch.trim(),
      });
      await reload();
      const skipped = new Set<string>();
      if (complaint) {
        const ids = result.flatMap((record) => {
          const email = record.message;
          if (!email || complaint.emailIds.includes(email.id)) return [];
          if (
            (email.customer.trim() &&
              associationKey(email.customer) !== associationKey(customer)) ||
            (email.batch.trim() &&
              batch.trim() &&
              associationKey(email.batch) !== associationKey(batch))
          ) {
            skipped.add(email.id);
            return [];
          }
          return [email.id];
        });
        if (ids.length)
          await saveComplaint(
            {
              ...complaint,
              emailIds: [...new Set([...complaint.emailIds, ...ids])],
              summaryReviewed: false,
            },
            undefined,
            { optimistic: false },
          );
      }
      setMessage(
        result
          .map((r) => {
            const note =
              r.message && skipped.has(r.message.id)
                ? 'Customer or batch differs. Email was not linked to this complaint.'
                : r.reason;
            return `${r.name}: ${r.status}${note ? ` (${note})` : ''}`;
          })
          .join(' · '),
      );
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function edit(email: EmailMessage) {
    setBusy(true);
    try {
      await commit({ ...data, emails: data.emails.map((e) => (e.id === email.id ? email : e)) });
    } finally {
      setBusy(false);
    }
  }
  async function download(id: string, name: string) {
    try {
      await downloadFile(id, name);
    } catch (e) {
      notify((e as Error).message);
    }
  }
  return (
    <>
      <PageHeader
        title="Customer communications"
        description="Import customer correspondence and review its context before investigation."
      />
      {canEdit && (
        <Panel
          title="Import customer emails"
          description="Import .eml files for one customer and batch at a time. Each message keeps its original and attachments."
        >
          <Field label="Plant">
            <select
              value={plant}
              disabled={Boolean(complaint) || busy}
              onChange={(e) => setPlant(e.target.value)}
            >
              <option value="">Select plant</option>
              <option>Valia</option>
              <option>Taloja</option>
            </select>
          </Field>
          <Field label="Customer">
            <input
              value={customer}
              maxLength={500}
              disabled={Boolean(complaint) || busy}
              onChange={(e) => setCustomer(e.target.value)}
              placeholder="Enter the customer name"
            />
          </Field>
          <Field label="Batch (optional)">
            <input
              value={batch}
              maxLength={500}
              disabled={Boolean(complaint?.batch) || busy}
              onChange={(e) => setBatch(e.target.value)}
            />
          </Field>
          <UploadBox
            accept=".eml"
            multiple
            onFiles={upload}
            disabled={busy || !plant || !customer.trim()}
            title={busy ? 'Importing emails…' : 'Choose .eml files'}
            description="Headers, message body, attachments and identifiers · up to 20 MB per file"
          />
          {message && (
            <p role="status" className="callout">
              {message}
            </p>
          )}
        </Panel>
      )}
      <Panel
        title={complaint ? 'Emails linked to this complaint' : 'Conversation library by customer'}
        description="Open a customer to find messages by batch or complaint. Replies stay together within each group."
        actions={<Badge>{emails.length} messages</Badge>}
      >
        <div className="search-input">
          <Search size={17} />
          <input
            aria-label="Search communications"
            placeholder="Search customer, complaint, batch, subject or sender"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        {!customers.length && (
          <EmptyState
            title="No messages found"
            description="Import pre-complaint correspondence or change your search."
          />
        )}
        {complaint && (
          <div className="button-row">
            <Link className="button primary" to={`/complaints/${complaint.id}`}>
              Continue investigation
            </Link>
            <span className="muted small">
              Review imported message associations below before generating RCA.
            </span>
          </div>
        )}
        <div className="conversation-list">
          {customers.map((entry) => (
            <details
              className="conversation customer-conversation"
              key={entry.key}
              open={Boolean(complaint || query.trim())}
            >
              <summary>
                <span className="conversation-icon">
                  <Mail size={20} />
                </span>
                <span className="conversation-title">
                  <strong>{entry.name}</strong>
                  {!entry.key && <span>Assign a customer to these messages</span>}
                </span>
                <Badge>
                  {entry.sections.flatMap((section) => section.threads).flat().length} messages
                </Badge>
              </summary>
              <div className="customer-conversation-sections">
                {entry.sections.map((section) => (
                  <section key={section.key}>
                    <h3>
                      {section.label}
                      {section.plant && <span className="muted"> · {section.plant}</span>}
                    </h3>
                    {section.threads.map((group) => (
                      <EmailThread
                        key={group[0].id}
                        group={group}
                        disabled={!canEdit || busy}
                        save={edit}
                        download={download}
                      />
                    ))}
                  </section>
                ))}
              </div>
            </details>
          ))}
        </div>
      </Panel>
    </>
  );
}

function EmailThread({
  group,
  disabled,
  save,
  download,
}: {
  group: EmailMessage[];
  disabled: boolean;
  save: (email: EmailMessage) => Promise<void>;
  download: (id: string, name: string) => Promise<void>;
}) {
  return (
    <details className="conversation">
      <summary>
        <span className="conversation-icon">
          <Mail size={20} />
        </span>
        <span className="conversation-title">
          <strong>{group[0].subject}</strong>
          <span>
            {group.length} message{group.length > 1 ? 's' : ''}
          </span>
        </span>
        <Badge tone={group.every((e) => e.reviewed) ? 'teal' : 'amber'}>
          {group.every((e) => e.reviewed) ? 'Reviewed' : 'Needs review'}
        </Badge>
      </summary>
      {group.map((email) => {
        const body = visibleBody(email.body);
        return (
          <article className="email-message" key={email.id}>
            <div className="panel-heading">
              <h3>{email.subject}</h3>
              <span className="muted small">{dateLabel(email.date)}</span>
            </div>
            <dl className="email-metadata">
              <dt>From</dt>
              <dd>{email.from || 'Missing'}</dd>
              <dt>To / CC</dt>
              <dd>
                {email.to || 'Missing'}
                {email.cc && ` · CC: ${email.cc}`}
              </dd>
              <dt>Message-ID</dt>
              <dd>{email.messageId || 'Missing; exact-file hash used for deduplication'}</dd>
            </dl>
            <p className="email-body">{body.text}</p>
            {body.quoted && (
              <details>
                <summary>Show original body, including quoted content</summary>
                <p className="email-body">{email.body}</p>
              </details>
            )}
            <div className="file-actions">
              <button
                className="button compact"
                onClick={() => download(email.original.id, email.original.name)}
              >
                <Download size={15} />
                Original .eml
              </button>
              {email.attachments.map((a) => (
                <button
                  className="button compact"
                  key={a.id}
                  onClick={() => download(a.id, a.name)}
                >
                  <Paperclip size={14} />
                  {a.name}
                </button>
              ))}
            </div>
            <MessageAssociations
              key={JSON.stringify([
                email.customer,
                email.order,
                email.product,
                email.batch,
                email.reviewed,
              ])}
              email={email}
              disabled={disabled}
              save={save}
            />
            <p className="muted small">
              Review confirms the record and associations. Statements in this email remain
              attributed claims or responses until independently verified.
            </p>
          </article>
        );
      })}
    </details>
  );
}

function MessageAssociations({
  email,
  disabled,
  save,
}: {
  email: EmailMessage;
  disabled: boolean;
  save: (email: EmailMessage) => Promise<void>;
}) {
  const [draft, setDraft] = useState({
    customer: email.customer,
    order: email.order,
    product: email.product,
    batch: email.batch,
    reviewed: email.reviewed,
  });
  const [error, setError] = useState('');
  const changed =
    draft.customer !== email.customer ||
    draft.order !== email.order ||
    draft.product !== email.product ||
    draft.batch !== email.batch ||
    draft.reviewed !== email.reviewed;
  return (
    <form
      onSubmit={async (event) => {
        event.preventDefault();
        if (!changed || disabled) return;
        setError('');
        try {
          await save({
            ...email,
            ...draft,
            customer: draft.customer.trim(),
            batch: draft.batch.trim(),
          });
        } catch (error) {
          setError((error as Error).message);
        }
      }}
    >
      <div className="form-grid compact-grid">
        {(['customer', 'order', 'product', 'batch'] as const).map((key) => (
          <Field label={key[0].toUpperCase() + key.slice(1)} key={key}>
            <input
              disabled={disabled}
              maxLength={500}
              value={draft[key]}
              onChange={(event) =>
                setDraft({ ...draft, [key]: event.target.value, reviewed: false })
              }
            />
          </Field>
        ))}
      </div>
      <label className="check-field">
        <input
          type="checkbox"
          disabled={disabled}
          checked={draft.reviewed}
          onChange={(event) => setDraft({ ...draft, reviewed: event.target.checked })}
        />
        <ShieldCheck size={16} />I reviewed the message and its associations.
      </label>
      <button className="button compact" type="submit" disabled={disabled || !changed}>
        Save associations
      </button>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}
