import { useState } from 'react';
import { Copy } from 'lucide-react';

interface DemoAccount {
  role: string;
  username: string;
  password: string;
}

function localAccounts(): DemoAccount[] {
  if (!import.meta.env.DEV) return [];
  try {
    const accounts: unknown = JSON.parse(import.meta.env.VITE_LOCAL_DEMO_ACCOUNTS || '[]');
    return Array.isArray(accounts)
      ? accounts.filter(
          (a): a is DemoAccount =>
            a &&
            typeof a.role === 'string' &&
            typeof a.username === 'string' &&
            typeof a.password === 'string',
        )
      : [];
  } catch {
    return [];
  }
}

export function DemoAccessPanel() {
  const [accounts] = useState(localAccounts);
  const [notice, setNotice] = useState('');
  if (!accounts.length) return null;
  async function copy(value: string, label: string) {
    try {
      await navigator.clipboard.writeText(value);
      setNotice(`${label} copied.`);
    } catch {
      setNotice('Copy unavailable. Select and copy the displayed text.');
    }
  }
  return (
    <section className="demo-access" aria-label="Local demo accounts">
      <h2>Demo accounts</h2>
      <p className="muted small">Copy credentials to try each role. Local development only.</p>
      {accounts.map((account) => (
        <div className="demo-account" key={account.username}>
          <h3>{account.role}</h3>
          {(['username', 'password'] as const).map((field) => (
            <div className="demo-credential" key={field}>
              <span>{field === 'username' ? 'Username' : 'Password'}</span>
              <code>{account[field]}</code>
              <button
                type="button"
                className="icon-button"
                aria-label={`Copy ${account.role} ${field}`}
                onClick={() => void copy(account[field], `${account.role} ${field}`)}
              >
                <Copy size={16} />
              </button>
            </div>
          ))}
        </div>
      ))}
      <p className="demo-copy-status small" role="status">
        {notice}
      </p>
    </section>
  );
}
