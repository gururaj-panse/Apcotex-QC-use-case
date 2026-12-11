import { Link } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';
import type { Complaint } from '../../domain/types';
import { Badge, EmptyState, StatusBadge } from '../../components/ui';
import { useAuth } from '../auth/AuthProvider';
import { complaintLabel, dateLabel } from '../../lib/format';
export function ComplaintTable({
  complaints,
  review = false,
}: {
  complaints: Complaint[];
  review?: boolean;
}) {
  const { can } = useAuth();
  const path = can('investigations') ? '/complaints' : can('approvals') ? '/approvals' : null;
  if (!complaints.length)
    return (
      <EmptyState
        title="No complaints found"
        description="Try a different search or register a new complaint."
      />
    );
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Complaint / received</th>
            <th>Customer & product</th>
            <th>Category</th>
            <th>Priority</th>
            <th>Status</th>
            <th>
              <span className="sr-only">Open</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {complaints.map((c) => (
            <tr key={c.id}>
              <td>
                {path ? (
                  <Link className="case-link" to={`${path}/${c.id}`}>
                    {complaintLabel(c)}
                  </Link>
                ) : (
                  <strong>{complaintLabel(c)}</strong>
                )}
                <span className="cell-sub">{dateLabel(c.date)}</span>
              </td>
              <td>
                <strong>{c.customer}</strong>
                <span className="cell-sub">{c.product}</span>
              </td>
              <td>{c.category}</td>
              <td>
                <Badge tone={['High', 'Critical'].includes(c.severity) ? 'red' : 'neutral'}>
                  {c.severity}
                </Badge>
              </td>
              <td>
                <StatusBadge status={c.status} />
              </td>
              <td>
                {path && (
                  <Link
                    className={review ? 'button compact' : 'icon-button'}
                    to={`${path}/${c.id}`}
                    aria-label={`${review ? 'Review RCA/CAPA for' : 'Open'} ${complaintLabel(c)}`}
                  >
                    {review ? 'Review RCA/CAPA' : <ChevronRight size={18} />}
                  </Link>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
