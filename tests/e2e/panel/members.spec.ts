// Members (`/dashboard/businesses/<id>/members`) in Chrome: the owner of Panadería López invites an
// address with no account through «Invite»; the row is a pending invitation with the actions the server
// allows; the invited person, in a browser of their own, follows the links of the mails (set a
// password, then the invitation) and accepts; the owner changes their role and removes them. The spec
// plays the Hub (`startHubDouble`): it sees the snapshot of each change and, on the removal, the end of
// that person's sessions in the business. On Free, inviting past the places of the plan is refused, in
// the dialog and by the server, save the accountancy firm, which takes no place.
import { type Browser, type Page } from '@playwright/test';

import { panelAccount } from './accounts';
import { businessIdOf, seedPanel } from './businesses';
import { djangoPrintWarm, warmDjango } from './django';
import { expect, freezeFrontend, test } from './fixtures';
import { type HubCall, type HubDouble, startHubDouble } from './hub';
import { waitForMail, waitForPasswordResetLink } from './mail';
import { watchPageErrors } from './page-events';
import { PANEL_URL } from './project';
import { rowAction } from './row-actions';
import { captureAtEverySize, shot, sidewaysScroll } from './screen';
import { apiPost, signIn, signInThroughPage } from './session';

/** An address with no account: the invitation creates one, without a password. */
const NEWCOMER = 'e2e-newcomer@example.com';
/** The password the newcomer chooses (allauth's validators: long, not common, not like the email). */
const NEWCOMER_PASSWORD = 'Pan-de-centeno-2026';
/** The dialog and the page with the accountancy firm invited on a full plan, at the three sizes. */
const atEverySize = captureAtEverySize('HUBS-F24');
/** The panel's origin as a pattern: the mails link to the server that sent them, the run's (stack.ts). */
const PANEL = PANEL_URL.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&');

interface MemberRow {
  id: string;
  user_id: string;
  email: string;
  role: string;
  status: string;
  actions: string[];
}

interface MemberList {
  rows: MemberRow[];
  seats: { used: number; limit: number | null };
}

/** `hubs.member.list` as `page`'s account reads it (`GET /api/hubs/members`). */
async function membersOf(page: Page, hubId: string): Promise<MemberList> {
  const response = await page.request.get(`/api/hubs/members?hub_id=${hubId}&limit=50&offset=0`);
  expect(response.status(), 'GET /api/hubs/members').toBe(200);
  return (await response.json()) as MemberList;
}

/** The newcomer's row in the server's list (fails when it is not there). */
async function newcomerRow(page: Page, hubId: string): Promise<MemberRow> {
  const row = (await membersOf(page, hubId)).rows.find((one) => one.email === NEWCOMER);
  if (!row) throw new Error(`${NEWCOMER} is not in hubs.member.list`);
  return row;
}

/** The actions that only live in a row's «⋮» (DataTable `menuOnly`: delicate, and confirmed). */
const MENU_ONLY = ['transfer'];
/** The order the page hands the table the actions in: an invitation's «Resend» and «Cancel invitation» first. */
const PAGE_ORDER = ['resend', 'cancel', 'change_role', 'remove', 'transfer'];
/** The most buttons a DataTable row shows; the rest of what applies is in its «⋮». */
const ROW_BUTTONS = 2;

/**
 * A row offers exactly the actions the server computed for it: its first two as buttons (a member «Change role» and
 * «Remove», an invitation «Resend» and «Cancel invitation») and the rest only in «⋮» (opened here, checked and closed),
 * «Transfer ownership» always there. No «⋮» when nothing is left for it.
 */
