// No text of the SaaS is painted in a faded grey of its own that misses the 4.5:1 WCAG AA asks of body text. A sheet
// that fades the text colour (`color-mix(…, var(--ion-text-color) N%, transparent)` or `rgba(var(--ion-text-color-rgb),
// a)`) is measured as the browser paints it, over the theme's card and canvas, light and dark. The secondary text the
// theme already measures is `--ep-text-muted`.
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { glob, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';

import { describe, expect, it, onTestFinished } from 'vitest';

import { SAAS_DIR, SHEETS } from './__tests__/hand-written-sheets';

const AA = 4.5;
const THEME = join(SAAS_DIR, 'packages/ui/src/shell/theme/variables.css');

type Rgb = readonly [number, number, number];

const TEXT_TOKEN = String.raw`var\(--(?:ion-text-color|ep-text)(?:,[^()]*)?\)`;
const TEXT_RGB_TOKEN = String.raw`var\(--(?:ion-text-color|ep-text)-rgb(?:,[^()]*)?\)`;
/** A text colour (`color`, or an Ionic component's `--color`) that fades the text colour: the share is a percentage
 *  of a colour-mix with transparent, or the alpha of an rgba. */
const FADED_TEXT = new RegExp(
  String.raw`(?<![\w-])(?:--)?color\s*:\s*(?:color-mix\(in [a-z]+,\s*${TEXT_TOKEN}\s+([\d.]+)%,\s*transparent\)|rgba\(${TEXT_RGB_TOKEN},\s*([\d.]+)\))`,
  'g',
);

function rgb(hex: string): Rgb {
  return [1, 3, 5].map((at) => Number.parseInt(hex.slice(at, at + 2), 16)) as unknown as Rgb;
}

/** The first `#rrggbb` the theme block that opens with `selector {` gives to `token`. */
function themeColour(css: string, selector: string, token: string): Rgb {
  const start = css.indexOf(`${selector} {`);
  const body = css.slice(start, css.indexOf('}', start));
  const value = start >= 0 ? new RegExp(String.raw`${token}:\s*(#[0-9a-fA-F]{6});`).exec(body) : null;
  if (!value) throw new Error(`${token} has no #rrggbb in the theme's ${selector} block`);
  return rgb(value[1]);
}

function themes(css: string) {
  return (['light', 'dark'] as const).map((mode) => {
    const selector = mode === 'light' ? ':root' : ':root.ion-palette-dark';
    return {
      mode,
      text: themeColour(css, selector, '--ion-text-color'),
      surfaces: { card: themeColour(css, selector, '--ion-card-background'), canvas: themeColour(css, selector, '--ion-background-color') },
    };
  });
}

/** WCAG 2.x relative luminance. */
function luminance(colour: Rgb): number {
  const [r, g, b] = colour.map((channel) => {
    const c = channel / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: Rgb, b: Rgb): number {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (high + 0.05) / (low + 0.05);
}

/** The text colour at `share` over `surface`, as the browser composites it and paints it: 8 bits a channel. */
function painted(text: Rgb, surface: Rgb, share: number): Rgb {
  return text.map((channel, at) => Math.round(share * channel + (1 - share) * surface[at])) as unknown as Rgb;
}

/** Every faded text colour of the `sources` that misses AA on a surface of the theme (`file:line`, its share and its
 *  lowest ratio), and the globs that matched no file. */
async function fadedTextsBelowAA(root: string, sources: readonly string[], themeCss: string) {
  const below: string[] = [];
  const emptyGlobs: string[] = [];
  for (const pattern of sources) {
    const files: string[] = [];
    for await (const file of glob(pattern, { cwd: root })) files.push(file.replaceAll('\\', '/'));
    if (files.length === 0) emptyGlobs.push(pattern);
    for (const file of files.sort()) {
      const text = await readFile(join(root, file), 'utf8');
      for (const match of text.matchAll(FADED_TEXT)) {
        const share = match[1] ? Number(match[1]) / 100 : Number(match[2]);
        const lowest = Math.min(
          ...themes(themeCss).flatMap((theme) =>
            Object.values(theme.surfaces).map((surface) => contrast(painted(theme.text, surface, share), surface)),
          ),
        );
        const line = text.slice(0, match.index).split('\n').length;
        if (lowest < AA) below.push(`${file}:${line} ${Math.round(share * 100)}% (${lowest.toFixed(2)}:1)`);
      }
    }
  }
  return { below, emptyGlobs };
}

describe('guardrail: no text of the SaaS in a faded grey of its own below AA', () => {
  const themeCss = readFileSync(THEME, 'utf8');

  it('every text colour that fades the text colour reaches 4.5:1 on the card and the canvas, light and dark, and every glob reads something', async () => {
    expect(await fadedTextsBelowAA(SAAS_DIR, SHEETS, themeCss)).toEqual({ below: [], emptyGlobs: [] });
  });

  it('catches a faded text in a component, an Ionic colour and an rgba with a fallback, and leaves a readable one, a background and a border', async () => {
    const root = sheetsIn({
      'faded/Form.vue': '<style scoped>\n.intro {\n  color: color-mix(in oklch, var(--ion-text-color) 45%, transparent);\n}\n</style>',
      'faded/button.css': '.link { --color: color-mix(in oklab, var(--ion-text-color, #1c1b18) 50%, transparent); }',
      'faded/muted.css': '.muted { color: rgba(var(--ion-text-color-rgb, 24, 24, 27), 0.6); }',
      'readable/lead.css': '.lead { color: color-mix(in oklch, var(--ion-text-color) 70%, transparent); }',
      'readable/surfaces.css':
        '.tabs { background-color: color-mix(in oklab, var(--ion-text-color) 7%, transparent); border-color: color-mix(in oklch, var(--ion-text-color) 12%, transparent); }',
    });
    expect(await fadedTextsBelowAA(root, ['faded/*.{vue,css}', 'readable/*.css', 'nothing/*.css'], themeCss)).toEqual({
      below: ['faded/Form.vue:3 45% (2.83:1)', 'faded/button.css:1 50% (3.23:1)', 'faded/muted.css:1 60% (4.37:1)'],
      emptyGlobs: ['nothing/*.css'],
    });
  });

  it('measures the dark theme too: a share that reads on the light card misses on a dim dark text colour', async () => {
    const root = sheetsIn({ 'lead.css': '.lead { color: color-mix(in oklch, var(--ion-text-color) 70%, transparent); }' });
    const dimDark = themeCss.replace(/(:root\.ion-palette-dark \{[^}]*--ion-text-color:\s*)#[0-9a-fA-F]{6}/, '$1#8a8d93');
    expect(dimDark).not.toBe(themeCss);
    expect(await fadedTextsBelowAA(root, ['*.css'], dimDark)).toEqual({ below: ['lead.css:1 70% (3.27:1)'], emptyGlobs: [] });
  });
});

/** A folder of its own, removed after the test, with each of `sheets` (path → text) written in it. */
function sheetsIn(sheets: Record<string, string>): string {
  const root = mkdtempSync(join(tmpdir(), 'text-contrast-'));
  onTestFinished(() => rmSync(root, { recursive: true, force: true }));
  for (const [file, css] of Object.entries(sheets)) {
    mkdirSync(dirname(join(root, file)), { recursive: true });
    writeFileSync(join(root, file), css);
  }
  return root;
}
