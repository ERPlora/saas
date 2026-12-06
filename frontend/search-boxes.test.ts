// The search boxes of the public web (the apps store, the help center): Ionic names their input «search text» and their
// clear button «reset», in English on a Spanish page, so each one takes the two texts its template wrote.
import { afterEach, beforeAll, describe, expect, it } from 'vitest';

// By its file: the library's public entry for it, `@erplora/ui/testing/data-table`, loads the DataTable, which
// registers Ionic's own searchbar before this test can put the stand-in in its place.
import { FakeIonSearchbar } from '../packages/ui/src/testing/ionicStandIns';
import { page } from './__tests__/public-entry';
import { nameSearchBoxes } from './search-boxes';

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));
const names = (bar: Element) => [...bar.children].map((part) => part.getAttribute('aria-label'));

let boot: (doc: Document) => void;
beforeAll(async () => {
  // Before the entry, which registers Ionic's own searchbar unless there is one already.
  customElements.define('ion-searchbar', FakeIonSearchbar);
  ({ boot } = await import('./public'));
});
afterEach(() => document.body.replaceChildren());

describe('nameSearchBoxes', () => {
  it('names each search box by its hint and its clear button by the template’s text', async () => {
    const doc = page(
      '<form><ion-searchbar placeholder="Buscar apps" data-clear-label="Borrar búsqueda"></ion-searchbar></form>' +
        '<ion-searchbar placeholder="Buscar en la ayuda..." data-clear-label="Borrar búsqueda"></ion-searchbar>',
    );
    nameSearchBoxes(doc);
    await settle();
    expect([...doc.querySelectorAll('ion-searchbar')].map(names)).toEqual([
      ['Buscar apps', 'Borrar búsqueda'],
      ['Buscar en la ayuda...', 'Borrar búsqueda'],
    ]);
  });

  it('runs when a page of the public web loads', async () => {
    const doc = page('<ion-searchbar placeholder="Buscar apps" data-clear-label="Borrar búsqueda"></ion-searchbar>');
    boot(doc);
    await settle();
    expect([...doc.querySelectorAll('ion-searchbar')].map(names)).toEqual([['Buscar apps', 'Borrar búsqueda']]);
  });

  it('does nothing on a page without one', () => {
    expect(() => nameSearchBoxes(page('<main></main>'))).not.toThrow();
  });
});
