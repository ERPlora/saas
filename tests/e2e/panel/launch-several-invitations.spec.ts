// flow: HUBS-F25
// The entry with several invitations waiting: with businesses, one notice counts them, names every one and leaves the
// list of businesses in view, also on a phone; withdrawn with the page open, it leaves the count. Without any business
// the card is all of them, and answering one leaves the other. Accounts of the spec, invited through the API.
import { type Browser, type Page } from '@playwright/test';

import { createAccountWarm } from './accounts';
import { readyBusinessOn } from './businesses';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';
import { account, browserOf, PASSWORD, PREFIX, removeOwnRows, rowOf } from './people';
import { settled, shot, sidewaysScroll } from './screen';
import { apiPost, signIn } from './session';

const SIZES = [
  { width: 375, height: 667 },
  { width: 820, height: 1180 },
  { width: 1440, height: 900 },
] as const;
// 31 characters with no space: nowhere to break but inside the word.
const ONE_WORD = 'PanaderíaLópezDeLaEsquinaGrande';
const INVITING = ['Peluquería Ana', ONE_WORD, 'Distribuciones López', 'Consultoría Vega', 'Taller Ruiz'];

test.beforeAll(() => removeOwnRows());
test.afterAll(() => removeOwnRows());

/** An account speaking Spanish, signed in on `page`. */
async function invitee(page: Page, tag: string): Promise<string> {
  const email = `${PREFIX}${tag}-${Date.now()}@example.com`;
  await createAccountWarm(email, PASSWORD, { language: 'es', firstName: 'Laura', lastName: 'Martín' });
  await signIn(page.request, { email, password: PASSWORD });
  return email;
}

/** A business called `name`, of an owner of its own, invites `email`; what withdraws the invitation. */
async function invitedTo(browser: Browser, name: string, index: number, email: string): Promise<() => Promise<void>> {
  const owner = await account(`owner-${index}`, 'Carlos', 'Ruiz');
  const { context, page } = await browserOf(browser, owner);
  const id = await readyBusinessOn(page.request, name, 'free');
  const invited = await apiPost(page.request, '/api/hubs/members/invite', { hub_id: id, email, role: 'hub_employee', message: '' });
  expect(invited.status(), await invited.text()).toBe(200);
  return async () => {
    const { id: member } = await rowOf(page, id, email);
    expect((await apiPost(page.request, '/api/hubs/members/cancel', { id: member })).status()).toBe(200);
    await context.close();
  };
}

/** The pixels of the card's content hidden past its edge: the card clips them, so the page never scrolls sideways. */
function hiddenByTheCard(page: Page): Promise<number> {
  return page.locator('ion-card.shell-card').evaluate((card) => card.scrollWidth - card.clientWidth);
}

test('with businesses: five invitations are counted and named in one notice, and the list stays in view', async ({ page, browser }) => {
  const errors = watchPageErrors(page);
  const email = await invitee(page, 'several');
  await readyBusinessOn(page.request, 'Panadería López', 'free');
  const withdraw: Array<() => Promise<void>> = [];
  for (const [index, name] of INVITING.entries()) withdraw.push(await invitedTo(browser, name, index, email));
  const notice = page.getByTestId('launch-invitation');
  for (const size of SIZES) {
    await page.setViewportSize(size);
    await page.goto('/launch');
    await expect(notice).toContainText('Tienes 5 invitaciones');
    for (const name of INVITING) await expect(notice).toContainText(name);
    await settled(page);
    await expect(page.getByTestId('launch-business')).toBeInViewport({ ratio: 1 });
    expect(await sidewaysScroll(page), `/launch scrolls sideways at ${size.width} px`).toEqual([]);
    expect(await hiddenByTheCard(page), `the card hides a name at ${size.width} px`).toBe(0);
    await page.screenshot({ path: shot(`launch-five-invitations-${size.width}x${size.height}`) });
  }
  for (const cancel of withdraw.slice(1)) await cancel();
  await expect(notice).toContainText('Te han invitado a Peluquería Ana');
  await withdraw[0]!();
  await expect(notice).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('without a business: the card is both invitations; declining one leaves the other', async ({ page, browser }) => {
  const errors = watchPageErrors(page);
  const email = await invitee(page, 'none');
  for (const [index, name] of INVITING.slice(0, 2).entries()) await invitedTo(browser, name, index, email);
  for (const size of SIZES) {
    await page.setViewportSize(size);
    await page.goto('/launch');
    await expect(page.getByRole('heading', { name: 'Te han invitado', exact: true })).toBeVisible();
    await expect(page.getByTestId('invitation-accept')).toHaveCount(2);
    await settled(page);
    expect(await sidewaysScroll(page), `/launch scrolls sideways at ${size.width} px`).toEqual([]);
    expect(await hiddenByTheCard(page), `the card hides a name at ${size.width} px`).toBe(0);
    await page.screenshot({ path: shot(`launch-two-invitations-no-business-${size.width}x${size.height}`), fullPage: true });
  }
  await page.locator('[data-testid^="businesses-invitation-"]', { hasText: 'Peluquería Ana' }).getByTestId('invitation-decline').click();
  await page.getByTestId('decline-dialog-submit').click();
  await page.setViewportSize(SIZES[0]);
  await expect(page.getByRole('heading', { name: `Te han invitado a ${ONE_WORD}` })).toBeVisible();
  await expect(page.getByTestId('launch-accept')).toBeVisible();
  expect(await hiddenByTheCard(page), 'the entry hides the name of the only invitation').toBe(0);
  await page.goto('/invitation');
  await expect(page.locator('.invite-card')).toContainText(ONE_WORD);
  await settled(page);
  expect(await hiddenByTheCard(page), 'the invitations page hides the name').toBe(0);
  expect(errors).toEqual([]);
});
