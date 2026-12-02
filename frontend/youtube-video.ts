// The Hub's own video player on a server-rendered page. Imported by its file and not from `@erplora/ui/components`,
// whose barrel would bring the whole library to a public page.
import { addIcons } from 'ionicons';
import { createApp } from 'vue';

import YouTubeEmbed from '../packages/ui/src/components/YouTubeEmbed/YouTubeEmbed.vue';
import { ION_ICONS } from '../packages/ui/src/shell/icons';

/** Replaces what `holder` has with the player its `data-*` describe (public/components/youtube_video.html). */
export function mountYouTubeVideo(holder: HTMLElement): void {
  addIcons(ION_ICONS);
  const { youtubeVideo: videoId = '', title = '', language } = holder.dataset;
  createApp(YouTubeEmbed, { videoId, title, language }).mount(holder);
}
