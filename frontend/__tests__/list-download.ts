// What the tests of a list's «Download» share: a request of the table, and the network that refuses every file while
// it keeps the title each download asked for.
import type { DataTableExportRequest } from '@erplora/ui/components';
import { vi } from 'vitest';

/** The field of the rows each column of `columns` downloads (`exportKey`, else its `key`), in their order. */
export function downloadedFields(columns: Array<{ key: string; exportKey?: string }>): string[] {
  return columns.map((column) => column.exportKey ?? column.key);
}

/** A request of a table's «Download», as `@erplora/ui` makes it. */
export function listRequest(extra: Partial<DataTableExportRequest> = {}): DataTableExportRequest {
  return { operation: 'hubs.business.list', params: {}, format: 'csv', title: '', columns: [], filterColumns: [], filters: {}, ...extra };
}

/** The title each download asks for, in order; every answer is refused, so nothing is saved. */
export function askedTitles(): string[] {
  const asked: string[] = [];
  vi.stubGlobal('fetch', (url: string) => {
    asked.push(new URL(url, 'http://localhost').searchParams.get('title') ?? '');
    return Promise.resolve(Response.json({ error: { code: 'x', message: 'x' } }, { status: 500 }));
  });
  return asked;
}
