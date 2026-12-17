import { createContext, useContext, useState } from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import type { Complaint, Role } from '../../domain/types';
import { newComplaint } from '../../services/mock/seed';
import { InvestigationPage } from './InvestigationPage';
import { storeFile } from '../../services/files';

vi.mock('../../services/files', () => ({
  storeFile: vi.fn().mockResolvedValue(undefined),
  downloadFile: vi.fn().mockResolvedValue(undefined),
}));

const TestWorkspace = createContext<Record<string, unknown>>({});
const save = vi.fn();
vi.mock('../../app/WorkspaceProvider', () => ({ useWorkspace: () => useContext(TestWorkspace) }));
vi.mock('../auth/AuthProvider', () => ({
  useAuth: () => {
    const { role } = useContext(TestWorkspace);
    return {
      can: (permission: string) =>
        role === 'Quality Officer'
          ? permission === 'investigations'
          : ['approve', 'approvals', 'reports'].includes(permission),
    };
  },
}));

function Harness({
  initial,
  role = 'Quality Officer',
  reviewOnly = false,
}: {
  initial: Complaint;
  role?: Role;
  reviewOnly?: boolean;
}) {
  const [caseData, setCaseData] = useState(initial);
  const context = {
    data: { complaints: [caseData], emails: [] },
    role,
    notify: vi.fn(),
    flush: vi.fn().mockResolvedValue(undefined),
    reload: vi.fn(),
    getVersion: () => caseData.version,
    saveComplaint: async (next: Complaint) => {
      await save(next);
      setCaseData({ ...next, version: (caseData.version ?? 1) + 1 });
    },
  };
  return (
    <TestWorkspace.Provider value={context}>
      <MemoryRouter initialEntries={[`/investigations/${initial.id}`]}>
        <Routes>
          <Route
            path="/investigations/:id"
            element={<InvestigationPage reviewOnly={reviewOnly} />}
          />
        </Routes>
      </MemoryRouter>
    </TestWorkspace.Provider>
  );
}

beforeEach(() => save.mockReset().mockResolvedValue(undefined));
afterEach(() => vi.unstubAllGlobals());
const fixture = () => ({
  ...newComplaint(),
  id: 'SECTION-SAVE',
  summaryReviewed: true,
  version: 1,
});

it('generates CAPA for the chosen current cause', async () => {
  const generate = vi.fn(async () => Response.json({ retrieved: [], run_id: 'test-cause' }));
  vi.stubGlobal('fetch', generate);
  render(
    <Harness
      initial={{
        ...fixture(),
        causes: [
          { id: 'a', description: 'Missing hold', status: 'Validated', evidence: '', outflow: '' },
          {
            id: 'b',
            description: 'Filling variation',
            status: 'Hypothesis',
            evidence: '',
            outflow: '',
          },
          {
            id: 'c',
            description: 'Ruled out filter',
            status: 'Eliminated',
            evidence: '',
            outflow: '',
          },
        ],
      }}
    />,
  );
  fireEvent.click(screen.getByRole('button', { name: 'CAPA & actions' }));
  const selector = screen.getByLabelText('Cause for CAPA');
  expect(screen.getByRole('button', { name: 'Generate CAPA' })).toBeDisabled();
  expect(selector).not.toHaveTextContent('Ruled out filter');
  fireEvent.change(selector, { target: { value: 'b' } });
  const button = screen.getByRole('button', { name: 'Generate CAPA' });
  expect(button).toBeEnabled();
  fireEvent.click(button);
  expect(await screen.findByText(/OpenAI draft saved/)).toBeVisible();
  expect(generate).toHaveBeenCalledWith(
    expect.stringMatching(/\/generate\/capa$/),
    expect.objectContaining({ body: expect.stringContaining('"cause_id":"b"') }),
  );
});

