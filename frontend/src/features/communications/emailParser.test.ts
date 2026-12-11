import { describe, expect, it, vi } from 'vitest';
import { webcrypto } from 'node:crypto';
import { conversationGroups, duplicateEmail, parseEmail, visibleBody } from './emailParser';
import { seedData } from '../../services/mock/seed';
import { storeFile } from '../../services/files';
vi.mock('../../services/files', () => ({ storeFile: vi.fn().mockResolvedValue(undefined) }));

describe('email ingestion', () => {
  it('parses MIME headers, identifiers and attachment while preserving originals', async () => {
    vi.stubGlobal('crypto', webcrypto);
    const source =
      'From: Customer <customer@example.invalid>\r\nTo: quality@example.invalid\r\nCc: sales@example.invalid\r\nSubject: Batch query\r\nMessage-ID: <m1@example.invalid>\r\nDate: Wed, 18 Nov 2026 09:00:00 +0530\r\nMIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary="sample"\r\n\r\n--sample\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nPlease confirm batch allocation.\r\n--sample\r\nContent-Type: text/plain\r\nContent-Disposition: attachment; filename="batch.txt"\r\n\r\nBatch 123\r\n--sample--';
    const bytes = new TextEncoder().encode(source);
    const file = {
      name: 'sample.eml',
      size: bytes.length,
      arrayBuffer: async () => bytes.buffer,
    } as File;
    const result = await parseEmail(file);
    expect(result.messageId).toBe('<m1@example.invalid>');
    expect(result.cc).toContain('sales@example.invalid');
    expect(result.body).toContain('Please confirm');
    expect(result.attachments[0].name).toBe('batch.txt');
    expect(storeFile).toHaveBeenCalledTimes(2);
    expect(result.reviewed).toBe(false);
    vi.unstubAllGlobals();
  });
  it('deduplicates by message ID or hash and threads replies without merging subjects alone', () => {
    const base = seedData().emails[0];
    expect(duplicateEmail({ ...base, id: 'new' }, [base])).toBe(true);
    const reply = {
      ...base,
      id: 'reply',
      hash: 'other',
      messageId: '<reply>',
      inReplyTo: base.messageId,
    };
    const unrelated = {
      ...base,
      id: 'unrelated',
      hash: 'third',
      messageId: '<unrelated>',
      inReplyTo: '',
    };
    expect(
      conversationGroups([base, reply, unrelated])
        .map((g) => g.length)
        .sort(),
    ).toEqual([1, 2]);
  });
  it('collapses quoted content without removing the source body', () => {
    const body = 'New finding\n\nOn Wednesday customer wrote:\n> Earlier content';
    expect(visibleBody(body)).toEqual({ text: 'New finding', quoted: true });
    expect(body).toContain('Earlier content');
  });
  it('never joins message identifiers or duplicates across plants', () => {
    const base = { ...seedData().emails[0], plant: 'Valia' };
    const other = { ...base, id: 'other-plant', plant: 'Taloja', inReplyTo: base.messageId };
    expect(conversationGroups([base, other])).toHaveLength(2);
    expect(duplicateEmail(other, [base])).toBe(false);
  });
});