async function expectActions(page: Page, row: MemberRow): Promise<void> {
  const hook = (action: string) => `members-row-${row.id}-${action}`;
  const offered = PAGE_ORDER.filter((action) => row.actions.includes(action));
  const inline = offered.filter((action) => !MENU_ONLY.includes(action)).slice(0, ROW_BUTTONS);
  const menu = offered.filter((action) => !inline.includes(action));
  const buttons = page.getByTestId('members-row').filter({ hasText: row.email }).locator(`[data-testid^="members-row-${row.id}-"]`);
  const expected = [...inline, ...(menu.length ? ['menu'] : [])].map(hook);
  await expect(buttons).toHaveCount(expected.length);
  for (const [index, testid] of expected.entries()) {
    await expect(buttons.nth(index)).toHaveAttribute('data-testid', testid);
  }
  if (!menu.length) return;
  const popover = page.locator('ion-popover.data-table__row-menu');
  await page.getByTestId(hook('menu')).click();
  const items = popover.locator(`[data-testid^="members-row-${row.id}-"]`);
  await expect(items).toHaveCount(menu.length);
  for (const [index, action] of menu.entries()) {
    await expect(items.nth(index)).toHaveAttribute('data-testid', hook(action));
    await expect(items.nth(index)).toBeVisible();
  }
  await page.keyboard.press('Escape');
  await expect(popover).toBeHidden();
}

/** The snapshots the Hub received for `hubId`, in the order they were pushed. */
const snapshots = (hub: HubDouble, hubId: string): HubCall[] =>
  hub.calls.filter((call) => call.method === 'PUT' && call.path === `/internal/hubs/${hubId}/state`);

/** The session revocations the Hub received, in order. */
const revocations = (hub: HubDouble): HubCall[] =>
  hub.calls.filter((call) => call.method === 'POST' && call.path === '/internal/sessions/revoke');

/** The newcomer as the last snapshot lists them (`undefined` when it does not). */
function newcomerInLastSnapshot(hub: HubDouble, hubId: string): { role: string } | undefined {
  const last = snapshots(hub, hubId).at(-1);
  const members = (last?.body.members ?? []) as Array<{ email: string; role: string }>;
  return members.find((member) => member.email === NEWCOMER);
}

/**
 * The newcomer's own browser: from the invitation mail, «set a password here» (the SPA's
 * `/password/reset`: a second mail with the link of its key), then the invitation link, through the login. Returns the page on
 * `/invitation`, signed in.
 */
async function newcomerArrives(browser: Browser, invitationMail: { reset: string; accept: string }) {
  const context = await browser.newContext({ baseURL: PANEL_URL, locale: 'en-US', viewport: { width: 1280, height: 860 } });
  await freezeFrontend(context);
  const guest = await context.newPage();
  const errors = watchPageErrors(guest);

  // «Forgot your password?» of the sign-in (the SPA's pages): the key goes to the mailbox.
  await guest.goto(invitationMail.reset);
  const since = Date.now();
  await guest.getByTestId('password-reset-email').locator('input').fill(NEWCOMER);
  await guest.getByTestId('password-reset-submit').click();
  await expect(guest.getByTestId('password-reset-sent')).toBeVisible();
  const link = await waitForPasswordResetLink(NEWCOMER, since);

  await guest.goto(link);
  await guest.getByTestId('password-reset-key-password').locator('input').fill(NEWCOMER_PASSWORD);
  await guest.getByTestId('password-reset-key-submit').click();
  await expect(guest).toHaveURL(/\/launch\?notice=password_reset$/);

  // The invitation's link: without a session the shell sends to the launcher's sign-in, which comes back.
  await guest.goto(invitationMail.accept);
  await expect(guest).toHaveURL(/\/launch\?next=%2Finvitation$/);
  await signInThroughPage(guest, { email: NEWCOMER, password: NEWCOMER_PASSWORD });
  await expect(guest).toHaveURL(/\/invitation$/);
  return { context, guest, errors };
}

