import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import type { Complaint, Role, WorkspaceData } from '../domain/types';
import { useAuth } from '../features/auth/AuthProvider';
import {
  createComplaint,
  loadWorkspace,
  reviewComplaint,
  updateComplaint,
} from '../services/workspaceApi';
import { apiRequest } from '../services/api/client';

interface Workspace {
  data: WorkspaceData;
  role: Role;
  commit: (next: WorkspaceData) => Promise<void>;
  saveComplaint: (
    complaint: Complaint,
    event?: string,
    options?: { optimistic: boolean },
  ) => Promise<void>;
  notify: (text: string) => void;
  reload: () => Promise<void>;
  flush: () => Promise<void>;
  getVersion: (id: string) => number;
}
const Context = createContext<Workspace | null>(null);
export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const { user, can } = useAuth();
  const role = user!.role;
  const [data, setData] = useState<WorkspaceData | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const latest = useRef<WorkspaceData | null>(null);
  const versions = useRef(new Map<string, number>());
  const queue = useRef(Promise.resolve());
  const sequence = useRef(new Map<string, number>());
  const accept = useCallback((next: WorkspaceData) => {
    latest.current = next;
    setData(next);
    for (const c of next.complaints) versions.current.set(c.id, c.version ?? 1);
  }, []);
  const reload = useCallback(async () => {
    const before = latest.current;
    const next = await loadWorkspace();
    if (latest.current === before) accept(next);
  }, [accept]);
  useEffect(() => {
    let active = true;
    loadWorkspace()
      .then((next) => {
        if (active) accept(next);
      })
      .catch(() => {
        if (active)
          setError('Could not load backend records. Check the API and database, then reload.');
      });
    return () => {
      active = false;
    };
  }, [accept]);
  async function commit(next: WorkspaceData) {
    try {
      if (can('communications')) {
        for (const email of next.emails) {
          const previous = latest.current?.emails.find((e) => e.id === email.id);
          if (previous && JSON.stringify(email) !== JSON.stringify(previous))
            await apiRequest(`/communications/${email.id}`, {
              method: 'PUT',
              body: JSON.stringify(email),
            });
        }
      }
      if (can('settings'))
        await apiRequest('/settings', { method: 'PUT', body: JSON.stringify(next.settings) });
      await reload();
    } catch (e) {
      setNotice((e as Error).message);
      throw e;
    }
  }
  async function saveComplaint(
    complaint: Complaint,
    event?: string,
    options?: { optimistic: boolean },
  ) {
    void event;
    if (!can('investigations') && !can('approve')) throw new Error('Permission denied');
    const previous = latest.current?.complaints.find((c) => c.id === complaint.id);
    const n = (sequence.current.get(complaint.id) ?? 0) + 1;
    sequence.current.set(complaint.id, n);
    const optimistic = {
      ...latest.current!,
      complaints: previous
        ? latest.current!.complaints.map((c) => (c.id === complaint.id ? complaint : c))
        : [complaint, ...latest.current!.complaints],
    };
    if (options?.optimistic !== false) {
      latest.current = optimistic;
      setData(optimistic);
    }
    const operation = queue.current.then(async () => {
      let result: Complaint;
      const version = versions.current.get(complaint.id) ?? 1;
      if (!previous) result = await createComplaint(complaint);
      else if (can('approve')) {
        const action =
          complaint.status === 'Closed'
            ? 'close'
            : complaint.status === 'Returned'
              ? 'return'
              : complaint.status === 'Approved'
                ? 'approve'
                : 'reopen';
        result = await reviewComplaint(complaint.id, version, action, complaint.reviewComment);
      } else result = await updateComplaint({ ...complaint, version }, version);
      versions.current.set(result.id, result.version ?? version + 1);
      if (sequence.current.get(result.id) === n) {
        const next = {
          ...latest.current!,
          complaints: latest.current!.complaints.map((c) => (c.id === result.id ? result : c)),
        };
        latest.current = next;
        setData(next);
      }
    });
    queue.current = operation.catch(() => {});
    try {
      await operation;
    } catch (e) {
      setNotice((e as Error).message);
      if (options?.optimistic !== false)
        setError(
          'Changes could not be saved. Reload to reconcile this workspace before continuing.',
        );
      throw e;
    }
  }
  if (error)
    return (
      <main className="fatal" role="alert">
        <p>{error}</p>
        <button className="button" onClick={() => window.location.reload()}>
          Reload workspace
        </button>
      </main>
    );
  if (!data) return <p className="fatal">Loading database records…</p>;
  return (
    <Context.Provider
      value={{
        data,
        role,
        commit,
        saveComplaint,
        notify: setNotice,
        reload,
        flush: () => queue.current,
        getVersion: (id) => versions.current.get(id) ?? 1,
      }}
    >
      {children}
      {notice && (
        <div className="toast" role="status">
          <span>{notice}</span>
          <button aria-label="Dismiss notification" onClick={() => setNotice('')}>
            ×
          </button>
        </div>
      )}
    </Context.Provider>
  );
}
export function useWorkspace() {
  const value = useContext(Context);
  if (!value) throw new Error('Workspace provider missing');
  return value;
}
