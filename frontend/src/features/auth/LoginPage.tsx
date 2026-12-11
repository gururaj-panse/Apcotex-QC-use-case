import { useState, type FormEvent } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from './AuthProvider';
import { Field } from '../../components/ui';
import { DemoAccessPanel } from './DemoAccessPanel';
export function LoginPage() {
  const { user, login, loading } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/" replace />;
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await login(username, password);
      setPassword('');
      navigate('/', { replace: true });
    } catch {
      setError('Sign-in failed. Check your credentials or try again later.');
      setPassword('');
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login-screen">
      <form className="login-card" onSubmit={submit}>
        <img src="/apcotex-logo.png" alt="Apcotex" />
        <h1>Complaint Intelligence</h1>
        <p className="muted">Sign in to your quality workspace</p>
        <Field label="Username">
          <input
            autoComplete="username"
            required
            maxLength={100}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
        </Field>
        <Field label="Password">
          <input
            type="password"
            autoComplete="current-password"
            required
            maxLength={256}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button className="button primary" disabled={busy || loading}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
        <DemoAccessPanel />
      </form>
    </main>
  );
}
