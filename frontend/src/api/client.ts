import { API_BASE_URL } from '../utils/constants';
import { getPartnerId } from '../utils/storage';

class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

/** The API sends `{"error": "..."}`; anything else is shown as it came. */
function errorMessage(body: string): string {
  try {
    const parsed = JSON.parse(body);
    return typeof parsed?.error === 'string' ? parsed.error : body;
  } catch {
    return body;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const partnerId = getPartnerId();
  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(partnerId ? { 'X-Partner-Id': partnerId } : {}),
      ...options.headers,
    },
  });

  if (!response.ok) {
    const body = await response.text();
    throw new ApiError(response.status, errorMessage(body) || response.statusText);
  }

  return response.json();
}

export function get<T>(path: string, headers?: Record<string, string>): Promise<T> {
  return request<T>(path, { method: 'GET', headers });
}

export function post<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    body: body ? JSON.stringify(body) : undefined,
  });
}

export function patch<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: 'PATCH',
    body: body ? JSON.stringify(body) : undefined,
  });
}

export function put<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: 'PUT',
    body: body ? JSON.stringify(body) : undefined,
  });
}

/** Whether the same request could work later: no connection, a busy or broken
 *  server. Anything else means the server understood it and said no. */
export function isTemporary(err: unknown): boolean {
  return !(err instanceof ApiError) || err.status === 429 || err.status >= 500;
}

export { ApiError };
