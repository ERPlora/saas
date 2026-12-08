// «Download» of a list of the panel (HUBS-F40), the panel's answer to the table's request (`createShell({ chrome:
// { exportList } })`): `base.list.export` writes the file of the whole list, with the list's params and the table's
// columns as JSON (a read, served by GET) and each filter set as the list shows it, for the heading of a PDF. The answer
// is the file itself (`download.ts`); a refusal reaches the table as the API's error, which it says. A table without a
// title of its own is named after its screen.
import type {
  DataTableColumn,
  DataTableExportFormat,
  DataTableExportRequest,
  DataTableFilters,
} from '@erplora/ui/components';

import { downloadFile } from './download';
import { OPERATION_ROUTES } from './generated/operation-routes';

/** What each format is asked for as. */
const FILE_TYPES: Readonly<Record<DataTableExportFormat, string>> = {
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  pdf: 'application/pdf',
  csv: 'text/csv',
};
/** The most filters a PDF's heading says. */
const SHOWN_MAX = 12;

/** Each filter set in `filters`, as the list shows it («Status: Paid»), in the order of its filters. */
export function shownFilters(columns: readonly DataTableColumn<never>[], filters: DataTableFilters): string[] {
  return columns.flatMap((column) => {
    const filter = column.filter;
    const value = filter ? filters[filter.key ?? column.key]?.trim() : undefined;
    if (!filter || !value) return [];
    const said = filter.type === 'select' ? filter.options?.find((option) => option.value === value)?.label : undefined;
    return [`${column.label}: ${said ?? value}`];
  });
}

/** The address of the download the table asks for (`request.title`: the list's name). */
export function listExportUrl(request: DataTableExportRequest): string {
  const query = new URLSearchParams({
    operation: request.operation,
    params: JSON.stringify(request.params),
    format: request.format,
    title: request.title,
    columns: JSON.stringify(request.columns),
  });
  for (const said of shownFilters(request.filterColumns, request.filters).slice(0, SHOWN_MAX)) query.append('shown', said);
  return `${OPERATION_ROUTES['base.list.export'].path}?${query.toString()}`;
}

/** Downloads the whole list the table asks for, in its format; `screen` names the screen the list is on. */
export function exportList(request: DataTableExportRequest, screen: () => string): Promise<void> {
  const named = { ...request, title: request.title || screen() };
  return downloadFile(listExportUrl(named), FILE_TYPES[request.format], `${named.title || 'list'}.${request.format}`);
}
