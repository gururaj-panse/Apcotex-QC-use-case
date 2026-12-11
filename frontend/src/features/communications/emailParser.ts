import PostalMime from 'postal-mime';
import type { EmailMessage } from '../../domain/types';
import { storeFile } from '../../services/files';
import { uid } from '../../lib/format';

export async function parseEmail(file: File, plant = ''): Promise<EmailMessage> {
  if (!/\.eml$/i.test(file.name)) throw new Error(`${file.name}: select an .eml file.`);
  if (file.size > 20 * 1024 * 1024) throw new Error(`${file.name}: exceeds the 20 MB demo limit.`);
  const bytes = await file.arrayBuffer();
  const parsed = await PostalMime.parse(bytes);
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
  const id = uid();
  await storeFile(id, file, plant);
  const attachments = [];
  for (const a of parsed.attachments) {
    const content = a.content instanceof Uint8Array ? new Uint8Array(a.content).buffer : a.content;
    const attachmentId = uid();
    const blob = new Blob([content], { type: a.mimeType });
    await storeFile(attachmentId, blob, plant);
    attachments.push({
      id: attachmentId,
      name: a.filename || 'unnamed-attachment',
      size: blob.size,
    });
  }
  const address = (a: { name?: string; address?: string }) =>
    a.name ? `${a.name} <${a.address ?? ''}>` : (a.address ?? '');
  const list = (values?: { name?: string; address?: string }[]) =>
    (values ?? []).map(address).join(', ');
  return {
    id,
    hash,
    messageId: parsed.messageId ?? '',
    inReplyTo: parsed.inReplyTo ?? '',
    references: parsed.references ?? '',
    subject: parsed.subject ?? '(No subject)',
    from: parsed.from ? address(parsed.from) : '',
    to: list(parsed.to),
    cc: list(parsed.cc),
    date:
      parsed.date && !Number.isNaN(Date.parse(parsed.date))
        ? new Date(parsed.date).toISOString()
        : '',
    body:
      parsed.text ||
      (parsed.html
        ? (new DOMParser().parseFromString(parsed.html, 'text/html').body.textContent ?? '')
        : ''),
    customer: '',
    order: '',
    product: '',
    batch: '',
    reviewed: false,
    original: { id, name: file.name, size: file.size },
    attachments,
  };
}
export function duplicateEmail(incoming: EmailMessage, existing: EmailMessage[]) {
  return existing.some(
    (e) =>
      (e.plant ?? '') === (incoming.plant ?? '') &&
      (e.hash === incoming.hash ||
        (Boolean(incoming.messageId) && e.messageId === incoming.messageId)),
  );
}
export function visibleBody(body: string) {
  const lines = body.split(/\r?\n/);
  const index = lines.findIndex((l) =>
    /^\s*(On .+wrote:|_{5,}|-{2,}\s*Original Message\s*-{2,}|>)/i.test(l),
  );
  return index > 0
    ? { text: lines.slice(0, index).join('\n').trim(), quoted: true }
    : { text: body, quoted: false };
}
export function conversationGroups(emails: EmailMessage[]) {
  const parent = new Map(emails.map((e) => [e.id, e.id]));
  const find = (id: string): string => (parent.get(id) === id ? id : find(parent.get(id)!));
  const byMessageId = new Map(
    emails.filter((e) => e.messageId).map((e) => [`${e.plant ?? ''}|${e.messageId}`, e.id]),
  );
  for (const email of emails) {
    for (const ref of [email.inReplyTo, ...(email.references.match(/<[^>]+>/g) ?? [])]) {
      const other = byMessageId.get(`${email.plant ?? ''}|${ref}`);
      if (other) parent.set(find(email.id), find(other));
    }
  }
  const groups = new Map<string, EmailMessage[]>();
  emails.forEach((e) => {
    const root = find(e.id);
    groups.set(root, [...(groups.get(root) ?? []), e]);
  });
  return [...groups.values()].map((g) =>
    g.sort((a, b) => (Date.parse(a.date) || Infinity) - (Date.parse(b.date) || Infinity)),
  );
}
