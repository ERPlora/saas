// «Download» of a list as a person uses it: the table's own button, or «List actions» where its tools fold (a phone, a
// toolbar with no room), then the format in its menu.
import { type Download, expect, type Page } from '@playwright/test';

export type ListFormat = 'xlsx' | 'pdf' | 'csv';

/** What opens the list's tools of the table `table` on screen: its «Download», or «List actions» where they fold. */
export async function listToolsOpener(page: Page, table: string) {
  const own = page.locator(`[data-testid="${table}-download"]:visible`);
  return (await own.count()) ? own : page.locator(`[data-testid="${table}-list-actions"]:visible`);
}

/** Presses «Download» of the table `table` and `format` in its menu. The menu of a previous download has gone first:
 *  a menu opened while the last one is still closing is closed by it. */
export async function pressDownload(page: Page, table: string, format: ListFormat): Promise<void> {
  await expect(page.locator(`[data-testid^="${table}-download-"]:visible`)).toHaveCount(0);
  const opener = await listToolsOpener(page, table);
  await expect(opener).toBeEnabled();
  await opener.click();
  await page.locator(`[data-testid="${table}-download-${format}"]:visible`).click();
}

/** «Download» of the list whose table is `table` in `format`, and the file the browser receives. */
export async function downloadFrom(page: Page, table: string, format: ListFormat): Promise<Download> {
  const downloaded = page.waitForEvent('download');
  await pressDownload(page, table, format);
  return downloaded;
}
