import { Link, useSearchParams } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { PageHeader, Panel } from '../../components/ui';
import { ComplaintTable } from './ComplaintTable';
export function ComplaintListPage({ investigations = false }: { investigations?: boolean }) {
  const { data, role } = useWorkspace();
  const [params, setParams] = useSearchParams();
  const query = params.get('q') ?? '';
  const status = params.get('status') ?? 'All statuses';
  const rows = data.complaints.filter(
    (c) =>
      (!investigations || c.status !== 'Closed') &&
      (status === 'All statuses' || c.status === status) &&
      [c.id, c.customer, c.product, c.batch].join(' ').toLowerCase().includes(query.toLowerCase()),
  );
  function filter(key: string, value: string) {
    const next = new URLSearchParams(params);
    next.set(key, value);
    setParams(next);
  }
  return (
    <>
      <PageHeader
        title={investigations ? 'Investigation workspace' : 'Complaint register'}
        description={
          investigations
            ? 'Review evidence, build the RCA, and prepare cause-linked corrective actions.'
            : 'Every customer concern, with clear ownership and a traceable path to resolution.'
        }
        actions={
          role === 'Quality Officer' && (
            <Link className="button primary" to="/complaints/new">
              <Plus size={17} />
              Register complaint
            </Link>
          )
        }
      />
      <Panel>
        <div className="filterbar">
          <div className="search-input">
            <Search size={17} />
            <input
              aria-label="Filter complaints"
              placeholder="Search ID, customer, product or batch"
              value={query}
              onChange={(e) => filter('q', e.target.value)}
            />
          </div>
          <select
            aria-label="Filter status"
            value={status}
            onChange={(e) => filter('status', e.target.value)}
          >
            {[
              'All statuses',
              'Investigation',
              'Awaiting approval',
              'Returned',
              'Approved',
              'Closed',
            ].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <span className="muted small">{rows.length} complaints</span>
        </div>
        <ComplaintTable complaints={rows} />
      </Panel>
    </>
  );
}
