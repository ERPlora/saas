// The public web of erplora.com, flow by flow (public/WORKBOOK.md PUBLIC-F01…F14), in a real
// Chrome under the production CSP with zero violations: the home, the plans and the price painted against the
// price of each plan's page, the industries, the product pages, what the web promises, /compliance/, the
// company pages, every «Start free» down to the sign-in, the «coming soon» pages and the retired addresses,
// the footer's language switcher, and robots, the sitemap, llms.txt and the structured data. Each screen is
// captured at 390×844, 834×1112 and 1440×900 in `.artifacts/`.
// flow: PUBLIC-F01 PUBLIC-F02 PUBLIC-F03 PUBLIC-F04 PUBLIC-F05 PUBLIC-F06 PUBLIC-F07 PUBLIC-F08 PUBLIC-F09
// flow: PUBLIC-F10 PUBLIC-F11 PUBLIC-F12 PUBLIC-F13 PUBLIC-F14
import { execFileSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import type { Page } from '@playwright/test';

import { djangoEnv } from './django-env';
import { horizontalOverflow } from './horizontal-overflow';
import { capCell, capLine, catalogueSize } from './plan-caps';
import { expect, test } from './public-test';
import { ARTIFACTS, expectPlanCardsLinedUp, watch } from './public-web';

const HERE = dirname(fileURLToPath(import.meta.url));
const SAAS_DIR = join(HERE, '..', '..');
const VIEWPORTS = [
  { width: 390, height: 844 },
  { width: 834, height: 1112 },
  { width: 1440, height: 900 },
];

/** The page at the three viewports, each loaded afresh and captured whole. */
async function captureEverywhere(page: Page, path: string, key: string, ready: (page: Page) => Promise<void>) {
  mkdirSync(ARTIFACTS, { recursive: true });
  for (const viewport of VIEWPORTS) {
    await page.setViewportSize(viewport);
    await page.goto(path);
    await ready(page);
    const overflow = await horizontalOverflow(page);
    expect(overflow, `${path} overflows sideways at ${viewport.width}px`).toBeLessThanOrEqual(0);
    await page.screenshot({ path: join(ARTIFACTS, `APP-PUBLIC-1-${key}-${viewport.width}.png`), fullPage: true });
  }
}

const heading = (page: Page) => page.getByRole('heading', { level: 1 });

test.beforeAll(() => {
  // The industries are the taxonomy every deploy seeds (saas-migrate runs seed_taxonomy): the same here.
  execFileSync('uv', ['run', 'python', 'manage.py', 'seed_taxonomy'], { cwd: SAAS_DIR, env: djangoEnv(true) });
});

// Reduced motion paints every revealed block at once, so a full-page capture shows the whole page (as public-dark.spec.ts).
test.use({ locale: 'en-GB', reducedMotion: 'reduce' });

test('PUBLIC-F01 the home shows the product, its apps, its plans and its three doors', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/en/', 'PUBLIC-G30', async (p) => {
    await expect(heading(p)).toContainText('One ERP.');
    await expect(p.locator('section.hero-bg a.ep-button[href="/launch"]')).toBeVisible();
  });

  await expect(page.locator('section.hero-bg a.ep-button[href="/en/demo/"]')).toBeVisible();
  await expect(page.locator('section.hero-bg a.ep-button[href="/en/download/"]')).toBeVisible();
  await expect(page.locator('#planes .ep-pricing-card')).not.toHaveCount(0);
  // captureEverywhere leaves the page at 1440 px: one alignment for every section head, and the plan cards lined up with their buttons at the foot.
  const offCentre = await page.locator('.ep-section-head').evaluateAll((heads) =>
    heads.filter((head) => getComputedStyle(head).textAlign !== 'center').map((head) => head.textContent?.trim()),
  );
  expect(offCentre).toEqual([]);
  await expectPlanCardsLinedUp(page, '/ at 1440px');
  await clean('/en/');
});

