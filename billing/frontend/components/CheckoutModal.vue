<script setup lang="ts">
// Buying for a business Stripe does not bill yet: Stripe's Embedded Checkout inside our own dialog.
//   1. Who pays: without a name, a country and a postal code — or when the payer is another account's (after a
//      transfer) — the form comes first and is saved; otherwise «Invoice to … · Change».
//   2. `billing.checkout.start` gives a Checkout Session's `client_secret`; Stripe.js mounts it as soon as the
//      dialog's content is on screen (Ionic may render it after Stripe answers). A place the tax cannot be worked
//      out for sends back to the form with the server's reason.
//   3. Stripe's `onComplete` → «Paying…», the checkout is destroyed and the page goes to the business, where a
//      toast says what happened (the webhook applies the plan).
// Every failure is said, with «Retry»: a silent spinner is the most expensive failure. Closing the dialog destroys
// the checkout (Stripe allows one at a time). Off the web nothing starts: the apps sell nothing.
// «Keep it with my card» (kind `takeover`): the plan of a business handed over, still on the previous owner's card,
// is kept with the new owner's through `billing.plan.take_over`, whose checkout charges nothing today and bills
// from the end of the paid period (`from`).
import { InlineFeedback } from '@erplora/ui/components';
import { toastSuccess, useSurface } from '@erplora/ui/shell';
import { type ApiError, useCommand } from '@erplora/ui/sdk';
import { computed, onBeforeUnmount, shallowRef, useTemplateRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRouter } from 'vue-router';

import { BUSINESSES } from '../../../accounts/frontend/paths';
import { useErrorText } from '../../../hubs/frontend/error-text';
import type { BillingInterval, CheckoutStartOut } from '../../../frontend/sdk-types/store';
import { DETAILS_CODES, needsDetails, useCheckoutPayer } from '../checkout-payer';
import { useEmbeddedCheckout } from '../embedded-checkout';
import { formatDate } from '../format';
import CheckoutDialog from './CheckoutDialog.vue';
import CheckoutPayStep from './CheckoutPayStep.vue';

export interface CheckoutPurchase {
  kind: 'plan' | 'module' | 'takeover';
  slug: string;
  name: string;
  interval: BillingInterval;
  /** `takeover`: the day the period paid with the previous owner's card ends, when the new card starts paying. */
  from?: string | null;
}

const props = defineProps<{
  business: { id: string; name: string };
  purchase: CheckoutPurchase | null;
  /** A promo code the owner typed in the Store (a plan only). */
  promoCode: string;
  /** The business whose card (the same payer's) the bank declined: the checkout asks for another. */
  declinedFor?: string | null;
}>();

const open = defineModel<boolean>('open', { default: false });

const emit = defineEmits<{
  /** The business pays already: the Store asks the price again and confirms it with its proration. */
  stale: [];
}>();

type Step = 'loading' | 'details' | 'pay';

const { t, locale } = useI18n();
const { text, forDialog } = useErrorText();
const { isWeb } = useSurface();
const router = useRouter();
const start = useCommand('billing.checkout.start');
const takeOver = useCommand('billing.plan.take_over');

const step = shallowRef<Step>('loading');
/** Fixed on opening: once paid, the Store left behind in the stack loses its `?business=` and may pick another one. */
const paidFor = shallowRef(props.business);
const declined = shallowRef(props.declinedFor);
const payer = useCheckoutPayer(() => paidFor.value.id);
const { profile, draft, dialogError, invoiceTo, detailsComplete, saving } = payer;
const payStep = useTemplateRef<InstanceType<typeof CheckoutPayStep>>('payStep');
const stripe = useEmbeddedCheckout(
  computed(() => payStep.value?.place ?? null),
  () => void complete(),
);
const { state: payState, error: payError } = stripe;

const title = computed(() => {
  const purchase = props.purchase;
  if (!purchase) return '';
  if (purchase.kind === 'takeover') return t('billing.checkout.titleTakeOver', { plan: purchase.name });
  return purchase.kind === 'plan'
    ? t('billing.checkout.titlePlan', { plan: purchase.name })
    : t('billing.checkout.titleModule', { module: purchase.name });
});
const period = computed(() => t(`billing.checkout.period.${props.purchase?.interval ?? 'month'}`));
/** The day a kept plan starts being paid with the new card. */
const keptFrom = computed(() => formatDate(props.purchase?.from ?? null, locale.value));
const forLine = computed(() =>
  props.purchase?.kind === 'takeover'
    ? t('billing.checkout.forTakeOver', { business: paidFor.value.name, date: keptFrom.value })
    : t('billing.checkout.forBusiness', { business: paidFor.value.name, period: period.value }),
);

