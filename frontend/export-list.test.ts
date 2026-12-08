// «Download» of a list of the panel: the table's request becomes one GET of `base.list.export` with the list's params
// and the table's columns as JSON and each filter set as the list shows it, for the heading of a PDF; the answer is the
// file itself, saved under the server's name. A refusal reaches the table as the API's error, which it says.
import type { DataTableColumn, DataTableExportRequest } from '@erplora/ui/components';
import { ApiError } from '@erplora/ui/sdk';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { exportList, listExportUrl, shownFilters } from './export-list';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const FILTERS = [
  {
    key: 'status',
    label: 'Estado',
    filter: { type: 'select', options: [{ value: 'paid', label: 'Pagadas' }, { value: 'open', label: 'No cobradas' }] },
  },
  { key: 'year', label: 'Año', filter: { type: 'select', options: [{ value: '2026', label: '2026' }] } },
  { key: 'business', label: 'Negocio', filter: { type: 'select', key: 'hub', options: [] } },
] as unknown as DataTableColumn<never>[];

function request(extra: Partial<DataTableExportRequest> = {}): DataTableExportRequest {
  return {
    operation: 'billing.invoice.list',
    params: { status: 'paid', search: 'ERP', sort: '-date' },
    format: 'xlsx',
    title: 'Facturas',
    columns: [{ key: 'name', label: 'Factura' }, { key: 'total_cents', label: 'Importe' }],
    filterColumns: FILTERS,
    filters: { status: 'paid', hub: 'h-1' },
    ...extra,
  };
}

describe('shownFilters', () => {
  it('says each filter set as the list shows it, a value it does not name as it is, in the order of its filters', () => {
    expect(shownFilters(FILTERS, { year: '2026', status: 'open', hub: 'h-1' })).toEqual([
      'Estado: No cobradas',
      'Año: 2026',
      'Negocio: h-1',
    ]);
  });

  it('says nothing of a filter that is not set', () => {
    expect(shownFilters(FILTERS, { status: '  ' })).toEqual([]);
  });
});

describe('listExportUrl', () => {
  it('is the route of the download with the list, its params and the columns as JSON and the filters set', () => {
    const url = new URL(listExportUrl(request()), 'http://localhost');

    expect(url.pathname).toBe('/api/lists/export');
    expect(Object.fromEntries(url.searchParams)).toMatchObject({
      operation: 'billing.invoice.list',
      format: 'xlsx',
      title: 'Facturas',
    });
    expect(JSON.parse(url.searchParams.get('params') ?? '')).toEqual({ status: 'paid', search: 'ERP', sort: '-date' });
    expect(JSON.parse(url.searchParams.get('columns') ?? '')).toEqual(request().columns);
    expect(url.searchParams.getAll('shown')).toEqual(['Estado: Pagadas', 'Negocio: h-1']);
  });
});

describe('exportList', () => {
  function serve(answer: Response): string[] {
    const asked: string[] = [];
    vi.stubGlobal('fetch', (url: string, init: RequestInit) => {
      asked.push(`${(init.headers as Record<string, string>).Accept} ${url.split('?')[0]}`);
      return Promise.resolve(answer);
    });
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:http://localhost/1');
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {});
    return asked;
  }

  it('asks for the file of its format and saves it under the server’s name', async () => {
    const asked = serve(
      new Response(new Blob(['%PDF']), {
        headers: { 'Content-Type': 'application/pdf', 'Content-Disposition': 'attachment; filename="Facturas-2026-12-08.pdf"' },
      }),
    );
    const saved: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      saved.push(this.download);
    });

    await exportList(request({ format: 'pdf' }), () => 'Facturación');

    expect(asked).toEqual(['application/pdf /api/lists/export']);
    expect(saved).toEqual(['Facturas-2026-12-08.pdf']);
  });

  it('asks a CSV and an Excel as what they are', async () => {
    const asked = serve(Response.json({ error: { code: 'x', message: 'x' } }, { status: 500 }));

    await exportList(request({ format: 'csv' }), () => '').catch(() => undefined);
    await exportList(request({ format: 'xlsx' }), () => '').catch(() => undefined);

    expect(asked).toEqual([
      'text/csv /api/lists/export',
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet /api/lists/export',
    ]);
  });

  it('a table without a title of its own is named after its screen, and one with it keeps its own', async () => {
    const asked: string[] = [];
    vi.stubGlobal('fetch', (url: string) => {
      asked.push(new URL(url, 'http://localhost').searchParams.get('title') ?? '');
      return Promise.resolve(Response.json({ error: { code: 'x', message: 'x' } }, { status: 500 }));
    });

    await exportList(request({ title: '' }), () => 'Negocios').catch(() => undefined);
    await exportList(request(), () => 'Facturación').catch(() => undefined);

    expect(asked).toEqual(['Negocios', 'Facturas']);
  });

  it('rejects with the API’s error, which the table says', async () => {
    serve(Response.json({ error: { code: 'base.list_too_long', message: 'Filtra más.' } }, { status: 422 }));

    const failure = await exportList(request(), () => '').catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiError);
    expect((failure as ApiError).message).toBe('Filtra más.');
  });
});
