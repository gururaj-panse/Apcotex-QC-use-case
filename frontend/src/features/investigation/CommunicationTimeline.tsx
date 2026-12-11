import type { EmailMessage } from '../../domain/types';
import { visibleBody } from '../communications/emailParser';
import { dateLabel } from '../../lib/format';
import { Badge } from '../../components/ui';

export function CommunicationTimeline({ emails }: { emails: EmailMessage[] }) {
  if (!emails.length) return null;
  return (
    <div className="conversation-list" aria-label="Linked communication chronology">
      {[...emails]
        .sort((a, b) => Date.parse(a.date) - Date.parse(b.date))
        .map((email) => {
          const body = visibleBody(email.body);
          return (
            <details className="conversation" key={email.id}>
              <summary>
                <span className="conversation-title">
                  <strong>{email.subject}</strong>
                  <span>
                    {dateLabel(email.date)} · {email.from}
                  </span>
                </span>
                <Badge tone={email.reviewed ? 'teal' : 'amber'}>
                  {email.reviewed ? 'Context reviewed' : 'Review required'}
                </Badge>
              </summary>
              <article className="email-message">
                <p className="small">
                  To: {email.to} · CC: {email.cc || 'None'}
                </p>
                <p className="small muted">Message ID: {email.messageId || 'Unavailable'}</p>
                <p className="callout">
                  Customer claim or company response; independently verify technical statements.
                </p>
                <pre className="email-body">{body.text}</pre>
                {body.quoted && (
                  <details>
                    <summary>Full original body including quoted content</summary>
                    <pre className="email-body">{email.body}</pre>
                  </details>
                )}
              </article>
            </details>
          );
        })}
    </div>
  );
}
