import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { Action, Complaint } from '../../domain/types';
import { newComplaint } from '../../services/mock/seed';
import { ReportsPage } from './ReportsPage';
import { complaintAgeing } from './analytics';

const { complaints } = vi.hoisted(() => ({ complaints: [] as Complaint[] }));

vi.mock('../../app/WorkspaceProvider', () => ({
  useWorkspace: () => ({ data: { complaints } }),
}));
vi.mock('../auth/AuthProvider', () => ({ useAuth: () => ({ can: () => true }) }));

function complaint(id: string, fields: Partial<Complaint> = {}): Complaint {
  return {
    ...newComplaint(),
    id,
    site: 'Valia',
    customer: 'Test Customer',
    product: 'Grade A',
    date: '2026-12-01',
    category: 'Viscosity',
    ...fields,
  };
}

const action: Action = {
  id: 'first-action',
  description: 'Check batch measurements',
  owner: 'QC Lead',
  due: '2026-12-06',
  causeId: 'first-cause',
  verified: false,
  proof: '',
};

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(new Date('2026-12-07T08:00:00+05:30'));
});

afterEach(() => {
  cleanup();
  complaints.length = 0;
  vi.useRealTimers();
});

it('shows category percentages and ranked classified shares, and opens the hotspot cases', () => {
  complaints.push(
    complaint('CASE-1'),
    complaint('CASE-2'),
    complaint('CASE-3', {
      customer: 'Another Customer',
      product: 'Grade B',
      category: 'Foreign matter',
    }),
    complaint('CASE-4', { site: 'Taloja', category: '' }),
  );
  render(
    <MemoryRouter>
      <ReportsPage analytics />
    </MemoryRouter>,
  );
  const unclassified = screen.getByText('Unclassified', { selector: '.analytics-bars span' });
  expect(unclassified.parentElement).toHaveTextContent('1 (25.0%)');
  expect(screen.getByText('66.7% cumulative')).toBeInTheDocument();
  expect(screen.getByText('100.0% cumulative')).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Plant'), { target: { value: 'Valia' } });
  fireEvent.click(screen.getByRole('button', { name: 'Grade B 1' }));
  const register = screen.getByRole('region', { name: 'Filtered complaint register' });
  expect(register).toHaveFocus();
  expect(within(register).getByRole('link', { name: 'CASE-3' })).toBeInTheDocument();
  expect(within(register).queryByRole('link', { name: 'CASE-1' })).not.toBeInTheDocument();
  expect(screen.getByLabelText('Product')).toHaveValue('Grade B');
  fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
  expect(within(register).getByRole('link', { name: 'CASE-4' })).toBeInTheDocument();
});

it('separates overdue, due-today and verified work and skips excluded actions', () => {
  complaints.push(
    complaint('CASE-1', {
      actions: [
        action,
        { ...action, id: 'today', description: 'Due today', due: '2026-12-07' },
        { ...action, id: 'done', description: 'Completed check', verified: true, proof: 'Signed' },
        { ...action, id: 'removed', description: 'Excluded action', included: false },
      ],
    }),
  );
  render(
    <MemoryRouter>
      <ReportsPage analytics />
    </MemoryRouter>,
  );
  const table = screen.getByRole('table', { name: 'CAPA actions' });
  expect(
    within(table).getByRole('row', {
      name: /Check batch measurements.*QC Lead.*Overdue.*1 day late/,
    }),
  ).toBeInTheDocument();
  expect(within(table).getByRole('row', { name: /Due today.*Pending/ })).toBeInTheDocument();
  expect(
    within(table).getByRole('row', { name: /Completed check.*Completed/ }),
  ).toBeInTheDocument();
  expect(within(table).queryByText('Excluded action')).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Action status'), { target: { value: 'Overdue' } });
  expect(within(table).getAllByRole('row')).toHaveLength(2);
});

it('handles ageing bucket boundaries, closed cases and missing or invalid receipt dates', () => {
  const cases = [
    ...[
      '2026-11-30',
      '2026-11-29',
      '2026-11-22',
      '2026-11-21',
      '2026-11-07',
      '2026-11-06',
      '',
      '2026-11-31',
      '2026-12-08',
    ].map((date, index) => complaint(String(index), { date })),
    complaint('closed', { date: '2026-11-01', status: 'Closed' }),
  ];
  expect(complaintAgeing(cases, '2026-12-07').map(({ count }) => count)).toEqual([1, 2, 2, 1, 3]);
});
