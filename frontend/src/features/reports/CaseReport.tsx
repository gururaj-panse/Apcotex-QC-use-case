import { useEffect, useState, type ReactNode } from 'react';
import { Download, Printer } from 'lucide-react';
import type { Complaint } from '../../domain/types';
import { Badge, Panel } from '../../components/ui';
import { isApproved } from '../../domain/workflow';
import { complaintLabel } from '../../lib/format';

export function CaseReport({ c, actions }: { c: Complaint; actions?: ReactNode }) {
  const [includeAnnex, setIncludeAnnex] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const identity = JSON.stringify([
    c.id,
    c.version,
    c.revision,
    c.status,
    c.approvedAt,
    includeAnnex,
    attempt,
  ]);
  return (
    <>
      {actions}
      <ReportPreview
        key={identity}
        c={c}
        includeAnnex={includeAnnex}
        onIncludeAnnexChange={setIncludeAnnex}
        onRetry={() => setAttempt((value) => value + 1)}
      />
    </>
  );
}

function ReportPreview({
  c,
  includeAnnex,
  onIncludeAnnexChange,
  onRetry,
}: {
  c: Complaint;
  includeAnnex: boolean;
  onIncludeAnnexChange: (value: boolean) => void;
  onRetry: () => void;
}) {
  const [resource, setResource] = useState<{ url: string } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl: string | undefined;
    const query = includeAnnex ? '?include_annex=true' : '';
    void fetch(`/api/v1/complaints/${c.id}/report.pdf${query}`, {
      credentials: 'include',
      cache: 'no-store',
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error('Report could not be loaded. Please retry.');
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        objectUrl = URL.createObjectURL(blob);
        setResource({ url: objectUrl });
      })
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) setError((reason as Error).message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [c.id, includeAnnex]);

  const filename = `${complaintLabel(c).replace(/[<>:"/\\|?*]/g, '-')}-R${c.revision}.pdf`;
  return (
    <>
      <div className="no-print">
        <Panel
          title="RCA/CAPA report"
          description="MKF3/R01 corrective action form following the Altek reference. Preview, download and print the same PDF."
        >
          <Badge tone={isApproved(c) ? 'teal' : 'amber'}>
            {isApproved(c) ? `Approved · revision ${c.approvedRevision}` : 'Draft · not approved'}
          </Badge>
          <label className="check-field">
            <input
              type="checkbox"
              checked={includeAnnex}
              onChange={(event) => onIncludeAnnexChange(event.target.checked)}
            />
            Include internal traceability annex
          </label>
          {resource && (
            <div className="button-row">
              <a className="button primary" href={resource.url} download={filename}>
                <Download size={16} />
                Download RCA/CAPA PDF
              </a>
              <a className="button" href={resource.url} target="_blank" rel="noopener noreferrer">
                <Printer size={16} />
                Open PDF / print
              </a>
            </div>
          )}
          {loading && <p role="status">Preparing report preview…</p>}
          {error && (
            <>
              <p className="error" role="alert">
                {error}
              </p>
              <button className="button" onClick={onRetry}>
                Retry report
              </button>
            </>
          )}
        </Panel>
      </div>
      {resource && (
        <div className="report-document pdf-report-preview">
          <iframe src={resource.url} title="RCA/CAPA report preview" />
          <p className="small muted no-print">
            If the embedded viewer is unavailable, use Open PDF / print or download the report
            above.
          </p>
        </div>
      )}
    </>
  );
}
