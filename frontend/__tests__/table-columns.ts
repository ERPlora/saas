import { DataTable, type DataTableColumn } from '@erplora/ui/components';
import type { VueWrapper } from '@vue/test-utils';
import type { Component } from 'vue';

/** What a column without `priority` is worth, as the DataTable reads it. */
const DEFAULT_PRIORITY = 10;

/**
 * The columns of a page's DataTable after its first (which names the row and never leaves), from the one a narrowing
 * table keeps longest to the one it takes away first: a lower `priority` stays longer and, between equals, the
 * leftmost. What leaves waits under its row.
 */
export function keptLongestFirst(wrapper: VueWrapper): string[] {
  const { columns } = wrapper.findComponent(DataTable as unknown as Component).props() as { columns: DataTableColumn[] };
  return columns
    .slice(1)
    .map((column, index) => ({ key: column.key, priority: column.priority ?? DEFAULT_PRIORITY, index }))
    .sort((a, b) => a.priority - b.priority || a.index - b.index)
    .map((column) => column.key);
}
