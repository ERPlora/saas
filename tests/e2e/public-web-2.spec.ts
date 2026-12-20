// The public web of erplora.com, part 2 (public/WORKBOOK.md PUBLIC-F15…F28), in a real Chrome under
// the production CSP with zero violations: the help center and its search, the support routes, the contact form
// (its topic, what reaches support and what comes back when a message is refused), the cookie notice that only
// asks when there is something to ask, the legal texts and the responsible declaration, the documentation's old
// address, the app store with its filters and an app's page, the free hub on /download/ with the Free plan's
// limits, the app's page, the published version and the retired Bridge. Each screen is captured at 390×844,
// 834×1112 and 1440×900 in `.artifacts/`.
// flow: PUBLIC-F15 PUBLIC-F16 PUBLIC-F17 PUBLIC-F18 PUBLIC-F19 PUBLIC-F20
// flow: PUBLIC-F21 PUBLIC-F22 PUBLIC-F23 PUBLIC-F24 PUBLIC-F25 PUBLIC-F26
import { execFileSync } from 'node:child_process';
import { mkdirSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import type { Page, Route } from '@playwright/test';

import { djangoEnv } from './django-env';
import { horizontalOverflow } from './horizontal-overflow';
import { PUBLIC_MAIL_DIR } from './playwright.config';
import { expect, test } from './public-test';

const HERE = dirname(fileURLToPath(import.meta.url));
const SAAS_DIR = join(HERE, '..', '..');
const ARTIFACTS = join(HERE, '.artifacts');
const VIEWPORTS = [
  { width: 390, height: 844 },
  { width: 834, height: 1112 },
  { width: 1440, height: 900 },
];
/** The app global-setup seeds (store_docs_seed.py): listed, with Spanish documentation, requiring another. */
const APP = 'e2e_store_docs';

/** Every CSP violation and page error, however the browser reports it (as public-web.spec.ts). */
async function watch(page: Page) {
  const reports: string[] = [];
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/csp-report/')) reports.push(request.postData() ?? '');
  });
  page.on('console', (message) => {
    if (/content security policy|trusted ?type|refused to/i.test(message.text())) consoleErrors.push(message.text());
  });
  page.on('pageerror', (error) => pageErrors.push(String(error)));
  await page.addInitScript(() => {
    const w = window as unknown as { __csp: string[] };
    w.__csp = [];
    document.addEventListener('securitypolicyviolation', (event) =>
      w.__csp.push(`${event.violatedDirective} ${event.blockedURI}`),
    );
  });
  return async (where: string) => {
    const violations = await page.evaluate(() => (window as unknown as { __csp: string[] }).__csp);
    expect({ violations, reports, consoleErrors, pageErrors }, where).toEqual({
      violations: [],
      reports: [],
      consoleErrors: [],
      pageErrors: [],
    });
  };
}

/** The page at the three viewports, each loaded afresh and captured whole. */
async function captureEverywhere(page: Page, path: string, key: string, ready: (page: Page) => Promise<void>) {
  mkdirSync(ARTIFACTS, { recursive: true });
  for (const viewport of VIEWPORTS) {
    await page.setViewportSize(viewport);
    await page.goto(path);
    await ready(page);
    const overflow = await horizontalOverflow(page);
    expect(overflow, `${path} overflows sideways at ${viewport.width}px`).toBeLessThanOrEqual(0);
    await page.screenshot({ path: join(ARTIFACTS, `APP-PUBLIC-2-${key}-${viewport.width}.png`), fullPage: true });
  }
}

const heading = (page: Page) => page.getByRole('heading', { level: 1 });

/** The mails the public server wrote (Django's file backend), newest last. */
function mails(): string[] {
  try {
    return readdirSync(PUBLIC_MAIL_DIR)
      .sort()
      .map((name) => readFileSync(join(PUBLIC_MAIL_DIR, name), 'utf8'));
  } catch {
    return [];
  }
}

/** Types into an ion-input / ion-textarea of the contact form. */
async function fill(page: Page, name: string, value: string) {
  await page.locator(`#contact-form [name="${name}"] :is(input, textarea)`).fill(value);
}

test.beforeAll(() => {
  // The cookie groups every deploy seeds (saas-migrate runs init_cookie_groups): the same here.
  execFileSync('uv', ['run', 'python', 'manage.py', 'init_cookie_groups'], { cwd: SAAS_DIR, env: djangoEnv(true) });
});

// Reduced motion paints every revealed block at once, so a full-page capture shows the whole page.
test.use({ locale: 'en-GB', reducedMotion: 'reduce' });

