// What a screen reader hears of a search box or of the eye of a password field, in the language of the page. Ionic
// gives both a fixed name in English («search text», «reset», «Show password») and ignores an `aria-label` on the
// element, so a page that leaves it there speaks English to a Spanish customer. This reads every template of the public
// web and every component of the panel:
//   - a search box of a Django template writes its hint and the name of its clear button translated, and
//     `frontend/search-boxes.ts` puts them where the screen reader looks;
//   - a search box of the panel is named by its component with `syncSearchbarInputName` of `@erplora/ui`;
//   - the eye of a password field is `accounts/frontend/components/PasswordToggle.vue`, never Ionic's.
import { globSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

import { SAAS_DIR } from './__tests__/public-entry';

const TRANSLATED = String.raw`="\{% (?:trans|translate) (?:'[^']+'|"[^"]+") %\}"`;
const HINT = new RegExp(String.raw`\splaceholder${TRANSLATED}`);
const CLEAR = new RegExp(String.raw`\sdata-clear-label${TRANSLATED}`);
const SEARCH_BOX = /<(?:ion-searchbar|IonSearchbar)(?=[\s/>])[^>]*>/g;
const IONIC_EYE = /<(?:ion-input-password-toggle|IonInputPasswordToggle)(?=[\s/>])/;
const COMMENTS = /<!--[\s\S]*?-->|\{% comment %\}[\s\S]*?\{% endcomment %\}|\{#.*?#\}/g;

/** Why a screen reader would hear English in a template of the public web or in a component of the panel. */
function englishNames(file: string, source: string): string[] {
  const text = source.replace(COMMENTS, '');
  const boxes = text.match(SEARCH_BOX) ?? [];
  const unnamed = file.endsWith('.vue')
    ? boxes.length > [...text.matchAll(/\bsyncSearchbarInputName\(/g)].length
    : boxes.some((box) => !HINT.test(box) || !CLEAR.test(box));
  return [...(unnamed ? [`${file}: search box`] : []), ...(IONIC_EYE.test(text) ? [`${file}: password eye`] : [])];
}

const read = (pattern: string) =>
  globSync(pattern, { cwd: SAAS_DIR }).map((file) => ({ file, source: readFileSync(join(SAAS_DIR, file), 'utf8') }));

describe('the search boxes and the eyes of the password fields are named in the language of the page', () => {
  it('finds the ones Ionic names in English, and nothing else', () => {
    const named = `<ion-searchbar name="q" placeholder="{% trans 'Search apps' %}"\n data-clear-label="{% trans 'Clear search' %}">`;
    expect(englishNames('a.html', named)).toEqual([]);
    expect(englishNames('a.html', named.replace('data-clear-label', 'aria-label'))).toEqual(['a.html: search box']);
    expect(englishNames('a.html', named.replace("{% trans 'Search apps' %}", 'Search apps'))).toEqual(['a.html: search box']);
    expect(englishNames('a.html', `${named}<ion-searchbar>`)).toEqual(['a.html: search box']);
    expect(englishNames('a.html', '<!-- <ion-searchbar> --><ion-searchbar-like>')).toEqual([]);

    const component = '<script setup>syncSearchbarInputName(root.value, () => hint)</script><template><ion-searchbar /></template>';
    expect(englishNames('A.vue', component)).toEqual([]);
    expect(englishNames('A.vue', component.replace('<ion-searchbar />', '<ion-searchbar /><IonSearchbar />'))).toEqual([
      'A.vue: search box',
    ]);
    expect(englishNames('A.vue', '<template><ion-input><ion-input-password-toggle slot="end" /></ion-input></template>')).toEqual([
      'A.vue: password eye',
    ]);
    expect(englishNames('a.html', '<ion-input-password-toggle>')).toEqual(['a.html: password eye']);
  });

  it('none is left in the public web or in the panel', () => {
    const templates = read('{*/templates,templates}/**/*.html');
    const components = read('{*/frontend,frontend}/**/*.vue');
    expect([templates.length, components.length].every((found) => found > 50)).toBe(true);
    expect([...templates, ...components].flatMap(({ file, source }) => englishNames(file, source))).toEqual([]);
  });
});
