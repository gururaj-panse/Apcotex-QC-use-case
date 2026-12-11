import { useEffect, useState } from 'react';
import { Panel } from '../../components/ui';
import type { Complaint } from '../../domain/types';
import { getWorkbookComparisons, type WorkbookComparisons } from '../../services/numericComparison';
import { ComparisonTable } from './ComparisonTable';

const sections = [
  {
    key: 'dcs',
    title: 'DCS parameters',
    description: 'DCS readings are averaged by tag over each batch’s recorded window.',
  },
  { key: 'batch_processing', title: 'Batch processing parameters' },
] as const;

export function NumericComparisonPanel({
  c,
  savedEvidence = c.evidence,
}: {
  c: Complaint;
  savedEvidence?: Complaint['evidence'];
}) {
  const [response, setResponse] = useState<{
    key: string;
    data?: WorkbookComparisons;
    error?: string;
  }>();
  const [refresh, setRefresh] = useState(0);
  const workbookIds = savedEvidence
    .filter((file) => /\.xlsx?$/i.test(file.name))
    .map((file) => file.id)
    .join(',');
  const requestKey = workbookIds ? `${c.id}:${workbookIds}:${refresh}` : '';
  const current = response?.key === requestKey ? response : undefined;
  const workbooks = current?.data;
  const unrecognized = workbooks?.unrecognized;
  const olderBackend = !!workbooks && unrecognized === undefined;
  useEffect(() => {
    if (!requestKey) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const next = await getWorkbookComparisons(c.id, controller.signal);
        if (controller.signal.aborted) return;
        setResponse({ key: requestKey, data: next });
        if (next.unrecognized !== undefined && next.pending.length)
          timer = setTimeout(() => void load(), 2000);
      } catch (e) {
        if (!controller.signal.aborted)
          setResponse({ key: requestKey, error: (e as Error).message });
      }
    }
    void load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [c.id, requestKey]);

  if (!requestKey) return null;
  return (
    <Panel
      title="QC comparison"
      description="Reference readings come from the workbook or the registered reference for this product and plant. Workbook specifications are used where reference readings are unavailable."
    >
      <button
        type="button"
        className="button compact"
        disabled={!current}
        onClick={() => setRefresh((value) => value + 1)}
      >
        {!current ? 'Refreshing comparisons…' : 'Refresh comparisons'}
      </button>
      {!current && <p role="status">Checking the complaint workbook…</p>}
      {olderBackend && (
        <p className="callout" role="alert">
          The workbook was saved. The QC comparison service needs a backend restart to load the
          current workbook results.
        </p>
      )}
      {!olderBackend && !!workbooks?.pending.length && (
        <p className="callout" role="status">
          Processing {workbooks.pending.join(', ')}…
        </p>
      )}
      {!!workbooks?.failed.length && (
        <p className="error" role="alert">
          Could not parse {workbooks.failed.join(', ')}.
        </p>
      )}
      {!!unrecognized?.length && (
        <p className="callout">
          No complaint batch measurements were found in {unrecognized.join(', ')}.
        </p>
      )}
      {current?.error && (
        <p className="error" role="alert">
          {current.error}
        </p>
      )}
      {!olderBackend &&
        workbooks?.reports.flatMap((report) =>
          report.warnings.map((warning) => (
            <p className="callout" key={`${report.comparison_key}-${warning}`}>
              {warning}
            </p>
          )),
        )}
      {!olderBackend &&
        !!workbooks?.reports.length &&
        sections.map((section) => {
          const reports = workbooks.reports
            .map((report) => ({
              report,
              rows: report.rows.filter((row) => row.section === section.key),
            }))
            .filter(({ rows }) => rows.length > 0);
          return (
            <section className="comparison-section" key={section.key}>
              <h3>{section.title}</h3>
              {'description' in section && <p className="muted small">{section.description}</p>}
              {!reports.length && <p className="muted">No measurements found in the workbook.</p>}
              {reports.map(({ report, rows }) => (
                <div key={report.comparison_key}>
                  {workbooks.reports.length > 1 && <h4>{report.sources[0]?.name}</h4>}
                  <ComparisonTable report={report} rows={rows} title={section.title} />
                </div>
              ))}
            </section>
          );
        })}
    </Panel>
  );
}
