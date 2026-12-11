import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { NumericComparisonPanel } from './NumericComparisonPanel';
import { EvidencePanel } from './EvidencePanel';
import { ErrorBoundary } from '../../components/ErrorBoundary';
import { newComplaint } from '../../services/mock/seed';
import { storeFile } from '../../services/files';
import { getWorkbookComparisons, type ComparisonRow } from '../../services/numericComparison';

vi.mock('../../services/numericComparison', () => ({ getWorkbookComparisons: vi.fn() }));
vi.mock('../../services/files', () => ({ storeFile: vi.fn(), downloadFile: vi.fn() }));

const workbook = {
  id: 'a',
  name: 'batch-evidence.xlsx',
  size: 20,
  finding: '',
  kind: 'Customer claim' as const,
  reviewed: false,
};
const source = {
  source_id: 'a',
  name: workbook.name,
  sheet: 'Complaint batch flow rates',
  sha256: 'test',
  batch: '101',
  unit: '',
  original_unit: '',
  value: '6',
  mean: '6',
  min: '4',
  max: '8',
  count: 3,
  excluded_rows: [],
  locators: [{ row: 6, column: 4 }],
};
const dcs: ComparisonRow = {
  section: 'dcs',
  key: 'dcs/flow_styr11_27',
  parameter: 'FLOW_STYR11_27',
  unit: '',
  complaint: source,
  reference: { ...source, value: '5' },
  reference_basis: 'ok_batch',
  source_candidates: [[source], [source]],
  difference: '1',
  percent_difference: null,
  difference_unit: '',
  status: 'Compared',
  notes: [],
};
const processing: ComparisonRow = {
  ...dcs,
  section: 'batch_processing',
  key: 'process/aqchargeresults/1/ph',
  parameter: 'Process · Aq.charge results / pH',
  unit: 'pH',
  complaint: { ...source, value: '7.8', count: 1 },
  reference: null,
  reference_basis: 'workbook_specification',
  reference_specification: {
    text: '9.10 ± 1.0',
    status: 'Outside specification',
    locator: { row: 2, column: 8 },
    sheet: 'Complaint bt processing details',
  },
  source_candidates: [[source], []],
  difference: null,
};

it('resets all evidence after confirmation and keeps the reset available if saving fails', async () => {
  const resetEvidence = vi
    .fn()
    .mockRejectedValueOnce(new Error('Reset could not be saved'))
    .mockResolvedValue(undefined);
  render(
    <EvidencePanel
      c={{ ...newComplaint(), evidence: [workbook] }}
      editable
      update={vi.fn()}
      attachWorkbook={vi.fn()}
      removeWorkbook={vi.fn()}
      resetEvidence={resetEvidence}
    />,
  );
  fireEvent.click(screen.getByRole('button', { name: 'Reset evidence' }));
  expect(resetEvidence).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: 'Confirm reset' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Reset could not be saved');
  fireEvent.click(screen.getByRole('button', { name: 'Confirm reset' }));
  await waitFor(() => expect(resetEvidence).toHaveBeenCalledTimes(2));
  await waitFor(() =>
    expect(screen.queryByRole('button', { name: 'Confirm reset' })).not.toBeInTheDocument(),
  );
});

it('keeps the workspace usable when the running backend returns the older response', async () => {
  vi.mocked(getWorkbookComparisons).mockResolvedValue({ reports: [], pending: [], failed: [] });
  render(
    <ErrorBoundary>
      <NumericComparisonPanel c={{ ...newComplaint(), evidence: [workbook] }} />
    </ErrorBoundary>,
  );
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'The workbook was saved. The QC comparison service needs a backend restart',
  );
  expect(screen.queryByText('The workspace could not be loaded')).not.toBeInTheDocument();
});

