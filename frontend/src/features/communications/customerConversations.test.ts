import { expect, it } from 'vitest';
import type { Complaint } from '../../domain/types';
import { newComplaint, seedData } from '../../services/mock/seed';
import { customerConversations } from './customerConversations';

it('keeps independent emails for the same customer and batch together without joining other batches or customers', () => {
  const base = {
    ...seedData().emails[0],
    id: 'first',
    plant: 'Valia',
    customer: 'ACME Latex',
    batch: 'LOT-1',
    messageId: '<first>',
    inReplyTo: '',
    references: '',
    subject: 'Initial notice',
  };
  const reply = {
    ...base,
    id: 'reply',
    customer: ' acme  latex ',
    messageId: '<reply>',
    inReplyTo: '<first>',
    subject: 'Unique reply subject',
  };
  const independent = { ...base, id: 'other', messageId: '<other>' };
  const otherBatch = { ...reply, id: 'batch-2', messageId: '<batch-2>', batch: 'LOT-2' };
  const otherCustomer = { ...reply, id: 'beta', messageId: '<beta>', customer: 'Beta' };
  const emails = [base, reply, independent, otherBatch, otherCustomer];

  const customers = customerConversations(emails, []);
  expect(customers.map((customer) => customer.name)).toEqual(['ACME Latex', 'Beta']);
  expect(customers[0].sections.map((section) => section.label)).toEqual([
    'Batch LOT-1',
    'Batch LOT-2',
  ]);
  expect(customers[0].sections[0].threads.map((thread) => thread.map((email) => email.id))).toEqual(
    [['first', 'reply'], ['other']],
  );
  const matches = customerConversations(emails, [], 'unique reply subject');
  expect(matches[0].sections[0].threads[0].map((email) => email.id)).toEqual(['first', 'reply']);
});

it('uses existing complaint links for older unassigned messages and leaves unknown customers separate', () => {
  const base = { ...seedData().emails[0], plant: 'Valia', customer: '', batch: '' };
  const linked = { ...base, id: 'linked' };
  const unknown = { ...base, id: 'unknown' };
  const complaint: Complaint = {
    ...newComplaint(),
    id: 'QC-01',
    customer: 'Acme',
    site: 'Valia',
    batch: '',
    emailIds: ['linked'],
  };

  const customers = customerConversations([unknown, linked], [complaint]);
  expect(customers.map((customer) => customer.name)).toEqual(['Acme', 'Unassigned customer']);
  expect(customers[0].sections[0].label).toBe('Complaint QC-01');
  expect(customers[1].sections[0].threads[0][0].id).toBe('unknown');
  expect(
    customerConversations([linked], [{ ...complaint, batch: 'LOT-9' }])[0].sections[0].label,
  ).toBe('Batch LOT-9');
});
