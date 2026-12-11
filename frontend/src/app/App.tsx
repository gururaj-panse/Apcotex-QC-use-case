import { BrowserRouter, Route, Routes, Link } from 'react-router-dom';
import { AuthProvider } from '../features/auth/AuthProvider';
import { ProtectedRoute } from '../features/auth/ProtectedRoute';
import { LoginPage } from '../features/auth/LoginPage';
import { WorkspaceProvider } from './WorkspaceProvider';
import { AppLayout } from './AppLayout';
import { DashboardPage } from '../features/dashboard/DashboardPage';
import { ComplaintListPage } from '../features/complaints/ComplaintListPage';
import { RegistrationPage } from '../features/complaints/RegistrationPage';
import { InvestigationPage } from '../features/investigation/InvestigationPage';
import { CommunicationsPage } from '../features/communications/CommunicationsPage';
import { ApprovalsPage } from '../features/approvals/ApprovalsPage';
import { ApprovalsLayout } from '../features/approvals/ApprovalsLayout';
import { ReportsPage } from '../features/reports/ReportsPage';
import { ChatPage } from '../features/chat/ChatPage';
import { SettingsPage } from '../features/admin/SettingsPage';
import { PipelineJobsPage } from '../features/admin/PipelineJobsPage';
export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<ProtectedRoute />}>
            <Route
              element={
                <WorkspaceProvider>
                  <AppLayout />
                </WorkspaceProvider>
              }
            >
              <Route element={<ProtectedRoute permission="overview" />}>
                <Route index element={<DashboardPage />} />
              </Route>
              <Route element={<ProtectedRoute permission="complaints" />}>
                <Route path="complaints" element={<ComplaintListPage />} />
              </Route>
              <Route element={<ProtectedRoute permission="complaints" />}>
                <Route path="complaints/new" element={<RegistrationPage />} />
              </Route>
              <Route element={<ProtectedRoute permission="investigations" />}>
                <Route path="complaints/:id/communications" element={<CommunicationsPage />} />
                <Route path="complaints/:id" element={<InvestigationPage />} />
              </Route>
              <Route element={<ProtectedRoute permission="communications" />}>
                <Route path="communications" element={<CommunicationsPage />} />
              </Route>
              <Route element={<ProtectedRoute permission="investigations" />}>
                <Route path="investigations" element={<ComplaintListPage investigations />} />
              </Route>
              <Route element={<ProtectedRoute permission="approvals" />}>
                <Route path="approvals" element={<ApprovalsLayout />}>
                  <Route index element={<ApprovalsPage />} />
                  <Route path=":id" element={<InvestigationPage reviewOnly />} />
                </Route>
              </Route>
              <Route element={<ProtectedRoute permission="reports" />}>
                <Route path="reports" element={<ReportsPage />} />
              </Route>
              <Route element={<ProtectedRoute permission="analytics" />}>
                <Route path="analytics" element={<ReportsPage analytics />} />
              </Route>
              <Route element={<ProtectedRoute permission="chat" />}>
                <Route path="chat" element={<ChatPage />} />
              </Route>
              <Route element={<ProtectedRoute permission="settings" />}>
                <Route path="settings" element={<SettingsPage />} />
                <Route path="jobs" element={<PipelineJobsPage />} />
              </Route>
              <Route
                path="*"
                element={
                  <div>
                    <h1>Page not found</h1>
                    <Link to="/">Return to overview</Link>
                  </div>
                }
              />
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