test('PUBLIC-F15 the help center lists the guides, opens one and finds by search', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/help/', 'PUBLIC-G01', async (p) => {
    await expect(heading(p)).toContainText('Help center.');
    await expect(p.locator('[data-help-section]')).not.toHaveCount(0);
  });

  // Every guide starts folded (PUBLIC-F15): the click opens the first one. Ionic marks the accordion `hydrated` once
  // its header listens; a click before that is lost.
  const first = page.locator('[data-help-section]').first();
  await expect(first).toHaveClass(/\bhydrated\b/);
  await expect(first.locator('[slot="content"]')).toBeHidden();
  await first.locator('ion-item[slot="header"]').click();
  await expect(first).toHaveClass(/\baccordion-expanded\b/);
  await expect(first.locator('[slot="content"]')).toBeVisible();

  await page.locator('#help-search input').fill('zzzz-no-guide-says-this');
  await expect(page.locator('#help-no-results')).toBeVisible();
  await page.locator('#help-search input').fill('');
  await expect(page.locator('#help-no-results')).toBeHidden();
  await clean('/help/');
});

test('PUBLIC-F15 the support page offers the guides, the form and the address', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/support/', 'PUBLIC-G19', async (p) => {
    await expect(heading(p)).toContainText('We are here to help.');
  });

  const routes = page.locator('.ep-grid-cards a');
  await expect(routes).toHaveCount(3);
  await routes.nth(1).click();
  await expect(page).toHaveURL(/\/contact\/$/);
  await clean('/support/');
});

test('PUBLIC-F16 PUBLIC-F17 PUBLIC-F18 a message from Collaborate reaches support on its topic, answerable by «Reply»', async ({ page }) => {
  const clean = await watch(page);
  rmSync(PUBLIC_MAIL_DIR, { recursive: true, force: true });

  await captureEverywhere(page, '/contact/?subject=collaborate', 'PUBLIC-G39', async (p) => {
    await expect(heading(p)).toContainText('Get in Touch');
    await expect(p.locator('#contact-form input[name="subject"]')).toHaveValue('collaborate');
  });
  // One address, one chat and one reply time (PUBLIC-F18).
  await expect(page.getByText('Within 4 business hours', { exact: true })).toBeVisible();
  await expect(page.locator('main a[href^="https://wa.me/"]')).toHaveCount(1);
  await expect(page.locator('a[href^="tel:"]')).toHaveCount(0);
  await expect(page.locator('a[href="mailto:info@erplora.com"]')).toHaveCount(0);

  // From Collaborate, its button opens the form on its topic (PUBLIC-F17).
  await page.goto('/collaborate/');
  await page.locator('a.ep-button[href="/contact/?subject=collaborate"]').first().click();
  await expect(page).toHaveURL(/\/contact\/\?subject=collaborate$/);

  await fill(page, 'first_name', 'Anne');
  await fill(page, 'last_name', 'Garcia');
  await fill(page, 'email', 'anne@example.com');
  await fill(page, 'message', 'We would like to join the programme.');
  await page.locator('#contact-form ion-button[type="submit"]').click();

  await expect(page).toHaveURL(/\/contact\/#contacto$/);
  await expect(page.locator('ion-toast')).toContainText('within 4 business hours');
  const [mail] = mails();
  expect(mail).toContain('Subject: Contact Form [Collaborator program]: Anne Garcia');
  expect(mail).toContain('Reply-To: anne@example.com');
  expect(mail).toContain('We would like to join the programme.');
  await clean('/contact/');
});

test('PUBLIC-F16 a refused message comes back with what was typed', async ({ page }) => {
  const clean = await watch(page);
  rmSync(PUBLIC_MAIL_DIR, { recursive: true, force: true });
  await page.goto('/contact/');

  await fill(page, 'first_name', 'Anne');
  await fill(page, 'last_name', 'Garcia');
  // The browser's check takes it (a dot after the @); the server's does not.
  await fill(page, 'email', 'anne@example..com');
  await fill(page, 'message', 'Please call me back.');
  await page.locator('#contact-form ion-button[type="submit"]').click();

  await expect(page.locator('ion-toast')).toContainText('Enter a valid email address.');
  await expect(page.locator('#contact-form [name="first_name"] input')).toHaveValue('Anne');
  await expect(page.locator('#contact-form [name="email"] input')).toHaveValue('anne@example..com');
  await expect(page.locator('#contact-form [name="message"] textarea')).toHaveValue('Please call me back.');
  expect(mails()).toEqual([]);
  await clean('/contact/ refused');
});

/** Opens the contact form and fills what it asks. */
async function fillContactForm(page: Page) {
  await page.goto('/contact/');
  await fill(page, 'first_name', 'Anne');
  await fill(page, 'last_name', 'Garcia');
  await fill(page, 'email', 'anne@example.com');
  await fill(page, 'message', 'Two taps, one message.');
}

test('PUBLIC-F16 a double tap on «Get in touch» sends the message once', async ({ page }) => {
  const clean = await watch(page);
  rmSync(PUBLIC_MAIL_DIR, { recursive: true, force: true });
  await fillContactForm(page);
  const posts: string[] = [];
  page.on('request', (request) => {
    if (request.method() === 'POST' && new URL(request.url()).pathname === '/contact/submit/') posts.push(request.url());
  });
  // The message is held on its way, as on a slow network, so that the second tap lands while it travels.
  let release = () => {};
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route('**/contact/submit/', async (route: Route) => {
    await released;
    // The browser drops a message on its way when a newer one replaces it: there is nothing left to continue.
    await route.continue().catch(() => undefined);
  });
  // A finger taps where the button is: raw input, which the held page change does not wait for as a locator does.
  const button = page.locator('#contact-form ion-button[type="submit"]');
  await button.scrollIntoViewIfNeeded();
  const box = await button.boundingBox();
  if (!box) throw new Error('the contact form has no «Get in touch» on screen');
  const tap = () => page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);

  await tap();
  await expect.poll(() => posts.length).toBe(1);
  await tap();
  await page.waitForTimeout(500); // time for the browser to set off a second message
  release();

  await expect(page).toHaveURL(/\/contact\/#contacto$/);
  await expect(page.locator('ion-toast')).toContainText('within 4 business hours');
  expect(posts).toHaveLength(1);
  expect(mails()).toHaveLength(1);
  await clean('/contact/ double tap');
});

test('PUBLIC-F16 a contact page the browser brings back from its cache sends again', async ({ page }) => {
  // The page stays put: each send is counted instead of leaving it.
  await page.addInitScript(() => {
    const counted = window as unknown as { sends: number };
    counted.sends = 0;
    HTMLFormElement.prototype.submit = function () {
      counted.sends += 1;
    };
  });
  await fillContactForm(page);
  const button = page.locator('#contact-form ion-button[type="submit"]');
  const sends = () => page.evaluate(() => (window as unknown as { sends: number }).sends);

  await button.click();
  await expect.poll(sends).toBe(1);
  await expect(button).toHaveAttribute('disabled');

  await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })));
  await expect(button).not.toHaveAttribute('disabled');
  await button.click();
  await expect.poll(sends).toBe(2);
});

