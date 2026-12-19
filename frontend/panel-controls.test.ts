// The panel's controls: a clean interface where nothing slides an action sheet up from the bottom and every
// list fills the page between the topbar and the tabbar, one table at every size with no card view.
// In the shell's `ios` mode an `ion-select` without `interface` opens an action sheet: every select of the
// panel is a popover (or, with 2–4 visible options, an `ion-segment`), a date picker lives in a popover,
// and every DataTable fills its page (`fill`, the page with `content-layout="detail-fill"`). A guard over the
// sources of the panel's apps, so a new screen cannot bring them back.
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const SAAS_DIR = join(dirname(fileURLToPath(import.meta.url)), '..');
/** The apps whose frontend is the panel (`vite.config.ts` FRONTEND_APPS). */
const PANEL_APPS = ['hubs', 'billing', 'accounts'];

/** Every `.vue` of a panel app's frontend, but the tests' helpers. */
function vueFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return entry.name === '__tests__' ? [] : vueFiles(path);
    return entry.name.endsWith('.vue') ? [path] : [];
  });
}

const SOURCES = PANEL_APPS.flatMap((app) => vueFiles(join(SAAS_DIR, app, 'frontend'))).map((file) => ({
  file: relative(SAAS_DIR, file),
  template: templateOf(readFileSync(file, 'utf8')),
  source: readFileSync(file, 'utf8'),
}));

/** The `<template>` of a single-file component (its outermost one). */
function templateOf(source: string): string {
  const start = source.indexOf('<template>');
  const end = source.lastIndexOf('</template>');
  return start === -1 || end === -1 ? '' : source.slice(start, end);
}

/** Every opening tag `<name …>` of `template`, whole: a `>` inside a quoted attribute (`=>`) does not end it. */
function openingTags(template: string, name: string): string[] {
  const tags: string[] = [];
  const opener = new RegExp(`<${name}(?=[\\s/>])`, 'g');
  for (let match = opener.exec(template); match; match = opener.exec(template)) {
    let quote = '';
    let at = match.index + match[0].length;
    for (; at < template.length; at += 1) {
      const char = template[at];
      if (quote) {
        if (char === quote) quote = '';
      } else if (char === '"' || char === "'") {
        quote = char;
      } else if (char === '>') {
        break;
      }
    }
    tags.push(template.slice(match.index, at + 1));
  }
  return tags;
}

/** The `ion-select`s that would not open as a popover. */
const selectsWithoutPopover = (template: string) =>
  openingTags(template, 'ion-select').filter((tag) => !/\sinterface="popover"/.test(tag));

/** What slides up from the bottom: an action sheet, or a select that asks for one (or for an alert). */
const ACTION_SHEETS = /ion-action-sheet|IonActionSheet|actionSheetController|interface="(action-sheet|alert)"/;

/** A date picker painted inline in the page: it belongs in a popover (or behind an `ion-datetime-button`). */
const inlineDatetime = (template: string) =>
  openingTags(template, 'ion-datetime').length > 0 && !/<ion-popover[\s>]|<ion-datetime-button[\s>]/.test(template);

/** The DataTables that do not fill their page. */
const tablesWithoutFill = (template: string) =>
  openingTags(template, 'DataTable').filter((tag) => !/\s:?fill(?=[\s=/>])/.test(tag));

/** The DataTables not linked to their server table, so they offer no «Download» of their list. */
const tablesWithoutTable = (template: string) =>
  openingTags(template, 'DataTable').filter((tag) => !/\s(?:v-bind:|:)table=/.test(tag));

/** The tables of the panel without «Download», closed and each with its reason: they are no list of records. */
const UNDOWNLOADED_TABLES: Readonly<Record<string, string>> = {
  [join('accounts', 'frontend', 'components', 'SessionsTable.vue')]:
    "The account's open sessions, a security setting: each is closed from its row, there is nothing to take away.",
  [join('accounts', 'frontend', 'components', 'ApiKeysTable.vue')]:
    "The account's API keys, a setting: a key is made, renamed and revoked there, and its secret is never shown again.",
};

/** Every `.vue`, `.ts` and `.css` of the SPA (`frontend/` and each app's `frontend/`), but tests and their helpers. */
function spaFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return entry.name === '__tests__' ? [] : spaFiles(path);
    if (/\.(test|spec)\.ts$/.test(entry.name)) return [];
    return /\.(vue|ts|css)$/.test(entry.name) ? [path] : [];
  });
}

