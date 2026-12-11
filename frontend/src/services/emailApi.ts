import type { EmailMessage } from '../domain/types';
export async function importEmailFiles(
  files: File[],
  plant: string,
  { customer, batch }: { customer: string; batch: string },
) {
  if (!['Valia', 'Taloja'].includes(plant))
    throw new Error('Choose a plant before importing emails.');
  const form = new FormData();
  form.set('customer', customer);
  form.set('batch', batch);
  files.forEach((f) => form.append('files', f));
  const response = await fetch(`/api/v1/communications/import?plant=${encodeURIComponent(plant)}`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'X-Requested-With': 'Apcotex' },
    body: form,
  });
  if (!response.ok) throw new Error(`Email import failed (${response.status}).`);
  return response.json() as Promise<
    { name: string; status: string; reason?: string; message?: EmailMessage }[]
  >;
}
