// One brand blue, the logo's, and @erplora/ui is where it lives: the SaaS writes no other by hand, neither in its sheets
// (the fallback or the declared value of a primary token, or an older brand blue) nor as the colour the browser paints
// its bar with (`theme-color`). `offBrandBlues` is the reader @erplora/ui runs on itself; here it reads the SaaS's sheets.
import { globSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { BRAND_BLUE } from '@erplora/ui/shell';
import { offBrandBlues } from '@erplora/ui/testing';
import { describe, expect, it } from 'vitest';

import { FRONTEND_APPS } from '../vite.config';

/** The root of the SaaS: the globs below are relative to it. */
const SAAS_DIR = join(dirname(fileURLToPath(import.meta.url)), '..');
/** Where the SaaS writes styles: the panel's entry, the frontend of every app, the public web and the shared sheets. */
const SHEETS = [
  'frontend/**/*.css',
  `{${FRONTEND_APPS.join(',')}}/frontend/**/*.{vue,css}`,
  'public/static/public/**/*.css',
  'static/css/*.css',
];

describe('guardrail: the SaaS paints no blue of its own', () => {
  it('every primary token its sheets write by hand holds a value of the theme, no older blue is left, and every glob reads something', async () => {
    expect(await offBrandBlues({ root: SAAS_DIR, sources: SHEETS })).toEqual({ offBrand: [], emptyGlobs: [] });
  });

  it('every page that names a theme-color names the brand blue', () => {
    const pages = globSync('**/templates/**/*.html', { cwd: SAAS_DIR, exclude: (name) => name === 'node_modules' || name === 'packages' });
    const colours = pages.flatMap((page) =>
      [...readFileSync(join(SAAS_DIR, page), 'utf8').matchAll(/<meta name="theme-color" content="([^"]*)">/g)].map((m) => [page, m[1]]),
    );
    expect(colours.map(([page]) => page)).toContain('public/templates/public/public_base.html');
    expect(colours.filter(([, colour]) => colour !== BRAND_BLUE)).toEqual([]);
  });
});
