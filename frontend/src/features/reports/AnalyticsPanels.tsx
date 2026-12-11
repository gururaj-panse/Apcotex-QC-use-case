import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge, Field, Panel } from '../../components/ui';
import type { Complaint } from '../../domain/types';
import { complaintLabel, dateLabel, today } from '../../lib/format';
import { useAuth } from '../auth/AuthProvider';
import { TrendChart } from '../dashboard/charts';
import { capaProgress, complaintAgeing, complaintCategory, rankComplaints } from './analytics';

type Bar = { label: string; count: number };
type HotspotField = 'customer' | 'product';

function AnalyticsBars({
  bars,
  total,
  onSelect,
}: {
  bars: Bar[];
  total?: number;
  onSelect?: (label: string) => void;
}) {
  if (!bars.length) return <p className="muted">No data in this selection.</p>;
  const scale = total ?? Math.max(1, ...bars.map(({ count }) => count));
  return (
    <ul className="bar-chart analytics-bars">
      {bars.map(({ label, count }) => {
        const share = scale ? (count / scale) * 100 : 0;
        const content = (
          <>
            <span className="bar-label">
              <span>{label}</span>
              <strong>{total ? `${count} (${share.toFixed(1)}%)` : count}</strong>
            </span>
            <span className="analytics-track" aria-hidden="true">
              <span style={{ width: `${share}%` }} />
            </span>
          </>
        );
        return (
          <li key={label}>
            {onSelect ? (
              <button
                type="button"
                className="analytics-bar-button"
                onClick={() => onSelect(label)}
              >
                {content}
              </button>
            ) : (
              content
            )}
          </li>
        );
      })}
    </ul>
  );
}

