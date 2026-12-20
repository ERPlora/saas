<script setup lang="ts">
// Buying a physical product for a business: Stripe's Embedded Checkout inside our own dialog. The Store starts the
// order from the product's «Buy» and opens this dialog with its session, or on the payer's details when the server
// asked for them. Saving the details or «Retry» starts the order again. Once Stripe takes the payment, «Paying…» and
// Billing › Orders, the same address Stripe comes back to when it redirects. Off the web nothing starts: the apps sell
// nothing.
import { useSurface } from '@erplora/ui/shell';
import { useCommand } from '@erplora/ui/sdk';
import { computed, shallowRef, useTemplateRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRouter } from 'vue-router';

import { BILLING } from '../../../accounts/frontend/paths';
import type { OrderStartOut, ProductOut } from '../../../frontend/sdk-types/billing-products';
import { useErrorText } from '../../../hubs/frontend/error-text';
import { DETAILS_CODES, useCheckoutPayer } from '../checkout-payer';
import { useEmbeddedCheckout } from '../embedded-checkout';
import { formatCents } from '../format';
import type { ProductStart } from '../product-orders';
import CheckoutDialog from './CheckoutDialog.vue';
import CheckoutPayStep from './CheckoutPayStep.vue';

const props = defineProps<{
  business: { id: string; name: string };
  product: ProductOut | null;
  start: ProductStart | null;
}>();

const open = defineModel<boolean>('open', { default: false });

type Step = 'loading' | 'details' | 'pay';

const { t, locale } = useI18n();
const { text, forDialog } = useErrorText();
const { isWeb } = useSurface();
const router = useRouter();
const order = useCommand('billing.order.start');

const step = shallowRef<Step>('loading');
/** Fixed on opening: the business this order is for, whatever the Store picks behind the dialog. */
const paidFor = shallowRef(props.business);
/** The session on screen: the orders page names it when the payment is done. */
let sessionId = '';
const payer = useCheckoutPayer(() => paidFor.value.id);
const { profile, draft, dialogError, invoiceTo, detailsComplete, saving } = payer;
const payStep = useTemplateRef<InstanceType<typeof CheckoutPayStep>>('payStep');
const stripe = useEmbeddedCheckout(
  computed(() => payStep.value?.place ?? null),
  () => void complete(),
);
const { state: payState, error: payError } = stripe;

const title = computed(() => (props.product ? t('billing.products.checkout.title', { product: props.product.name }) : ''));
const forLine = computed(() =>
  t('billing.products.checkout.for', {
    business: paidFor.value.name,
    price: formatCents(props.product?.price_cents ?? 0, locale.value),
  }),
);

async function show(session: OrderStartOut, mine: number): Promise<void> {
  step.value = 'pay';
  stripe.waiting();
  sessionId = session.session_id;
  await stripe.embed(session.publishable_key, session.client_secret, mine);
}

async function startOrder(mine: number): Promise<void> {
  const product = props.product;
  if (!product) return;
  step.value = 'pay';
  stripe.waiting();
  try {
    const session = await order.run({ hub_id: paidFor.value.id, product: product.slug });
    if (stripe.isCurrent(mine)) await show(session, mine);
  } catch {
    if (stripe.isCurrent(mine)) refused(order.error.value);
  }
}

function refused(failure: { code: string; message: string; status: number } | null): void {
  if (failure && DETAILS_CODES.has(failure.code)) {
    step.value = 'details';
    dialogError.value = forDialog(failure);
    return;
  }
  stripe.fail(text(failure));
}

/** Opening (`first`, what the Store started) or «Retry» (none: the order starts again). */
async function begin(first: ProductStart | null = null): Promise<void> {
  const mine = stripe.renew();
  dialogError.value = null;
  step.value = 'loading';
  try {
    const found = await payer.read();
    if (!stripe.isCurrent(mine)) return;
    payer.adopt(found);
  } catch (error) {
    if (!stripe.isCurrent(mine)) return;
    step.value = 'pay';
    stripe.fail(text(error as never));
    return;
  }
  if (first && 'refused' in first) refused(first.refused);
  else if (first) await show(first.session, mine);
  else await startOrder(mine);
}

async function complete(): Promise<void> {
  stripe.completing();
  await router.push({ path: `${BILLING}/orders`, query: { business: paidFor.value.id, checkout: sessionId } });
  stripe.renew();
  open.value = false;
}

async function saveDetails(): Promise<void> {
  if (!detailsComplete.value) return;
  if (await payer.store()) await startOrder(stripe.renew());
}

function changeDetails(): void {
  stripe.renew();
  dialogError.value = null;
  step.value = 'details';
}

watch(
  open,
  (isOpen) => {
    if (isOpen) paidFor.value = props.business;
    if (isOpen && isWeb.value && props.product) {
      void begin(props.start);
      return;
    }
    stripe.renew();
  },
  { immediate: true },
);
</script>

<template>
  <CheckoutDialog
    v-model:open="open"
    v-model:draft="draft"
    testid="product-checkout"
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
      :terms="$t('billing.products.checkout.terms')"
      @change="changeDetails"
      @retry="begin()"
    />
  </CheckoutDialog>
</template>

