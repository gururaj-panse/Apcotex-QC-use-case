import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import { App } from '../../app/App';
import type { AuthUser } from './AuthProvider';
import { seedData } from '../../services/mock/seed';
let session: AuthUser | null;
const account = (role: AuthUser['role'], permissions: string[]): AuthUser => ({
  id: role,
  username: 'tester',
  role,
  permissions,
  active: true,
});
beforeEach(() => {
  session = null;
  const workspace = seedData();
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string, options?: RequestInit) => {
      if (String(input).endsWith('/auth/login')) {
        if (JSON.parse(String(options?.body)).password !== 'test-password')
          return new Response('{}', { status: 401 });
        session = account('Quality Officer', [
          'overview',
          'complaints',
          'communications',
          'investigations',
          'analytics',
          'chat',
        ]);
      }
      if (String(input).endsWith('/auth/logout')) {
        session = null;
        return new Response('{}');
      }
      if (String(input).endsWith('/users')) return new Response('[]');
      if (String(input).endsWith('/jobs')) return new Response('[]');
      if (String(input).endsWith('/workspace')) return new Response(JSON.stringify(workspace));
      if (String(input).endsWith('/complaints') && options?.method === 'POST') {
        const complaint = { ...JSON.parse(String(options.body)), version: 1 };
        workspace.complaints.push(complaint);
        return new Response(JSON.stringify(complaint), { status: 201 });
      }
      return new Response(JSON.stringify(session ?? {}), { status: session ? 200 : 401 });
    }),
  );
});
it('redirects anonymous visitors, signs in and signs out', async () => {
  window.history.replaceState({}, '', '/complaints');
  render(<App />);
  await screen.findByRole('heading', { name: 'Complaint Intelligence' });
  fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'tester' } });
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'test-password' } });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
  await screen.findByRole('heading', { name: 'Customer complaint overview' });
  expect(screen.queryByLabelText('Demo persona')).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Log out' }));
  await screen.findByRole('heading', { name: 'Complaint Intelligence' });
});
it('recovers to login when the backend returns after an initial connection failure', async () => {
  vi.mocked(globalThis.fetch).mockRejectedValueOnce(new TypeError('Backend unavailable'));
  window.history.replaceState({}, '', '/');
  render(<App />);
  expect(await screen.findByRole('alert')).toHaveTextContent('Authentication service unavailable');
  fireEvent(window, new Event('focus'));
  expect(
    await screen.findByRole('heading', { name: 'Complaint Intelligence' }),
  ).toBeInTheDocument();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});
for (const [role, permissions, allowed, denied] of [
  ['Admin', ['overview', 'reports', 'settings'], 'Admin settings', 'Customer communications'],
  [
    'Quality Manager',
    ['overview', 'reports', 'analytics', 'chat', 'approvals', 'approve'],
    'Approvals',
    'Customer communications',
  ],
  [
    'Quality Officer',
    ['overview', 'complaints', 'communications', 'investigations', 'analytics', 'chat'],
    'Customer communications',
    'Approvals',
  ],
] as const) {
  it(`filters navigation for ${role}`, async () => {
    session = account(role, [...permissions]);
    window.history.replaceState({}, '', '/');
    render(<App />);
    await screen.findByRole('heading', { name: 'Customer complaint overview' });
    expect(
      screen.getByRole('link', { name: allowed === 'Approvals' ? 'Approvals 1' : allowed }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole('link', { name: denied === 'Approvals' ? 'Approvals 1' : denied }),
    ).not.toBeInTheDocument();
    const jobsLink = screen.queryByRole('link', { name: 'Ingestion & indexing jobs' });
    const reportsLink = screen.queryByRole('link', { name: 'Reports' });
    if (role === 'Quality Officer') expect(reportsLink).toBeNull();
    else expect(reportsLink).toBeVisible();
    if (role === 'Admin') {
      fireEvent.click(screen.getByRole('link', { name: 'Admin settings' }));
      await screen.findByRole('heading', { name: 'Admin settings' });
      expect(screen.queryByRole('button', { name: 'Reindex approved knowledge' })).toBeNull();
      expect(jobsLink).toHaveAttribute('href', '/jobs');
      fireEvent.click(jobsLink!);
      await screen.findByRole('heading', { name: 'Ingestion & indexing jobs' });
      expect(screen.getByRole('button', { name: 'Reindex approved knowledge' })).toBeVisible();
    } else {
      expect(jobsLink).toBeNull();
    }
  });
}
it('blocks direct officer approval access and handles session expiry', async () => {
  session = account('Quality Officer', ['overview', 'complaints']);
  window.history.replaceState({}, '', '/approvals');
  render(<App />);
  await screen.findByRole('heading', { name: '403 — Access denied' });
  window.dispatchEvent(new Event('auth-expired'));
  await screen.findByRole('heading', { name: 'Complaint Intelligence' });
});
it('preserves registration for the authenticated officer', async () => {
  session = account('Quality Officer', ['overview', 'complaints', 'investigations']);
  window.history.replaceState({}, '', '/complaints/new');
  render(<App />);
  await screen.findByRole('heading', { name: 'Register a complaint' });
  fireEvent.change(screen.getByLabelText('Customer *'), { target: { value: 'Journey Customer' } });
  fireEvent.change(screen.getByLabelText('Product / material *'), { target: { value: 'VP 150' } });
  fireEvent.change(screen.getByLabelText('Plant *'), { target: { value: 'Valia' } });
  fireEvent.change(screen.getByLabelText('Complaint statement *'), {
    target: { value: 'Labels damaged.' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Register & investigate' }));
  await screen.findByRole('heading', { name: 'Customer communications' });
  expect(window.location.pathname).toMatch(/\/complaints\/.+\/communications$/);
});
