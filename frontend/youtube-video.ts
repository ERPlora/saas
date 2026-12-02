// The Hub's own video player on a server-rendered page. Imported by its file and not from `@erplora/ui/components`,
// whose barrel would bring the whole library to a public page.
import { addIcons } from 'ionicons';
import { createApp } from 'vue';

import YouTubeEmbed from '../packages/ui/src/components/YouTubeEmbed/YouTubeEmbed.vue';
import { ION_ICONS, resolveIcon } from '../packages/ui/src/shell/icons';

/** Replaces what `holder` has with the player its `data-*` describe (public/components/youtube_video.html). */
export function mountYouTubeVideo(holder: HTMLElement): void {
  addIcons(ION_ICONS);
  const { youtubeVideo: videoId = '', title = '', language, icon } = holder.dataset;
  // The Hub names the icon, and it may have one that this site's library does not have yet.
  const known = icon && resolveIcon(icon) ? icon : undefined;
  createApp(YouTubeEmbed, { videoId, title, language, icon: known }).mount(holder);
}