function ParetoChart({ categories }: { categories: Bar[] }) {
  const classified = categories.filter(({ label }) => label !== 'Unclassified');
  const total = classified.reduce((sum, category) => sum + category.count, 0);
  if (!total) return <p className="muted">No classified complaints in this selection.</p>;
  let cumulative = 0;
  const points = [];
  for (const [index, { label, count }] of classified.entries()) {
    cumulative += count;
    points.push({
      label,
      count,
      x: ((index + 0.5) / classified.length) * 100,
      share: (cumulative / total) * 100,
    });
  }
  const max = classified[0].count;
  return (
    <>
      <div className="chart-legend analytics-legend">
        <span>
          <i className="pareto-count-key" /> Complaint count
        </span>
        <span>
          <i className="pareto-share-key" /> Cumulative share
        </span>
      </div>
      <div className="pareto-scroll">
        <div style={{ minWidth: classified.length * 104 }}>
          <div className="pareto-plot" aria-hidden="true">
            {points.map(({ label, count }) => (
              <div className="pareto-column" key={label}>
                <div className="pareto-bar" style={{ height: `${(count / max) * 100}%` }} />
              </div>
            ))}
            <svg viewBox="0 0 100 100" preserveAspectRatio="none">
              <polyline points={points.map(({ x, share }) => `${x},${100 - share}`).join(' ')} />
            </svg>
            {points.map(({ label, x, share }) => (
              <span
                className="pareto-dot"
                key={label}
                style={{ left: `${x}%`, bottom: `${share}%` }}
              />
            ))}
          </div>
          <ul className="pareto-labels">
            {points.map(({ label, count, share }) => (
              <li key={label}>
                <strong>{label}</strong>
                <span>
                  {count} {count === 1 ? 'complaint' : 'complaints'}
                </span>
                <span className="pareto-share">{share.toFixed(1)}% cumulative</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </>
  );
}

function CapaPanel({ complaints, asOf }: { complaints: Complaint[]; asOf: string }) {
  const { can } = useAuth();
  const [filter, setFilter] = useState('All actions');
  const actions = capaProgress(complaints, asOf);
  const visible = actions.filter(({ status }) => filter === 'All actions' || status === filter);
  const casePath = can('investigations') ? '/complaints' : can('approvals') ? '/approvals' : null;
  return (
    <Panel
      title="CAPA progress"
      description="Completed actions are verified with evidence. Overdue actions are past their due date."
    >
      <dl className="capa-totals">
        {(['Completed', 'Pending', 'Overdue'] as const).map((status) => (
          <div key={status} className={`capa-total ${status.toLowerCase()}`}>
            <dt>{status}</dt>
            <dd>{actions.filter((action) => action.status === status).length}</dd>
          </div>
        ))}
      </dl>
      {actions.length > 0 && (
        <Field label="Action status" className="capa-status-filter no-print">
          <select value={filter} onChange={(event) => setFilter(event.target.value)}>
            {['All actions', 'Completed', 'Pending', 'Overdue'].map((status) => (
              <option key={status}>{status}</option>
            ))}
          </select>
        </Field>
      )}
      {visible.length > 0 ? (
        <div className="table-scroll capa-table">
          <table aria-label="CAPA actions">
            <thead>
              <tr>
                <th>Action</th>
                <th>Complaint</th>
                <th>Owner</th>
                <th>Due date</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {visible.map(({ complaint, action, due, status, overdueDays }) => (
                <tr key={`${complaint.id}:${action.id}`}>
                  <td>{action.description}</td>
                  <td>
                    {casePath ? (
                      <Link className="case-link" to={`${casePath}/${complaint.id}`}>
                        {complaintLabel(complaint)}
                      </Link>
                    ) : (
                      complaintLabel(complaint)
                    )}
                  </td>
                  <td>{action.owner?.trim() || 'Unassigned'}</td>
                  <td>{due === null ? 'Not set' : dateLabel(action.due)}</td>
                  <td>
                    <Badge
                      tone={
                        status === 'Completed' ? 'green' : status === 'Overdue' ? 'red' : 'amber'
                      }
                    >
                      {status}
                    </Badge>
                    {overdueDays > 0 && (
                      <span className="cell-sub">
                        {overdueDays} {overdueDays === 1 ? 'day' : 'days'} late
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="muted">
          {actions.length
            ? 'No actions with this status.'
            : 'No CAPA actions for these complaints.'}
        </p>
      )}
    </Panel>
  );
}

export function AnalyticsPanels({
  complaints,
  onHotspot,
}: {
  complaints: Complaint[];
  onHotspot: (field: HotspotField, label: string) => void;
}) {
  const categories = rankComplaints(complaints, complaintCategory);
  const asOf = today();
  return (
    <>
      <div className="dashboard-grid analytics-grid">
        <Panel
          title="Complaint categories"
          description="Counts and share of all matching complaints."
        >
          <AnalyticsBars bars={categories} total={complaints.length} />
        </Panel>
        <Panel
          title="Top complaint categories (Pareto)"
          description="Categories ranked by count. The line shows the running share of classified complaints."
        >
          <ParetoChart categories={categories} />
        </Panel>
        <Panel
          title="Customer hotspots"
          description="Top 5 by complaint count. Select a customer to see its cases."
        >
          <AnalyticsBars
            bars={rankComplaints(complaints, (c) => c.customer).slice(0, 5)}
            onSelect={(label) => onHotspot('customer', label)}
          />
        </Panel>
        <Panel
          title="Product hotspots"
          description="Top 5 by complaint count. Select a product to see its cases."
        >
          <AnalyticsBars
            bars={rankComplaints(complaints, (c) => c.product).slice(0, 5)}
            onSelect={(label) => onHotspot('product', label)}
          />
        </Panel>
        <Panel
          title="Complaint ageing"
          description={`Calendar days since receipt for open complaints, as of ${dateLabel(asOf)}.`}
        >
          {complaints.some((c) => c.status !== 'Closed') ? (
            <AnalyticsBars bars={complaintAgeing(complaints, asOf)} />
          ) : (
            <p className="muted">No open complaints in this selection.</p>
          )}
        </Panel>
        <Panel
          title="Received & closed"
          description="Last six calendar months for the selected complaints."
        >
          <TrendChart complaints={complaints} />
        </Panel>
      </div>
      <CapaPanel complaints={complaints} asOf={asOf} />
    </>
  );
}