test('PUBLIC-F16 a message stopped by the form’s own checks leaves «Get in touch» ready to send', async ({ page }) => {
  const clean = await watch(page);
  rmSync(PUBLIC_MAIL_DIR, { recursive: true, force: true });
  await fillContactForm(page);
  await fill(page, 'message', '');
  const button = page.locator('#contact-form ion-button[type="submit"]');

  await button.click();
  await expect(page.locator('#contact-form ion-textarea[name="message"]')).toHaveClass(/ion-invalid/);
  await expect(button).not.toHaveAttribute('disabled');

  await fill(page, 'message', 'Now it says what I need.');
  await button.click();
  await expect(page.locator('ion-toast')).toContainText('within 4 business hours');
  expect(mails()).toHaveLength(1);
  await clean('/contact/ after its checks');
});

test('PUBLIC-F19 no tracker configured: no notice, only technical cookies, and the choice per group', async ({
  page,
  context,
}) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/legal/cookies/', 'PUBLIC-G43', async (p) => {
    await expect(heading(p)).toBeVisible();
    await expect(p.locator('.cookie-banner, #cookie-banner, [data-cookie-banner]')).toHaveCount(0);
  });
  await page.goto('/');
  const names = (await context.cookies()).map((cookie) => cookie.name).sort();
  expect(names.every((name) => ['csrftoken', 'sessionid', 'django_language', '_lang', 'messages'].includes(name))).toBe(true);

  await captureEverywhere(page, '/cookies/', 'PUBLIC-G44', async (p) => {
    await expect(p.getByText('Manage optional cookies')).toBeVisible();
  });
  await expect(page.getByText('Essential cookies', { exact: true })).toBeVisible();
  await expect(page.getByText('Analytical cookies', { exact: true })).toBeVisible();
  await clean('/cookies/');
});

