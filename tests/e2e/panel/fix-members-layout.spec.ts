// flow: HUBS-F29
// How the people of a business on Free fit the screen, in Chrome, with screenshots at the three sizes as a person
// sees the page:
// - with four people the places of the plan sit under the table, so at 1440×900 the four rows miss fitting by a few
//   pixels. The rows' box still reaches the pager (no empty band) and the fourth person is on screen, cut at the pager
//   only by what does not fit; before, the box stopped after the third row and left a band where the fourth one was;
// - in cards, an invitation's card has the invited address as its title, and a long one, with a hyphen and a long run
//   of characters with nowhere to break, used to spill past the right side of the title and hide there. It now breaks
//   at the card's edge and reads whole, on the phone, on the tablet and in the cards a person picks on a computer;
// - the «You» mark beside a person's own name stays in one piece when the name takes two lines of its card.
import type { Page } from '@playwright/test';

import { panelAccount } from './accounts';
import { businessIdOf, seedPanel } from './businesses';
import { djangoPrintWarm } from './django';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { settled, shot, VIEWPORTS } from './screen';
import { apiPost, signIn } from './session';

/** A hyphen, then 43 characters with no place to break: wider than a card's title at any size. */
const LONG_EMAIL = 'e2e-invitation1795796439771longname@example.com';

// Each test starts from the seed: Frutería Sol with only its owner, every place of the plan but one free.
test.beforeEach(() => seedPanel());
test.afterAll(() => seedPanel('clear'));

/** Signs in as Frutería Sol's owner, invites each address with its role through the API and returns the business's id. */
async function inviteToFruteria(page: Page, invites: Array<[email: string, role: string]>): Promise<string> {
  await signIn(page.request, panelAccount('free'));
  const id = await businessIdOf(page.request, 'Frutería Sol');
  for (const [email, role] of invites) {
    const invited = await apiPost(page.request, '/api/hubs/members/invite', { hub_id: id, email, role, message: '' });
    expect(invited.status(), await invited.text()).toBe(200);
  }
  return id;
}

/** The size of the title box of the long invitation's card and of what it holds, in px. */
async function cardTitleOf(page: Page): Promise<{ text: string; scroll: [number, number]; client: [number, number] }> {
  const title = page.getByTestId('members-row').filter({ hasText: LONG_EMAIL }).locator('.data-table__card-title');
  return title.evaluate((box) => ({
    text: box.textContent?.trim() ?? '',
    scroll: [box.scrollWidth, box.scrollHeight],
    client: [box.clientWidth, box.clientHeight],
  }));
}

/** Where the rows' box ends, where the pager starts and where the last row's name ends, in px from the top. */
async function rowsAndPager(page: Page): Promise<{ boxBottom: number; pagerTop: number; lastNameBottom: number }> {
  return page.evaluate(() => {
    const box = document.querySelector<HTMLElement>('.data-table--fill .data-table__scroll');
    const pager = document.querySelector<HTMLElement>('.data-table--fill .data-table__pager');
    const names = document.querySelectorAll<HTMLElement>('.data-table--fill .data-table__row--data .member-name');
    const last = names[names.length - 1];
    if (!box || !pager || !last) throw new Error('no filled list with its pager and its rows on screen');
    return {
      boxBottom: box.getBoundingClientRect().bottom,
      pagerTop: pager.getBoundingClientRect().top,
      lastNameBottom: last.getBoundingClientRect().bottom,
    };
  });
}

test('four people on Free at 1440×900: the four rows show and their box reaches the pager', async ({ page }) => {
  const errors = watchPageErrors(page);
  // The owner, two employees (the plan's three places) and the accountancy firm, which takes none.
  const id = await inviteToFruteria(page, [
    ['e2e-fourth-1@example.com', 'hub_employee'],
    ['e2e-fourth-2@example.com', 'hub_employee'],
    ['e2e-fourth-3@example.com', 'hub_accountant'],
  ]);

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`/dashboard/businesses/${id}/members`);
  await expect(page.getByTestId('members-row')).toHaveCount(4);
  await expect(page.getByTestId('members-seats')).toBeVisible();
  await settled(page);
  const { boxBottom, pagerTop, lastNameBottom } = await rowsAndPager(page);
  expect(Math.abs(pagerTop - boxBottom), 'an empty band between the rows and the pager').toBeLessThanOrEqual(1);
  expect(lastNameBottom, 'the fourth person is hidden under the bottom of the rows').toBeLessThanOrEqual(boxBottom);

  for (const size of VIEWPORTS) {
    await page.setViewportSize(size);
    await expect(page.getByTestId('members-row')).toHaveCount(4);
    await settled(page);
    await page.screenshot({ path: shot(`members-four-people-${size.width}`) });
  }
  expect(errors).toEqual([]);
});

test('a long invited address reads whole in its card title, at the three sizes', async ({ page }) => {
  const errors = watchPageErrors(page);
  const id = await inviteToFruteria(page, [[LONG_EMAIL, 'hub_employee']]);

  await page.goto(`/dashboard/businesses/${id}/members`);
  for (const size of VIEWPORTS) {
    await page.setViewportSize(size);
    // Up to 900 px the list is cards; on a computer the person picks them.
    if (size.width > 900) await page.getByTestId('members-view-cards').click();
    await expect(page.locator('ion-card[data-testid="members-row"]').filter({ hasText: LONG_EMAIL })).toBeVisible();
    await settled(page);
    const { text, scroll, client } = await cardTitleOf(page);
    expect(text, `${size.width} px: the title is the address`).toBe(LONG_EMAIL);
    expect(scroll[0], `${size.width} px: the address spills past the side of its title`).toBeLessThanOrEqual(client[0]);
    expect(scroll[1], `${size.width} px: the end of the address is hidden under its title`).toBeLessThanOrEqual(client[1]);
    await page.screenshot({ path: shot(`members-card-long-email-${size.width}`) });
  }
  expect(errors).toEqual([]);
});

test('the «You» mark stays on one line beside a long name in its card, on the phone', async ({ page }) => {
  const errors = watchPageErrors(page);
  const owner = panelAccount('free');
  await djangoPrintWarm(
    [
      'from django.contrib.auth import get_user_model',
      `get_user_model().objects.filter(email=${JSON.stringify(owner.email)}).update(first_name="María del Carmen", last_name="Fernández Rodríguez")`,
    ].join('\n'),
  );
  const id = await inviteToFruteria(page, []);

  await page.setViewportSize(VIEWPORTS[0]);
  await page.goto(`/dashboard/businesses/${id}/members`);
  const mark = page.locator('ion-card[data-testid="members-row"]').getByTestId('member-you');
  await expect(mark).toBeVisible();
  await settled(page);
  const { height, lineHeight } = await mark.evaluate((tag) => ({
    height: tag.getBoundingClientRect().height,
    lineHeight: Number.parseFloat(getComputedStyle(tag).lineHeight) || Number.parseFloat(getComputedStyle(tag).fontSize) * 1.5,
  }));
  expect(height, 'the mark is broken into two lines, a letter on each').toBeLessThan(lineHeight * 1.5);
  await page.screenshot({ path: shot('members-card-long-name-you-390') });
  expect(errors).toEqual([]);
});
