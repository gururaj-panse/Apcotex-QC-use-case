import { downloadBlob } from '../lib/format';
import { ApiError } from './api/client';

export async function storeFile(id: string, file: Blob, plant: string) {
  if (!['Valia', 'Taloja'].includes(plant)) throw new Error('Choose a plant before uploading.');
  const form = new FormData();
  form.append('file', file, file instanceof File ? file.name : 'source');
  const response = await fetch(`/api/v1/files/${id}?plant=${encodeURIComponent(plant)}`, {
    method: 'PUT',
    credentials: 'include',
    headers: { 'X-Requested-With': 'Apcotex' },
    body: form,
  });
  if (!response.ok)
    throw new ApiError(`File storage failed (${response.status}).`, response.status);
}
export async function downloadFile(id: string, name: string) {
  const response = await fetch(`/api/v1/files/${id}`, { credentials: 'include' });
  if (!response.ok) throw new Error(`Source download failed (${response.status}).`);
  downloadBlob(await response.blob(), name);
}
