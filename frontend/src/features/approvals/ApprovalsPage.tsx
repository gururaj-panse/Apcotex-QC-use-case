import { useAuth } from '../auth/AuthProvider';
import { useState } from 'react';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { PageHeader, Panel } from '../../components/ui';
import { ComplaintTable } from '../complaints/ComplaintTable';
import { HistoricalReview } from './HistoricalReview';
export function ApprovalsPage() {
  const { can } = useAuth();
  const { data } = useWorkspace();
  const [view, setView] = useState('Awaiting approval');
  return (
    <>
      <PageHeader
        eyebrow="QUALITY GOVERNANCE"
        title="Approvals"
        description="One review of the RCA and CAPA. Clear decisions, accountable actions."
      />
      {can('approve') && <HistoricalReview />}
      {!can('approvals') && (
        <div className="callout">
          Review queue preview. Quality Manager permission is required to approve, return, or close
          a complaint.
        </div>
      )}
      <Panel>
        <div className="segmented">
          {['Awaiting approval', 'Approved', 'Returned', 'Closed'].map((x) => (
            <button key={x} className={view === x ? 'active' : ''} onClick={() => setView(x)}>
              {x} <span>{data.complaints.filter((c) => c.status === x).length}</span>
            </button>
          ))}
        </div>
        <ComplaintTable complaints={data.complaints.filter((c) => c.status === view)} review />
      </Panel>
    </>
  );
}