test('PUBLIC-F07 the home and the plans promise only what the product does', async ({ page }) => {
  const clean = await watch(page);
  await page.goto('/en/');

  // ERPlora only: no table against other products, nor its link.
  await expect(page.locator('#comparativa, a[href$="#comparativa"]')).toHaveCount(0);
  // No plan caps WhatsApp messages (Meta bills the business for them), so no plan sells a WhatsApp quota.
  for (const claim of ['v3.4', 'QuickBooks', 'HR and payroll', 'Support tickets', 'Healthcare', 'WhatsApp quota']) {
    await expect(page.getByText(claim, { exact: false })).toHaveCount(0);
  }
  // Every plan includes all the apps: the home sells no tier of apps.
  await expect(page.locator('#planes .ep-section-sub')).toHaveText(
    'Every plan includes all the apps. Paid plans add unlimited devices, more capacity and higher AI quotas.',
  );
  await expect(page.locator('#ecosystem')).toContainText('One ecosystem. Every app on every plan.');
  expect(await page.evaluate(() => document.body.innerText)).not.toMatch(/premium|free apps/i);

  await captureEverywhere(page, '/en/pricing/', 'PUBLIC-G49', async (p) => {
    await expect(p.locator('#plan-compare')).toBeVisible();
    await expect(p.locator('#comparativa')).toHaveCount(0);
  });
  for (const claim of ['TicketBAI', 'bank reconciliation', 'multi-warehouse', 'WhatsApp quota']) {
    await expect(page.getByText(claim, { exact: false })).toHaveCount(0);
  }
  await clean('/ and /pricing/');
});

test('PUBLIC-F02 the plans: a card per plan on sale, the upgrade-only ones under More capacity, the annual saving worked out and the storage answer', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/en/pricing/', 'PUBLIC-G31', async (p) => {
    // Three plans to sign up on, then the three upgrade-only ones under «More capacity».
    await expect(p.locator('.ep-pricing-card')).toHaveCount(6);
    await expect(p.locator('#more-capacity .ep-pricing-card')).toHaveCount(3);
    await expect(p.locator('#more-capacity a.ep-button[href="/launch"]')).toBeVisible();
    // With its column of the apps turned on at once, the table still fits its surface at every width.
    const spill = await p.locator('#plan-compare').evaluate((table) => table.scrollWidth - (table.parentElement?.clientWidth ?? 0));
    expect(spill, `the plan table spills out of its surface at ${p.viewportSize()?.width}px`).toBeLessThanOrEqual(0);
  });
  await expectPlanCardsLinedUp(page, '/en/pricing/ at 1440px');

  // More capacity: Pro, Enterprise and Max from their rows, each saying when it opens instead of a
  // sign-up button, and one call to action to start free.
  const more = page.locator('#more-capacity');
  await expect(more.getByRole('heading', { level: 2 })).toHaveText('More capacity');
  await expect(more.locator('.ep-pricing-card__name')).toHaveText(['Pro', 'Enterprise', 'Max']);
  await expect(more.locator('.ep-pricing-card__amount')).toHaveText(['€109.99', '€209.99', '€419.99']);
  await expect(more.locator('.ep-pricing-card__cta')).toHaveText(Array(3).fill('Available once you are on Starter'));
  await expect(more.locator('.ep-pricing-card [href]')).toHaveCount(0);
  await expect(more.locator('[href]')).toHaveCount(1);
  await expect(more.locator('a.ep-button[href="/launch"]')).toContainText('Start free and upgrade whenever you want');
  const table = page.locator('#plan-compare');
  await expect(table.locator('tbody strong')).toHaveText(['Free', 'Starter', 'Standard', 'Pro', 'Enterprise', 'Max']);
  await expect(table.getByText('Available once you are on Starter')).toHaveCount(3);
  await expect(page.getByText('all your locations', { exact: false })).toHaveCount(0);
  // Every plan includes all the apps: no tier of apps on the page, no «Apps included» column.
  await expect(page.getByText('Every plan includes all the apps. Paid plans add unlimited devices', { exact: false })).toBeVisible();
  await expect(table.locator('thead th')).toHaveCount(9);
  await expect(table.locator('thead th', { hasText: 'Apps included' })).toHaveCount(0);
  // WhatsApp is no part of any plan: neither a column of the table nor a line of a card.
  await expect(table.locator('thead th', { hasText: 'WhatsApp' })).toHaveCount(0);
  await expect(page.locator('.ep-pricing-card li', { hasText: 'WhatsApp' })).toHaveCount(0);
  expect(await page.evaluate(() => document.body.innerText)).not.toMatch(/premium/i);

  const starter = page.locator('.ep-pricing-card', { has: page.locator('.ep-pricing-card__name', { hasText: 'Starter' }) });
  await expect(starter).toContainText('€29.99');
  await expect(starter).toContainText('≈ €299.90/year · 2 months free');
  // The apps a business may turn on at once, the cap the Hub applies, read from each plan's row: a column
  // next to the devices and users, and a line of every card right after what the plan includes. A cap the
  // catalogue does not reach reads as every app.
  const catalogue = await catalogueSize(page.request);
  await expect(table.locator('thead th').nth(3)).toHaveText('Apps turned on at once');
  await expect(table.locator('thead th').nth(2)).toHaveText('Devices and users');
  await expect(table.locator('tbody td[data-title="Apps turned on at once"]')).toHaveText([20, 40, 80, 0, 0, 0].map((cap) => capCell(cap, catalogue)));
  await expect(starter.locator('li')).toContainText(['All apps included', capLine(40, catalogue)]);
  const pro = more.locator('.ep-pricing-card', { has: page.locator('.ep-pricing-card__name', { hasText: 'Pro' }) });
  await expect(pro.locator('li')).toContainText(['Everything in Standard', 'All the apps turned on at once']);
  // The custom domain of the business's website (HUBS-F17, saas#301), read from each plan's row: a column of the table
  // and a line of the cards of the plans that include it, never of the others.
  const domainLine = 'Your own domain for your website (www.yourbusiness.com)';
  await expect(table.locator('thead th', { hasText: 'Own domain' })).toHaveCount(1);
  await expect(table.locator('tbody td[data-title="Own domain"]')).toHaveText(['Not included', 'Not included', ...Array(4).fill('For your website')]);
  await expect(starter.locator('li', { hasText: domainLine })).toHaveCount(0);
  await expect(pro.locator('li', { hasText: domainLine })).toHaveCount(1);
  await expect(page.getByText('Pay for the year and get 2 months free.')).toBeVisible();
  await page.locator('ion-accordion[value="storage"] ion-item').click();
  const storage = page.locator('ion-accordion[value="storage"] [slot="content"]');
  // Of the AI the answer says one thing; which one it is, who serves it and where are the privacy policy's.
  await expect(storage).toContainText('The AI has no direct access to the database.');
  await expect(storage).not.toContainText('language model');
  await expect(storage.getByRole('link', { name: 'Read the privacy policy' })).toHaveAttribute('href', '/en/legal/privacy/');
  await clean('/en/pricing/');
});

