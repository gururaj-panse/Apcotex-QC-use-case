import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from './AuthProvider';
export function ProtectedRoute({ permission }: { permission?: string }) {
  const { user, loading, error } = useAuth();
  const location = useLocation();
  if (loading) return <p className="fatal">Checking session…</p>;
  if (error)
    return (
      <div className="fatal" role="alert">
        {error}
        <button className="button" onClick={() => window.location.reload()}>
          Retry
        </button>
      </div>
    );
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (permission && !user.permissions.includes(permission))
    return (
      <div className="fatal">
        <h1>403 — Access denied</h1>
        <p>Your role does not have permission to open this screen.</p>
        <a href="/">Return to overview</a>
      </div>
    );
  return <Outlet />;
}
