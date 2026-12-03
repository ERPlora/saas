// The eye of the password fields, with the page in Spanish: a screen reader and the pointer get «Mostrar contraseña» or
// «Ocultar contraseña», and the field does what it says. Signed out, in both tabs of the entry; signed in, in the two
// fields of «Cambiar tu contraseña».
import type { Locator } from '@playwright/test';

import { removeAccountsWarm, signInNewAccount } from './accounts';
import { expect, test } from './fixtures';
import { watchPageErrors } from './page-events';

test.use({ locale: 'es-ES', extraHTTPHeaders: { 'Accept-Language': 'es-ES' } });

const TYPED = 'una-clave-larga-42';
const ACCOUNTS = 'e2e-password-eye-';

test.afterAll(() => removeAccountsWarm(ACCOUNTS));

/** Types in `field` (an `ion-input`), shows it and hides it with its eye. */
async function showsAndHides(field: Locator): Promise<void> {
  const input = field.locator('input');
  await input.fill(TYPED);
  await expect(input).toHaveAttribute('type', 'password');

  const show = field.getByRole('button', { name: 'Mostrar contraseña', exact: true });
  await expect(field.getByTitle('Mostrar contraseña', { exact: true })).toBeVisible();
  await show.click();
  await expect(input).toHaveAttribute('type', 'text');
  await expect(input).toHaveValue(TYPED);

  await expect(field.getByTitle('Ocultar contraseña', { exact: true })).toBeVisible();
  await field.getByRole('button', { name: 'Ocultar contraseña', exact: true }).click();
  await expect(input).toHaveAttribute('type', 'password');
  await expect(show).toBeVisible();
}

test('ACCOUNTS-F04 ACCOUNTS-F01 the eye of the entry, in «Entrar» and in «Crear cuenta»', async ({ page }) => {
  const errors = watchPageErrors(page);
  for (const path of ['/launch', '/launch?tab=signup']) {
    await page.goto(path);
    await showsAndHides(page.getByTestId('login-password'));
  }
  expect(errors).toEqual([]);
});

test('ACCOUNTS-F08 the eyes of the two fields of «Cambiar tu contraseña»', async ({ page }) => {
  const errors = watchPageErrors(page);
  await signInNewAccount(page.request, `${ACCOUNTS}${Date.now()}@example.com`, 'Pan-de-centeno-2026', { language: 'es' });
  await page.goto('/dashboard/account/security');
  await page.getByTestId('password-row-change').click();
  for (const field of ['password-current', 'password-new']) await showsAndHides(page.getByTestId(field));
  expect(errors).toEqual([]);
});