test('PUBLIC-F02 a plan card writes its assistant messages as the language does', async ({ page }) => {
  const clean = await watch(page);
  const standard = page.locator('.ep-pricing-card', { has: page.locator('.ep-pricing-card__name', { hasText: 'Standard' }) });
  await page.goto('/en/pricing/');
  await expect(standard).toContainText('AI assistant: 1,000 messages a month');
  await page.goto('/es/precios/');
  await expect(standard).toContainText('Asistente de IA: 1.000 mensajes al mes');
  await clean('/es/precios/');
});

test('PUBLIC-F03 PUBLIC-F04 a plan page paints the price of its card', async ({ page }) => {
  const clean = await watch(page);
  await page.goto('/en/pricing/');
  const painted = await page
    .locator('.ep-pricing-card', { has: page.locator('.ep-pricing-card__name', { hasText: 'Standard' }) })
    .locator('.ep-pricing-card__amount')
    .textContent();

  await captureEverywhere(page, '/en/pricing/standard/', 'PUBLIC-G32', async (p) => {
    await expect(heading(p)).toContainText('Standard');
  });

  expect(painted).toBe('€54.99');
  await expect(page.getByText(capLine(80, await catalogueSize(page.request)))).toBeVisible();
  await expect(page.getByText('€54.99', { exact: false }).first()).toBeVisible();
  await expect(page.getByText('All prices exclude VAT', { exact: false }).first()).toBeVisible();
  expect((await page.goto('/en/pricing/pro/'))?.status()).toBe(404);
  await clean('/en/pricing/standard/');
});