test('PUBLIC-F20 the legal texts read, each with its own page', async ({ page }) => {
  const clean = await watch(page);
  for (const [path, key] of [
    ['/legal/privacy/', 'PUBLIC-G45-privacy'],
    ['/legal/terms/', 'PUBLIC-G45-terms'],
    ['/legal/legal-notice/', 'PUBLIC-G45-legal-notice'],
  ] as const) {
    await captureEverywhere(page, path, key, async (p) => {
      await expect(heading(p)).toBeVisible();
    });
  }
  await page.goto('/legal/privacy/');
  await expect(page.getByText('Ireland region, eu-west-1', { exact: false }).first()).toBeVisible();
  await clean('legal');
});

test.describe('in Spanish', () => {
  test.use({ locale: 'es-ES' });

  // flow: PUBLIC-F20 PUBLIC-F08
  test('PUBLIC-F20 the privacy policy says who hears a dictation and that ERPlora keeps no audio', async ({ page }) => {
    const clean = await watch(page);
    mkdirSync(ARTIFACTS, { recursive: true });
    for (const viewport of VIEWPORTS) {
      await page.setViewportSize(viewport);
      await page.goto('/legal/privacy/');
      const recipients = page.getByRole('heading', { level: 2, name: '5. Destinatarios — Encargados del tratamiento' });
      const transfers = page.getByRole('heading', { level: 2, name: '6. Transferencias internacionales' });
      const dictation = page.locator('li', { hasText: 'Dictado por voz:' });
      await expect(dictation).toContainText('en tu hub y en el panel de tu cuenta de erplora.com');
      await expect(dictation).toContainText('En Chrome, ese reconocimiento de voz es un servicio de Google, que recibe el audio');
      await expect(dictation).toContainText('Ni tu hub ni ERPlora recibe ni guarda el audio');
      // erplora.com no longer sends a dictation to any provider.
      await expect(page.locator('li', { hasText: 'API de OpenAI:' })).toHaveCount(0);
      await expect(transfers).toBeVisible();
      await expect(page.getByText('Estas transferencias', { exact: false })).toHaveCount(0);
      const overflow = await horizontalOverflow(page);
      expect(overflow, `/legal/privacy/ overflows sideways at ${viewport.width}px`).toBeLessThanOrEqual(0);
      // The whole of section 5, from its heading to the next one.
      await recipients.scrollIntoViewIfNeeded();
      const top = await recipients.evaluate((node) => node.getBoundingClientRect().top + window.scrollY);
      const bottom = await transfers.evaluate((node) => node.getBoundingClientRect().top + window.scrollY);
      await page.screenshot({
        path: join(ARTIFACTS, `PUBLIC-F20-privacy-dictation-${viewport.width}.png`),
        fullPage: true,
        clip: { x: 0, y: Math.max(0, top - 16), width: viewport.width, height: bottom - top + 16 },
      });
    }
    await clean('privacy, in Spanish');
  });
});

test('PUBLIC-F21 the responsible declaration in force, with its archive', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/legal/declaracion-responsable/', 'PUBLIC-G46', async (p) => {
    await expect(heading(p)).toBeVisible();
  });
  await expect(page.locator('a[href*="/legal/declaracion-responsable/v"]').first()).toBeVisible();
  await clean('/legal/declaracion-responsable/');
});

test('PUBLIC-F15 the documentation address leads to the help center', async ({ page }) => {
  const response = await page.goto('/documentation/');

  expect(response?.url()).toMatch(/\/help\/$/);
  await expect(heading(page)).toContainText('Help center.');
});

test('PUBLIC-F22 the store lists the apps by section, filters them and takes the old addresses', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/apps/', 'PUBLIC-G26', async (p) => {
    await expect(p.locator(`a[href="/apps/${APP}/"]`).first()).toBeVisible();
  });
  // Every plan includes all the apps: no «Free» / «Premium» filter, every card says so.
  await expect(page.locator('nav[aria-label="Filter by access"]')).toHaveCount(0);
  await expect(page.locator(`a[href="/apps/${APP}/"] .ep-product-card__price`).first()).toHaveText('Included in every plan');
  expect(await page.evaluate(() => document.body.innerText)).not.toMatch(/premium/i);
  await page.locator('nav[aria-label="Filter by category"] .ep-store-filters__chip').nth(1).click();
  await expect(page).toHaveURL(/category=/);
  await page.goto('/apps/?q=zzzz-nothing');
  await expect(page.getByText('No app matches your search.')).toBeVisible();

  for (const old of ['/modules/', '/solutions/', '/marketplace/']) {
    const response = await page.goto(old);
    expect(new URL(response!.url()).pathname, old).toBe('/apps/');
  }
  await clean('/apps/');
});

