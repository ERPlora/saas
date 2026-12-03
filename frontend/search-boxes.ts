// The search boxes of the public web, named for a screen reader in the language of the page: the template writes the
// hint (`placeholder`) and the name of the clear button (`data-clear-label`) translated, and Ionic ignores both there.
// By its file and not from `@erplora/ui/components`, whose barrel would bring Vue and the whole library to the page.
import { nameSearchbar } from '../packages/ui/src/components/DataTable/nameSearchbar';

/** Names the input of every search box of the page by its hint, and its clear button by its own text. */
export function nameSearchBoxes(doc: Document): void {
  for (const bar of doc.querySelectorAll<HTMLElement>('ion-searchbar')) {
    nameSearchbar(
      bar,
      () => bar.getAttribute('placeholder') ?? '',
      () => bar.dataset.clearLabel ?? '',
    );
  }
}
