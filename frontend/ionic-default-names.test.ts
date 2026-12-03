// What a screen reader hears where Ionic fixes a name in English and ignores an `aria-label` on the element («search
// text», «reset», «Show password», «Previous month»…), so a page that leaves it there speaks English to a Spanish
// customer. This reads every template of the public web and every component of the panel:
//   - a search box of a Django template writes its hint and the name of its clear button translated, and
//     `frontend/search-boxes.ts` puts them where the screen reader looks;
//   - a search box of the panel is named by its component with `syncSearchbarInputName` of `@erplora/ui`;
//   - the eye of a password field is `accounts/frontend/components/PasswordToggle.vue`, never Ionic's;
//   - what has no way to take another name (the clear button of a field, the date picker, the code field, the
//     collapsed breadcrumbs, the handle of a sheet) is not used, and the rest is given its name.
import { globSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

import { SAAS_DIR } from './__tests__/public-entry';

const TRANSLATED = String.raw`="\{% (?:trans|translate) (?:'[^']+'|"[^"]+") %\}"`;
const HINT = new RegExp(String.raw`\splaceholder${TRANSLATED}`);
const CLEAR = new RegExp(String.raw`\sdata-clear-label${TRANSLATED}`);
/** A back button takes its name from its text when it has one; without it Ionic says «back». */
const BACK_TEXT = /\s:?text="[^"]/;
const COMMENTS = /<!--[\s\S]*?-->|\{% comment %\}[\s\S]*?\{% endcomment %\}|\{#.*?#\}/g;

/** The opening tags of an Ionic element, written `ion-select` or `IonSelect`; a `>` in a quoted value is read on. */
function tags(text: string, element: string): string[] {
  const component = element.replace(/(?:^|-)(\w)/g, (_, letter: string) => letter.toUpperCase());
  const tag = String.raw`<(?:${element}|${component})(?=[\s/>])(?:[^>"']|"[^"]*"|'[^']*')*>`;
  return text.match(new RegExp(tag, 'g')) ?? [];
}

/** Whether an opening tag sets an attribute, written plain or bound (`:attribute`). */
const has = (tag: string, attribute: string) => new RegExp(String.raw`\s:?${attribute}(?=[\s=/>])`).test(tag);

function searchBoxUnnamed(file: string, text: string): boolean {
  const boxes = tags(text, 'ion-searchbar');
  const cancel = boxes.some((box) => /\s:?show-cancel-button(?!="never")/.test(box) && !has(box, 'cancel-button-text'));
  const unnamed = file.endsWith('.vue')
    ? boxes.length > [...text.matchAll(/\bsyncSearchbarInputName\(/g)].length
    : boxes.some((box) => !HINT.test(box) || !CLEAR.test(box));
  return cancel || unnamed;
}

/** A select shown as an alert has «Cancel» and «OK»; as an action sheet, «Cancel»; as a modal, «Close». */
function selectUnnamed(tag: string): boolean {
  const shown = /\sinterface="([\w-]+)"/.exec(tag)?.[1] ?? 'alert';
  const texts = shown === 'popover' ? [] : shown === 'alert' ? ['cancel-text', 'ok-text'] : ['cancel-text'];
  return texts.some((attribute) => !has(tag, attribute));
}

const RULES: [string, (text: string) => boolean][] = [
  ['password eye', (text) => tags(text, 'ion-input-password-toggle').length > 0],
  ['clear button', (text) => tags(text, 'ion-input').some((tag) => has(tag, 'clear-input'))],
  ['date picker', (text) => tags(text, 'ion-datetime').length > 0],
  ['code field', (text) => tags(text, 'ion-input-otp').length > 0],
  ['breadcrumbs', (text) => tags(text, 'ion-breadcrumbs').some((tag) => has(tag, 'max-items'))],
  [
    'sheet handle',
    (text) => tags(text, 'ion-modal').some((tag) => has(tag, 'breakpoints') && !/\s:?handle="false"/.test(tag)),
  ],
  [
    'menu or back button',
    (text) =>
      ['ion-menu', 'ion-menu-button'].some((element) => tags(text, element).some((tag) => !has(tag, 'aria-label'))) ||
      tags(text, 'ion-back-button').some((tag) => !has(tag, 'aria-label') && !BACK_TEXT.test(tag)),
  ],
  ['select', (text) => tags(text, 'ion-select').some(selectUnnamed)],
];

/** Why a screen reader would hear English in a template of the public web or in a component of the panel. */
function englishNames(file: string, source: string): string[] {
  const text = source.replace(COMMENTS, '');
  const found = RULES.filter(([, uses]) => uses(text)).map(([what]) => what);
  return [...(searchBoxUnnamed(file, text) ? ['search box'] : []), ...found].map((what) => `${file}: ${what}`);
}

const read = (pattern: string) =>
  globSync(pattern, { cwd: SAAS_DIR }).map((file) => ({ file, source: readFileSync(join(SAAS_DIR, file), 'utf8') }));

describe('what Ionic names in English is named in the language of the page', () => {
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

  it('finds the rest of the names Ionic fixes in English', () => {
    const found = (source: string) => englishNames('A.vue', `<template>${source}</template>`);
    expect(found('<ion-input :clear-input="true" />')).toEqual(['A.vue: clear button']);
    expect(found('<ion-input clear-input>')).toEqual(['A.vue: clear button']);
    expect(found('<ion-input clear-on-edit />')).toEqual([]);
    expect(found('<ion-datetime presentation="date" />')).toEqual(['A.vue: date picker']);
    expect(found('<IonInputOtp :length="6" />')).toEqual(['A.vue: code field']);
    expect(found('<ion-breadcrumbs :max-items="4">')).toEqual(['A.vue: breadcrumbs']);
    expect(found('<ion-breadcrumbs>')).toEqual([]);
    expect(found('<ion-modal :breakpoints="[0, 1]">')).toEqual(['A.vue: sheet handle']);
    expect(found('<ion-modal :breakpoints="[0, 1]" :handle="false">')).toEqual([]);

    expect(found('<ion-menu-button />')).toEqual(['A.vue: menu or back button']);
    expect(found('<ion-back-button text="" />')).toEqual(['A.vue: menu or back button']);
    expect(found(`<ion-back-button :text="t('back')" />`)).toEqual([]);
    expect(found('<IonMenu content-id="main">')).toEqual(['A.vue: menu or back button']);
    expect(found(`<ion-menu-button :aria-label="t('menu')" /><ion-back-button aria-label="Atrás" />`)).toEqual([]);

    expect(found('<ion-select :label="x">')).toEqual(['A.vue: select']);
    expect(found(`<ion-select :cancel-text="t('cancel')">`)).toEqual(['A.vue: select']);
    expect(found(`<ion-select :cancel-text="t('cancel')" :ok-text="t('ok')">`)).toEqual([]);
    expect(found('<ion-select interface="action-sheet">')).toEqual(['A.vue: select']);
    expect(found(`<ion-select interface="modal" :cancel-text="t('close')">`)).toEqual([]);
    expect(found('<ion-select\n  interface="popover"\n>')).toEqual([]);
    expect(found('<ion-select v-if="payers.length > 1" interface="popover">')).toEqual([]);

    const component =
      '<script setup>syncSearchbarInputName(root.value, () => hint)</script>' +
      '<template><ion-searchbar show-cancel-button="focus" /></template>';
    expect(englishNames('A.vue', component)).toEqual(['A.vue: search box']);
    expect(englishNames('A.vue', component.replace('/>', `:cancel-button-text="t('cancel')" />`))).toEqual([]);
    expect(englishNames('A.vue', component.replace('"focus"', '"never"'))).toEqual([]);
  });

  it('none is left in the public web or in the panel', () => {
    const templates = read('{*/templates,templates}/**/*.html');
    const components = read('{*/frontend,frontend}/**/*.vue');
    expect([templates.length, components.length].every((found) => found > 50)).toBe(true);
    expect([...templates, ...components].flatMap(({ file, source }) => englishNames(file, source))).toEqual([]);
  });
});
