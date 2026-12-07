// A row action of a `DataTable` (`@erplora/ui`) is one of the row's buttons (two at most) or an entry of its «⋮», and
// the table decides which by measuring its box a frame or more after a resize or new rows: what the row showed a
// moment ago may not be what a click finds. The same measure decides which columns stay in the row: on a narrow table
// the others wait under it, shown when its arrow opens it.
import type { Locator, Page } from '@playwright/test';

import { settled } from './screen';

/** The page on screen: Ionic keeps the ones left behind in the DOM, hidden. */
const shown = (page: Page): Locator => page.locator('ion-router-outlet > .ion-page:not(.ion-page-hidden)').last();

/** The row menu «⋮», which Ionic presents outside the page. */
export const rowMenu = (page: Page): Locator => page.locator('ion-popover.data-table__row-menu');

/** The hooks `DataTable` gives a row action of `table`: its button (and its entry inside «⋮»), and the row's «⋮». */
function rowHooks(table: string, id: string, action: string): { hook: string; menuHook: string } {
  return { hook: `${table}-row-${id}-${action}`, menuHook: `${table}-row-${id}-menu` };
}

/** Runs a row action: its button, or its entry inside «⋮» when the row keeps it there. Right after a resize the row
 *  still shows its buttons as the old width had them, and a «⋮» opened then loses the entry when they unfold: the click
 *  waits until the row has decided. It goes to whichever of the two the row shows when it lands, and the entry is
 *  looked for in «⋮» only when that is where it landed. */
export async function rowAction(page: Page, table: string, id: string, action: string): Promise<void> {
  const { hook, menuHook } = rowHooks(table, id, action);
  await stableCount(shown(page).getByTestId(hook));
  const landed = await clickLanding(page, shown(page).getByTestId(hook).or(shown(page).getByTestId(menuHook)).first());
  if (landed === hook) return;
  if (landed !== menuHook) throw new Error(`rowAction ${hook}: the click landed on ${landed ?? 'nothing'}, neither the button nor «⋮»`);
  await rowMenu(page).getByTestId(hook).click();
}

/** The words of a row action wherever the row keeps it: its button, or its entry inside «⋮», read and closed again. */
export async function rowActionText(page: Page, table: string, id: string, action: string): Promise<string> {
  const { hook, menuHook } = rowHooks(table, id, action);
  if ((await stableCount(shown(page).getByTestId(hook))) > 0) return (await shown(page).getByTestId(hook).innerText()).trim();
  await shown(page).getByTestId(menuHook).click();
  // Escape closes «⋮» only once it is presented: before, Ionic is still sliding it in and ignores the key.
  const entry = rowMenu(page).getByTestId(hook);
  await entry.waitFor({ state: 'visible' });
  const text = (await entry.innerText()).trim();
  await page.keyboard.press('Escape');
  await entry.waitFor({ state: 'hidden' });
  return text;
}

/** Clicks `target` and says the `data-testid` of what the click landed on. A locator that matches either of two things
 *  (`a.or(b)`) is resolved again on each try, so the answer is what was there when the click went through. */
async function clickLanding(page: Page, target: Locator): Promise<string | null> {
  type Landing = Window & { e2eClickLanding?: string | null };
  await page.evaluate(() => {
    const record = (event: Event) => {
      (window as Landing).e2eClickLanding = (event.target as Element | null)?.closest('[data-testid]')?.getAttribute('data-testid') ?? null;
    };
    (window as Landing).e2eClickLanding = undefined;
    document.addEventListener('click', record, { capture: true, once: true });
  });
  await target.click();
  return page.evaluate(() => (window as Landing).e2eClickLanding ?? null);
}

/** How many elements `target` matches once the table stops changing its mind: after a resize it fits its columns and
 *  folds or unfolds its row buttons again a frame or more later, and nothing on the page moves meanwhile for `settled`
 *  to see. */
async function stableCount(target: Locator): Promise<number> {
  let last = -1;
  for (let same = 0; same < 8; ) {
    const now = await target.count();
    same = now === last ? same + 1 : 0;
    last = now;
    await target.page().waitForTimeout(125);
  }
  return last;
}

/** Whether the row has its arrow, once the table has settled. */
async function hasArrow(row: Locator): Promise<boolean> {
  return (await stableCount(row.locator('.data-table__expand'))) > 0;
}

/** Where a row's fields are, once its table has settled: the row and, when the table left some column out of it (the
 *  row then has an arrow), what it shows under itself, opened. One row is open at a time: this one closes another. */
export async function rowFields(row: Locator): Promise<Locator> {
  await settled(row.page());
  if (!(await hasArrow(row))) return row;
  const arrow = row.locator('.data-table__expand');
  if ((await arrow.getAttribute('aria-expanded')) !== 'true') await arrow.click();
  const under = row.locator('xpath=following-sibling::tr[1]').and(row.page().locator('.data-table__child'));
  await under.waitFor();
  return row.or(under);
}

/** All a row says: its cells and, on a narrow table, what waits under it. */
export async function rowText(row: Locator): Promise<string> {
  return (await (await rowFields(row)).allInnerTexts()).join('\n');
}