test('PUBLIC-F05 the industries: the list, one business type and its links', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/en/industries/', 'PUBLIC-G34', async (p) => {
    await expect(p.locator('a.ep-product-card[href="/en/industries/hair_salon/"]')).toBeVisible();
  });
  await page.locator('a.ep-product-card[href="/en/industries/hair_salon/"]').click();
  await expect(page).toHaveURL(/\/industries\/hair_salon\/$/);

  await captureEverywhere(page, '/en/industries/hair_salon/', 'PUBLIC-G06', async (p) => {
    await expect(heading(p)).toContainText('hair salon', { ignoreCase: true });
  });
  await expect(page.locator('a.ep-feature-card[href="/en/compliance/"]')).toBeVisible();
  await clean('/en/industries/');
});

test('PUBLIC-F06 PUBLIC-F08 features, security and updates say what runs', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/en/features/', 'PUBLIC-G35', async (p) => {
    await expect(heading(p)).toBeVisible();
  });
  await captureEverywhere(page, '/en/updates/', 'PUBLIC-G16', async (p) => {
    await expect(p.locator('a.ep-button[href="/en/legal/terms/"]', { hasText: 'Read section 7' })).toBeVisible();
  });
  await captureEverywhere(page, '/en/security/', 'PUBLIC-G50', async (p) => {
    await expect(p.getByText('HTTPS only, with TLS 1.2 or 1.3')).toBeVisible();
  });
  for (const claim of ['TLS 1.3 required', 'security audits', 'pentest']) {
    await expect(page.getByText(claim, { exact: false })).toHaveCount(0);
  }
  await page.locator('a.ep-button', { hasText: 'Contact Security Team' }).click();
  // The form opens on the security topic (PUBLIC-F17).
  await expect(page).toHaveURL(/\/contact\/\?subject=security$/);
  await expect(page.locator('form[action="/en/contact/submit/"]')).toBeVisible();
  await clean('/en/security/ → /contact/');
});

test('PUBLIC-F09 compliance: the countries, the one connected and the rest, from the footer', async ({ page }) => {
  const clean = await watch(page);
  await page.goto('/en/');
  await page.locator('footer a[href="/en/compliance/"]').click();
  await expect(page).toHaveURL(/\/compliance\/$/);

  await captureEverywhere(page, '/en/compliance/', 'PUBLIC-G36', async (p) => {
    await expect(heading(p)).toContainText('EU compliance.');
    await expect(p.locator('[data-country="ES"]')).toContainText('VeriFactu');
  });
  await expect(page.locator('[data-country]')).toHaveCount(27);
  await expect(page.locator('[data-figure="connected"]')).toHaveText('1');
  await expect(page.locator('[data-country="ES"]')).toContainText('TicketBAI');
  await expect(page.locator('[data-country="FR"]')).toContainText('Not connected yet');
  await clean('/en/compliance/');
});

test('PUBLIC-F10 the company: about, collaborate, the old address and the coming-soon pages', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/en/about/', 'PUBLIC-G37', async (p) => {
    await expect(heading(p)).toContainText('About ERPlora.');
  });
  await captureEverywhere(page, '/en/collaborate/', 'PUBLIC-G12', async (p) => {
    await expect(p.getByText('valued at €299.90/year', { exact: false })).toBeVisible();
  });
  await page.goto('/company/');
  await expect(page).toHaveURL(/\/about\/$/);
  await clean('/en/about/, /collaborate/, /company/');
});

test('PUBLIC-F11 every «Start free» and «Get started» ends at the sign-in, which also signs up', async ({ page }) => {
  const doors: Array<[string, string]> = [
    ['/en/', 'section.hero-bg a.ep-button[href="/launch"]'],
    ['/en/', '#planes a.ep-button[href="/launch"] >> nth=1'],
    ['/en/pricing/', '.ep-pricing-card a.ep-button[href="/launch"] >> nth=0'],
    ['/en/pricing/starter/', 'main a.ep-button[href="/launch"] >> nth=0'],
    ['/en/industries/hair_salon/', 'main a.ep-button[href="/launch"] >> nth=0'],
    ['/en/features/', 'main a.ep-button[href="/launch"] >> nth=0'],
    ['/en/compliance/', 'nav a.ep-button[href="/launch"]'],
  ];
  for (const [path, door] of doors) {
    await page.goto(path);
    await page.locator(door).click();
    await expect(page, `${path} ${door}`).toHaveURL(/\/launch$/);
    await expect(page.getByTestId('login-form')).toBeVisible();
  }
  await expect(page.locator('#planes')).toHaveCount(0);

  await captureEverywhere(page, '/launch', 'PUBLIC-G51', async (p) => {
    await expect(p.getByTestId('login-form')).toBeVisible();
  });
  await page.goto('/en/');
  await expect(page.locator('#planes .ep-pricing-card').first()).toContainText('Start free');
  await expect(page.locator('#planes .ep-pricing-card').nth(1)).toContainText('Get started');
});

