export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}
async function apiResponse(path: string, options: RequestInit) {
  const response = await fetch(`${import.meta.env.VITE_API_BASE_URL ?? '/api/v1'}${path}`, {
    ...options,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      'X-Requested-With': 'Apcotex',
      ...options.headers,
    },
    signal: options.signal ?? AbortSignal.timeout(30000),
  });
  if (response.status === 401) window.dispatchEvent(new Event('auth-expired'));
  if (!response.ok) {
    const payload: { detail?: unknown } | null = await response.json().catch(() => null);
    throw new ApiError(
      typeof payload?.detail === 'string'
        ? payload.detail
        : Array.isArray(payload?.detail) && payload.detail.every((item) => typeof item === 'string')
          ? payload.detail.join('. ')
          : `Request failed (${response.status}). Check the current record and try again.`,
      response.status,
    );
  }
  return response;
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  return (await apiResponse(path, options)).json() as Promise<T>;
}

export async function apiBlob(path: string, options: RequestInit): Promise<Blob> {
  return (await apiResponse(path, options)).blob();
}
