import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, apiDownload, apiRequest, getToken, sanitizeDownloadFilename, setToken } from '../lib/api';

describe('API client validation & safe downloads', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  // A. Non-JSON, malformed, normal JSON success, and JSON API error responses
  it('returns parsed payload on normal JSON success response', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ status: 'ok', count: 3 }), {
        status: 200,
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
      })
    );

    const data = await apiRequest<{ status: string; count: number }>('/health');
    expect(data).toEqual({ status: 'ok', count: 3 });
  });

  it('rejects HTML responses with Content-Type: text/html using a controlled ApiError', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('<html><body>502 Bad Gateway</body></html>', {
        status: 200,
        headers: { 'Content-Type': 'text/html' },
      })
    );

    await expect(apiRequest('/analytics/dashboard')).rejects.toMatchObject({
      message: 'Unexpected non-JSON response received from server.',
      status: 200,
    });
  });

  it('rejects malformed JSON bodies cleanly', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('{not-valid-json', {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    await expect(apiRequest('/auth/me')).rejects.toThrow();
  });

  it('parses FastAPI string detail, array validation detail, and plain-text errors', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'Rate limit exceeded.' }), {
        status: 429,
        headers: { 'Content-Type': 'application/json' },
      })
    );
    await expect(apiRequest('/transactions')).rejects.toThrow('Rate limit exceeded.');

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: [{ msg: 'Invalid email' }, { msg: 'Password too short' }] }), {
        status: 422,
        headers: { 'Content-Type': 'application/json' },
      })
    );
    await expect(apiRequest('/auth/register', { method: 'POST' })).rejects.toThrow('Invalid email; Password too short');

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('Internal Server Error', {
        status: 500,
        statusText: 'Internal Server Error',
        headers: { 'Content-Type': 'text/plain' },
      })
    );
    await expect(apiRequest('/transactions')).rejects.toBeInstanceOf(ApiError);
  });

  it('clears token and dispatches spendwise:unauthorized on HTTP 401', async () => {
    setToken('fake-token');
    const handler = vi.fn();
    window.addEventListener('spendwise:unauthorized', handler);

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'Session expired.' }), {
        status: 401,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    await expect(apiRequest('/auth/me')).rejects.toThrow('Session expired.');
    expect(getToken()).toBeNull();
    expect(handler).toHaveBeenCalledTimes(1);
    window.removeEventListener('spendwise:unauthorized', handler);
  });

  // B. Content-Disposition filename safety
  it('allows normal safe filenames', () => {
    expect(
      sanitizeDownloadFilename('attachment; filename="spendwise-monthly-2026-11.pdf"', 'fallback.pdf')
    ).toBe('spendwise-monthly-2026-11.pdf');
    expect(
      sanitizeDownloadFilename('attachment; filename=report_2026.csv', 'fallback.csv')
    ).toBe('report_2026.csv');
  });

  it('strips POSIX and Windows path traversal and encoded separators', () => {
    expect(
      sanitizeDownloadFilename('attachment; filename="../../etc/passwd.csv"', 'fallback.csv')
    ).toBe('passwd.csv');
    expect(
      sanitizeDownloadFilename('attachment; filename="C:\\\\Windows\\\\System32\\\\evil.pdf"', 'fallback.pdf')
    ).toBe('evil.pdf');
    expect(
      sanitizeDownloadFilename("attachment; filename*=UTF-8''..%2F..%2Fsecret%5Creport.csv", 'fallback.csv')
    ).toBe('report.csv');
  });

  it('decodes RFC 5987 UTF-8 encoded filenames safely', () => {
    expect(
      sanitizeDownloadFilename("attachment; filename*=UTF-8''SpendWise%20Report%202026.pdf", 'fallback.pdf')
    ).toBe('SpendWise Report 2026.pdf');
    // Malformed percent-encoding falls back cleanly without throwing
    expect(
      sanitizeDownloadFilename("attachment; filename*=UTF-8''%E0%A4%A", 'fallback.pdf')
    ).toBe('fallback.pdf');
  });

  it('neutralizes quotes, control characters, dot-only names, and reserved Windows names', () => {
    expect(
      sanitizeDownloadFilename('attachment; filename="bad\\name\r\n\t\x00evil.csv"', 'fallback.csv')
    ).toBe('nameevil.csv');
    expect(
      sanitizeDownloadFilename('attachment; filename=".."', 'fallback.csv')
    ).toBe('fallback.csv');
    expect(
      sanitizeDownloadFilename('attachment; filename="CON.csv"', 'fallback.csv')
    ).toBe('fallback.csv');
    expect(
      sanitizeDownloadFilename('attachment; filename="   .hidden.csv  "', 'fallback.csv')
    ).toBe('hidden.csv');
  });

  it('handles missing or malformed Content-Disposition headers with fallback', () => {
    expect(sanitizeDownloadFilename(null, 'spendwise-default.pdf')).toBe('spendwise-default.pdf');
    expect(sanitizeDownloadFilename('', 'spendwise-default.pdf')).toBe('spendwise-default.pdf');
    expect(sanitizeDownloadFilename('attachment; brokenheader', 'spendwise-default.pdf')).toBe('spendwise-default.pdf');
  });

  it('uses sanitized Content-Disposition filename inside apiDownload', async () => {
    const createObjectURL = vi.fn(() => 'blob:mock-url');
    const revokeObjectURL = vi.fn();
    Object.defineProperty(URL, 'createObjectURL', { writable: true, value: createObjectURL });
    Object.defineProperty(URL, 'revokeObjectURL', { writable: true, value: revokeObjectURL });

    const clickedDownloads: string[] = [];
    const origCreate = document.createElement.bind(document);
    vi.spyOn(document, 'createElement').mockImplementation((tag: string) => {
      const el = origCreate(tag);
      if (tag.toLowerCase() === 'a') {
        vi.spyOn(el as HTMLAnchorElement, 'click').mockImplementation(() => {
          clickedDownloads.push((el as HTMLAnchorElement).download);
        });
      }
      return el;
    });

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('csv-body', {
        status: 200,
        headers: {
          'Content-Type': 'text/csv',
          'Content-Disposition': 'attachment; filename*=UTF-8\'\'..%2F..%2Fevil%2Fspend*wise.csv',
        },
      })
    );
    await apiDownload('/reports/export/csv', 'fallback.csv');
    expect(clickedDownloads[0]).toBe('spend_wise.csv');

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('pdf-body', {
        status: 200,
        headers: { 'Content-Type': 'application/pdf' },
      })
    );
    await apiDownload('/reports/export/pdf', 'spendwise-monthly.pdf');
    expect(clickedDownloads[1]).toBe('spendwise-monthly.pdf');
    expect(revokeObjectURL).toHaveBeenCalledTimes(2);
  });
});
