import { useEffect } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { useWorkspace } from '../../app/WorkspaceProvider';

export function ApprovalsLayout() {
  const { reload } = useWorkspace();
  const { pathname } = useLocation();

  useEffect(() => {
    let refreshing = false;
    async function refresh() {
      if (refreshing || document.visibilityState === 'hidden') return;
      refreshing = true;
      try {
        await reload();
      } catch {
        // Keep the current view available and retry on the next refresh.
      } finally {
        refreshing = false;
      }
    }
    void refresh();
    const timer = window.setInterval(refresh, 30_000);
    window.addEventListener('focus', refresh);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', refresh);
    };
  }, [pathname, reload]);

  return <Outlet />;
}
