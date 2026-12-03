<script setup lang="ts">
// The eye of a password field: `<PasswordToggle />` inside its `ion-input`. Ionic's `ion-input-password-toggle` has a
// fixed name in English and no title, so this is the same button with both in the language of the page. A press does
// not take the focus off the field (`pointerdown.prevent`), which would close the phone's keyboard.
import { HubIcon } from '@erplora/ui/shell';
import { IonButton } from '@ionic/vue';
import { computed, shallowRef, useTemplateRef } from 'vue';

const button = useTemplateRef<{ $el: HTMLElement }>('button');
const shown = shallowRef(false);
const label = computed(() => (shown.value ? 'accounts.passwordToggle.hide' : 'accounts.passwordToggle.show'));

function toggle(): void {
  const input = button.value?.$el.closest<HTMLElement & { type: string }>('ion-input');
  if (!input) return;
  shown.value = !shown.value;
  input.type = shown.value ? 'text' : 'password';
}
</script>

<template>
  <ion-button
    ref="button"
    slot="end"
    data-testid="password-toggle"
    type="button"
    color="primary"
    fill="clear"
    shape="round"
    :aria-label="$t(label)"
    :title="$t(label)"
    @pointerdown.prevent
    @click="toggle"
  >
    <HubIcon
      slot="icon-only"
      :name="shown ? 'ion:eye-off' : 'ion:eye'"
      aria-hidden="true"
    />
  </ion-button>
</template>
