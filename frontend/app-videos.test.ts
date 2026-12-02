// The video of an app's page (public/components/youtube_video.html, PUBLIC-F23): the server writes a link to YouTube and
// the page puts in its place the player of the Hub's help (YouTubeEmbed of @erplora/ui), which asks Google for nothing
// until it is tapped.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { mountVideos } from './app-videos';
import { page, SOURCE } from './__tests__/public-entry';

const VIDEO = 'DOqTuM2fCJE';

function appPage(icon = 'ion:cart-outline'): Document {
  return page(`
    <div data-youtube-video="${VIDEO}" data-title="Cómo funciona Ventas" data-language="es" data-icon="${icon}">
      <a href="https://www.youtube.com/watch?v=${VIDEO}">Cómo funciona Ventas</a>
    </div>`);
}

const holder = () => document.querySelector<HTMLElement>('[data-youtube-video]')!;

beforeEach(() => {
  document.documentElement.lang = 'es';
});

afterEach(() => {
  vi.restoreAllMocks();
  document.body.innerHTML = '';
});

describe('mountVideos (frontend/app-videos.ts)', () => {
  it('does not even load the player on a page without a video', async () => {
    const load = vi.fn();

    expect(await mountVideos(page('<main></main>'), load)).toBe(false);
    expect(load).not.toHaveBeenCalled();
  });

  it('puts the poster of the Hub in place of the link, and nothing of Google', async () => {
    expect(await mountVideos(appPage())).toBe(true);

    expect(holder().querySelector('button')?.getAttribute('aria-label')).toBe('Reproducir Cómo funciona Ventas');
    expect(holder().textContent).toContain('El vídeo se carga desde YouTube al pulsar.');
    expect(holder().querySelector('a, iframe, img')).toBeNull();
  });

  it('plays it from youtube-nocookie on the page once tapped, with captions in the language of the page', async () => {
    await mountVideos(appPage());
    holder().querySelector('button')!.click();
    await vi.waitFor(() => expect(holder().querySelector('iframe')).not.toBeNull());

    const player = holder().querySelector('iframe')!;
    const src = new URL(player.getAttribute('src')!);
    expect(src.origin + src.pathname).toBe(`https://www.youtube-nocookie.com/embed/${VIDEO}`);
    expect(src.searchParams.get('cc_lang_pref')).toBe('es');
    expect(player.getAttribute('title')).toBe('Cómo funciona Ventas');
  });

  it("paints the app's icon next to the title, as the Hub does", async () => {
    await mountVideos(appPage());

    expect([...holder().querySelectorAll('ion-icon')].map((icon) => icon.getAttribute('name'))).toContain('cart-outline');
  });

  it('paints the poster without an icon this site does not have yet', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {});

    expect(await mountVideos(appPage('ion:not-baked-yet'))).toBe(true);

    expect(holder().querySelector('button')).not.toBeNull();
    expect(holder().querySelectorAll('ion-icon')).toHaveLength(1);
    expect(error).not.toHaveBeenCalled();
  });

  it('leaves the link to YouTube and says why when the player does not load', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {});

    expect(await mountVideos(appPage(), () => Promise.reject(new Error('offline')))).toBe(false);

    expect(holder().querySelector('a')?.getAttribute('href')).toBe(`https://www.youtube.com/watch?v=${VIDEO}`);
    expect(error).toHaveBeenCalledOnce();
  });

  it('runs when the page boots', () => {
    expect(SOURCE).toContain('void mountVideos(doc);');
  });
});