test('PUBLIC-F12 the coming-soon pages are not indexed and the retired addresses answer for good', async ({ page }) => {
  const clean = await watch(page);

  await captureEverywhere(page, '/en/blog/', 'PUBLIC-G52', async (p) => {
    await expect(heading(p)).toBeVisible();
  });
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex, follow');
  for (const path of ['/en/careers/', '/en/press/']) {
    await page.goto(path);
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex, follow');
  }
  for (const path of ['/developers/', '/bridge/']) {
    expect((await page.goto(path))?.status(), path).toBe(404);
  }
  for (const path of ['/marketplace/', '/solutions/', '/modules/']) {
    await page.goto(path);
    await expect(page, path).toHaveURL(/\/apps\/$/);
  }
  await clean('coming soon and retired');
});

test('PUBLIC-F13 a visitor switches the language from the footer and it stays', async ({ page, context }) => {
  const clean = await watch(page);
  await page.goto('/en/pricing/');
  await expect(heading(page)).toContainText('Start free.');

  await page.locator('.ep-footer__language ion-button[lang="es"]').click();

  await expect(page).toHaveURL(/\/es\/precios\/$/);
  await expect(heading(page)).toContainText('Precios del TPV y ERP.');
  // Ionic moves aria-current into the native button of its shadow, where assistive technology reads it.
  await expect(page.locator('.ep-footer__language ion-button[lang="es"] button')).toHaveAttribute('aria-current', 'true');
  expect((await context.cookies()).find((cookie) => cookie.name === '_lang')?.value).toBe('es');
  await page.goto('/compliance/');
  await expect(page).toHaveURL(/\/es\/cumplimiento\/$/);
  await expect(heading(page)).toContainText('Cumplimiento en la UE.');
  await expect(page.locator('[data-country="FR"]')).toContainText('Francia');

  await captureEverywhere(page, '/compliance/', 'PUBLIC-G42', async (p) => {
    await expect(p.locator('.ep-footer__language')).toBeVisible();
  });
  await page.locator('.ep-footer__language ion-button[lang="en"]').click();
  await expect(page).toHaveURL(/\/en\/compliance\/$/);
  await expect(heading(page)).toContainText('EU compliance.');
  await clean('language switch');
});

test('PUBLIC-F13 an address without a language leads to the first one the browser and the web share, else Spanish', async ({
  browser,
  baseURL,
}) => {
  for (const [locale, address] of [
    ['fr-FR', '/es/precios/?ref=mail'],
    ['es-ES', '/es/precios/?ref=mail'],
    ['en-GB', '/en/pricing/?ref=mail'],
  ]) {
    const context = await browser.newContext({ locale, baseURL });
    const visitor = await context.newPage();
    const response = await visitor.goto('/pricing/?ref=mail');

    expect(response?.status(), locale).toBe(200);
    await expect(visitor, locale).toHaveURL(address);
    await context.close();
  }
});

test('PUBLIC-F14 robots, the sitemap, llms.txt and the structured data', async ({ page, request }) => {
  const robots = await request.get('/robots.txt');
  expect(robots.status()).toBe(200);
  expect(await robots.text()).toContain('User-agent: *');

  const sitemap = await (await request.get('/sitemap.xml')).text();
  for (const path of ['/en/compliance/</loc>', '/en/pricing/</loc>', '/en/industries/hair_salon/</loc>']) {
    expect(sitemap).toContain(path);
  }
  const llms = await (await request.get('/llms.txt')).text();
  expect(llms).toContain('/en/compliance/)');

  await page.goto('/en/');
  const blocks = await page.locator('script[type="application/ld+json"]').allTextContents();
  const application = blocks.map((block) => JSON.parse(block)).find((block) => block['@type'] === 'SoftwareApplication');
  expect(application.operatingSystem).toBe('Web, Windows, Linux, Android');
});
