/** The rows-per-page choice of a list, only when it has more rows than the shortest page holds. */
export function choosesPageSize(sizes: readonly number[], total: number): boolean {
  return sizes.length > 0 && total > Math.min(...sizes);
}