it('groups only workbook readings into DCS and batch processing comparisons', async () => {
  vi.mocked(getWorkbookComparisons).mockResolvedValue({
    pending: [],
    failed: [],
    unrecognized: [],
    reports: [
      {
        comparison_key: 'batch-evidence',
        sources: [source],
        warnings: [],
        selected_batches: { complaint: '101', reference: '102' },
        rows: [processing, dcs],
      },
    ],
  });
  render(
    <NumericComparisonPanel
      c={{
        ...newComplaint(),
        evidence: [workbook],
        numericFindings: [
          { kind: 'automatic_batch_comparison', rows: [{ parameter: 'Unrelated test' }] },
        ],
      }}
    />,
  );

  const dcsTable = await screen.findByRole('table', { name: /DCS parameters/i });
  expect(within(dcsTable).getByText('FLOW_STYR11_27')).toBeInTheDocument();
  expect(within(dcsTable).getByText('OK batch 102')).toBeInTheDocument();
  const processingTable = screen.getByRole('table', { name: /Batch processing parameters/i });
  expect(within(processingTable).getByText('Process · Aq.charge results / pH')).toBeInTheDocument();
  expect(within(processingTable).getByText('9.10 ± 1.0')).toBeInTheDocument();
  expect(within(processingTable).getByText('Workbook specification')).toBeInTheDocument();
  expect(within(processingTable).getByText('Outside specification')).toBeInTheDocument();
  expect(screen.getAllByRole('table')).toEqual([dcsTable, processingTable]);
  expect(screen.queryByText('Unrelated test')).not.toBeInTheDocument();
  expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
  const requests = vi.mocked(getWorkbookComparisons).mock.calls.length;
  fireEvent.click(screen.getByRole('button', { name: 'Refresh comparisons' }));
  await waitFor(() => expect(getWorkbookComparisons).toHaveBeenCalledTimes(requests + 1));
  expect(await screen.findByRole('table', { name: /DCS parameters/i })).toBeInTheDocument();
});

it('attaches a single Excel workbook as soon as its upload finishes', async () => {
  const attachWorkbook = vi.fn().mockResolvedValue(undefined);
  const update = vi.fn();
  const c = { ...newComplaint(), site: 'Taloja' as const };
  render(
    <EvidencePanel
      c={c}
      update={update}
      attachWorkbook={attachWorkbook}
      removeWorkbook={vi.fn()}
      resetEvidence={vi.fn()}
      editable
    />,
  );
  const input = screen.getByLabelText(/Choose complaint workbook/);
  const file = new File(['test workbook'], workbook.name);
  expect(input).toHaveAttribute('accept', '.xlsx,.xls');
  expect(input).not.toHaveAttribute('multiple');
  fireEvent.change(input, { target: { files: [file] } });
  await waitFor(() => expect(attachWorkbook).toHaveBeenCalledTimes(1));
  const attached = attachWorkbook.mock.calls[0][0];
  expect(attached.name).toBe(workbook.name);
  expect(storeFile).toHaveBeenCalledWith(attached.id, file, 'Taloja');
  expect(update).not.toHaveBeenCalled();
});

it('allows comparison review with optional additional information', () => {
  const update = vi.fn();
  const c = { ...newComplaint(), evidence: [workbook] };
  const { rerender } = render(
    <EvidencePanel
      c={c}
      update={update}
      attachWorkbook={vi.fn()}
      removeWorkbook={vi.fn()}
      resetEvidence={vi.fn()}
      editable
    />,
  );
  expect(screen.queryByLabelText('Evidence classification')).not.toBeInTheDocument();
  expect(screen.queryByLabelText('Findings / reviewed excerpt')).not.toBeInTheDocument();
  const review = screen.getByRole('checkbox', { name: 'QC comparison reviewed' });
  expect(review).toBeEnabled();
  fireEvent.click(review);
  const reviewed = update.mock.calls.at(-1)![0];
  expect(reviewed.evidence[0]).toMatchObject({
    reviewed: true,
    finding: '',
    kind: 'Calculated finding',
  });
  rerender(
    <EvidencePanel
      c={reviewed}
      update={update}
      attachWorkbook={vi.fn()}
      removeWorkbook={vi.fn()}
      resetEvidence={vi.fn()}
      editable
    />,
  );
  fireEvent.change(screen.getByLabelText('Additional information'), {
    target: { value: 'Checked the processing specification.' },
  });
  expect(update.mock.calls.at(-1)![0].evidence[0]).toMatchObject({
    finding: 'Checked the processing specification.',
    reviewed: false,
  });
});

it('removes a mistaken upload only after confirmation and reports save failures', async () => {
  const removeWorkbook = vi
    .fn()
    .mockRejectedValueOnce(new Error('Save failed'))
    .mockResolvedValue(undefined);
  render(
    <EvidencePanel
      c={{ ...newComplaint(), evidence: [workbook] }}
      update={vi.fn()}
      attachWorkbook={vi.fn()}
      removeWorkbook={removeWorkbook}
      resetEvidence={vi.fn()}
      editable
    />,
  );
  fireEvent.click(screen.getByRole('button', { name: 'Remove file' }));
  expect(removeWorkbook).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: 'Confirm removal' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Save failed');
  fireEvent.click(screen.getByRole('button', { name: 'Confirm removal' }));
  await waitFor(() => expect(removeWorkbook).toHaveBeenCalledTimes(2));
  expect(removeWorkbook).toHaveBeenLastCalledWith(workbook.id);
});
