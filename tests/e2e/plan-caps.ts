// How the specs word a plan's cap of apps (`max_apps`): the run's catalogue is the local database's apps plus the
// seeds', so its size is read, never typed.
import type { APIRequestContext } from '@playwright/test';

/** How many apps the catalogue of this run lists, as llms.txt says it. */
export async function catalogueSize(request: APIRequestContext): Promise<number> {
  const llms = await (await request.get('/llms.txt')).text();
  return Number(/\((\d+) listed apps\)/.exec(llms)?.[1] ?? 0);
}

/** A cap of 0, or one the catalogue does not reach, is every app; an empty catalogue leaves the plan's number. */
export function capsEveryApp(cap: number, catalogue: number): boolean {
  return cap === 0 || (catalogue > 0 && cap >= catalogue);
}

/** The cell of the cap in a table or a summary. */
export const capCell = (cap: number, catalogue: number) => (capsEveryApp(cap, catalogue) ? 'Unlimited' : String(cap));

/** The line of the cap on a plan's card. */
export const capLine = (cap: number, catalogue: number) =>
  capsEveryApp(cap, catalogue) ? 'All the apps turned on at once' : `Up to ${cap} apps turned on at once`;
