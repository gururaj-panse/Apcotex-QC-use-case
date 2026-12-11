import type { Complaint } from '../../domain/types';
const colors = ['#1764b0', '#19b5b5', '#eaab54', '#95b9d8', '#a6d9c9'];
export function CategoryChart({ complaints }: { complaints: Complaint[] }) {
  const entries = Object.entries(
    complaints.reduce<Record<string, number>>((a, c) => {
      a[c.category] = (a[c.category] ?? 0) + 1;
      return a;
    }, {}),
  ).sort((a, b) => b[1] - a[1]);
  return (
    <div className="bar-chart">
      {entries.map(([label, count], i) => (
        <div key={label}>
          <div className="bar-label">
            <span>{label}</span>
            <strong>{count}</strong>
          </div>
          <div className="bar-track">
            <div
              style={{
                width: `${(count / Math.max(1, ...entries.map((x) => x[1]))) * 100}%`,
                background: colors[i % colors.length],
              }}
            />
          </div>
        </div>
      ))}
      {!entries.length && <p className="muted">No data in this selection.</p>}
    </div>
  );
}
export function TrendChart({ complaints }: { complaints: Complaint[] }) {
  const months = Array.from({ length: 6 }, (_, i) => {
    const d = new Date();
    d.setDate(1);
    d.setMonth(d.getMonth() - 5 + i);
    return {
      key: `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`,
      label: d.toLocaleDateString('en', { month: 'short' }),
    };
  });
  const values = months.map((m) => ({
    ...m,
    received: complaints.filter((c) => c.date.startsWith(m.key)).length,
    closed: complaints.filter((c) => c.closedAt?.startsWith(m.key)).length,
  }));
  const max = Math.max(4, ...values.map((x) => Math.max(x.received, x.closed)));
  return (
    <div className="trend-chart">
      <div className="chart-legend">
        <span>
          <i style={{ background: '#1764b0' }} />
          Received
        </span>
        <span>
          <i style={{ background: '#19b5b5' }} />
          Closed
        </span>
      </div>
      <svg
        viewBox="0 0 600 230"
        role="img"
        aria-label="Complaints received and closed over the last six calendar months"
      >
        {[0, 0.5, 1].map((v) => (
          <g key={v}>
            <line
              x1="30"
              x2="580"
              y1={185 - v * 150}
              y2={185 - v * 150}
              stroke="#e9eef3"
              strokeDasharray="4 4"
            />
            <text x="4" y={190 - v * 150} fill="#748399" fontSize="12">
              {Math.ceil(max * v)}
            </text>
          </g>
        ))}
        {values.map((v, i) => (
          <g key={v.key}>
            <rect
              x={56 + i * 89}
              y={185 - (v.received / max) * 150}
              width="22"
              height={(v.received / max) * 150}
              rx="4"
              fill="#1764b0"
            >
              <title>
                {v.label}: {v.received} received
              </title>
            </rect>
            <rect
              x={82 + i * 89}
              y={185 - (v.closed / max) * 150}
              width="22"
              height={(v.closed / max) * 150}
              rx="4"
              fill="#19b5b5"
            >
              <title>
                {v.label}: {v.closed} closed
              </title>
            </rect>
            <text x={80 + i * 89} y="215" textAnchor="middle" fontSize="13" fill="#748399">
              {v.label}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