it('sends each selected retrieval scope and keeps the choice for RCA generation', async () => {
  const fetchHistory = vi.fn(async (path: string) => {
    if (path.endsWith('/retrieve')) return Response.json([]);
    return Response.json({ retrieved: [], run_id: 'test-scope' });
  });
  vi.stubGlobal('fetch', fetchHistory);
  render(<Harness initial={{ ...fixture(), site: 'Valia' }} />);
  fireEvent.click(screen.getByRole('button', { name: 'RCA workbench' }));
  expect(screen.getByText('Run RCA uses historical evidence from Valia.')).toBeVisible();
  const dropdown = screen.getByRole('combobox', { name: 'Retrieve historical evidence' });
  for (const [scope, label] of [
    ['both', 'both plants'],
    ['Valia', 'Valia'],
    ['Taloja', 'Taloja'],
  ]) {
    fireEvent.change(dropdown, { target: { value: scope } });
    expect(
      await screen.findByText(`0 approved historical excerpts retrieved from ${label}.`),
    ).toBeVisible();
    expect(fetchHistory).toHaveBeenLastCalledWith(
      expect.stringMatching(/\/retrieve$/),
      expect.objectContaining({ body: expect.stringContaining(`"plant_scope":"${scope}"`) }),
    );
  }
  fireEvent.click(screen.getByRole('button', { name: 'Summary' }));
  fireEvent.click(screen.getByRole('button', { name: 'RCA workbench' }));
  fireEvent.click(screen.getByRole('button', { name: 'Run RCA with LLM' }));
  expect(await screen.findByText(/OpenAI draft saved/)).toBeVisible();
  expect(fetchHistory).toHaveBeenLastCalledWith(
    expect.stringMatching(/\/generate\/rca$/),
    expect.objectContaining({ body: expect.stringContaining('"plant_scope":"Taloja"') }),
  );
});

it('lets an officer retrieve historical evidence from a closed complaint', async () => {
  const retrieve = vi.fn(async () => Response.json([]));
  vi.stubGlobal('fetch', retrieve);
  render(<Harness initial={{ ...fixture(), status: 'Closed' }} />);
  fireEvent.click(screen.getByRole('button', { name: 'RCA workbench' }));
  expect(screen.getByRole('button', { name: 'Run RCA with LLM' })).toBeDisabled();
  const dropdown = screen.getByRole('combobox', { name: 'Retrieve historical evidence' });
  expect(dropdown).toBeEnabled();
  fireEvent.change(dropdown, { target: { value: 'both' } });
  expect(
    await screen.findByText('0 approved historical excerpts retrieved from both plants.'),
  ).toBeVisible();
  expect(save).not.toHaveBeenCalled();
});

it('completes CAPA, enables report submission, and shows the PDF in manager review', async () => {
  vi.stubGlobal(
    'URL',
    class extends URL {
      static createObjectURL = () => 'blob:approved-report-test';
      static revokeObjectURL = vi.fn();
    },
  );
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation(() => Promise.resolve(new Response('%PDF-test'))),
  );
  const initial: Complaint = {
    ...fixture(),
    occurrence: 'Confirmed cause',
    escape: 'Missed by release check',
    effectiveness: '',
    causes: [
      {
        id: 'cause-1',
        status: 'Validated',
        description: 'Confirmed cause',
        evidence: 'Reviewed record',
        outflow: 'Escaped inspection',
      },
      {
        id: 'eliminated',
        status: 'Eliminated',
        description: 'Cause ruled out',
        evidence: '',
        outflow: '',
      },
    ],
    actions: [
      {
        id: 'action-1',
        causeId: 'eliminated',
        description: 'Update release check',
        owner: 'Quality Officer',
        due: '',
        verified: false,
        proof: '',
      },
    ],
  };
  const officer = render(<Harness initial={initial} />);
  expect(screen.queryByRole('button', { name: 'Report & history' })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Submission & history' }));
  expect(screen.queryByTitle('RCA/CAPA report preview')).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Send to QC Manager' })).toBeDisabled();
  expect(
    screen.getByText('CAPA Action 1 needs a current linked cause, target date.'),
  ).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'CAPA & actions' }));
  expect(screen.getByRole('option', { name: /eliminated/ })).toBeDisabled();
  fireEvent.change(screen.getByLabelText('Linked cause'), { target: { value: 'cause-1' } });
  fireEvent.change(screen.getByLabelText('Target date'), { target: { value: '2026-12-20' } });
  fireEvent.click(screen.getByRole('button', { name: 'Save CAPA and open submission' }));
  expect(await screen.findByRole('button', { name: 'Send to QC Manager' })).toBeEnabled();
  fireEvent.click(screen.getByRole('button', { name: 'Send to QC Manager' }));
  expect(await screen.findByText(/sent to the QC Manager for approval/)).toBeVisible();
  expect(screen.getByRole('button', { name: 'Send to QC Manager' })).toBeDisabled();
  const completed = {
    ...initial,
    actions: [{ ...initial.actions[0], causeId: 'cause-1', due: '2026-12-20' }],
  };
  expect(save).toHaveBeenLastCalledWith({
    ...completed,
    version: 2,
    status: 'Awaiting approval',
    reviewComment: '',
  });
  officer.unmount();

  render(
    <Harness
      initial={{ ...completed, status: 'Awaiting approval', version: 3 }}
      role="Quality Manager"
      reviewOnly
    />,
  );
  expect(await screen.findByTitle('RCA/CAPA report preview')).toBeVisible();
  expect(screen.queryByLabelText('Recipient email')).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('checkbox', { name: /I reviewed the RCA findings/ }));
  fireEvent.click(screen.getByRole('button', { name: 'Approve RCA & CAPA' }));
  expect(await screen.findByLabelText('Recipient email')).toBeVisible();
});

