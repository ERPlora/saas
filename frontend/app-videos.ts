// The video of an app's page (public/components/youtube_video.html). The server writes a link to YouTube, which is what
// stays without JavaScript or if the player does not load; here the player of the Hub's help takes its place. The player
// and Vue are another chunk, loaded only on a page with a video.

type Player = { mountYouTubeVideo(holder: HTMLElement): void };

/** Mounts the player in every `[data-youtube-video]` of the page; whether there was one and it is there. */
export async function mountVideos(
  doc: Document,
  load: () => Promise<Player> = () => import('./youtube-video'),
): Promise<boolean> {
  const holders = [...doc.querySelectorAll<HTMLElement>('[data-youtube-video]')];
  if (holders.length === 0) return false;
  try {
    const { mountYouTubeVideo } = await load();
    holders.forEach((holder) => mountYouTubeVideo(holder));
    return true;
  } catch (error) {
    console.error('public: the video player could not be loaded', error);
    return false;
  }
}
