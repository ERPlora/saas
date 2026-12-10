// The public web's forms say which action they are (`data-recaptcha-action`) and get the token in `recaptcha_token`
// before their own checks run. A token that cannot be had (Google blocked, slow) leaves the field empty: the server
// refuses it and says why. Google's loader and the token itself are tested in `@erplora/ui/sdk`.
import { resetRecaptcha } from '@erplora/ui/sdk';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { protectForms } from './recaptcha';

type Enterprise = { ready: (callback: () => void) => void; execute: ReturnType<typeof vi.fn> };

/** A page as Google's loader sees it: its head (the scripts and the styles put in it), and Google's `grecaptcha` once
 *  its script loads. */
function page(options: { execute?: Enterprise['execute'] } = {}) {
  const appended: HTMLScriptElement[] = [];
  const styles: HTMLStyleElement[] = [];
  const win: { grecaptcha?: { enterprise?: Enterprise } } = {};
  const execute = options.execute ?? vi.fn(async (_key: string, { action }: { action: string }) => `token-for-${action}`);
  const doc = {
    createElement: (tag: string) => document.createElement(tag),
    querySelector: (selector: string) => (selector === 'style[data-recaptcha-badge]' ? (styles[0] ?? null) : null),
    head: {
      append: (el: HTMLScriptElement | HTMLStyleElement) => {
        if (el instanceof HTMLStyleElement) {
          styles.push(el);
          return;
        }
        appended.push(el);
        queueMicrotask(() => {
          win.grecaptcha = { enterprise: { ready: (callback) => callback(), execute } };
          el.onload?.(new Event('load'));
        });
      },
    },
  } as unknown as Document;
  return { doc, win: win as unknown as Window, appended, styles, execute };
}

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
});

let stop: (() => void) | undefined;

afterEach(() => {
  stop?.();
  stop = undefined;
  resetRecaptcha();
  vi.restoreAllMocks();
  document.body.innerHTML = '';
});

describe('protectForms: the public web’s forms', () => {
  function form(action = 'contact') {
    document.body.innerHTML = `
      <form id="f" method="post" action="/contact/submit/" data-recaptcha-action="${action}" data-recaptcha-site-key="site-key">
        <input type="hidden" name="recaptcha_token" value="">
        <button type="submit">Send</button>
      </form>`;
    const el = document.getElementById('f') as HTMLFormElement;
    const requestSubmit = vi.spyOn(el, 'requestSubmit').mockImplementation(() => undefined);
    const token = () => (el.querySelector('input[name="recaptcha_token"]') as HTMLInputElement).value;
    return { el, requestSubmit, token };
  }

  function submit(el: HTMLFormElement): Event {
    const event = new Event('submit', { bubbles: true, cancelable: true });
    el.dispatchEvent(event);
    return event;
  }

  it('loads Google’s script as the page opens, for the score', () => {
    form();
    const p = page();

    stop = protectForms(document, { doc: p.doc, win: p.win });

    expect(p.appended).toHaveLength(1);
  });

  it('holds the first submit, fills the token of the form’s action, then submits again', async () => {
    const { el, requestSubmit, token } = form('demo_request');
    const p = page();
    const own = vi.fn();
    el.addEventListener('submit', own);
    stop = protectForms(document, { doc: p.doc, win: p.win });

    const first = submit(el);
    expect(first.defaultPrevented).toBe(true);
    expect(own).not.toHaveBeenCalled();
    await vi.waitFor(() => expect(requestSubmit).toHaveBeenCalledOnce());
    expect(token()).toBe('token-for-demo_request');

    const second = submit(el);
    expect(second.defaultPrevented).toBe(false);
    expect(own).toHaveBeenCalledOnce();
  });

  it('asks for a fresh token at the next submit (a token lives two minutes and is used once)', async () => {
    const { el, requestSubmit } = form();
    const p = page();
    stop = protectForms(document, { doc: p.doc, win: p.win });

    submit(el);
    await vi.waitFor(() => expect(requestSubmit).toHaveBeenCalledTimes(1));
    submit(el);
    submit(el);
    await vi.waitFor(() => expect(requestSubmit).toHaveBeenCalledTimes(2));

    expect(p.execute).toHaveBeenCalledTimes(2);
  });

  it('a second press while Google is asked does not ask twice', async () => {
    const { el, requestSubmit } = form();
    const p = page();
    stop = protectForms(document, { doc: p.doc, win: p.win });

    submit(el);
    const again = submit(el);
    await vi.waitFor(() => expect(requestSubmit).toHaveBeenCalledOnce());

    expect(again.defaultPrevented).toBe(true);
    expect(p.execute).toHaveBeenCalledOnce();
  });

  it('without a token the form still goes, empty, for the server to refuse and say why', async () => {
    const { el, requestSubmit, token } = form();
    const p = page({ execute: vi.fn(async () => Promise.reject(new Error('blocked'))) });
    stop = protectForms(document, { doc: p.doc, win: p.win });

    submit(el);

    await vi.waitFor(() => expect(requestSubmit).toHaveBeenCalledOnce());
    expect(token()).toBe('');
  });

  it('adds the token field when the form has none', async () => {
    const { el, requestSubmit } = form();
    el.querySelector('input[name="recaptcha_token"]')?.remove();
    const p = page();
    stop = protectForms(document, { doc: p.doc, win: p.win });

    submit(el);

    await vi.waitFor(() => expect(requestSubmit).toHaveBeenCalledOnce());
    const field = el.querySelector('input[name="recaptcha_token"]') as HTMLInputElement;
    expect([field.type, field.value]).toEqual(['hidden', 'token-for-contact']);
  });

  it('leaves alone a page without a protected form, and the forms that are not', () => {
    document.body.innerHTML = '<form id="g" method="get" action="/store/"><button type="submit">Go</button></form>';
    const p = page();
    stop = protectForms(document, { doc: p.doc, win: p.win });

    const event = submit(document.getElementById('g') as HTMLFormElement);

    expect(event.defaultPrevented).toBe(false);
    expect(p.appended).toEqual([]);
    expect(p.styles).toEqual([]);
  });
});
