import { apiRequest } from './api/client';

export interface ParameterSummary {
  source_id: string;
  name: string;
  sheet: string;
  unit: string;
  original_unit: string;
  batch: string;
  mean: string | null;
  min: string | null;
  max: string | null;
  value: string | null;
  count: number;
  excluded_rows: number[];
  locators: { row: number; column: number }[];
  sample_context?: Record<string, string>;
  specification?: {
    text: string;
    status: string | null;
    locator: { row: number; column: number };
  };
}
export interface ComparisonRow {
  key: string;
  section: 'dcs' | 'batch_processing';
  parameter: string;
  unit: string;
  complaint: ParameterSummary | null;
  reference: ParameterSummary | null;
  reference_basis: 'ok_batch' | 'stored_ok_batch' | 'workbook_specification' | null;
  reference_specification?: NonNullable<ParameterSummary['specification']> & { sheet: string };
  source_candidates: ParameterSummary[][];
  difference: string | null;
  percent_difference: string | null;
  difference_unit: string;
  status: 'Compared' | 'Needs review' | 'Not comparable';
  notes: string[];
}
export interface WorkbookComparison {
  comparison_key: string;
  sources: { source_id: string; name: string; sha256: string }[];
  rows: ComparisonRow[];
  warnings: string[];
  selected_batches: { complaint: string; reference: string };
}
export interface WorkbookComparisons {
  reports: WorkbookComparison[];
  pending: string[];
  failed: string[];
  unrecognized?: string[];
}
export function getWorkbookComparisons(id: string, signal: AbortSignal) {
  return apiRequest<WorkbookComparisons>(`/complaints/${id}/compare/workbooks`, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),
  });
}
