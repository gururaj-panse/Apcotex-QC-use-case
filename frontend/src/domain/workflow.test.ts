import { describe, expect, it } from 'vitest';
import {
  canEdit,
  closureErrors,
  emailPredatesComplaint,
  isHistoricalEligible,
  submissionErrors,
} from './workflow';
import { seedData } from '../services/mock/seed';

describe('approved business lifecycle', () => {
  it('makes combined approval eligible while effectiveness is still pending', () => {
    const c = seedData().complaints.find((c) => c.status === 'Approved')!;
    expect(isHistoricalEligible(c)).toBe(true);
    expect(closureErrors(c)).not.toHaveLength(0);
  });
  it('excludes pending, returned, and revised packages from eligibility', () => {
    const data = seedData();
    for (const c of data.complaints.filter((c) => !['Approved', 'Closed'].includes(c.status)))
      expect(isHistoricalEligible(c)).toBe(false);
    const approved = data.complaints.find((c) => c.status === 'Approved')!;
    expect(isHistoricalEligible({ ...approved, revision: approved.revision + 1 })).toBe(false);
  });
  it('requires three verified supplies but leaves customer feedback optional', () => {
    const c = seedData().complaints.find((c) => c.status === 'Closed')!;
    expect(c.feedback).toBe('');
    expect(closureErrors(c)).toEqual([]);
    expect(closureErrors({ ...c, supplies: c.supplies.slice(0, 2) })).not.toEqual([]);
    expect(
      closureErrors({
        ...c,
        supplies: c.supplies.map((s, i) => (i === 0 ? { ...s, result: 'Unsatisfactory' } : s)),
      }),
    ).not.toEqual([]);
  });
  it('requires linked, owned CAPA actions and an evidence-supported cause', () => {
    const c = seedData().complaints.find((c) => c.status === 'Awaiting approval')!;
    expect(submissionErrors(c)).toEqual([]);
    expect(
      submissionErrors({ ...c, causes: c.causes.map((a) => ({ ...a, evidence: '' })) }),
    ).not.toEqual([]);
    expect(
      submissionErrors({ ...c, actions: c.actions.map((a) => ({ ...a, causeId: 'missing' })) }),
    ).not.toEqual([]);
  });
  it('restricts content editing to officers before review', () => {
    const c = seedData().complaints[0];
    expect(canEdit('Quality Officer', c)).toBe(true);
    expect(canEdit('Quality Manager', c)).toBe(false);
    expect(canEdit('Quality Officer', { ...c, status: 'Awaiting approval' })).toBe(false);
  });
  it('does not link post-complaint or undated messages', () => {
    expect(emailPredatesComplaint('2026-11-18T08:00:00Z', '2026-11-20')).toBe(true);
    expect(emailPredatesComplaint('2026-11-21T08:00:00Z', '2026-11-20')).toBe(false);
    expect(emailPredatesComplaint('', '2026-11-20')).toBe(false);
  });
});
