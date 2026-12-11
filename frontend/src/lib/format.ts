import type { Complaint } from '../domain/types';

export const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
export const dateLabel = (value: string) =>
  value && !Number.isNaN(Date.parse(value))
    ? new Intl.DateTimeFormat('en-IN', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        timeZone: 'Asia/Kolkata',
      }).format(new Date(value))
    : 'Not provided';
export const uid = () => crypto.randomUUID();
export const daysOpen = (date: string) =>
  Math.max(0, Math.floor((Date.now() - Date.parse(date)) / 86_400_000));
export function downloadBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export const csvCell = (value: unknown) =>
  `"${String(value ?? '')
    .replace(/^[=+@\-\t\r]/, "'$&")
    .replaceAll('"', '""')}"`;
export function complaintLabel(c: Pick<Complaint, 'id' | 'customer' | 'batch' | 'product'>) {
  if (!c.id.startsWith('HIST-')) return c.id;
  return `${c.customer?.trim() || 'Historical complaint'} · ${c.batch?.trim() || c.product?.trim() || 'Batch not recorded'}`;
}
