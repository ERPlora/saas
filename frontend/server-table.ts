// The state of a list of the panel the server pages (a DataTable with `server-side`): its page, its rows per page and
// its sort. On a phone the end of the scroll grows the rows from the page's first one (`loadMore`) up to what one
// answer holds (`MAX_ROWS`, the table's `max-window`); past it the phone pages too. A new page size or sort starts
// again from the first page, as does a new search. Until the person picks a column, the server keeps its own order. Its
// «Download» reads the list with its filters and its order, without its page.
import type { DataTableListQuery, DataTableSort } from '@erplora/ui/components';
import { computed, type Ref, shallowRef, watch } from 'vue';

/** The most rows one answer of a list of the panel holds (the `limit` its reads take). */
export const MAX_ROWS = 100;

/** A sort as the server takes it: the column, with a leading `-` for descending. */
export type ServerSort<K extends string> = K | `-${K}`;

export interface ServerTableOptions<K extends string> {
  pageSize: number;
  /** The rows-per-page options of the table; none, no choice. */
  pageSizes?: readonly number[];
  /** The columns the list's read sorts by. */
  sorts?: readonly K[];
}

export interface ServerTableParams<K extends string> {
  limit: number;
  offset: number;
  sort?: ServerSort<K>;
}

/** What a page of a list's answer says of where it is. */
interface PageShape {
  rows: readonly unknown[];
  total: number;
  offset: number;
}

export function useServerTable<K extends string = never>(options: ServerTableOptions<K>) {
  /** 0-based, as the DataTable counts. */
  const page = shallowRef(0);
  const pageSize = shallowRef(options.pageSize);
  /** Pages the window holds from `page` on: 1 on a desk; each end of the scroll on a phone adds one. */
  const windowPages = shallowRef(1);
  const sorted = shallowRef<DataTableSort | null>(null);

  function goToPage(n: number): void {
    page.value = n;
    windowPages.value = 1;
  }

  function setPageSize(size: number): void {
    pageSize.value = size;
    goToPage(0);
  }

  function loadMore(): void {
    windowPages.value += 1;
  }

  function setSort(next: DataTableSort): void {
    if (!options.sorts?.includes(next.sort as K)) return;
    sorted.value = next;
    goToPage(0);
  }

  const params = computed<ServerTableParams<K>>(() => {
    const rows = { limit: Math.min(pageSize.value * windowPages.value, MAX_ROWS), offset: page.value * pageSize.value };
    const sort = sorted.value;
    if (!sort) return rows;
    const key = sort.sort as K;
    return { ...rows, sort: sort.dir === 'desc' ? `-${key}` : key };
  });

  /** The rows-per-page selector, only when there are more rows than the shortest page holds. */
  function pageSizeChooser(total: number): boolean {
    return !!options.pageSizes?.length && total > Math.min(...options.pageSizes);
  }

  /** A page emptied elsewhere (rows gone in another tab) steps back to the last page that still has rows. */
  function followResult(result: Readonly<Ref<PageShape | undefined>>): void {
    watch(result, (now) => {
      if (now && now.rows.length === 0 && now.total > 0 && now.offset >= now.total) {
        goToPage(Math.ceil(now.total / pageSize.value) - 1);
      }
    });
  }

  /** What the table's «Download» reads (its `list-query`): the list `operation` with its `filters` and its order. */
  const listQuery = (operation: string, filters: () => object) => listQueryOf(params, operation, filters);
  const box = useSearchBox(goToPage);

  return { page, pageSize, sorted, params, ...box, goToPage, setPageSize, loadMore, setSort, pageSizeChooser, followResult, listQuery };
}

/** The table's search, the box's `v-model:search` (`query`): a new search starts again from the first page. `searched()`
 *  is the search as the list's read takes it, none while the box is empty. */
function useSearchBox(goToPage: (n: number) => void) {
  const search = shallowRef('');
  const query = computed({
    get: () => search.value,
    set: (value: string) => {
      search.value = value;
      goToPage(0);
    },
  });
  const searched = () => (search.value.trim() ? { search: search.value.trim() } : {});
  return { search, query, searched };
}

/** The list `operation` with its `filters` and the order of `params`, without its page. */
function listQueryOf(params: Readonly<Ref<{ sort?: string }>>, operation: string, filters: () => object): Readonly<Ref<DataTableListQuery>> {
  return computed(() => {
    const sort = params.value.sort;
    return { operation, params: { ...filters(), ...(sort ? { sort } : {}) } };
  });
}
