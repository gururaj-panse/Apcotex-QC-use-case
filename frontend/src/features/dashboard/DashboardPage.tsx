import { useAuth } from '../auth/AuthProvider';
import { Link } from 'react-router-dom';
import {
  Plus,
  ClipboardList,
  Clock3,
  CheckCircle2,
  ShieldCheck,
  ArrowUpRight,
  FileCheck2,
} from 'lucide-react';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { Badge, PageHeader, Panel } from '../../components/ui';
import { ComplaintTable } from '../complaints/ComplaintTable';
import { CategoryChart, TrendChart } from './charts';
import { daysOpen } from '../../lib/format';
export function DashboardPage() {
  const { can } = useAuth();
  const { data, role } = useWorkspace();
  const cases = data.complaints;
  const open = cases.filter((c) => c.status !== 'Closed');
  const pending = cases.filter((c) => c.status === 'Awaiting approval');
  const approved = cases.filter((c) => c.status === 'Approved');
  const metrics = [
    {
      label: 'Total complaints',
      value: cases.length,
      caption: 'Across the complaint register',
      icon: ClipboardList,
      tone: 'blue',
    },
    {
      label: 'Open investigations',
      value: open.length,
      caption: `${open.filter((c) => daysOpen(c.date) > 30).length} open for more than 30 days`,
      icon: Clock3,
      tone: 'amber',
    },
    {
      label: 'Awaiting approval',
      value: pending.length,
      caption: 'Combined RCA & CAPA review',
      icon: FileCheck2,
      tone: 'purple',
    },
    {
      label: 'Closed complaints',
      value: cases.filter((c) => c.status === 'Closed').length,
      caption: 'Effectiveness verified',
      icon: CheckCircle2,
      tone: 'teal',
    },
  ];
  return (
    <>
      <PageHeader
        eyebrow="QUALITY AT A GLANCE"
        title="Customer complaint overview"
        description="A clear view of customer concerns, investigation progress, and actions that matter."
        actions={
          role === 'Quality Officer' && (
            <Link className="button primary" to="/complaints/new">
              <Plus size={17} />
              Register complaint
            </Link>
          )
        }
      />
      <div className="overview-banner">
        <div>
          <Badge tone="blue">Quality workspace</Badge>
          <h2>From customer concern to lasting improvement.</h2>
          <p>Investigate with evidence. Act with accountability. Close with confidence.</p>
        </div>
        <ShieldCheck className="banner-icon" size={88} />
      </div>
      <div className="metric-grid">
        {metrics.map(({ label, value, caption, icon: Icon, tone }) => (
          <div className="metric-card" key={label}>
            <div className="metric-top">
              <span>{label}</span>
              <span className={`metric-icon ${tone}`}>
                <Icon size={20} />
              </span>
            </div>
            <strong className="metric-value">{String(value).padStart(2, '0')}</strong>
            <span className="muted small">{caption}</span>
          </div>
        ))}
      </div>
      <div className="dashboard-grid">
        <Panel
          title="Complaint inflow & closure"
          description="Received and closed per calendar month"
        >
          <TrendChart complaints={cases} />
        </Panel>
        <Panel
          title="Needs your attention"
          description="The next decisions in your quality workflow"
          className="attention-panel"
        >
          {can('approvals') && (
            <Link className="attention-item" to="/approvals">
              <span className="attention-icon purple">
                <FileCheck2 size={20} />
              </span>
              <div>
                <strong>
                  {pending.length} package{pending.length === 1 ? '' : 's'} awaiting approval
                </strong>
                <p>Review RCA and CAPA together.</p>
              </div>
              <ArrowUpRight size={18} />
            </Link>
          )}
          {can('complaints') && (
            <Link className="attention-item" to="/complaints?status=Approved">
              <span className="attention-icon teal">
                <ShieldCheck size={20} />
              </span>
              <div>
                <strong>
                  {approved.length} effectiveness check{approved.length === 1 ? '' : 's'} pending
                </strong>
                <p>Verify three consecutive supplies.</p>
              </div>
              <ArrowUpRight size={18} />
            </Link>
          )}
          <div className="attention-note">
            Approval establishes historical eligibility. Closure follows effectiveness verification.
          </div>
        </Panel>
      </div>
      <div className="dashboard-grid lower">
        <Panel
          title="Recent complaints"
          description="Latest registered customer concerns"
          actions={
            can('complaints') && (
              <Link className="text-link" to="/complaints">
                View register
              </Link>
            )
          }
        >
          <ComplaintTable complaints={cases.slice(0, 4)} />
        </Panel>
        <Panel
          title="Complaint themes"
          description="Reported categories · counts, not defect rates"
        >
          <CategoryChart complaints={cases} />
        </Panel>
      </div>
    </>
  );
}