it('keeps excluded CAPA fields and saves inclusion again without creating a duplicate', async () => {
  const action = {
    id: 'retained-action',
    description: 'Retain the release test details',
    causeId: 'cause-1',
    owner: 'Quality Officer',
    due: '2026-12-20',
    verified: false,
    proof: '',
  };
  render(<Harness initial={{ ...fixture(), actions: [action] }} />);
  fireEvent.click(screen.getByRole('button', { name: 'CAPA & actions' }));
  expect(screen.getByRole('button', { name: 'Action Added 1' })).toBeDisabled();
  fireEvent.click(screen.getByRole('button', { name: 'Delete action 1' }));
  expect(screen.getByRole('status')).toHaveTextContent('The action has been removed from CAPA.');
  expect(screen.getByDisplayValue(action.description)).toBeVisible();
  expect(screen.getByDisplayValue(action.owner)).toBeVisible();
  expect(screen.getByDisplayValue(action.due)).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'Save CAPA' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Save CAPA' })).toBeDisabled());
  expect(save.mock.calls[0][0].actions).toEqual([{ ...action, included: false }]);
  fireEvent.click(screen.getByRole('button', { name: 'Summary' }));
  fireEvent.click(screen.getByRole('button', { name: 'CAPA & actions' }));
  expect(screen.getByDisplayValue(action.description)).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'Add Action 1' }));
  expect(screen.getByRole('button', { name: 'Action Added 1' })).toBeDisabled();
  fireEvent.click(screen.getByRole('button', { name: 'Save CAPA' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Save CAPA' })).toBeDisabled());
  expect(save.mock.calls[1][0].actions).toEqual([{ ...action, included: true }]);
});

it('saves RCA and CAPA only on Save and preserves the existing summary review', async () => {
  render(<Harness initial={fixture()} />);
  fireEvent.click(screen.getByRole('button', { name: 'RCA workbench' }));
  fireEvent.change(screen.getByLabelText('Occurrence conclusion'), {
    target: { value: 'Reviewed occurrence' },
  });
  fireEvent.change(screen.getByLabelText('Escape / outflow conclusion'), {
    target: { value: 'Reviewed escape' },
  });
  expect(save).not.toHaveBeenCalled();
  expect(
    screen.queryByRole('checkbox', { name: /I reviewed the complaint summary/ }),
  ).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Run RCA with LLM' })).toBeDisabled();
  expect(screen.getByRole('button', { name: 'CAPA & actions' })).toBeDisabled();
  fireEvent.click(screen.getByRole('button', { name: 'Save RCA' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Save RCA' })).toBeDisabled());
  expect(save).toHaveBeenCalledTimes(1);
  expect(save.mock.calls[0][0]).toMatchObject({
    summaryReviewed: true,
    occurrence: 'Reviewed occurrence',
    escape: 'Reviewed escape',
  });
  expect(screen.getByRole('button', { name: 'Run RCA with LLM' })).toBeEnabled();
  fireEvent.click(screen.getByRole('button', { name: 'CAPA & actions' }));
  fireEvent.change(screen.getByLabelText('Preventive actions / horizontal deployment'), {
    target: { value: 'Prevent recurrence' },
  });
  expect(save).toHaveBeenCalledTimes(1);
  expect(
    screen.queryByRole('button', { name: 'Submit RCA & CAPA for approval' }),
  ).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Save CAPA' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Save CAPA' })).toBeDisabled());
  expect(save.mock.calls[1][0]).toMatchObject({
    summaryReviewed: true,
    preventive: 'Prevent recurrence',
    version: 2,
  });
});

