// A field of a panel dialog as a person sees it in Chrome: what it says under it once they leave it.
import type { Locator } from '@playwright/test';

import { expect } from './fixtures';

/** Types a mistyped email in the Ionic `field`: nothing is said while it is typed; once the person leaves the field it
 *  is marked, with `reason` under it. */
export async function leaveMistypedEmail(field: Locator, reason: string): Promise<void> {
  await field.locator('input').fill('nope@@x.com');
  await expect(field.locator('.error-text')).toBeHidden();
  await field.locator('input').blur();
  await expect(field).toHaveClass(/ion-invalid/);
  await expect(field.locator('.error-text')).toHaveText(reason);
}
