import { useAuth } from '../auth/AuthProvider';
import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { Save } from 'lucide-react';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { Field, PageHeader, Panel } from '../../components/ui';
import { newComplaint } from '../../services/mock/seed';
import type { Complaint } from '../../domain/types';

export function RegistrationPage() {
  const { can } = useAuth();
  const { saveComplaint } = useWorkspace();
  const navigate = useNavigate();
  const [draft, setDraft] = useState(newComplaint);
  const [error, setError] = useState('');
  const set = (key: keyof Complaint, value: string) => setDraft((d) => ({ ...d, [key]: value }));
  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      await saveComplaint(draft, 'Complaint registered; manually confirmed field values.');
      navigate(`/complaints/${draft.id}/communications`);
    } catch (e) {
      setError((e as Error).message);
    }
  }
  if (!can('complaints'))
    return (
      <Panel title="Quality Officer access">
        <p>Sign in as a Quality Officer to register a complaint.</p>
      </Panel>
    );
  return (
    <>
      <PageHeader
        title="Register a complaint"
        description="Enter the complaint details and confirm the record before investigation."
      />
      <form onSubmit={submit}>
        <Panel
          title="Complaint details"
          description="Confirm the required fields marked * before registration."
        >
          <div className="form-grid">
            {(
              [
                ['Customer *', 'customer', 'text'],
                ['Product / material *', 'product', 'text'],
                ['Complaint received date *', 'date', 'date'],
                ['Batch / lot', 'batch', 'text'],
                ['Affected quantity (kg)', 'quantity', 'number'],
                ['Received by', 'receivedBy', 'text'],
              ] as const
            ).map(([label, key, type]) => (
              <Field label={label} key={key}>
                <input
                  type={type}
                  min={type === 'number' ? '0' : undefined}
                  step={type === 'number' ? 'any' : undefined}
                  required={label.includes('*')}
                  value={draft[key]}
                  onChange={(e) => set(key, e.target.value)}
                />
              </Field>
            ))}
            <Field label="Plant *">
              <select required value={draft.site} onChange={(e) => set('site', e.target.value)}>
                <option value="">Select plant</option>
                <option>Valia</option>
                <option>Taloja</option>
              </select>
            </Field>
            <Field label="Category">
              <select value={draft.category} onChange={(e) => set('category', e.target.value)}>
                {[
                  'Product quality',
                  'Foreign matter',
                  'Lumps / coagulation',
                  'Packaging / labeling',
                  'Application performance',
                  'Viscosity',
                  'Other',
                ].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </Field>
            <Field label="Severity">
              <select value={draft.severity} onChange={(e) => set('severity', e.target.value)}>
                {['Low', 'Medium', 'High', 'Critical'].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </Field>
            <Field label="Complaint statement *" className="full">
              <textarea
                required
                rows={4}
                value={draft.statement}
                onChange={(e) => set('statement', e.target.value)}
                placeholder="Describe what the customer reported. Keep claims distinct from verified findings."
              />
            </Field>
            <Field label="Additional information" className="full">
              <textarea
                rows={3}
                value={draft.other}
                onChange={(e) => set('other', e.target.value)}
              />
            </Field>
          </div>
        </Panel>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="form-footer">
          <button type="button" className="button" onClick={() => navigate('/complaints')}>
            Cancel
          </button>
          <button className="button primary">
            <Save size={17} />
            Register & investigate
          </button>
        </div>
      </form>
    </>
  );
}
