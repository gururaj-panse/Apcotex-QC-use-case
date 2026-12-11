import { useEffect, useState, type FormEvent } from 'react';
import { apiRequest } from '../../services/api/client';
import type { AuthUser } from './AuthProvider';
import { Field, Panel } from '../../components/ui';
export function UserManagement() {
  const [users, setUsers] = useState<AuthUser[]>([]);
  const [error, setError] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState('Quality Officer');
  const [resetPasswords, setResetPasswords] = useState<Record<string, string>>({});
  const load = () =>
    apiRequest<AuthUser[]>('/users')
      .then(setUsers)
      .catch(() => setError('Could not load accounts.'));
  useEffect(() => {
    void load();
  }, []);
  async function create(e: FormEvent) {
    e.preventDefault();
    try {
      await apiRequest('/users', {
        method: 'POST',
        body: JSON.stringify({ username, password, role }),
      });
      setPassword('');
      setUsername('');
      setError('');
      await load();
    } catch {
      setError(
        'Could not create account. Check for duplicate username and password length (12+ characters).',
      );
    }
  }
  async function change(user: AuthUser, nextRole: string, active: boolean) {
    try {
      await apiRequest(`/users/${user.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ role: nextRole, active }),
      });
      await load();
    } catch {
      setError('Account update denied or failed. You cannot modify your own account.');
    }
  }
  async function reset(user: AuthUser) {
    const next = resetPasswords[user.id];
    if (!next) return;
    try {
      await apiRequest(`/users/${user.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ role: user.role, active: user.active, password: next }),
      });
      setError('Password reset; existing sessions revoked.');
      setResetPasswords((p) => ({ ...p, [user.id]: '' }));
    } catch {
      setError('Password reset failed.');
    }
  }
  return (
    <Panel
      title="User accounts"
      description="Role, activation and password changes revoke the target user’s sessions."
    >
      {error && (
        <p role="status" className="callout">
          {error}
        </p>
      )}
      <form onSubmit={create}>
        <div className="form-grid">
          <Field label="New username">
            <input
              required
              maxLength={100}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </Field>
          <Field label="Initial password">
            <input
              required
              type="password"
              minLength={12}
              maxLength={256}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </Field>
          <Field label="Role">
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {['Admin', 'Quality Manager', 'Quality Officer'].map((r) => (
                <option key={r}>{r}</option>
              ))}
            </select>
          </Field>
        </div>
        <button className="button primary">Create account</button>
      </form>
      {users.map((u) => (
        <div className="editor-card" key={u.id}>
          <strong>{u.username}</strong>
          <Field label={`Role for ${u.username}`}>
            <select value={u.role} onChange={(e) => void change(u, e.target.value, u.active)}>
              {['Admin', 'Quality Manager', 'Quality Officer'].map((r) => (
                <option key={r}>{r}</option>
              ))}
            </select>
          </Field>
          <button className="button" onClick={() => void change(u, u.role, !u.active)}>
            {u.active ? 'Deactivate' : 'Activate'}
          </button>{' '}
          <Field label={`New password for ${u.username}`}>
            <input
              type="password"
              autoComplete="new-password"
              minLength={12}
              maxLength={256}
              value={resetPasswords[u.id] ?? ''}
              onChange={(e) => setResetPasswords((p) => ({ ...p, [u.id]: e.target.value }))}
            />
          </Field>
          <button
            className="button"
            disabled={(resetPasswords[u.id]?.length ?? 0) < 12}
            onClick={() => void reset(u)}
          >
            Reset password
          </button>
        </div>
      ))}
    </Panel>
  );
}
