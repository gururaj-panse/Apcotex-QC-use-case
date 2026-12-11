import type { Action, Complaint, Role } from './types';

export const isApproved = (c: Complaint) =>
  c.approvedRevision === c.revision &&
  Boolean(c.approvedAt) &&
  ['Approved', 'Closed'].includes(c.status);
export const isHistoricalEligible = isApproved;
export const canEdit = (role: Role, c: Complaint) =>
  role === 'Quality Officer' && ['Investigation', 'Returned'].includes(c.status);
export const canEditEffectiveness = (role: Role, c: Complaint) =>
  role === 'Quality Officer' && c.status !== 'Closed';

export function missingCapaFields(action: Action, causes: Complaint['causes']) {
  const fields: string[] = [];
  if (!action.description.trim()) fields.push('action description');
  if (!causes.some((cause) => cause.id === action.causeId && cause.status !== 'Eliminated'))
    fields.push('a current linked cause');
  if (!action.owner.trim()) fields.push('responsible owner');
  if (!action.due?.trim()) fields.push('target date');
  return fields;
}

export function submissionErrors(c: Complaint): string[] {
  const errors: string[] = [];
  if (!c.summaryReviewed) errors.push('Review the complaint summary.');
  if (!c.causes.some((x) => x.status === 'Validated' && x.evidence.trim()))
    errors.push('Validate at least one cause with current-case evidence.');
  if (c.causes.some((x) => !x.description.trim()))
    errors.push('Complete or remove empty cause rows.');
  if (!c.occurrence.trim() || !c.escape.trim())
    errors.push('Complete occurrence and outflow conclusions.');
  if (!c.actions.some((action) => action.included !== false)) {
    errors.push('Include at least one action in CAPA & actions.');
  }
  for (const [index, action] of c.actions.entries()) {
    if (action.included === false) continue;
    const fields = missingCapaFields(action, c.causes);
    if (fields.length) errors.push(`CAPA Action ${index + 1} needs ${fields.join(', ')}.`);
  }
  return errors;
}
export function closureErrors(c: Complaint): string[] {
  const errors: string[] = [];
  const actions = c.actions.filter((a) => a.included !== false);
  if (!isApproved(c)) errors.push('Combined manager approval is required.');
  if (
    !actions.length ||
    actions.some((a) => !a.verified || (!a.proof.trim() && !a.implementationFiles?.length))
  )
    errors.push('Verify all CAPA actions and record implementation evidence.');
  if (
    c.supplies.length !== 3 ||
    c.supplies.some(
      (s) =>
        s.result !== 'Satisfactory' ||
        !s.reference.trim() ||
        (!s.evidence.trim() && !s.evidenceFiles?.length),
    )
  )
    errors.push('Record three satisfactory supplies with references and verification evidence.');
  return errors;
}
export function emailPredatesComplaint(emailDate: string, complaintDate: string) {
  return (
    Boolean(emailDate) &&
    !Number.isNaN(Date.parse(emailDate)) &&
    Date.parse(emailDate) <= Date.parse(`${complaintDate}T23:59:59+05:30`)
  );
}
