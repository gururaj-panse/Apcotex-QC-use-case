import { useRef, useState } from 'react';
import { Download, Printer } from 'lucide-react';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { Field, PageHeader, Panel } from '../../components/ui';
import { ComplaintTable } from '../complaints/ComplaintTable';
import { complaintLabel, csvCell, downloadBlob } from '../../lib/format';
import { AnalyticsPanels } from './AnalyticsPanels';
import { complaintCategory } from './analytics';

const options = (values: string[]) =>
  [...new Set(values.filter(Boolean))].sort((a, b) => a.localeCompare(b));

export function ReportsPage({ analytics = false }: { analytics?: boolean }) {
  const { data } = useWorkspace();
  const [status, setStatus] = useState('All');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [customer, setCustomer] = useState('');
  const [plant, setPlant] = useState('');
  const [product, setProduct] = useState('');
  const [category, setCategory] = useState('');
  const registerRef = useRef<HTMLDivElement>(null);
  const cases = data.complaints.filter(
    (c) =>
      (status === 'All' || c.status === status) &&
      (!customer || c.customer.trim() === customer) &&
      (!plant || c.site === plant) &&
      (!product || c.product.trim() === product) &&
      (!category || complaintCategory(c) === category) &&
      (!(analytics && (from || to)) || Boolean(c.date)) &&
      (!from || c.date >= from) &&
      (!to || c.date <= to),
  );
  const open = cases.filter((c) => c.status !== 'Closed').length;
  const exportCsv = () => {
    const keys = [
      'id',
      'customer',
      'product',
      'batch',
      'date',
      'category',
      'severity',
      'status',
    ] as const;
    downloadBlob(
      new Blob(
        [
          [
            keys.map((k) => (k === 'id' ? 'complaint' : k)).join(','),
            ...cases.map((c) =>
              keys.map((k) => csvCell(k === 'id' ? complaintLabel(c) : c[k])).join(','),
            ),
          ].join('\r\n'),
        ],
        { type: 'text/csv;charset=utf-8' },
      ),
      'apcotex-complaints.csv',
    );
  };
  return (
    <>
      <div className="no-print">
        <PageHeader
          title={analytics ? 'Analytics' : 'Reports'}
          description="Explore complaint patterns and investigation outcomes."
          actions={
            <>
              <button className="button" onClick={exportCsv}>
                <Download size={16} />
                Export CSV
              </button>
              <button className="button" onClick={() => window.print()}>
                <Printer size={16} />
                Print report
              </button>
            </>
          }
        />
        <Panel
          title={analytics ? 'Analytics filters' : 'Report filters'}
          actions={
            analytics && (
              <button
                type="button"
                className="button compact"
                disabled={
                  !(status !== 'All' || customer || plant || product || category || from || to)
                }
                onClick={() => {
                  setStatus('All');
                  setCustomer('');
                  setPlant('');
                  setProduct('');
                  setCategory('');
                  setFrom('');
                  setTo('');
                }}
              >
                Clear filters
              </button>
            )
          }
        >
          <div className="form-grid">
            <Field label="Status">
              <select value={status} onChange={(e) => setStatus(e.target.value)}>
                {[
                  'All',
                  'Investigation',
                  'Awaiting approval',
                  'Returned',
                  'Approved',
                  'Closed',
                ].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </Field>
            <Field label="Customer">
              <select value={customer} onChange={(e) => setCustomer(e.target.value)}>
                <option value="">All</option>
                {options(data.complaints.map((c) => c.customer.trim())).map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </Field>
            <Field label="Received from">
              <input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
            </Field>
            <Field label="Received through">
              <input type="date" min={from} value={to} onChange={(e) => setTo(e.target.value)} />
            </Field>
            {analytics &&
              [
                {
                  label: 'Plant',
                  value: plant,
                  set: setPlant,
                  choices: data.complaints.map((c) => c.site),
                },
                {
                  label: 'Product',
                  value: product,
                  set: setProduct,
                  choices: data.complaints.map((c) => c.product.trim()),
                },
                {
                  label: 'Category',
                  value: category,
                  set: setCategory,
                  choices: data.complaints.map(complaintCategory),
                },
              ].map(({ label, value, set, choices }) => (
                <Field label={label} key={label}>
                  <select value={value} onChange={(e) => set(e.target.value)}>
                    <option value="">All</option>
                    {options(choices).map((choice) => (
                      <option key={choice}>{choice}</option>
                    ))}
                  </select>
                </Field>
              ))}
          </div>
          {from && to && from > to && (
            <p className="error">The end date must be on or after the start date.</p>
          )}
        </Panel>
      </div>
      <div className="metric-grid three">
        {[
          ['Matching complaints', cases.length],
          ['Open complaints', open],
          ['Closed', cases.length - open],
        ].map(([label, value]) => (
          <div className="metric-card" key={label}>
            <span className="muted">{label}</span>
            <strong className="metric-value">{value}</strong>
          </div>
        ))}
      </div>
      {analytics && (
        <AnalyticsPanels
          complaints={cases}
          onHotspot={(field, label) => {
            (field === 'customer' ? setCustomer : setProduct)(label);
            registerRef.current?.focus();
          }}
        />
      )}
      <div
        ref={registerRef}
        tabIndex={analytics ? -1 : undefined}
        role={analytics ? 'region' : undefined}
        aria-label={analytics ? 'Filtered complaint register' : undefined}
      >
        <Panel
          title="Filtered complaint register"
          description={analytics ? [customer, product].filter(Boolean).join(' · ') : undefined}
        >
          <ComplaintTable complaints={cases} />
        </Panel>
      </div>
      {!analytics && (
        <p className="muted small">
          Illustrative / browser-local data. Historical-reference documents are excluded from
          operational metrics.
        </p>
      )}
    </>
  );
}
