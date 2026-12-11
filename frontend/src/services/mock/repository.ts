import type { WorkspaceData } from '../../domain/types';
import { seedData } from './seed';

const KEY = 'apcotex-workspace-v1';
export function loadWorkspace(): WorkspaceData {
  const saved = localStorage.getItem(KEY);
  if (!saved) return seedData();
  try {
    const parsed: unknown = JSON.parse(saved);
    if (
      !parsed ||
      typeof parsed !== 'object' ||
      !('version' in parsed) ||
      parsed.version !== 1 ||
      !('complaints' in parsed) ||
      !Array.isArray(parsed.complaints) ||
      !('emails' in parsed) ||
      !Array.isArray(parsed.emails) ||
      !('settings' in parsed)
    )
      throw new Error();
    return parsed as WorkspaceData;
  } catch {
    throw new Error(
      'Saved demo data could not be read. Export browser storage before clearing the apcotex-workspace-v1 key.',
    );
  }
}
export function saveWorkspace(data: WorkspaceData) {
  try {
    localStorage.setItem(KEY, JSON.stringify(data));
  } catch {
    throw new Error('Could not save changes. Browser storage may be full or disabled.');
  }
}
