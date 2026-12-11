import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import type { Complaint } from '../domain/types';
import { newComplaint, seedData } from '../services/mock/seed';
import { loadWorkspace, updateComplaint } from '../services/workspaceApi';
import { WorkspaceProvider, useWorkspace } from './WorkspaceProvider';

vi.mock('../features/auth/AuthProvider', () => ({
  useAuth: () => ({
    user: { role: 'Quality Officer' },
    can: (permission: string) => permission === 'investigations',
  }),
}));
vi.mock('../services/workspaceApi', () => ({
  loadWorkspace: vi.fn(),
  updateComplaint: vi.fn(),
  createComplaint: vi.fn(),
  reviewComplaint: vi.fn(),
}));
const original: Complaint = {
  ...newComplaint(),
  id: 'SAVE-CONTRACT',
  occurrence: 'Saved conclusion',
  version: 1,
};

function Section() {
  const { data, saveComplaint } = useWorkspace();
  const c = data.complaints[0];
  return (
    <>
      <p>{c.occurrence}</p>
      <button
        onClick={() => {
          void saveComplaint({ ...c, occurrence: 'Changed conclusion' }, undefined, {
            optimistic: false,
          }).catch(() => {});
        }}
      >
        Save section
      </button>
    </>
  );
}

beforeEach(() => {
  vi.mocked(loadWorkspace).mockResolvedValue({ ...seedData(), complaints: [original] });
  vi.mocked(updateComplaint).mockReset();
});

it('shows a section as saved only after the server confirms persistence', async () => {
  let complete!: (value: Complaint) => void;
  vi.mocked(updateComplaint).mockImplementation(
    () =>
      new Promise((resolve) => {
        complete = resolve;
      }),
  );
  render(
    <WorkspaceProvider>
      <Section />
    </WorkspaceProvider>,
  );
  fireEvent.click(await screen.findByRole('button', { name: 'Save section' }));
  await waitFor(() => expect(updateComplaint).toHaveBeenCalledTimes(1));
  expect(screen.getByText('Saved conclusion')).toBeVisible();
  expect(screen.queryByText('Changed conclusion')).not.toBeInTheDocument();
  complete({ ...original, occurrence: 'Changed conclusion', version: 2 });
  expect(await screen.findByText('Changed conclusion')).toBeVisible();
});

it('keeps the persisted record unchanged and allows a failed section save to be retried', async () => {
  vi.mocked(updateComplaint)
    .mockRejectedValueOnce(new Error('Save failed'))
    .mockResolvedValueOnce({ ...original, occurrence: 'Changed conclusion', version: 2 });
  render(
    <WorkspaceProvider>
      <Section />
    </WorkspaceProvider>,
  );
  fireEvent.click(await screen.findByRole('button', { name: 'Save section' }));
  expect(await screen.findByText('Save failed')).toBeVisible();
  expect(screen.getByText('Saved conclusion')).toBeVisible();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Save section' }));
  expect(await screen.findByText('Changed conclusion')).toBeVisible();
  expect(updateComplaint).toHaveBeenLastCalledWith(expect.objectContaining({ version: 1 }), 1);
});
