import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { newComplaint } from '../../services/mock/seed';
import { CaseReport } from './CaseReport';

const createObjectURL = vi.fn();
const revokeObjectURL = vi.fn();
const complaint = {
  ...newComplaint(),
  id: 'HIST-private',
  customer: 'Test Customer',
  batch: 'LOT-001',
  version: 1,
};

beforeEach(() => {
  createObjectURL.mockReset().mockReturnValue('blob:report-preview');
  revokeObjectURL.mockReset();
  vi.stubGlobal('URL', { createObjectURL, revokeObjectURL });
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({
      ok: true,
      blob: async () => new Blob(['%PDF-test'], { type: 'application/pdf' }),
    }),
  );
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it('uses exactly the same PDF for preview, download and print without showing the historical ID', async () => {
  const { container } = render(<CaseReport c={complaint} />);
  const download = await screen.findByRole('link', { name: 'Download RCA/CAPA PDF' });
  expect(download).toHaveAttribute('href', 'blob:report-preview');
  expect(download).toHaveAttribute('download', 'Test Customer · LOT-001-R1.pdf');
  expect(screen.getByTitle('RCA/CAPA report preview')).toHaveAttribute(
    'src',
    'blob:report-preview',
  );
  expect(screen.getByRole('link', { name: 'Open PDF / print' })).toHaveAttribute(
    'href',
    'blob:report-preview',
  );
  expect(globalThis.fetch).toHaveBeenCalledTimes(1);
  expect(container.textContent).not.toContain('HIST-');
  expect(
    screen.getByRole('checkbox', { name: 'Include internal traceability annex' }),
  ).not.toBeChecked();
});

it('requests the annex only when selected and releases the previous PDF URL', async () => {
  render(<CaseReport c={complaint} />);
  await screen.findByRole('link', { name: 'Download RCA/CAPA PDF' });
  fireEvent.click(screen.getByRole('checkbox', { name: 'Include internal traceability annex' }));
  await waitFor(() =>
    expect(globalThis.fetch).toHaveBeenCalledWith(
      '/api/v1/complaints/HIST-private/report.pdf?include_annex=true',
      expect.objectContaining({ credentials: 'include' }),
    ),
  );
  expect(revokeObjectURL).toHaveBeenCalledWith('blob:report-preview');
});

it('shows a retry action on failure and does not display a stale PDF', async () => {
  vi.mocked(globalThis.fetch).mockRejectedValueOnce(new Error('Local service unavailable'));
  render(<CaseReport c={complaint} />);
  expect(await screen.findByRole('alert')).toHaveTextContent('Local service unavailable');
  expect(screen.queryByTitle('RCA/CAPA report preview')).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Retry report' }));
  expect(await screen.findByRole('link', { name: 'Download RCA/CAPA PDF' })).toBeInTheDocument();
});
