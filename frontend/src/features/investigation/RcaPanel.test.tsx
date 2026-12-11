import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { RcaPanel } from './RcaPanel';
import { newComplaint } from '../../services/mock/seed';

vi.mock('./GenerationControls', () => ({ GenerationControls: () => null }));

it('shows the generated hypothesis and gaps without rewriting the model conclusions', () => {
  const c = newComplaint();
  c.occurrence = 'Undetermined; controlled testing is still required.';
  c.escape = 'The release sequence needs verification.';
  c.rcaAssessment = {
    status: 'Insufficient evidence',
    probable_cause: 'Possible recipe mismatch',
    supporting_findings: ['A recipe discrepancy was reported'],
    evidence_refs: ['source-1'],
    confidence: 'Low',
    confidence_basis: 'No controlled test supplied',
    missing_evidence: ['Verify the applied recipe'],
  };
  render(<RcaPanel c={c} update={vi.fn()} editable onPlantScopeChange={vi.fn()} />);
  expect(screen.getByText('Possible recipe mismatch', { exact: false })).toBeInTheDocument();
  expect(screen.getByText('Verify the applied recipe')).toBeInTheDocument();
  expect(screen.getByDisplayValue(c.occurrence)).toBeInTheDocument();
  expect(screen.getByDisplayValue(c.escape)).toBeInTheDocument();
});
