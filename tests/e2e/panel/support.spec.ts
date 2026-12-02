// The support chat from the panel (support/WORKBOOK.md), whole: a customer writes with files, the team gets it in its
// mailbox with where it was written, an agent answers with «Reply» and the answer comes up on the screen that is open,
// the customer gets its copy and answers it from their mail. The worker's passes and the two mail programs are played by
// support_mail.py. Accounts of this spec: `e2e-support-…`.
import type { Page } from '@playwright/test';

import { createAccountWarm, removeAccountsWarm } from './accounts';
import { djangoPrintWarm, runSeedWarm } from './django';
import { expect, test } from './fixtures';
import { openUserMenu } from './language-review';
import { MAILING, mailPartsOf } from './mail';
import { watchPageErrors } from './page-events';
import { captureAtEverySize } from './screen';
import { signIn } from './session';

const atEverySize = captureAtEverySize('SUPPORT');

const PREFIX = 'e2e-support-';
const PASSWORD = 'Centeno-y-masa-madre-26';

/** A photo of 4×4 px and a file no browser shows. */
const PHOTO = {
  name: 'ticket.png',
  mimeType: 'image/png',
  buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAQAAAAECAIAAAAmkwkpAAAAEElEQVR4nGM4YSMHRwzEcQDiIxIhbVeJpgAAAABJRU5ErkJggg==', 'base64'),
};
const PDF = { name: 'factura de mayo.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.7\n%%EOF\n') };

const mailing = (...args: string[]) => runSeedWarm('support_mail.py', args, MAILING);

const messages = (page: Page) => page.getByTestId('support-chat-message');
/** The pictures of the conversation, loaded: their widths (0: the server did not give it). */
const pictures = (page: Page) =>
  messages(page)
    .locator('img')
    .evaluateAll((images) => images.map((image) => (image as HTMLImageElement).naturalWidth));

/** Where the team reads (`SUPPORT_EMAIL`): only Django knows it, read once before the tests. */
let team: string;

test.beforeAll(() => removeAccountsWarm(PREFIX));
test.beforeAll(async () => {
  team = await djangoPrintWarm('from django.conf import settings\nprint(settings.SUPPORT_EMAIL)');
  // The first pass boots the worker's twin: on no test's clock.
  await mailing('deliver');
});
test.afterAll(() => removeAccountsWarm(PREFIX));

test('SUPPORT-F01 · SUPPORT-F03 · SUPPORT-F04: a message with files leaves by email, and the answer sent by email comes up on the open chat', async ({
  page,
}) => {
  const errors = watchPageErrors(page);
  const me = await createAccountWarm(`${PREFIX}ana-${Date.now()}@example.com`, PASSWORD, { language: 'en' });
  await signIn(page.request, me);

  await page.goto('/dashboard/account/profile');
  await openUserMenu(page);
  await page.getByTestId('user-menu-support').click();
  await expect(page).toHaveURL(/\/dashboard\/support$/);
  await atEverySize(page, 'empty', async () => {
    await expect(page.getByTestId('support-chat-empty')).toContainText('How can we help you?');
    await expect(page.getByTestId('support-chat-send')).toBeVisible();
  });

  // Written, with two files, and on the screen at once.
  await page.getByTestId('support-chat-attach-input').setInputFiles([PHOTO, PDF]);
  await page.getByTestId('support-chat-input').locator('textarea').fill('The printer stops.\nNothing comes out since this morning.');
  const since = Date.now();
  await page.getByTestId('support-chat-send').click();
  await expect(messages(page)).toHaveCount(1);
  await expect(messages(page)).toContainText('Nothing comes out since this morning.');
  await expect.poll(() => pictures(page)).toEqual([4]);
  await expect(page.getByTestId('support-chat-input').locator('textarea')).toHaveValue('');

  // The team's mail: the text, the files and where it was written.
  await mailing('deliver');
  const toTeam = await mailPartsOf(team, since, `[Support] ${me.email}`);
  expect(toTeam.parts).toEqual(['multipart/alternative', PHOTO.mimeType, PDF.mimeType]);
  for (const said of ['Nothing comes out since this morning.', me.email, '/dashboard/account/profile', 'Mozilla/5.0']) {
    expect(toTeam.text).toContain(said);
  }

  // An agent answers it with «Reply»: the answer comes up here by itself, without what the mail quotes.
  expect(await mailing('agent', me.email, 'Turn the printer off and on, as in the photo.')).toContain("'kept': 1");
  const answer = messages(page).nth(1);
  await expect(answer).toContainText('Turn the printer off and on, as in the photo.');
  await expect(answer).toHaveAttribute('data-author', 'agent');
  await expect(answer).toContainText('Marta Ruiz');
  await expect(answer).not.toContainText('wrote:');
  await expect.poll(async () => (await pictures(page)).every((width) => width > 0)).toBe(true);
  await atEverySize(page, 'answered', async () => {
    await expect(messages(page)).toHaveCount(2);
    await expect(page.getByTestId('support-chat-send')).toBeVisible();
  });

  // Seen, so read; and the customer has it in their mail too, which they answer.
  const readAt = `from support.models import Conversation\nprint(Conversation.objects.get(user__email=${JSON.stringify(me.email)}).customer_read_at is not None)`;
  await expect.poll(() => djangoPrintWarm(readAt)).toBe('True');
  await mailing('deliver');
  const copy = await mailPartsOf(me.email, since, 'Your ERPlora support chat');
  expect(copy.parts).toEqual(['multipart/alternative', 'image/png']);
  expect(copy.text).toContain('Turn the printer off and on, as in the photo.');
  expect(await mailing('customer', me.email, 'It works now, thank you.')).toContain("'kept': 1");
  await expect(messages(page).nth(2)).toContainText('It works now, thank you.');
  await expect(messages(page).nth(2)).toHaveAttribute('data-author', 'customer');

  // Opened again it is all there, and a file that is no picture is downloaded with its name.
  await page.reload();
  await expect(messages(page)).toHaveCount(3);
  const download = page.waitForEvent('download');
  await messages(page).first().getByText(PDF.name).click();
  expect((await download).suggestedFilename()).toBe(PDF.name);
  expect(errors).toEqual([]);
});

test('SUPPORT-F01: a message that does not leave says why and stays in the box, with its file', async ({ page }) => {
  const me = await createAccountWarm(`${PREFIX}lost-${Date.now()}@example.com`, PASSWORD, { language: 'en' });
  await signIn(page.request, me);
  await page.goto('/dashboard/support');
  await expect(page.getByTestId('support-chat-empty')).toBeVisible();

  await page.route('**/api/support/messages/send', (route) => route.abort());
  await page.getByTestId('support-chat-attach-input').setInputFiles([PHOTO]);
  const box = page.getByTestId('support-chat-input').locator('textarea');
  await box.fill('The printer stops.');
  await page.getByTestId('support-chat-send').click();
  await expect(page.getByTestId('support-chat-send-failed')).toContainText(team);
  await atEverySize(page, 'not-sent', async () => {
    await expect(page.getByTestId('support-chat-send-failed')).toBeVisible();
    await expect(box).toHaveValue('The printer stops.');
  });

  await page.unroute('**/api/support/messages/send');
  await page.getByTestId('support-chat-send').click();
  await expect(messages(page)).toHaveCount(1);
  await expect.poll(() => pictures(page)).toEqual([4]);
  await expect(page.getByTestId('support-chat-send-failed')).toHaveCount(0);
});
