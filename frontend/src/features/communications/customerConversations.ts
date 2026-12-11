import type { Complaint, EmailMessage } from '../../domain/types';
import { complaintLabel } from '../../lib/format';
import { conversationGroups } from './emailParser';

export function associationKey(value: string) {
  return value.trim().replace(/\s+/g, ' ').toLowerCase();
}

interface ConversationSection {
  key: string;
  label: string;
  plant: string;
  threads: EmailMessage[][];
}

interface CustomerConversations {
  key: string;
  name: string;
  sections: ConversationSection[];
}

export function customerConversations(
  emails: EmailMessage[],
  complaints: Complaint[],
  query = '',
): CustomerConversations[] {
  const links = new Map<string, Complaint[]>();
  for (const complaint of complaints) {
    for (const id of complaint.emailIds) {
      const linked = links.get(id) ?? [];
      linked.push(complaint);
      links.set(id, linked);
    }
  }

  const customers = new Map<
    string,
    {
      name: string;
      sections: Map<string, { label: string; plant: string; emails: EmailMessage[] }>;
    }
  >();
  for (const email of emails) {
    const linked = (links.get(email.id) ?? []).filter(
      (complaint) => complaint.site === email.plant,
    );
    const linkedCustomers = new Set(linked.map((complaint) => associationKey(complaint.customer)));
    // Legacy email metadata can be blank. Only fall back to an unambiguous explicit case link.
    const customer =
      email.customer.trim() || (linkedCustomers.size === 1 ? linked[0].customer : '');
    const key = associationKey(customer);
    const cases = linked.filter((complaint) => key && associationKey(complaint.customer) === key);
    const linkedBatches = new Set(cases.map((complaint) => associationKey(complaint.batch)));
    const batch = email.batch.trim() || (linkedBatches.size === 1 ? cases[0].batch.trim() : '');
    const singleCase = cases.length === 1 ? cases[0] : undefined;
    const label = batch
      ? `Batch ${batch}`
      : singleCase
        ? `Complaint ${complaintLabel(singleCase)}`
        : 'No batch or complaint assigned';
    const plant = email.plant ?? '';
    const sectionKey = JSON.stringify([
      plant,
      batch ? ['batch', associationKey(batch)] : ['case', singleCase?.id],
    ]);

    const customerGroup = customers.get(key) ?? {
      name: customer || 'Unassigned customer',
      sections: new Map(),
    };
    customers.set(key, customerGroup);
    const section = customerGroup.sections.get(sectionKey) ?? { label, plant, emails: [] };
    section.emails.push(email);
    customerGroup.sections.set(sectionKey, section);
  }

  const search = associationKey(query);
  return [...customers]
    .map(([key, customer]) => ({
      key,
      name: customer.name,
      sections: [...customer.sections]
        .map(([key, { label, plant, emails }]) => ({
          key,
          label,
          plant,
          threads: conversationGroups(emails).filter((thread) =>
            associationKey(
              [
                customer.name,
                label,
                plant,
                ...thread.flatMap((email) => [
                  email.subject,
                  email.from,
                  email.order,
                  email.batch,
                  ...(links.get(email.id) ?? []).map(complaintLabel),
                ]),
              ].join(' '),
            ).includes(search),
          ),
        }))
        .filter((section) => section.threads.length > 0)
        .sort((a, b) => a.label.localeCompare(b.label) || a.plant.localeCompare(b.plant)),
    }))
    .filter((customer) => customer.sections.length > 0)
    .sort((a, b) => Number(!a.key) - Number(!b.key) || a.name.localeCompare(b.name));
}
