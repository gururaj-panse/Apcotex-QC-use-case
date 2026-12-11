import { Badge } from '../../components/ui';
import type { ComparisonRow, WorkbookComparison } from '../../services/numericComparison';

function formatted(value: string | null, signed = false) {
  if (value === null) return '—';
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return value;
  if (numeric !== 0 && Math.abs(numeric) < 0.000001) return numeric.toExponential(4);
  const number = new Intl.NumberFormat('en-IN', {
    maximumFractionDigits: 6,
    minimumFractionDigits: 0,
  }).format(numeric);
  return signed && numeric > 0 ? `+${number}` : number;
}

export function ComparisonTable({
  report,
  rows,
  title,
}: {
  report: WorkbookComparison;
  rows: ComparisonRow[];
  title: string;
}) {
  return (
    <div className="table-scroll">
      <table className="comparison-table">
        <caption className="sr-only">
          {title} from {report.sources[0]?.name}
        </caption>
        <thead>
          <tr>
            <th>Parameter</th>
            <th>
              Complaint batch
              {report.selected_batches.complaint && (
                <span className="cell-sub">{report.selected_batches.complaint}</span>
              )}
            </th>
            <th>
              Reference
              {report.selected_batches.reference && (
                <span className="cell-sub">OK batch {report.selected_batches.reference}</span>
              )}
            </th>
            <th>Difference</th>
            <th>Difference %</th>
            <th>Status / source details</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const spec = row.reference_specification;
            const status = spec?.status ?? row.status;
            const favorable =
              row.status === 'Compared' &&
              (status === 'Compared' ||
                status === 'Within specification' ||
                status === 'At reference value' ||
                status === 'Matches stated appearance');
            return (
              <tr key={row.key}>
                <td>
                  <strong>{row.parameter}</strong>
                  {row.unit && row.unit !== 'pH' && <span className="cell-sub">{row.unit}</span>}
                </td>
                <td>
                  {formatted(row.complaint?.value ?? null)}
                  {row.complaint && (
                    <span className="cell-sub">
                      {row.complaint.count > 1
                        ? `Mean · ${row.complaint.count} readings`
                        : 'Reported value'}
                    </span>
                  )}
                  {row.complaint?.specification && !spec && (
                    <span className="cell-sub">
                      Specification · {row.complaint.specification.text}
                      {row.complaint.specification.status &&
                        ` · ${row.complaint.specification.status}`}
                    </span>
                  )}
                </td>
                <td>
                  {spec ? spec.text : formatted(row.reference?.value ?? null)}
                  {spec && <span className="cell-sub">Workbook specification</span>}
                  {(row.reference_basis === 'ok_batch' ||
                    row.reference_basis === 'stored_ok_batch') &&
                    row.reference && (
                      <span className="cell-sub">
                        {row.reference_basis === 'stored_ok_batch' && 'Stored reference · '}
                        {row.reference.count > 1
                          ? `Mean · ${row.reference.count} readings`
                          : 'Reported value'}
                      </span>
                    )}
                  {row.reference?.specification && !spec && (
                    <span className="cell-sub">
                      Specification · {row.reference.specification.text}
                      {row.reference.specification.status &&
                        ` · ${row.reference.specification.status}`}
                    </span>
                  )}
                </td>
                <td>
                  {formatted(row.difference, true)}
                  {row.difference !== null &&
                    row.difference_unit &&
                    row.difference_unit !== row.unit && (
                      <span className="cell-sub">{row.difference_unit}</span>
                    )}
                </td>
                <td>
                  {row.percent_difference === null
                    ? '—'
                    : `${formatted(row.percent_difference, true)}%`}
                </td>
                <td>
                  <Badge tone={favorable ? 'teal' : 'amber'}>{status}</Badge>
                  <details className="comparison-details">
                    <summary>View basis & sources</summary>
                    {row.notes.map((note, i) => (
                      <p key={i}>{note}</p>
                    ))}
                    {row.source_candidates.map((side, i) => (
                      <div key={i}>
                        <strong>{i === 0 ? 'Complaint source' : 'Reference source'}</strong>
                        {i === 1 && spec && (
                          <p>
                            {spec.sheet} · row {spec.locator.row}, column {spec.locator.column}
                          </p>
                        )}
                        {!side.length && !(i === 1 && spec) && <p>Parameter not found</p>}
                        {side.map((s, j) => (
                          <p key={j}>
                            {s.name} · {s.sheet}
                            {s.batch && ` · ${s.batch}`}
                            <br />
                            {s.locators.length
                              ? `Cells: ${s.locators
                                  .slice(0, 8)
                                  .map((l) => `row ${l.row}, column ${l.column}`)
                                  .join('; ')}${s.locators.length > 8 ? '…' : ''}`
                              : 'No data cells'}
                            <br />
                            {s.count > 0 && (
                              <>
                                Min {formatted(s.min)} · Max {formatted(s.max)} · {s.count} numeric
                                readings
                                <br />
                              </>
                            )}
                            {s.original_unit && (
                              <>
                                Original unit: {s.original_unit}
                                <br />
                              </>
                            )}
                            {s.sample_context &&
                              Object.entries(s.sample_context).map(([label, value]) => (
                                <span key={label}>
                                  {label} · {value}
                                  <br />
                                </span>
                              ))}
                            {s.specification && (
                              <>
                                Specification at row {s.specification.locator.row}, column{' '}
                                {s.specification.locator.column}
                                <br />
                              </>
                            )}
                            {s.excluded_rows.length > 0 && (
                              <>
                                Excluded empty rows: {s.excluded_rows.join(', ')}
                                <br />
                              </>
                            )}
                            Source ID: {s.source_id}
                          </p>
                        ))}
                      </div>
                    ))}
                  </details>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
