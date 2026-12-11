import { useState, type FormEvent } from 'react';
import { Mail } from 'lucide-react';
import type { Complaint } from '../../domain/types';
import { Field, Panel } from '../../components/ui';
import { complaintLabel, downloadBlob } from '../../lib/format';
import { apiBlob } from '../../services/api/client';

export function OutlookReportDraft({ c }: { c: Complaint }) {
  const [preparing, setPreparing] = useState(false);
  const [downloaded, setDownloaded] = useState(false);
  const [error, setError] = useState('');
  const path = `/complaints/${c.id}/report`;

  async function prepareDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setPreparing(true);
    setDownloaded(false);
    setError('');
    try {
      const draft = await apiBlob(`${path}/outlook-draft`, {
        method: 'POST',
        body: JSON.stringify({
          expected_version: c.version ?? 1,
          recipient: fields.get('recipient'),
          subject: fields.get('subject'),
          message: fields.get('message'),
        }),
      });
      const label = c.id.startsWith('HIST-') ? 'rca-capa' : c.id;
      downloadBlob(draft, `${label}-R${c.revision}-Outlook.eml`);
      setDownloaded(true);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setPreparing(false);
    }
  }

  return (
    <Panel title="Email approved report in Outlook" className="no-print">
      <form onSubmit={(event) => void prepareDraft(event)}>
        <div className="form-grid">
          <Field label="Recipient email">
            <input type="email" name="recipient" maxLength={254} required />
          </Field>
          <Field label="Subject">
            <input
              name="subject"
              defaultValue={`Approved RCA/CAPA report for ${complaintLabel(c)}`.slice(0, 255)}
              maxLength={255}
              required
            />
          </Field>
        </div>
        <Field label="Message">
          <textarea
            name="message"
            rows={4}
            maxLength={10000}
            defaultValue="Please find the approved RCA/CAPA report attached."
          />
        </Field>
        <button type="submit" className="button primary" disabled={preparing}>
          <Mail size={17} />
          {preparing ? 'Preparing Outlook draft…' : 'Download Outlook draft with PDF'}
        </button>
        {downloaded && (
          <p role="status">
            Open the downloaded .eml in Outlook, check the recipient and attachment, and select
            Send.
          </p>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </form>
      <p className="small muted">
        For Outlook on the web, download the RCA/CAPA PDF with the internal annex unchecked and
        attach it to a new message.
      </p>
    </Panel>
  );
}
