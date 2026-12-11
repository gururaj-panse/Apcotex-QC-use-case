import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { apiRequest, ApiError } from '../../services/api/client';
import type { Role } from '../../domain/types';

export interface AuthUser {
  id: string;
  username: string;
  role: Role;
  active: boolean;
  permissions: string[];
}
interface Auth {
  user: AuthUser | null;
  loading: boolean;
  error: string;
  can: (permission: string) => boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}
const Context = createContext<Auth | null>(null);
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  async function refresh() {
    try {
      const account = await apiRequest<AuthUser>('/auth/me');
      setUser(account);
      setError('');
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        setUser(null);
        // A valid anonymous response means the service has recovered from an outage.
        setError('');
      } else setError('Authentication service unavailable. Please retry.');
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    // refresh commits state only after the asynchronous session request completes.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
    const timer = setInterval(() => void refresh(), 60000);
    const expired = () => setUser(null);
    window.addEventListener('auth-expired', expired);
    window.addEventListener('focus', refresh);
    return () => {
      clearInterval(timer);
      window.removeEventListener('auth-expired', expired);
      window.removeEventListener('focus', refresh);
    };
  }, []);
  async function login(username: string, password: string) {
    setUser(
      await apiRequest<AuthUser>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      }),
    );
    setError('');
  }
  async function logout() {
    await apiRequest('/auth/logout', { method: 'POST' });
    setUser(null);
  }
  return (
    <Context.Provider
      value={{
        user,
        loading,
        error,
        can: (p) => Boolean(user?.permissions.includes(p)),
        login,
        logout,
        refresh,
      }}
    >
      {children}
    </Context.Provider>
  );
}
export function useAuth() {
  const auth = useContext(Context);
  if (!auth) throw new Error('Auth provider required');
  return auth;
}
