import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { expect, it, vi } from 'vitest';
import { ComplaintTable } from './ComplaintTable';
import { newComplaint } from '../../services/mock/seed';

const { can } = vi.hoisted(() => ({ can: vi.fn() }));
vi.mock('../auth/AuthProvider', () => ({ useAuth: () => ({ can }) }));

it.each([
  ['Quality Officer', 'investigations', '/complaints'],
  ['Quality Manager', 'approvals', '/approvals'],
  ['Admin', '', null],
])(
  'uses readable history labels for %s while preserving authorized record links',
  (_role, permission, path) => {
    can.mockImplementation((value: string) => value === permission);
    const complaint = {
      ...newComplaint(),
      id: 'HIST-fdcf069847f329f3a0a5',
      customer: 'Example Customer',
      batch: 'LOT-001',
    };
    const { container } = render(
      <MemoryRouter>
        <ComplaintTable complaints={[complaint]} />
      </MemoryRouter>,
    );
    expect(screen.getByText('Example Customer · LOT-001')).toBeVisible();
    expect(container.textContent).not.toContain(complaint.id);
    expect(complaint.id).toBe('HIST-fdcf069847f329f3a0a5');
    if (path) {
      expect(screen.getByRole('link', { name: 'Open Example Customer · LOT-001' })).toHaveAttribute(
        'href',
        `${path}/${complaint.id}`,
      );
    } else {
      expect(screen.queryByRole('link')).not.toBeInTheDocument();
    }
  },
);

it('uses descriptive fallbacks rather than exposing historical IDs when identity is missing', () => {
  can.mockReturnValue(false);
  const { container } = render(
    <MemoryRouter>
      <ComplaintTable
        complaints={[
          { ...newComplaint(), id: 'HIST-missing', customer: '', batch: '', product: '' },
        ]}
      />
    </MemoryRouter>,
  );
  expect(screen.getByText('Historical complaint · Batch not recorded')).toBeVisible();
  expect(container.textContent).not.toContain('HIST-');
});

it('preserves the business complaint number for newly registered cases', () => {
  can.mockReturnValue(false);
  render(
    <MemoryRouter>
      <ComplaintTable complaints={[{ ...newComplaint(), id: 'APC-2026-001' }]} />
    </MemoryRouter>,
  );
  expect(screen.getByText('APC-2026-001')).toBeVisible();
});
