import type { Complaint } from '../../domain/types';

export function complaintCategory(complaint: Complaint) {
  const category = complaint.category?.trim();
  return !category || category.toLowerCase() === 'unclassified' ? 'Unclassified' : category;
}

export function rankComplaints(complaints: Complaint[], labelFor: (c: Complaint) => string) {
  const counts = new Map<string, number>();
  for (const complaint of complaints) {
    const label = labelFor(complaint).trim();
    if (label) counts.set(label, (counts.get(label) ?? 0) + 1);
  }
  return [...counts]
    .map(([label, count]) => ({ label, count }))
    .sort((a, b) => b.count - a.count || a.label.localeCompare(b.label));
}

function calendarDate(value: string | undefined) {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
  const milliseconds = Date.parse(value);
  return Number.isFinite(milliseconds) && new Date(milliseconds).toISOString().startsWith(value)
    ? milliseconds
    : null;
}

const millisecondsPerDay = 86_400_000;

export function complaintAgeing(complaints: Complaint[], today: string) {
  const asOf = Date.parse(today);
  const buckets = [
    { label: '0–7 days', count: 0 },
    { label: '8–15 days', count: 0 },
    { label: '16–30 days', count: 0 },
    { label: 'Over 30 days', count: 0 },
    { label: 'Received date unavailable', count: 0 },
  ];
  for (const complaint of complaints) {
    if (complaint.status === 'Closed') continue;
    const received = calendarDate(complaint.date);
    if (received === null || received > asOf) {
      buckets[4].count++;
      continue;
    }
    const days = (asOf - received) / millisecondsPerDay;
    buckets[days <= 7 ? 0 : days <= 15 ? 1 : days <= 30 ? 2 : 3].count++;
  }
  return buckets;
}

export function capaProgress(complaints: Complaint[], today: string) {
  const asOf = Date.parse(today);
  return complaints
    .flatMap((complaint) =>
      (complaint.actions ?? [])
        .filter((action) => action.included !== false && action.description.trim())
        .map((action) => {
          const due = calendarDate(action.due);
          const completed =
            action.verified && Boolean(action.proof?.trim() || action.implementationFiles?.length);
          const overdueDays =
            !completed && due !== null ? Math.max(0, (asOf - due) / millisecondsPerDay) : 0;
          const status = completed ? 'Completed' : overdueDays > 0 ? 'Overdue' : 'Pending';
          return { complaint, action, due, status, overdueDays };
        }),
    )
    .sort(
      (a, b) =>
        b.overdueDays - a.overdueDays ||
        (a.due ?? Number.MAX_SAFE_INTEGER) - (b.due ?? Number.MAX_SAFE_INTEGER),
    );
}