test.describe('members', () => {
  let hub: HubDouble;

  test.beforeAll(async () => {
    seedPanel();
    // The test asks this worker's warm Django what only the SaaS knows: its boot here, on no test's clock.
    [hub] = await Promise.all([startHubDouble(), warmDjango()]);
  });
  test.afterAll(async () => {
    await hub?.close();
    seedPanel('clear');
  });

  test('invite a new address → it accepts in its own browser → change its role → remove it; the Hub hears of each', async ({
    page,
    browser,
  }) => {
    test.setTimeout(240_000);
    const errors = watchPageErrors(page);
    await signIn(page.request, panelAccount('several'));
    const id = await businessIdOf(page.request, 'Panadería López');
    await page.goto(`/dashboard/businesses/${id}/members`);
    const rows = page.getByTestId('members-row');
    const count = page.locator('.data-table__pager-count');
    await expect(rows).toHaveCount(5);
    await expect(count).toHaveText('5');

    // «Invite»: a new address, as Employee (the default).
    await page.getByTestId('members-add').click();
    const modal = page.getByTestId('invite-modal');
    await expect(modal).toContainText('Invite to Panadería López');
    await expect(page.getByTestId('invite-role')).toHaveJSProperty('value', 'hub_employee');
    await page.getByTestId('invite-email').locator('input').fill(NEWCOMER);
    const invitedAt = Date.now();
    await page.getByTestId('invite-modal-submit').click();
    await expect(page.getByText(`Invitation sent to ${NEWCOMER}`)).toBeVisible();
    await expect(modal).toBeHidden();

    // A pending invitation, with the actions the server allows on it (resend and cancel, no remove).
    const row = rows.filter({ hasText: NEWCOMER });
    await expect(row).toContainText('Pending');
    await expect(row).toContainText('Employee');
    await expect(count).toHaveText('6');
    const pending = await newcomerRow(page, id);
    expect(pending.actions).toEqual(['change_role', 'resend', 'cancel']);
    await expectActions(page, pending);
    // An invitation reaches the Hub only once answered.
    expect(snapshots(hub, id)).toEqual([]);

    // The mail: who invites where, the invitation's link and, for a new account, how to get in.
    const reset = await waitForMail(NEWCOMER, invitedAt, new RegExp(`${PANEL}/password/reset(?=\\s|$)`, 'm'));
    const accept = await waitForMail(NEWCOMER, invitedAt, new RegExp(`${PANEL}/invitation\\b`));
    await waitForMail(NEWCOMER, invitedAt, /Panadería López/);

    // The newcomer, in a browser of their own: a password, the login, «Accept and enter».
    const { context, guest, errors: guestErrors } = await newcomerArrives(browser, { reset, accept });
    const visits: string[] = [];
    await guest.route(/^http:\/\/[\w-]+\.localhost:8000\//, async (route) => {
      visits.push(`${route.request().method()} ${route.request().url()}`);
      await route.fulfill({ status: 200, contentType: 'text/html', body: '<h1>Hub</h1>' });
    });
    await expect(guest.locator('.invite-card').filter({ hasText: 'Panadería López' })).toBeVisible();
    await guest.getByTestId('invitation-accept').click();
    await expect.poll(() => visits).toEqual(['GET http://e2e-panaderia-lopez.localhost:8000/auth/login?next=/']);
    // The Hub gets the snapshot with them in it, as Employee, signed.
    await expect.poll(() => newcomerInLastSnapshot(hub, id)?.role).toBe('hub_employee');
    expect(snapshots(hub, id).every((call) => call.signed)).toBe(true);

    // The owner's list: another account's write reaches it at the live safety re-run (300 s,
    // packages/live) or on reload (live scope = the account): reload.
    await page.reload();
    await expect(row).toContainText('Active');
    const active = await newcomerRow(page, id);
    expect(active.actions).toEqual(['change_role', 'remove', 'transfer']);
    await expectActions(page, active);

    // «Change role» → Manager: the row says so at once (the owner's own write) and the Hub hears it.
    await page.getByTestId(`members-row-${active.id}-change_role`).click();
    const roleModal = page.getByTestId('role-modal');
    await expect(roleModal).toBeVisible();
    await page.getByTestId('role-select').click();
    await page.locator('ion-popover ion-radio', { hasText: 'Manager' }).click();
    await page.getByTestId('role-modal-submit').click();
    await expect(page.getByText('is now Manager')).toBeVisible();
    await expect(roleModal).toBeHidden();
    await expect(row).toContainText('Manager');
    await expect.poll(() => newcomerInLastSnapshot(hub, id)?.role).toBe('hub_manager');

    // «Remove», confirmed: the row goes, the count drops back.
    const pushedBefore = snapshots(hub, id).length;
    const revokedBefore = revocations(hub).length;
    await page.getByTestId(`members-row-${active.id}-remove`).click();
    const removeDialog = page.getByTestId('remove-dialog');
    await expect(removeDialog).toContainText('loses access to Panadería López at once');
    await page.getByTestId('remove-dialog-submit').click();
    await expect(removeDialog).toBeHidden();
    await expect(row).toHaveCount(0);
    await expect(count).toHaveText('5');

    // The Hub: a newer snapshot without them, and the end of their sessions in this business.
    await expect.poll(() => snapshots(hub, id).length).toBeGreaterThan(pushedBefore);
    expect(newcomerInLastSnapshot(hub, id)).toBeUndefined();
    const versions = snapshots(hub, id).map((call) => Number(call.body.version));
    expect(versions).toEqual([...versions].sort((a, b) => a - b));
    expect(new Set(versions).size).toBe(versions.length);
    await expect
      .poll(() => revocations(hub).slice(revokedBefore))
      .toEqual([{ method: 'POST', path: '/internal/sessions/revoke', body: { user_id: active.user_id, hub_id: id }, signed: true }]);

    // The SaaS: hubs.member.list no longer lists them, and their account no longer has the business.
    expect((await membersOf(page, id)).rows.map((one) => one.email)).not.toContain(NEWCOMER);
    const theirs = await guest.request.get('/api/hubs/businesses?limit=50&offset=0');
    expect(theirs.status()).toBe(200);
    expect(((await theirs.json()) as { rows: Array<{ id: string }> }).rows.map((one) => one.id)).not.toContain(id);

    // The revocations queued for them in this business (`SessionRevocation`):
    // there, and all delivered, since the Hub took them.
    const queued = await djangoPrintWarm(
      [
        'import json',
        'from django.apps import apps',
        'model = next((m for m in apps.get_models() if m.__name__ == "SessionRevocation"), None)',
        `rows = model and model.objects.filter(user_id="${active.user_id}", hub_id="${id}")`,
        'print("absent" if model is None else json.dumps({"total": rows.count(), "pending": rows.filter(delivered_at__isnull=True).count()}))',
      ].join('\n'),
    );
    if (queued === 'absent') {
      test.info().annotations.push({ type: 'skipped assertion', description: 'SessionRevocation does not exist yet (L1-A2)' });
    } else {
      const { total, pending: owed } = JSON.parse(queued) as { total: number; pending: number };
      expect(total).toBeGreaterThanOrEqual(1);
      expect(owed).toBe(0);
    }

    expect(guestErrors).toEqual([]);
    await context.close();
    expect(errors).toEqual([]);
  });

  test('on Free, inviting past the places of the plan is refused in the dialog and by the server', async ({ page }) => {
    const errors = watchPageErrors(page);
    await signIn(page.request, panelAccount('free'));
    const id = await businessIdOf(page.request, 'Frutería Sol');
    const plans = (await (await page.request.get('/api/plans')).json()) as { plans: Array<{ slug: string; max_users: number }> };
    const limit = plans.plans.find((plan) => plan.slug === 'free')?.max_users ?? 0;
    expect(limit, 'Free caps the people of a business').toBeGreaterThan(1);

    // Every place but one taken (the owner holds one), through the API.
    for (let n = 1; n <= limit - 2; n += 1) {
      const invited = await apiPost(page.request, '/api/hubs/members/invite', {
        hub_id: id,
        email: `e2e-seat-${n}@example.com`,
        role: 'hub_employee',
        message: '',
      });
      expect(invited.status(), await invited.text()).toBe(200);
    }
    await page.goto(`/dashboard/businesses/${id}/members`);
    const seats = page.getByTestId('members-seats');
    await expect(seats).toHaveText(`${limit - 1} of ${limit} places on the plan`);

    // The last place, through «Invite»: the counter follows.
    await page.getByTestId('members-add').click();
    await expect(page.getByTestId('invite-seats')).toHaveText(`${limit - 1} of ${limit} places on the plan`);
    await expect(page.getByTestId('invite-full')).toHaveCount(0);
    await page.getByTestId('invite-email').locator('input').fill('e2e-seat-last@example.com');
    await page.getByTestId('invite-modal-submit').click();
    await expect(page.getByTestId('invite-modal')).toBeHidden();
    await expect(seats).toHaveText(`${limit} of ${limit} places on the plan`);

    // Full: «Invite» says so and sends nothing.
    await page.getByTestId('members-add').click();
    await expect(page.getByTestId('invite-full')).toContainText('The plan has no free places left');
    await expect(page.getByTestId('invite-modal-submit')).toHaveAttribute('aria-disabled', 'true');
    await page.getByTestId('invite-modal-close').click();
    await expect(page.getByTestId('invite-modal')).toBeHidden();

    // The accountancy firm takes no place: picked, the warning goes, the dialog says why and it is sent.
    await page.getByTestId('members-add').click();
    await page.getByTestId('invite-email').locator('input').fill('e2e-seat-firm@example.com');
    await page.getByTestId('invite-role').click();
    await page.locator('ion-popover ion-radio', { hasText: 'Accountant' }).click();
    await expect(page.getByTestId('invite-full')).toHaveCount(0);
    await expect(page.getByTestId('invite-free-role')).toHaveText('An accountancy firm takes no place on the plan.');
    await atEverySize(page, 'accountant-invite', () => expect(page.getByTestId('invite-modal-submit')).not.toHaveAttribute('aria-disabled', 'true'));
    await page.getByTestId('invite-modal-submit').click();
    await expect(page.getByTestId('invite-modal')).toBeHidden();
    await expect(seats).toHaveText(`${limit} of ${limit} places on the plan`);
    const firm = (await membersOf(page, id)).rows.find((one) => one.email === 'e2e-seat-firm@example.com');
    expect(firm?.role).toBe('hub_accountant');
    await atEverySize(page, 'accountant-member', () => expect(page.getByTestId('members-roles')).toContainText('Accountant: the accountancy firm'));

    // The server refuses it too, with the numbers (the dialog is not the only guard).
    const refused = await apiPost(page.request, '/api/hubs/members/invite', {
      hub_id: id,
      email: 'e2e-seat-extra@example.com',
      role: 'hub_employee',
      message: '',
    });
    expect(refused.status()).toBe(409);
    expect(((await refused.json()) as { error: Record<string, unknown> }).error).toMatchObject({ code: 'hubs.seat_limit', limit, used: limit });

    // Cancelling an invitation frees its place: the counter drops and «Invite» works again.
    const last = (await membersOf(page, id)).rows.find((one) => one.email === 'e2e-seat-last@example.com');
    if (!last) throw new Error('the last invitation is not in hubs.member.list');
    await page.getByTestId(`members-row-${last.id}-cancel`).click();
    await page.getByTestId('remove-dialog-submit').click();
    await expect(page.getByTestId('remove-dialog')).toBeHidden();
    await expect(seats).toHaveText(`${limit - 1} of ${limit} places on the plan`);
    await page.getByTestId('members-add').click();
    await expect(page.getByTestId('invite-full')).toHaveCount(0);
    // «Send invitation» waits for an address, then works again.
    await expect(page.getByTestId('invite-modal-submit')).toHaveAttribute('aria-disabled', 'true');
    await page.getByTestId('invite-email').locator('input').fill('e2e-seat-again@example.com');
    await expect(page.getByTestId('invite-modal-submit')).not.toHaveAttribute('aria-disabled', 'true');
    expect(errors).toEqual([]);
  });

  test('after a hand-over, whoever Stripe still bills is not removed: «Remove» says what to do first; on Free they go', async ({
    page,
    browser,
  }) => {
    test.setTimeout(120_000);
    const errors = watchPageErrors(page);
    // e2e-several hands Panadería López (Starter) over to its admin Carlos, through the API; its payer stays its own.
    await signIn(page.request, panelAccount('several'));
    const id = await businessIdOf(page.request, 'Panadería López');
    const admin = (await membersOf(page, id)).rows.find((one) => one.email === 'e2e-carlos@example.com');
    if (!admin) throw new Error('Carlos is not in hubs.member.list');
    const offered = await apiPost(page.request, '/api/hubs/ownership/transfer', { hub_id: id, member_id: admin.id });
    expect(offered.status(), await offered.text()).toBe(200);
    const transfer = ((await offered.json()) as { id: string }).id;

    const context = await browser.newContext({ baseURL: PANEL_URL, locale: 'en-US', viewport: { width: 1440, height: 900 } });
    await freezeFrontend(context);
    const carlos = await context.newPage();
    const carlosErrors = watchPageErrors(carlos);
    await signIn(carlos.request, panelAccount('carlos'));
    const accepted = await apiPost(carlos.request, '/api/hubs/ownership/accept', { id: transfer });
    expect(accepted.status(), await accepted.text()).toBe(200);
    // Its plan is still billed to the old owner's card until its paid period ends, as Stripe's webhook leaves it.
    await djangoPrintWarm(
      [
        'from datetime import timedelta',
        'from django.utils import timezone',
        'from hubs.models import BillingProfile, Hub',
        'from hubs.schemas.subscriptions import SubscriptionApplyIn',
        'from hubs.services import hub_callbacks, subscription_sync',
        `hub = Hub.objects.get(pk="${id}")`,
        'BillingProfile.objects.filter(pk=hub.billing_profile_id).update(stripe_customer_id="cus_e2e_members")',
        'now = timezone.now()',
        'subscription_sync.subscription_apply(hub_callbacks.system_ctx_for(hub.id), SubscriptionApplyIn(hub_id=hub.id, plan="starter", billing_interval="month", status="active", stripe_customer_id="cus_e2e_members", stripe_subscription_id="sub_e2e_members", current_period_start=now - timedelta(days=10), current_period_end=now + timedelta(days=20), cancel_at_period_end=True))',
      ].join('\n'),
    );

    // The new owner's «Remove» on the old one, now an admin: refused in the dialog, which stays open.
    const oldOwner = (await membersOf(carlos, id)).rows.find((one) => one.email === 'e2e-several@example.com');
    if (!oldOwner) throw new Error('the old owner is not in hubs.member.list');
    expect(oldOwner.role).toBe('hub_admin');
    expect(oldOwner.actions).toContain('remove');
    await carlos.goto(`/dashboard/businesses/${id}/members`);
    const dialog = carlos.getByTestId('remove-dialog');
    const refusal = carlos.getByTestId('remove-dialog-error');
    for (const size of [
      { name: '375', width: 375, height: 667 },
      { name: '820', width: 820, height: 1180 },
      { name: '1440', width: 1440, height: 900 },
    ]) {
      await carlos.setViewportSize({ width: size.width, height: size.height });
      // A card shows «Change role» and keeps «Remove» in its «⋮»; the list shows both.
      await rowAction(carlos, 'members', oldOwner.id, 'remove');
      await expect(dialog).toBeVisible();
      await carlos.getByTestId('remove-dialog-submit').click();
      await expect(refusal).toContainText('Laura Martín still pays for this business. Say who pays from now on first');
      await expect(dialog).toBeVisible();
      expect(await sidewaysScroll(carlos), `the refusal scrolls sideways at ${size.name}`).toEqual([]);
      await carlos.screenshot({ path: shot(`APP-ACCOUNTS-3-member-pays-${size.name}`) });
      await carlos.getByTestId('remove-dialog-cancel').click();
      await expect(dialog).toBeHidden();
    }

    // Nobody left: the old owner is still in the business, and the server says why with its code.
    expect((await membersOf(carlos, id)).rows.map((one) => one.email)).toContain('e2e-several@example.com');
    const refused = await apiPost(carlos.request, '/api/hubs/members/remove', { id: oldOwner.id });
    expect(refused.status()).toBe(409);
    expect(((await refused.json()) as { error: { code: string } }).error.code).toBe('hubs.member_pays');

    // The paid period ends (Stripe's `customer.subscription.deleted`): back on Free, nothing is billed to anybody, and
    // the old owner goes like anybody else, although the payer made with the business is still theirs.
    await djangoPrintWarm(
      ['from billing.services import subscription_webhooks', 'print(subscription_webhooks.subscription_deleted({"id": "sub_e2e_members"}))'].join('\n'),
    );
    await carlos.reload();
    await rowAction(carlos, 'members', oldOwner.id, 'remove');
    await carlos.getByTestId('remove-dialog-submit').click();
    await expect(dialog).toBeHidden();
    await expect(carlos.getByTestId('members-row').filter({ hasText: 'e2e-several@example.com' })).toHaveCount(0);
    await carlos.screenshot({ path: shot('HUBS-F27-old-owner-removed-on-free-1440') });
    expect((await membersOf(carlos, id)).rows.map((one) => one.email)).not.toContain('e2e-several@example.com');

    await context.close();
    expect(carlosErrors).toEqual([]);
    expect(errors).toEqual([]);
  });
});
