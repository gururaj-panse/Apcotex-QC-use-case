import { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  ClipboardList,
  Mail,
  Microscope,
  CheckSquare,
  MessageSquare,
  BarChart3,
  Settings,
  Menu,
  Search,
  X,
  ShieldCheck,
  CircleHelp,
  ListChecks,
} from 'lucide-react';
import { useWorkspace } from './WorkspaceProvider';
import { useAuth } from '../features/auth/AuthProvider';
import { navigationPermissions } from '../features/auth/routes';

const navigation = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/complaints', label: 'Complaint register', icon: ClipboardList },
  { to: '/communications', label: 'Customer communications', icon: Mail },
  { to: '/investigations', label: 'Investigations', icon: Microscope },
  { to: '/approvals', label: 'Approvals', icon: CheckSquare },
  { to: '/chat', label: 'Chat with Data', icon: MessageSquare },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/reports', label: 'Reports', icon: BarChart3 },
  { to: '/jobs', label: 'Ingestion & indexing jobs', icon: ListChecks },
];
export function AppLayout() {
  const { role, data } = useWorkspace();
  const { user, can, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const navigate = useNavigate();
  const pending = data.complaints.filter((c) => c.status === 'Awaiting approval').length;
  return (
    <div className="app-shell">
      {open && (
        <button
          className="sidebar-backdrop"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}
      <aside className={`sidebar ${open ? 'is-open' : ''}`}>
        <NavLink to="/" className="brand" onClick={() => setOpen(false)}>
          <img src="/apcotex-logo.png" alt="Apcotex — Bonds Beyond Chemistry" />
        </NavLink>
        <div className="workspace-label">QUALITY WORKSPACE</div>
        <nav aria-label="Main navigation">
          {navigation
            .filter((n) => can(navigationPermissions[n.to]))
            .map(({ to, label, icon: Icon }) => (
              <NavLink key={to} to={to} end={to === '/'} onClick={() => setOpen(false)}>
                <Icon size={19} />
                <span>{label}</span>
                {to === '/approvals' && pending > 0 && <span className="nav-count">{pending}</span>}
              </NavLink>
            ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="governance">
            <ShieldCheck size={20} />
            <div>
              <strong>AI assisted. Human governed.</strong>
              <span>Evidence before conclusions.</span>
            </div>
          </div>
          {can('settings') && (
            <NavLink to="/settings" onClick={() => setOpen(false)}>
              <Settings size={19} />
              Admin settings
            </NavLink>
          )}
          <div className="sidebar-credit">
            Powered by <strong>S3K Technologies</strong>
          </div>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <button
            className="icon-button mobile-menu"
            aria-label="Open navigation"
            onClick={() => setOpen(true)}
          >
            <Menu />
          </button>
          {can('complaints') && (
            <form
              className="global-search"
              onSubmit={(e) => {
                e.preventDefault();
                navigate(`/complaints?q=${encodeURIComponent(search)}`);
              }}
            >
              <Search size={18} />
              <input
                aria-label="Search complaints"
                placeholder="Search complaints, customers, batches…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </form>
          )}
          <span className="environment">Connected workspace</span>
          <div className="persona">
            <span className="avatar">
              {role === 'Admin' ? 'AD' : role === 'Quality Manager' ? 'QM' : 'QO'}
            </span>
            <span>
              {user?.username} · {role}
            </span>
            <button
              className="button compact"
              onClick={() =>
                void logout().catch(() => window.alert('Logout failed. Please retry.'))
              }
            >
              Log out
            </button>
          </div>
        </header>
        <div className="demo-strip">
          <CircleHelp size={15} />
          <span>
            Connected workspace · Cases, source files and investigation history are stored on the
            backend.
          </span>
          <X size={14} className="decorative-x" />
        </div>
        <main className="page-content" id="main-content">
          <Outlet />
        </main>
        <footer className="app-footer">
          Apcotex Complaint Intelligence<span>Customer feedback requirement: TBD</span>
        </footer>
      </div>
    </div>
  );
}