test('PUBLIC-F23 an app page: overview, required apps and its documentation', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, `/apps/${APP}/`, 'PUBLIC-G27', async (p) => {
    await expect(heading(p)).toBeVisible();
    await expect(p.getByText('Required apps')).toBeVisible();
  });
  await captureEverywhere(page, `/apps/${APP}/docs/`, 'PUBLIC-G08', async (p) => {
    await expect(p.locator('.mermaid svg, pre.mermaid').first()).toBeVisible();
  });
  expect((await page.goto('/apps/no-such-app/'))?.status()).toBe(404);
  await clean(`/apps/${APP}/`);
});

test('PUBLIC-F24 PUBLIC-F25 the ways to get the app, the Free plan on /download/ and the version published', async ({
  page,
  request,
}) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/download/', 'PUBLIC-G28', async (p) => {
    await expect(heading(p)).toBeVisible();
    // The Free plan seeded by the migrations: 1 device, 3 users.
    await expect(p.getByText('1 device · 3 users')).toBeVisible();
  });
  await expect(page.getByText('3 local users')).toHaveCount(0);

  await captureEverywhere(page, '/app/', 'PUBLIC-G28-app', async (p) => {
    await expect(p.getByText('You need a hub before you need the app.')).toBeVisible();
  });

  expect((await page.goto('/bridge/'))?.status()).toBe(404);
  const release = await request.get('/api/v1/app/release/');
  expect(release.status()).toBe(200);
  expect(Object.keys(await release.json())).toEqual(['version']);
  await clean('/download/ and /app/');
});

test('PUBLIC-F26 from the installed app, the terms open in app mode and «Back» returns to the sign-in', async ({ page }) => {
  const clean = await watch(page);

  // The app simulated as the panel's specs do (`?surface=desktop`, packages/ui surface.ts): its sign-in links the
  // texts with the surface, and the public web keeps the app mode while the app reads them.
  await page.goto('/shell/?surface=desktop');
  const terms = page.locator('.foot a').first();
  await expect(terms).toHaveAttribute('href', '/legal/terms/?surface=desktop');
  await terms.click();
  await expect(page).toHaveURL(/\/legal\/terms\/\?surface=desktop$/);
  await expect(page.locator('nav.ep-navbar')).toHaveCount(0);
  await expect(page.locator('footer.ep-footer')).toHaveCount(0);
  await expect(page.locator('[href="/launch"]')).toHaveCount(0);

  // With the page's script run (a module: it runs before DOMContentLoaded), «Back» goes back through the history to
  // the screen that opened the text. Its link leads to the same address (saas#236), so only the history tells the
  // two apart: forward is the text again.
  await page.waitForLoadState('domcontentloaded');
  await page.locator('[data-app-back]').click();
  await expect(page).toHaveURL(/\/shell\/\?surface=desktop$/);
  await page.goForward();
  await expect(page).toHaveURL(/\/legal\/terms\/\?surface=desktop$/);

  await captureEverywhere(page, '/legal/privacy/', 'PUBLIC-G47', async (p) => {
    await expect(p.locator('[data-app-back]')).toBeVisible();
    await expect(p.locator('nav.ep-navbar')).toHaveCount(0);
  });
  await page.goto('/legal/privacy/?surface=web');
  await expect(page.locator('nav.ep-navbar')).toBeVisible();
  await clean('in-app legal texts');
});

test('PUBLIC-F26 on a slow device, «Back» returns to the sign-in even pressed before the page script has run', async ({
  page,
}) => {
  await page.goto('/shell/?surface=desktop');
  const terms = page.locator('.foot a').first();
  await expect(terms).toHaveAttribute('href', '/legal/terms/?surface=desktop');

  // The terms' scripts have not arrived yet when the person presses «Back» (saas#236): held until the end.
  const held: Route[] = [];
  await page.route('**/static/spa/**/*.js', (route) => {
    held.push(route);
  });
  await terms.click();
  await expect(page).toHaveURL(/\/legal\/terms\/\?surface=desktop$/);
  await expect(page.locator('[data-app-back]')).toBeVisible();

  await page.locator('[data-app-back]').click();
  await expect(page).toHaveURL(/\/shell\/\?surface=desktop$/);

  await page.unrouteAll({ behavior: 'ignoreErrors' });
  // Once its scripts arrive, the screen it returned to is the app's sign-in.
  await Promise.all(held.map((route) => route.continue().catch(() => undefined)));
  await expect(page.locator('.foot a').first()).toHaveAttribute('href', '/legal/terms/?surface=desktop');
});
