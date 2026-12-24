// What a screen reader hears of the search boxes of the public web, with the page in Spanish and in English: the hint
// of the box and «Clear search», never the «search text» and «reset» Ionic gives them in English.
import { expect, test } from './public-test';
import { watch } from './public-web';

for (const [locale, store, help, clear] of [
  ['es-ES', 'Buscar apps', 'Buscar en la ayuda...', 'Borrar búsqueda'],
  ['en-GB', 'Search apps', 'Search in help...', 'Clear search'],
] as const) {
  test.describe(`in ${locale}`, () => {
    test.use({ locale });

    // The addresses without a prefix: each browser is sent to the page in its language.
    for (const [flow, path, hint] of [
      ['PUBLIC-F22', '/apps/', store],
      ['PUBLIC-F15', '/help/', help],
    ] as const) {
      test(`${flow} the search box of ${path} says «${hint}»`, async ({ page }) => {
        const clean = await watch(page);
        await page.goto(path);
        const box = page.getByRole('searchbox');
        await expect(box).toHaveAccessibleName(hint);

        await box.fill('tpv');
        await page.getByRole('button', { name: clear, exact: true }).click();
        await expect(box).toHaveValue('');
        await expect(box).toHaveAccessibleName(hint);
        await clean(path);
      });
    }
  });
}