it('requires re-review for changed complaint details, then saves review in Summary', async () => {
  render(<Harness initial={fixture()} />);
  fireEvent.click(screen.getByText('Edit complaint details'));
  fireEvent.change(screen.getByLabelText('Customer'), { target: { value: 'Corrected customer' } });
  const review = screen.getByRole('checkbox', { name: /I reviewed the complaint summary/ });
  expect(review).not.toBeChecked();
  expect(save).not.toHaveBeenCalled();
  fireEvent.click(review);
  fireEvent.click(screen.getByRole('button', { name: 'Save summary' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Save summary' })).toBeDisabled());
  expect(save.mock.calls[0][0]).toMatchObject({
    customer: 'Corrected customer',
    summaryReviewed: true,
  });
});

it('keeps a failed section draft available for retry', async () => {
  save.mockRejectedValueOnce(new Error('Connection unavailable'));
  render(<Harness initial={fixture()} />);
  fireEvent.click(screen.getByRole('button', { name: 'RCA workbench' }));
  fireEvent.change(screen.getByLabelText('Occurrence conclusion'), {
    target: { value: 'Retain this draft' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Save RCA' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Connection unavailable');
  expect(screen.getByDisplayValue('Retain this draft')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Save RCA' })).toBeEnabled();
  expect(screen.getByRole('button', { name: 'Next section' })).toBeDisabled();
  fireEvent.click(screen.getByRole('button', { name: 'Save RCA' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Save RCA' })).toBeDisabled());
});

it('enables Next section after saving and follows the visible section order', async () => {
  render(<Harness initial={fixture()} />);
  fireEvent.click(screen.getByRole('button', { name: 'RCA workbench' }));
  fireEvent.change(screen.getByLabelText('Occurrence conclusion'), {
    target: { value: 'Saved occurrence conclusion' },
  });
  expect(screen.getByRole('button', { name: 'Next section' })).toBeDisabled();
  fireEvent.click(screen.getByRole('button', { name: 'Save RCA' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Next section' })).toBeEnabled());
  fireEvent.click(screen.getByRole('button', { name: 'Next section' }));
  expect(screen.getByRole('button', { name: 'CAPA & actions' })).toHaveAttribute(
    'aria-current',
    'page',
  );
  fireEvent.click(screen.getByRole('button', { name: 'Next section' }));
  expect(screen.getByRole('button', { name: 'Effectiveness' })).toHaveAttribute(
    'aria-current',
    'page',
  );
  fireEvent.click(screen.getByRole('button', { name: 'Next section' }));
  expect(screen.getByRole('button', { name: 'Submission & history' })).toHaveAttribute(
    'aria-current',
    'page',
  );
  expect(screen.queryByRole('button', { name: 'Next section' })).not.toBeInTheDocument();
});

it.each(['Awaiting approval', 'Approved'] as const)(
  'saves effectiveness independently when %s and keeps manager review read-only',
  async (status) => {
    const initial: Complaint = {
      ...fixture(),
      status,
      approvedRevision: status === 'Approved' ? 1 : undefined,
      approvedAt: status === 'Approved' ? '2026-12-03T09:00:00Z' : undefined,
      actions: [
        {
          id: 'a',
          description: 'Correct recipe',
          causeId: 'c',
          owner: 'Officer',
          due: '2026-12-04',
          proof: '',
          verified: false,
        },
      ],
    };
    const mounted = render(<Harness initial={initial} />);
    fireEvent.click(screen.getByRole('button', { name: 'Effectiveness' }));
    fireEvent.change(screen.getByLabelText('Implementation / verification evidence'), {
      target: { value: 'Signed implementation record' },
    });
    expect(save).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Save effectiveness' }));
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Save effectiveness' })).toBeDisabled(),
    );
    expect(save.mock.calls[0][0]).toMatchObject({ status, summaryReviewed: true });
    mounted.unmount();
    render(<Harness initial={initial} role="Quality Manager" reviewOnly />);
    fireEvent.click(screen.getByRole('button', { name: 'RCA workbench' }));
    expect(screen.getByLabelText('Occurrence conclusion')).toBeDisabled();
    expect(screen.queryByRole('button', { name: /^Save / })).not.toBeInTheDocument();
  },
);

it('allows implementation notes and optional verification during investigation', async () => {
  render(
    <Harness
      initial={{
        ...fixture(),
        actions: [
          {
            id: 'implementation',
            description: 'Update release check',
            causeId: 'cause',
            owner: 'Officer',
            due: '',
            proof: '',
            verified: false,
          },
        ],
      }}
    />,
  );
  fireEvent.click(screen.getByRole('button', { name: 'Effectiveness' }));
  const proof = screen.getByLabelText('Implementation / verification evidence');
  expect(proof).toBeEnabled();
  const verified = screen.getByRole('checkbox', { name: 'Action implemented and verified' });
  expect(verified).toBeDisabled();
  fireEvent.change(proof, { target: { value: 'Procedure updated and checked' } });
  expect(verified).not.toBeChecked();
  fireEvent.click(verified);
  fireEvent.click(screen.getByRole('button', { name: 'Save effectiveness' }));
  await waitFor(() =>
    expect(screen.getByRole('button', { name: 'Save effectiveness' })).toBeDisabled(),
  );
  expect(save.mock.calls[0][0].actions[0]).toMatchObject({
    proof: 'Procedure updated and checked',
    verified: true,
  });
});

it('uploads action evidence, saves the attachment, and supports file-only verification', async () => {
  render(
    <Harness
      initial={{
        ...fixture(),
        actions: [
          {
            id: 'implementation',
            description: 'Update release check',
            causeId: 'cause',
            owner: 'Officer',
            due: '',
            proof: '',
            verified: false,
          },
        ],
      }}
    />,
  );
  fireEvent.click(screen.getByRole('button', { name: 'Effectiveness' }));
  const upload = screen.getByLabelText(/Upload implementation evidence/);
  const photo = new File(['synthetic photograph'], 'completion.jpg', { type: 'image/jpeg' });
  const pdf = new File(['synthetic document'], 'inspection.pdf', { type: 'application/pdf' });
  fireEvent.change(upload, { target: { files: [photo, pdf] } });
  expect(await screen.findByText('completion.jpg')).toBeVisible();
  expect(screen.getByText('inspection.pdf')).toBeVisible();
  expect(storeFile).toHaveBeenCalledWith(expect.any(String), photo, expect.any(String));
  const verified = screen.getByRole('checkbox', { name: 'Action implemented and verified' });
  expect(verified).toBeEnabled();
  fireEvent.click(verified);
  fireEvent.click(screen.getByRole('button', { name: 'Save effectiveness' }));
  await waitFor(() =>
    expect(screen.getByRole('button', { name: 'Save effectiveness' })).toBeDisabled(),
  );
  expect(save.mock.calls[0][0].actions[0]).toMatchObject({
    verified: true,
    proof: '',
    implementationFiles: [
      { name: 'completion.jpg', id: expect.any(String), size: photo.size },
      { name: 'inspection.pdf', id: expect.any(String), size: pdf.size },
    ],
  });
  fireEvent.click(screen.getAllByRole('button', { name: 'Remove attachment' })[0]);
  expect(verified).not.toBeChecked();
  expect(screen.queryByText('completion.jpg')).not.toBeInTheDocument();
});

it('edits supply results before approval and saves files against the selected supply', async () => {
  render(<Harness initial={fixture()} />);
  fireEvent.click(screen.getByRole('button', { name: 'Effectiveness' }));
  const reference = screen.getAllByLabelText('Supply / dispatch reference')[0];
  const result = screen.getAllByLabelText('Verification result')[0];
  const observations = screen.getAllByLabelText('Verification evidence / observations')[0];
  const upload = screen.getByLabelText(/Upload verification evidence for Supply 1/);
  expect(reference).toBeEnabled();
  expect(observations).toBeEnabled();
  expect(upload).toBeDisabled();
  fireEvent.change(reference, { target: { value: 'DISPATCH-001' } });
  fireEvent.change(observations, { target: { value: 'Viscosity meets the agreed specification' } });
  fireEvent.change(result, { target: { value: 'Satisfactory' } });
  expect(upload).toBeEnabled();
  const file = new File(['synthetic supply record'], 'supply-1.pdf', { type: 'application/pdf' });
  fireEvent.change(upload, { target: { files: [file] } });
  expect(await screen.findByText('supply-1.pdf')).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'Save effectiveness' }));
  await waitFor(() =>
    expect(screen.getByRole('button', { name: 'Save effectiveness' })).toBeDisabled(),
  );
  expect(save.mock.calls[0][0].supplies[0]).toMatchObject({
    reference: 'DISPATCH-001',
    result: 'Satisfactory',
    evidence: 'Viscosity meets the agreed specification',
    evidenceFiles: [{ id: expect.any(String), name: 'supply-1.pdf', size: file.size }],
  });
  expect(save.mock.calls[0][0].supplies[1].evidenceFiles).toBeUndefined();
  fireEvent.click(screen.getByRole('button', { name: 'Summary' }));
  fireEvent.click(screen.getByRole('button', { name: 'Effectiveness' }));
  expect(screen.getByText('supply-1.pdf')).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: 'Remove attachment' }));
  expect(screen.queryByText('supply-1.pdf')).not.toBeInTheDocument();
  expect(screen.getAllByLabelText('Verification result')[0]).toHaveValue('Satisfactory');
});
