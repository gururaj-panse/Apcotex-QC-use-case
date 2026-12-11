import { useAuth } from '../auth/AuthProvider';
import { UserManagement } from '../auth/UserManagement';
import { useState } from 'react';
import { Settings, ShieldCheck, Mail } from 'lucide-react';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { Badge, Field, PageHeader, Panel } from '../../components/ui';
export function SettingsPage() {
  const { can } = useAuth();
  const { data, commit, notify } = useWorkspace();
  const [provider, setProvider] = useState(data.settings.provider);
  const [model, setModel] = useState(data.settings.model);
  return (
    <>
      <PageHeader
        title="Admin settings"
        description="Configure the quality workspace and prepare the next integration phase."
      />
      {!can('settings') ? (
        <Panel title="Administrator access">
          <Settings size={28} />
          <p>Administrator permission is required to manage platform configuration.</p>
        </Panel>
      ) : (
        <>
          <UserManagement />
          <Panel
            title="LLM configuration"
            description="Model execution uses the backend OpenAI integration. Configure the API key in the backend environment."
            actions={<Badge tone="amber">Backend configuration</Badge>}
          >
            <div className="form-grid two">
              <Field label="Provider">
                <select value={provider} onChange={(e) => setProvider(e.target.value)}>
                  {['OpenAI'].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </Field>
              <Field label="Approved model / deployment ID">
                <input
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  placeholder="Defined by your backend administrator"
                />
              </Field>
            </div>
            <button
              className="button primary"
              onClick={async () => {
                try {
                  await commit({ ...data, settings: { provider, model } });
                  notify('Backend model configuration saved.');
                } catch (e) {
                  notify((e as Error).message);
                }
              }}
            >
              Save configuration
            </button>
          </Panel>
          <div className="dashboard-grid">
            <Panel title="Customer email delivery" actions={<Mail size={21} />}>
              <Badge tone="neutral">Backend integration pending</Badge>
              <p>
                Sending customer emails is disabled for every role under the current permission
                matrix.
              </p>
            </Panel>
            <Panel title="Historical knowledge eligibility" actions={<ShieldCheck size={21} />}>
              <Badge tone="teal">Combined manager approval</Badge>
              <p>
                Approved packages are marked eligible. Effectiveness pending and closed cases remain
                distinguishable. Approval automatically queues vector indexing; reopened cases are
                excluded immediately.
              </p>
            </Panel>
          </div>
          <Panel title="Personas & governance">
            <div className="detail-grid">
              <div>
                <span>Admin</span>
                <strong>Platform and settings</strong>
              </div>
              <div>
                <span>Quality Officer</span>
                <strong>Intake and investigation</strong>
              </div>
              <div>
                <span>Quality Manager</span>
                <strong>Combined approval and closure</strong>
              </div>
            </div>
            <p className="muted">
              Login, complaints, evidence, communications and decisions are persisted by the
              backend.
            </p>
          </Panel>
        </>
      )}
    </>
  );
}
