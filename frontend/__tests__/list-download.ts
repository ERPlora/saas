// What the tests of a list's «Download» share: a request of the table, and the network that refuses every file while
// it keeps the title each download asked for.
import type { DataTableExportRequest } from '@erplora/ui/components';
import { vi } from 'vitest';

/** The field of the rows each column of `columns` downloads (`exportKey`, else its `key`), in their order. */
export function downloadedFields(columns: Array<{ key: string; exportKey?: string }>): string[] {
  return columns.map((column) => column.exportKey ?? column.key);
}

interface DownloadedColumn {
  key: string;
  exportKey?: string;
  exportOptions?: ReadonlyArray<{ value: string; label: string }>;
}

/** What the download writes in `column` for each of `rows`: the words its options give the field's value, else the
 *  field itself, as the server writes the file. */
export function downloadedCells(column: DownloadedColumn, rows: ReadonlyArray<object>): unknown[] {
  return rows.map((row) => {
    const value = (column.exportKey ?? column.key).split('.').reduce<unknown>((at, part) => (at as Record<string, unknown> | null)?.[part], row);
    return column.exportOptions?.find((option) => option.value === String(value))?.label ?? value;
  });
}

/** The words of the status pill of each row on screen, in order: what a list's status column shows. */
export function shownStatuses(wrapper: { findAll(selector: string): Array<{ text(): string }> }): string[] {
  return wrapper.findAll('[data-testid$="-row"] .status-pill__label').map((label) => label.text());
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
