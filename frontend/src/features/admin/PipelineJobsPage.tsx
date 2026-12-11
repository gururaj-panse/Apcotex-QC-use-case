import { useEffect, useState } from 'react';
import { apiRequest } from '../../services/api/client';
import { Panel, Badge, PageHeader } from '../../components/ui';
import { useWorkspace } from '../../app/WorkspaceProvider';
import { complaintLabel } from '../../lib/format';
interface Job {
  id: string;
  kind: string;
  target_id: string;
  status: string;
  attempts: number;
  error_code: string | null;
  details: unknown;
}
export function PipelineJobsPage() {
  const { data } = useWorkspace();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [error, setError] = useState('');
  function load() {
    return apiRequest<Job[]>('/jobs')
      .then(setJobs)
      .catch((e) => setError(e.message));
  }
  useEffect(() => {
    void load();
  }, []);
  async function retry(id: string) {
    try {
      await apiRequest(`/jobs/${id}/retry`, { method: 'POST' });
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  async function reindex() {
    try {
      const result = await apiRequest<{ queued: number }>('/knowledge/reindex', { method: 'POST' });
      setError(`${result.queued} eligible cases queued for indexing.`);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <>
      <PageHeader
        title="Ingestion & indexing jobs"
        description="Monitor job status, retry failed or blocked jobs, and reindex approved knowledge."
        actions={
          <>
            <button className="button" onClick={() => void reindex()}>
              Reindex approved knowledge
            </button>
            <button className="button" onClick={() => void load()}>
              Refresh
            </button>
          </>
        }
      />
      <Panel>
        {error && <p className="error">{error}</p>}
        <p>
          {jobs.filter((j) => j.status === 'succeeded').length} succeeded ·{' '}
          {jobs.filter((j) => j.status === 'blocked' || j.status === 'failed').length} need
          attention
        </p>
        {jobs.map((j) => (
          <details key={j.id} className="editor-card">
            <summary>
              {j.kind} ·{' '}
              {(() => {
                const complaint = data.complaints.find((c) => c.id === j.target_id);
                return complaint
                  ? complaintLabel(complaint)
                  : j.target_id.startsWith('HIST-')
                    ? 'Historical complaint'
                    : j.target_id;
              })()}{' '}
              <Badge>{j.status}</Badge>
            </summary>
            <p className="small">
              Job {j.id} · {j.attempts} attempts · {j.error_code ?? 'No error'}
            </p>
            <pre className="source-inspection">{JSON.stringify(j.details, null, 2)}</pre>
            {['failed', 'blocked'].includes(j.status) && (
              <button className="button" onClick={() => void retry(j.id)}>
                Retry job
              </button>
            )}
          </details>
        ))}
      </Panel>
    </>
  );
}
