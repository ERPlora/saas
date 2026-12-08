// A file the API answers as an attachment (an invoice's PDF, a downloaded list) is saved under the server's name, or the
// one the page gives when the server gives none, and only when the answer IS that file: an error is thrown as the API's,
// for the page to say, and nothing is saved.
import { ApiError } from '@erplora/ui/sdk';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { downloadFile, REVOKE_AFTER_MS } from './download';

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function serve(answer: Response): Array<{ url: string; init: RequestInit }> {
  const asked: Array<{ url: string; init: RequestInit }> = [];
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => {
    asked.push({ url, init });
    return Promise.resolve(answer);
  });
  return asked;
}

function watchSaves() {
  const saved: string[] = [];
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    saved.push(this.getAttribute('download') ?? 'none');
  });
  vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:http://localhost/1');
  const revoke = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {});
  return { saved, revoke };
}

const XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';

describe('downloadFile', () => {
  it('asks for the file as its type and saves it under the server’s name, then lets its URL go', async () => {
    vi.useFakeTimers();
    const asked = serve(
      new Response(new Blob(['xlsx']), {
        headers: { 'Content-Type': XLSX, 'Content-Disposition': "attachment; filename*=utf-8''Facturaci%C3%B3n.xlsx" },
      }),
    );
    const { saved, revoke } = watchSaves();

    await downloadFile('/api/lists/export?format=xlsx', XLSX, 'list.xlsx');

    expect(asked).toEqual([{ url: '/api/lists/export?format=xlsx', init: expect.objectContaining({ headers: { Accept: XLSX } }) }]);
    expect(saved).toEqual(['Facturación.xlsx']);
    expect(revoke).not.toHaveBeenCalled();
    vi.advanceTimersByTime(REVOKE_AFTER_MS);
    expect(revoke).toHaveBeenCalledWith('blob:http://localhost/1');
  });

  it('a CSV is asked as CSV, and its charset does not make it another file', async () => {
    const asked = serve(new Response('\ufeffNegocio;Estado\n', { headers: { 'Content-Type': 'text/csv; charset=utf-8' } }));
    const { saved } = watchSaves();

    await downloadFile('/api/lists/export?format=csv', 'text/csv', 'Negocios.csv');

    expect(asked[0].init).toEqual({ headers: { Accept: 'text/csv' }, credentials: 'same-origin' });
    expect(saved).toEqual(['Negocios.csv']);
  });

  it('takes the page’s name when the server gives none', async () => {
    serve(new Response(new Blob(['%PDF']), { headers: { 'Content-Type': 'application/pdf' } }));
    const { saved } = watchSaves();

    await downloadFile('/api/lists/export?format=pdf', 'application/pdf', 'list.pdf');

    expect(saved).toEqual(['list.pdf']);
  });

  it('saves nothing when the answer is an error, and throws it as the API’s', async () => {
    const refusal = { error: { code: 'base.list_too_long', message: 'Esta lista tiene más de 2.000 filas.' } };
    serve(Response.json(refusal, { status: 422 }));
    const { saved } = watchSaves();

    const failure = await downloadFile('/api/lists/export?format=pdf', 'application/pdf', 'list.pdf').catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiError);
    expect((failure as ApiError).message).toBe('Esta lista tiene más de 2.000 filas.');
    expect(saved).toEqual([]);
  });
});
