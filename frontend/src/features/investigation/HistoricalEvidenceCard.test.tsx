import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { HistoricalEvidenceCard } from './HistoricalEvidenceCard';

it('presents customer/batch and clean text while retaining provenance in collapsed details', () => {
  const source = {
    customer: 'Example Customer',
    batch: 'LOT-568-01',
    product: 'APCOTEX SR 568-HS',
    plant: 'Taloja',
    section: 'complaint',
    complaint_id: 'HIST-internal-reference',
    version: 2,
    historical_test_approval: true,
    legacy_status: 'Open',
    text: '[TEST-ONLY approval; technical findings not independently validated; original source status: Open]\nCustomer reported lump formation.',
    source_refs: [
      { name: 'Register.xlsx', sheet: 'Complaints', row: 4, id: 'source-id', sha256: 'checksum' },
    ],
  };
  const { container } = render(<HistoricalEvidenceCard source={source} />);
  expect(screen.getByRole('heading', { name: 'Example Customer' })).toBeVisible();
  expect(screen.getByText('LOT-568-01', { exact: false })).toBeVisible();
  expect(screen.getByText('Customer reported lump formation.')).toBeVisible();
  expect(screen.queryByText(/\[TEST-ONLY approval/)).not.toBeInTheDocument();
  expect(container.querySelector('details')).not.toHaveAttribute('open');
  expect(screen.queryByText(/HIST-internal-reference/)).not.toBeInTheDocument();
  expect(container.textContent).not.toContain('HIST-');
  expect(screen.getByText('Record version 2')).toBeInTheDocument();
  expect(screen.getByText('Register.xlsx')).toBeInTheDocument();
  expect(source.complaint_id).toBe('HIST-internal-reference');
  expect(source.text).toContain('[TEST-ONLY approval');
});

it('uses honest fallbacks for missing identity fields and preserves ordinary source text', () => {
  render(<HistoricalEvidenceCard source={{ text: '[Customer note] Trial failed.' }} />);
  expect(screen.getByRole('heading', { name: 'Customer not recorded' })).toBeVisible();
  expect(screen.getByText('[Customer note] Trial failed.')).toBeVisible();
  expect(screen.getByText('Similarity unavailable')).toBeVisible();
});

it.each([
  [0.824, '82.4%'],
  [0.42, '42.0%'],
  [0, '0.0%'],
  [-0.2, '0.0%'],
  [1.00000001, '100.0%'],
])('shows absolute cosine score %s as %s without inflating the top result', (score, expected) => {
  render(<HistoricalEvidenceCard source={{ customer: 'Example', score }} />);
  expect(screen.getByText(`Semantic similarity ${expected}`)).toBeVisible();
});

it.each([null, undefined, NaN, Infinity, '0.82'])(
  'does not invent similarity for invalid score %s',
  (score) => {
    render(<HistoricalEvidenceCard source={{ score }} />);
    expect(screen.getByText('Similarity unavailable')).toBeVisible();
  },
);
