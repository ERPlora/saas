<script setup lang="ts">
// One answer to what waits for the account, an invitation or an ownership offer: ✓ accepts, ✕ declines. It is only its
// icon, so its label is its accessible name and its title. Its one root is the button itself: a notice styles the
// buttons it is handed, and the caller gives it its `data-testid`, `size`, `expand`, `disabled` and `@click`.
import { HubIcon } from '@erplora/ui/shell';
import { IonButton, IonSpinner } from '@ionic/vue';

defineProps<{
  answer: 'accept' | 'decline';
  label: string;
  /** Its answer is being given. */
  busy?: boolean;
}>();
</script>

<template>
  <ion-button
    :class="{ 'is-decline': answer === 'decline' }"
    :fill="answer === 'decline' ? 'outline' : 'solid'"
    :aria-label="label"
    :title="label"
  >
    <ion-spinner
      v-if="busy"
      slot="icon-only"
      name="crescent"
      aria-hidden="true"
    />
    <HubIcon
      v-else
      slot="icon-only"
      :name="answer === 'accept' ? 'ion:checkmark-outline' : 'ion:close-outline'"
      aria-hidden="true"
    />
  </ion-button>
</template>

<style scoped src="./buttons.css"></style>
<style scoped>
.is-decline {
  --color: var(--ion-text-color);
  --border-color: color-mix(in oklab, var(--ion-text-color) 35%, transparent);
}
</style>
