const TOKEN_KEY = 'spendwise_access_token';
const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '/api/v1';

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function parseErrorMessage(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === 'string') return data.detail;
    if (Array.isArray(data?.detail)) return data.detail.map((d: any) => d.msg || String(d)).join('; ');
    return res.statusText || 'Request failed';
  } catch {
    return res.statusText || `HTTP ${res.status}`;
  }
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (!(options.body instanceof FormData) && options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && token) {
    setToken(null);
    window.dispatchEvent(new Event('spendwise:unauthorized'));
  }

  if (!res.ok) {
    throw new ApiError(await parseErrorMessage(res), res.status);
  }

  if (res.status === 204) return undefined as T;
  const contentType = res.headers.get('content-type') || '';
  if (!contentType.includes('application/json')) {
    throw new ApiError('Unexpected non-JSON response received from server.', res.status);
  }
  return (await res.json()) as T;
}

export function sanitizeDownloadFilename(
  disposition: string | null,
  fallbackFilename: string
): string {
  const safeFallback =
    fallbackFilename.split(/[\\/]/).pop()?.replace(/[\x00-\x1f\x7f<>:"|?*]+/g, '_').trim() ||
    'download';

  if (!disposition) return safeFallback;

  let rawCandidate: string | null = null;

  // Prefer RFC 5987 extended filename*=UTF-8''... when present
  const extMatch = disposition.match(/filename\*\s*=\s*(?:UTF-8|utf-8)'[^']*'([^;\r\n]+)/i);
  if (extMatch?.[1]) {
    try {
      rawCandidate = decodeURIComponent(extMatch[1].trim().replace(/^"(.*)"$/, '$1'));
    } catch {
      rawCandidate = null;
    }
  }

  // Standard filename="..." or filename=...
  // Only unescape \" so Windows backslashes (e.g. bad\name or C:\evil.csv) remain path separators.
  if (!rawCandidate) {
    const stdMatch = disposition.match(/filename\s*=\s*(?:"((?:\\"|[^"])*)"|([^;\r\n]+))/i);
    if (stdMatch) {
      rawCandidate = (stdMatch[1] ?? stdMatch[2] ?? '').replace(/\\"/g, '"').trim();
    }
  }

  if (!rawCandidate) return safeFallback;

  // Decode any residual percent-encoded separators before taking basename
  try {
    if (/%2f|%5c|%2e/i.test(rawCandidate)) {
      rawCandidate = decodeURIComponent(rawCandidate);
    }
  } catch {
    // keep raw string and sanitize aggressively below
  }

  // Strip ASCII control characters, split on both POSIX and Windows separators
  const cleaned = rawCandidate.replace(/[\x00-\x1f\x7f]+/g, '');
  const base = (cleaned.split(/[\\/]+/).pop() || '').trim();
  const safe = base
    .replace(/[^A-Za-z0-9._\- ]+/g, '_')
    .replace(/^[.\s]+/, '')
    .replace(/[.\s]+$/, '')
    .slice(0, 180);

  if (!safe || safe === '.' || safe === '..') return safeFallback;
  // Guard against Windows reserved device names (CON, PRN, AUX, NUL, COM1-9, LPT1-9)
  const stem = safe.split('.')[0].toUpperCase();
  if (/^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])$/.test(stem)) return safeFallback;

  return safe;
}

export async function apiDownload(path: string, fallbackFilename: string): Promise<void> {
  const token = getToken();
  const headers = new Headers();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const res = await fetch(`${API_BASE}${path}`, { headers });
  if (!res.ok) {
    throw new ApiError(await parseErrorMessage(res), res.status);
  }
  const blob = await res.blob();
  const filename = sanitizeDownloadFilename(res.headers.get('Content-Disposition'), fallbackFilename);

  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