const SPA_DIRS = [
  join(SAAS_DIR, 'frontend'),
  ...readdirSync(SAAS_DIR, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && existsSync(join(SAAS_DIR, entry.name, 'frontend')))
    .map((entry) => join(SAAS_DIR, entry.name, 'frontend')),
];
const SPA_SOURCES = SPA_DIRS.flatMap(spaFiles).map((file) => ({ file: relative(SAAS_DIR, file), source: readFileSync(file, 'utf8') }));

/** The DataTable's card view, gone: its props (`filterable` too: the filters are always behind the funnel) and its
 *  events on the tag, its slot, a column's card icon and its classes. */
const CARD_ATTRIBUTE =
  /\s(?:v-bind:|:)?(?:views|default-?view|card[\w-]*|filterable)(?=[\s=/>])|\s(?:@|v-on:)(?:view|columns)-?change(?=[\s=/>])/i;
const CARD_SLOT = /<template\s+(?:#|v-slot:)card(?=[\s=>])/g;
const CARD_SOURCE = /\bcardIcon\s*:|\.data-table__card/g;

/** What a source still keeps of the DataTable's card view. */
function cardViewLeftovers(source: string): string[] {
  const template = templateOf(source);
  const tags = [...openingTags(template, 'DataTable'), ...openingTags(template, 'data-table')];
  return [
    ...tags.filter((tag) => CARD_ATTRIBUTE.test(tag)),
    ...(template.match(CARD_SLOT) ?? []),
    ...(source.match(CARD_SOURCE) ?? []),
  ];
}

describe('the guard reads the templates as Vue does', () => {
  it('finds a select without a popover, even after an arrow function in another attribute', () => {
    expect(selectsWithoutPopover('<ion-select :value="(x) => x > 1" label="Plan"><ion-select-option /></ion-select>')).toHaveLength(1);
    expect(selectsWithoutPopover('<ion-select\n  interface="popover"\n  label="Plan"\n>')).toEqual([]);
    expect(selectsWithoutPopover('<ion-select-option value="a" />')).toEqual([]);
  });

  it('finds an action sheet, a select that asks for one and an inline date picker', () => {
    expect(ACTION_SHEETS.test('<ion-select interface="action-sheet">')).toBe(true);
    expect(ACTION_SHEETS.test("await actionSheetController.create({})")).toBe(true);
    expect(inlineDatetime('<ion-datetime presentation="date" />')).toBe(true);
    expect(inlineDatetime('<ion-popover><ion-datetime /></ion-popover>')).toBe(false);
  });

  it('finds a DataTable without `fill`', () => {
    expect(tablesWithoutFill('<DataTable :entity-label="(n: number) => n > 1" testid="x">')).toHaveLength(1);
    expect(tablesWithoutFill('<DataTable\n  fill\n  testid="x"\n>')).toEqual([]);
    expect(tablesWithoutFill('<DataTable :fill="true" testid="x">')).toEqual([]);
    expect(tablesWithoutFill('<DataTable testid="x" :fillers="1">')).toHaveLength(1);
  });

  it('finds a DataTable not linked to its server table', () => {
    expect(tablesWithoutTable('<DataTable :entity-label="(n: number) => n > 1" testid="x">')).toHaveLength(1);
    expect(tablesWithoutTable('<DataTable testid="x" :table-of="q">')).toHaveLength(1);
    expect(tablesWithoutTable('<DataTable\n  fill\n  :list-query="{ operation: \'hubs.business.list\', params }"\n>')).toHaveLength(1);
    expect(tablesWithoutTable('<DataTable\n  fill\n  :table="table"\n>')).toEqual([]);
  });

  it('finds what is left of the DataTable’s card view, and nothing that only says «card»', () => {
    const found = [
      `<template><DataTable fill :views="['table', 'cards']"></DataTable></template>`,
      '<template><DataTable\n  fill\n  card-title-column="name"\n></DataTable></template>',
      '<template><data-table fill :cardBreakpoint="900" /></template>',
      '<template><DataTable fill default-view="cards" /></template>',
      '<template><DataTable fill @view-change="onView" /></template>',
      '<template><DataTable fill filterable /></template>',
      '<template><DataTable fill :filterable="true" /></template>',
      '<template><DataTable fill @columns-change="onColumns" /></template>',
      '<template><DataTable fill @columnsChange="onColumns" /></template>',
      '<template><DataTable fill><template #card="{ row }">{{ row.name }}</template></DataTable></template>',
      "const columns = [{ key: 'email', cardIcon: 'ion:mail-outline' }];",
      '.list :deep(.data-table__card-title) { color: red; }',
    ];
    expect(found.map((source) => cardViewLeftovers(source).length)).toEqual(found.map(() => 1));
    const clean = [
      `<template><DataTable fill testid="cards" :title="t('cards')" :column-picker="true" /></template>`,
      '<template><h2 class="card-title">Plan</h2><CardShell /></template>',
      '<template><DataTable fill><template #cards-empty>—</template></DataTable></template>',
      '<template><DataTable fill :filters="filters" :filter-fields="fields" @update:filters="set" /></template>',
      '<template><DataTable fill @update:column-choice="pick" /></template>',
    ];
    expect(clean.flatMap(cardViewLeftovers)).toEqual([]);
  });
});

describe('the panel: no action sheet, every list fills its page', () => {
  it('reads the panel apps’ components', () => {
    expect(SOURCES.length).toBeGreaterThan(20);
    expect(SOURCES.some((s) => s.file === join('billing', 'frontend', 'components', 'InvoicesTab.vue'))).toBe(true);
  });

  it('every ion-select opens as a popover', () => {
    const offenders = SOURCES.flatMap((s) => selectsWithoutPopover(s.template).map((tag) => `${s.file}: ${tag}`));
    expect(offenders).toEqual([]);
  });

  it('nothing opens an action sheet', () => {
    expect(SOURCES.filter((s) => ACTION_SHEETS.test(s.source)).map((s) => s.file)).toEqual([]);
  });

  it('a date picker is never painted inline', () => {
    expect(SOURCES.filter((s) => inlineDatetime(s.template)).map((s) => s.file)).toEqual([]);
  });

  it('every DataTable fills its page (rows scroll inside, toolbar and footer stay)', () => {
    const offenders = SOURCES.flatMap((s) => tablesWithoutFill(s.template).map(() => s.file));
    expect(offenders).toEqual([]);
  });
});

describe('every list of the panel downloads in Excel, PDF or CSV (HUBS-F40)', () => {
  it('every DataTable is linked to its server table, or is one of the tables without «Download», with its reason', () => {
    const offenders = SOURCES.filter((s) => tablesWithoutTable(s.template).length > 0 && !(s.file in UNDOWNLOADED_TABLES));
    expect(offenders.map((s) => s.file)).toEqual([]);
  });

  it('each table without «Download» is still a table linked to none, and says why', () => {
    for (const [file, why] of Object.entries(UNDOWNLOADED_TABLES)) {
      const source = SOURCES.find((s) => s.file === file);
      expect(source && tablesWithoutTable(source.template).length, file).toBeGreaterThan(0);
      expect(why.length, file).toBeGreaterThan(20);
    }
  });
});

describe('every list is one table at every size', () => {
  it('reads every source of the SPA, scripts and styles too', () => {
    const files = SPA_SOURCES.map((s) => s.file);
    expect(files).toContain(join('hubs', 'frontend', 'pages', 'BusinessListPage.vue'));
    expect(files).toContain(join('accounts', 'frontend', 'components', 'SessionsTable.vue'));
    expect(files.some((file) => file.endsWith('.ts'))).toBe(true);
    expect(files.some((file) => file.endsWith('.test.ts'))).toBe(false);
  });

  it('nothing brings back the DataTable’s card view (its props, slot, event, column icon or classes)', () => {
    const offenders = SPA_SOURCES.flatMap((s) => cardViewLeftovers(s.source).map((hit) => `${s.file}: ${hit}`));
    expect(offenders).toEqual([]);
  });
});

describe('the panel: live data says loading, error or empty truthfully', () => {
  it('every component that follows live data reads it through `useLiveState` (never `data ?? []` as «empty»)', () => {
    const offenders = SOURCES.filter((s) => /\buseLive\(/.test(s.source) && !/\buseLiveState\(/.test(s.source)).map((s) => s.file);
    expect(offenders).toEqual([]);
  });
});
