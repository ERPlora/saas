import { describe, expect, it } from 'vitest';
import { nextTick, shallowRef } from 'vue';

import { MAX_ROWS, useServerTable } from './server-table';

const SIZES = [10, 25, 50] as const;

describe('useServerTable: the page, the rows per page and the sort of a list the server pages', () => {
  it('asks for one page from its first row, in the server’s own order until the person sorts', () => {
    const table = useServerTable({ pageSize: 25, pageSizes: SIZES, sorts: ['name'] });

    expect(table.params.value).toEqual({ limit: 25, offset: 0 });
    table.goToPage(2);
    expect(table.params.value).toEqual({ limit: 25, offset: 50 });
    expect(table.sorted.value).toBeNull();
  });

  it('a phone grows the rows from the page’s first one, never past what one answer holds', () => {
    const table = useServerTable({ pageSize: 50, pageSizes: SIZES });
    table.goToPage(1);

    table.loadMore();
    expect(table.params.value).toEqual({ limit: 100, offset: 50 });
    table.loadMore();
    expect(table.params.value.limit).toBe(MAX_ROWS);
    // Another page starts its window again.
    table.goToPage(3);
    expect(table.params.value).toEqual({ limit: 50, offset: 150 });
  });

  it('a new page size starts again from the first page', () => {
    const table = useServerTable({ pageSize: 25, pageSizes: SIZES });
    table.goToPage(4);

    table.setPageSize(10);

    expect(table.params.value).toEqual({ limit: 10, offset: 0 });
  });

  it('a column picked sorts both ways, from the first page, as the server names the sort', () => {
    const table = useServerTable({ pageSize: 25, pageSizes: SIZES, sorts: ['name', 'last_opened_at'] });
    table.goToPage(2);

    table.setSort({ sort: 'last_opened_at', dir: 'desc' });
    expect(table.params.value).toEqual({ limit: 25, offset: 0, sort: '-last_opened_at' });
    expect(table.sorted.value).toEqual({ sort: 'last_opened_at', dir: 'desc' });

    table.setSort({ sort: 'name', dir: 'asc' });
    expect(table.params.value.sort).toBe('name');
  });

  it('a column the server does not sort by is never sent', () => {
    const table = useServerTable({ pageSize: 25, pageSizes: SIZES, sorts: ['name'] });

    table.setSort({ sort: 'plan', dir: 'asc' });

    expect(table.params.value).toEqual({ limit: 25, offset: 0 });
    expect(table.sorted.value).toBeNull();
  });

  it('offers the rows per page only when there are more rows than the shortest page holds', () => {
    const table = useServerTable({ pageSize: 25, pageSizes: SIZES });

    expect([0, 10, 11, 500].map(table.pageSizeChooser)).toEqual([false, false, true, true]);
    expect(useServerTable({ pageSize: 25 }).pageSizeChooser(500)).toBe(false);
  });

  it('a page emptied elsewhere steps back to the last page that still has rows', async () => {
    const table = useServerTable({ pageSize: 10, pageSizes: SIZES });
    const result = shallowRef<{ rows: unknown[]; total: number; offset: number } | undefined>();
    table.followResult(result);
    table.goToPage(3);

    result.value = { rows: [], total: 21, offset: 30 };
    await nextTick();
    expect(table.page.value).toBe(2);

    result.value = { rows: [], total: 0, offset: 0 };
    await nextTick();
    expect(table.page.value).toBe(2);
  });
});
