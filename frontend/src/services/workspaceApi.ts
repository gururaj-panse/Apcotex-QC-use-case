import { apiRequest } from './api/client';
import type { Complaint, WorkspaceData } from '../domain/types';

export interface ContextCoverage {
  id: string;
  name: string;
  included_sections: number;
  total_sections: number;
  omitted_sections: number;
  excerpt_count?: number;
  compacted_sections?: number;
}
export type HistoricalPlantScope = 'both' | 'Valia' | 'Taloja';

export const loadWorkspace = () => apiRequest<WorkspaceData>('/workspace');
export const createComplaint = (data: Complaint) =>
  apiRequest<Complaint>('/complaints', { method: 'POST', body: JSON.stringify(data) });
export const updateComplaint = (data: Complaint, version: number) =>
  apiRequest<Complaint>(`/complaints/${data.id}`, {
    method: 'PUT',
    body: JSON.stringify({ data, expected_version: version }),
  });
export const reviewComplaint = (
  id: string,
  version: number,
  action: string,
  comment = '',
  attest = false,
) =>
  apiRequest<Complaint>(`/complaints/${id}/review`, {
    method: 'POST',
    body: JSON.stringify({ expected_version: version, action, comment, attest }),
  });
export const runGeneration = (
  id: string,
  task: 'rca' | 'capa',
  version: number,
  filters: Record<string, string> = {},
  plantScope?: HistoricalPlantScope,
  causeId?: string,
) =>
  apiRequest<{
    complaint: Complaint;
    run_id: string;
    retrieved: unknown[];
    context_coverage: ContextCoverage[];
  }>(`/complaints/${id}/generate/${task}`, {
    method: 'POST',
    body: JSON.stringify({
      expected_version: version,
      filters,
      plant_scope: plantScope,
      cause_id: causeId,
    }),
    signal: AbortSignal.timeout(360000),
  });