async function begin(): Promise<void> {
  const mine = stripe.renew();
  dialogError.value = null;
  stripe.waiting();
  step.value = 'loading';
  try {
    const found = await payer.read();
    if (!stripe.isCurrent(mine)) return;
    payer.adopt(found);
    if (needsDetails(found)) step.value = 'details';
    else await pay(mine);
  } catch (error) {
    if (!stripe.isCurrent(mine)) return;
    step.value = 'pay';
    stripe.fail(text(error as never));
  }
}

async function pay(mine = stripe.current()): Promise<void> {
  const purchase = props.purchase;
  if (!purchase) return;
  step.value = 'pay';
  stripe.waiting();
  const command = purchase.kind === 'takeover' ? takeOver : start;
  let session;
  try {
    session = await openSession(purchase);
  } catch {
    if (stripe.isCurrent(mine)) startFailed(command.error.value);
    return;
  }
  if (!stripe.isCurrent(mine)) return;
  if (session.flow !== 'checkout' || !session.client_secret || !session.publishable_key) {
    emit('stale');
    open.value = false;
    return;
  }
  await stripe.embed(session.publishable_key, session.client_secret, mine);
}

/** A kept plan opens its checkout with `billing.plan.take_over`; a plan or a module, with `billing.checkout.start`. */
function openSession(purchase: CheckoutPurchase): Promise<CheckoutStartOut> {
  const hub_id = paidFor.value.id;
  if (purchase.kind === 'takeover') return takeOver.run({ hub_id });
  return start.run(
    purchase.kind === 'plan'
      ? { hub_id, plan: purchase.slug, interval: purchase.interval, promo_code: props.promoCode }
      : { hub_id, module: purchase.slug, interval: purchase.interval },
  );
}

function startFailed(failure: ApiError | null): void {
  if (failure && DETAILS_CODES.has(failure.code)) {
    step.value = 'details';
    dialogError.value = forDialog(failure);
    return;
  }
  stripe.fail(text(failure));
}

async function complete(): Promise<void> {
  const purchase = props.purchase;
  stripe.completing();
  if (!purchase) return;
  const business = paidFor.value;
  const done =
    purchase.kind === 'takeover'
      ? t('billing.checkout.takenOver', { business: business.name, plan: purchase.name, date: keptFrom.value })
      : purchase.kind === 'plan'
        ? t('billing.checkout.plan', { business: business.name, plan: purchase.name })
        : t('billing.checkout.module', { module: purchase.name, business: business.name });
  // «Paying…» stays on screen until the business's page takes over, and the notice is said on that page: said
  // before, its seconds would run out while a slow page is still on its way, and the page would arrive silent.
  await router.push(`${BUSINESSES}/${business.id}/summary`);
  stripe.renew();
  open.value = false;
  toastSuccess(done);
}

async function saveDetails(): Promise<void> {
  if (!detailsComplete.value) return;
  if (await payer.store()) await pay(stripe.renew());
}

function changeDetails(): void {
  stripe.renew();
  dialogError.value = null;
  step.value = 'details';
}

watch(
  open,
  (isOpen) => {
    if (isOpen) {
      paidFor.value = props.business;
      declined.value = props.declinedFor;
    }
    if (isOpen && isWeb.value && props.purchase) {
      void begin();
      return;
    }
    stripe.renew();
  },
  { immediate: true },
);

onBeforeUnmount(() => stripe.renew());
</script>

<template>
  <CheckoutDialog
    v-model:open="open"
    v-model:draft="draft"
    testid="checkout-modal"
    :title="title"
    :for-line="forLine"
    :step="step"
    :pending="saving"
    :submit-disabled="!detailsComplete"
    :error="dialogError"
    :another-account="!!profile?.paid_by_another_account"
    @submit="saveDetails"
  >
    <CheckoutPayStep
      ref="payStep"
      :invoice-to="invoiceTo"
      :state="payState"
      :error="payError"
      :terms="$t('billing.checkout.terms')"
      @change="changeDetails"
      @retry="begin"
    >
      <InlineFeedback
        v-if="declined"
        tone="warning"
        icon="ion:card-outline"
        data-testid="checkout-declined"
      >
        {{ $t('billing.checkout.declined', { name: declined }) }}
      </InlineFeedback>
      <slot name="notice" />
    </CheckoutPayStep>
  </CheckoutDialog>
</template>

