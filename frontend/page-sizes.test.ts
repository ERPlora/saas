import { describe, expect, it } from 'vitest';

import { choosesPageSize } from './page-sizes';

describe('choosesPageSize: the rows-per-page choice of a list of the panel', () => {
  it('is offered only when there are more rows than the shortest page holds', () => {
    expect([0, 10, 11, 500].map((total) => choosesPageSize([10, 25, 50], total))).toEqual([false, false, true, true]);
  });

  it('is never offered to a list without page sizes', () => {
    expect(choosesPageSize([], 500)).toBe(false);
  });
});
