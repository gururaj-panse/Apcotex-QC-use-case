import { Link, useParams } from 'react-router-dom';
import { importEmailFiles } from '../../services/emailApi';
import { useAuth } from '../auth/AuthProvider';
import { useState } from 'react';
import { Download, Mail, Paperclip, Search, ShieldCheck } from 'lucide-react';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { Badge, EmptyState, Field, PageHeader, Panel, UploadBox } from '../../components/ui';
import { conversationGroups, visibleBody } from './emailParser';
import { downloadFile } from '../../services/files';
import { dateLabel } from '../../lib/format';
import type { EmailMessage } from '../../domain/types';

export function CommunicationsPage() {
  const { can } = useAuth();
  const { data, commit, reload, saveComplaint, notify } = useWorkspace();
  const { id } = useParams();
  const complaint = data.complaints.find((c) => c.id === id);
  const [plant, setPlant] = useState(complaint?.site ?? '');
  const [query, setQuery] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const groups = conversationGroups(
    data.emails.filter((e) =>
      [e.subject, e.customer, e.from, e.order, e.batch]
        .join(' ')
        .toLowerCase()
        .includes(query.toLowerCase()),
    ),
  );
  async function upload(files: File[]) {
    setBusy(true);
    setMessage('');
    try {
      const result = await importEmailFiles(files, plant);
      await reload();
      if (complaint) {
        const ids = result.flatMap((r) => (r.message ? [r.message.id] : []));
        await saveComplaint({
          ...complaint,
          emailIds: [...new Set([...complaint.emailIds, ...ids])],
          summaryReviewed: false,
        });
      }
      setMessage(
        result
          .map((r) => `${r.name}: ${r.status}${r.reason ? ' (' + r.reason + ')' : ''}`)
          .join(' · '),
      );
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function edit(email: EmailMessage) {
    try {
      await commit({ ...data, emails: data.emails.map((e) => (e.id === email.id ? email : e)) });
    } catch (e) {
      notify((e as Error).message);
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
      {can('communications') && (
        <Panel
          title="Import customer emails"
          description="Individual or multiple .eml files. Originals and attachments are preserved on the backend; review all associations."
        >
          <Field label="Plant">
            <select
              value={plant}
              disabled={Boolean(complaint)}
              onChange={(e) => setPlant(e.target.value)}
            >
              <option value="">Select plant</option>
              <option>Valia</option>
              <option>Taloja</option>
            </select>
          </Field>
          <UploadBox
            accept=".eml"
            multiple
            onFiles={upload}
            disabled={busy || !plant}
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
        title="Conversation library"
        description="Threads use message identifiers. Uncertain relationships remain separate for review."
        actions={<Badge>{data.emails.length} messages</Badge>}
      >
        <div className="search-input">
          <Search size={17} />
          <input
            aria-label="Search communications"
            placeholder="Search customer, subject, sender, order or batch"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        {!groups.length && (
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
          {groups.map((group) => (
            <details className="conversation" key={group[0].id}>
              <summary>
                <span className="conversation-icon">
                  <Mail size={20} />
                </span>
                <span className="conversation-title">
                  <strong>{group[0].subject}</strong>
                  <span>
                    {group[0].customer || 'Customer association needs review'} · {group.length}{' '}
                    message{group.length > 1 ? 's' : ''}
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
                      <dd>
                        {email.messageId || 'Missing; exact-file hash used for deduplication'}
                      </dd>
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
                    <div className="form-grid compact-grid">
                      {(['customer', 'order', 'product', 'batch'] as const).map((key) => (
                        <Field label={key[0].toUpperCase() + key.slice(1)} key={key}>
                          <input
                            disabled={!can('communications') || busy}
                            value={email[key]}
                            onChange={(e) =>
                              edit({ ...email, [key]: e.target.value, reviewed: false })
                            }
                          />
                        </Field>
                      ))}
                    </div>
                    <label className="check-field">
                      <input
                        type="checkbox"
                        disabled={!can('communications') || busy}
                        checked={email.reviewed}
                        onChange={(e) => edit({ ...email, reviewed: e.target.checked })}
                      />
                      <ShieldCheck size={16} />I reviewed the message and its associations.
                    </label>
                    <p className="muted small">
                      Review confirms the record and associations. Statements in this email remain
                      attributed claims or responses until independently verified.
                    </p>
                  </article>
                );
              })}
            </details>
          ))}
        </div>
      </Panel>
    </>
  );
}
