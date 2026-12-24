// The support WhatsApp number on the public web (PUBLIC-F18), in Spanish, at a phone's width and a desktop's: the
// contact page, the home's contact block and the footer show it written to be read, with the WhatsApp icon, as the
// link to the chat and never as a number to call. The captures stay in `.artifacts/whatsapp/` for review.
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';

import { horizontalOverflow } from './horizontal-overflow';
import { expect, test } from './public-test';
import { ARTIFACTS, watch } from './public-web';

const SHOTS = join(ARTIFACTS, 'whatsapp');
const NUMBER = '+34 643 75 90 40';
const CHAT = 'a[href="https://wa.me/34643759040"]';

test.use({ locale: 'es-ES' });

for (const width of [390, 1440]) {
  test(`the WhatsApp number is the link to the chat on the contact page, the home and the footer at ${width} px`, async ({ page }) => {
    const clean = await watch(page);
    mkdirSync(SHOTS, { recursive: true });
    // Reduced motion: the scroll reveal shows the home's contact block at once, so the capture has it.
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.setViewportSize({ width, height: 900 });

    await page.goto('/es/contacto/');
    const contact = page.locator(`main ${CHAT}`);
    await expect(contact).toContainText(NUMBER);
    await expect(contact).toContainText('WhatsApp');
    await contact.screenshot({ path: join(SHOTS, `contact-es-${width}.png`) });

    await page.goto('/es/');
    const block = page.locator('#contacto');
    await expect(block.locator(CHAT)).toContainText(NUMBER);
    await expect(block.locator(`${CHAT} svg`)).toBeVisible();
    await block.screenshot({ path: join(SHOTS, `home-contact-es-${width}.png`) });

    const footer = page.locator('footer.ep-footer');
    await expect(footer.locator(CHAT)).toHaveText(`WhatsApp ${NUMBER}`);
    await expect(footer.locator(`${CHAT} svg`)).toBeVisible();
    await footer.screenshot({ path: join(SHOTS, `footer-es-${width}.png`) });

    await expect(page.locator('a[href^="tel:"]')).toHaveCount(0);
    expect(await horizontalOverflow(page)).toBe(0);
    await clean(`the WhatsApp number at ${width} px`);
  });
}
