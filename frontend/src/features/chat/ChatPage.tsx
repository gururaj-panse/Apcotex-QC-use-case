import { useState, type FormEvent } from 'react';
import { Send, MessageSquare } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { Badge, PageHeader, Panel } from '../../components/ui';
import { useAuth } from '../auth/AuthProvider';
import { complaintLabel } from '../../lib/format';
export function ChatPage() {
  const { can } = useAuth();
  const { data } = useWorkspace();
  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState<{ question: string; answer: string; ids: string[] }[]>(
    [],
  );
  function ask(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    const terms =
      query
        .toLowerCase()
        .match(/[a-z0-9-]+/g)
        ?.filter((t) => t.length > 3) ?? [];
    const matches = data.complaints.filter((c) =>
      terms.some((t) =>
        [c.id, c.customer, c.product, c.category, c.statement, c.status]
          .join(' ')
          .toLowerCase()
          .includes(t),
      ),
    );
    const answer = /how many|count|status|open/.test(query.toLowerCase())
      ? `The register contains ${data.complaints.length} complaints; ${data.complaints.filter((c) => c.status !== 'Closed').length} are open. ${matches.map((c) => `${complaintLabel(c)}: ${c.status}`).join('. ')}`
      : matches.length
        ? matches
            .map(
              (c) => `${complaintLabel(c)}: Customer reports — ${c.statement} Status: ${c.status}.`,
            )
            .join('\n\n')
        : 'No matching complaint records. Try a complaint ID, product, customer, or category. This local search cannot infer a root cause.';
    setMessages((m) => [...m, { question: query, answer, ids: matches.map((c) => c.id) }]);
    setQuery('');
  }
  return (
    <>
      <PageHeader
        title="Chat with Data"
        description="Find complaint records and check progress, with links back to the source."
      />
      <Panel>
        <div className="callout">
          <Badge tone="blue">Register lookup</Badge>
          <p>
            This screen searches loaded complaint records by keyword and status. Use the RCA
            workbench for historical retrieval and OpenAI generation. Results do not verify customer
            claims.
          </p>
        </div>
        <div className="chat-log">
          {!messages.length && (
            <div className="empty-state">
              <MessageSquare size={34} />
              <h2>Start with a question</h2>
              <p className="muted">Look up a complaint or explore the register.</p>
              <div className="suggestions">
                {['How many complaints are open?', 'Packaging complaints', 'Apcoflex N273E'].map(
                  (x) => (
                    <button className="button" key={x} onClick={() => setQuery(x)}>
                      {x}
                    </button>
                  ),
                )}
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i}>
              <div className="chat-question">{m.question}</div>
              <div className="chat-answer">
                <Badge>Register lookup</Badge>
                <p>{m.answer}</p>
                <div className="button-row">
                  {m.ids.map((id) => (
                    <Link
                      className="text-link"
                      to={`${can('approvals') ? '/approvals' : '/complaints'}/${id}`}
                      key={id}
                    >
                      {(() => {
                        const complaint = data.complaints.find((c) => c.id === id);
                        return complaint ? complaintLabel(complaint) : 'Complaint record';
                      })()}
                    </Link>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
        <form className="chat-composer" onSubmit={ask}>
          <input
            aria-label="Ask about complaints"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask about a customer, product, or complaint status…"
          />
          <button className="button primary" disabled={!query.trim()}>
            <Send size={16} />
            Ask
          </button>
        </form>
      </Panel>
    </>
  );
}
