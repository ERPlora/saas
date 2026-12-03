// «Cancel plan», the same from Subscriptions and from the Store: the confirmation speaks of THAT business and its own
// dates; confirmed, `billing.plan.cancel` and a toast that says until when.
// clock: data only — no code under test compares these dates with now.
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('@ionic/vue', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).ionicWithModalStub(original));
vi.mock('@erplora/ui/shell', async (original) => (await import('../../../hubs/frontend/__tests__/module-mocks')).shellWithToastSpies(original));

import { toastSuccess } from '@erplora/ui/shell';

import { invoicePage, unpaidRow } from '../__tests__/billing-fixtures';
import { FREE } from '../__tests__/fixtures';
import { confirmDialogOf } from '../__tests__/confirm-dialog';
import { apiError, describeCall, flush, mountBilling } from '../__tests__/mount-billing';
import CancelPlanDialog, { type PlanToCancel } from './CancelPlanDialog.vue';

afterEach(() => {
  vi.mocked(toastSuccess).mockClear();
  document.body.innerHTML = '';
});

const BAKERY: PlanToCancel = {
  business: { id: 'bakery', name: 'Panadería López' },
  planName: 'Starter',
  endsAt: '2026-11-01T10:00:00Z',
  modules: ['Bookings', 'Loyalty'],
  owes: false,
};
const PLAZA: PlanToCancel = { ...BAKERY, business: { id: 'plaza', name: 'Bar La Plaza' }, modules: [] };
const CANCELLED = { hub_id: 'bakery', plan: 'starter', billing_interval: 'month', status: 'active', cancel_at_period_end: true, current_period_end: '2026-11-01T10:00:00Z', trial_end: null, modules: [], scheduled_change: null };

function seats(used: number) {
  return Response.json({ id: 'x', seats: { used, limit: null } });
}

async function setup(props: Record<string, unknown> = {}, api: (call: ReturnType<typeof describeCall>) => Response = () => seats(5), locale: 'en' | 'es' = 'en') {
  const s = await mountBilling(CancelPlanDialog, {
    locale,
    props: { open: true, target: BAKERY, freePlan: FREE, ...props },
    api: (call) => api(describeCall(call)),
  });
  await flush();
  const { dialog, dialogProp } = confirmDialogOf(s.wrapper);
  const lines = () => (dialogProp('consequences') as Array<{ text: string }>).map((line) => line.text);
  return { ...s, dialog, dialogProp, lines };
}

describe('CancelPlanDialog', () => {
  it('speaks of that business, its plan and its own dates', async () => {
    const s = await setup();
    expect(s.dialog().props()).toMatchObject({
      open: true,
      title: 'Cancel the plan',
      message: 'Panadería López · Starter',
      confirmLabel: 'Cancel plan',
      cancelLabel: 'Back',
      tone: 'danger',
      testid: 'cancel-plan',
    });
    expect(s.calls()).toEqual([{ method: 'GET', path: '/api/hubs/businesses/detail', body: undefined, query: { id: 'bakery' } }]);
    expect(s.lines()).toEqual([
      'It stays on Starter until Nov 1, 2026; then it goes to Free and is not charged again.',
      'Bookings and Loyalty turn off on Nov 1, 2026. Nothing is deleted: back on a paid plan, they are as they were.',
      'Free covers 3 users and 1 device at a time. Panadería López has 5 people: before Nov 1, 2026 you choose who stays.',
      'Until then you can undo it with «Keep the plan».',
    ]);
  });

  it('with few people, nothing changes for them; without modules, none turns off', async () => {
    const s = await setup({ target: PLAZA }, () => seats(2));
    expect(s.dialogProp('message')).toBe('Bar La Plaza · Starter');
    expect(s.lines()).toEqual([
      'It stays on Starter until Nov 1, 2026; then it goes to Free and is not charged again.',
      'Free covers 3 users and 1 device at a time. Bar La Plaza has 2 people, within that limit: nothing changes for the team.',
      'Until then you can undo it with «Keep the plan».',
    ]);
  });

  it('one person is said without a plural pronoun, in Spanish too', async () => {
    const s = await setup({ target: PLAZA }, () => seats(1), 'es');
    expect(s.lines()).toContain('En Gratis caben 3 usuarios y 1 dispositivo a la vez. Bar La Plaza tiene 1 persona, dentro de ese límite: no cambia nada en el equipo.');
  });

  it('an unpaid invoice stays pending: cancelling does not cancel it', async () => {
    const owed = [unpaidRow('i9'), unpaidRow('i8', { date: '2026-09-10' })];
    const s = await setup({ target: { ...PLAZA, owes: true } }, (call) => (call.path === '/api/billing/invoices' ? Response.json(invoicePage(owed)) : seats(2)));
    expect(s.calls().find((call) => call.path === '/api/billing/invoices')?.query).toEqual({ hub_id: 'plaza', status: 'open', limit: '100' });
    expect(s.lines()).toContain('The unpaid invoice of Sep 10, 2026 (€36.29) stays pending: cancelling does not cancel it.');
  });

  it('an unpaid invoice whose details did not load is still said, without its date', async () => {
    const s = await setup({ target: { ...PLAZA, owes: true } }, (call) => (call.path === '/api/billing/invoices' ? apiError(503, 'unavailable', 'Try again.') : seats(2)));
    expect(s.lines()).toContain('The unpaid invoice stays pending: cancelling does not cancel it.');
  });

  it('the people are not known: Free’s limits alone', async () => {
    const s = await setup({}, () => apiError(503, 'unavailable', 'Try again.'));
    expect(s.lines()[2]).toBe('Free covers 3 users and 1 device at a time.');
  });

  it('confirmed, it cancels the plan of that business and says until when', async () => {
    const s = await setup({}, (call) =>
      call.path === '/api/billing/plan/cancel'
        ? Response.json(CANCELLED)
        : seats(5),
    );
    s.dialog().vm.$emit('confirm');
    await flush();
    expect(s.calls().filter((c) => c.method === 'POST')).toEqual([{ method: 'POST', path: '/api/billing/plan/cancel', body: { hub_id: 'bakery' }, query: {} }]);
    expect(toastSuccess).toHaveBeenCalledWith('Plan cancelled: Panadería López stays on Starter until Nov 1, 2026');
    expect(s.wrapper.emitted('update:open')).toEqual([[false]]);
    expect(s.wrapper.emitted('done')).toEqual([[CANCELLED]]);
  });

  it('a refusal stays in the dialog, with the server’s words', async () => {
    const s = await setup({}, (call) =>
      call.path === '/api/billing/plan/cancel' ? apiError(409, 'billing.payer_required', 'Only the account that pays this business can change its plan.') : seats(5),
    );
    s.dialog().vm.$emit('confirm');
    await flush();
    expect(s.dialogProp('error')).toMatchObject({ message: 'Only the account that pays this business can change its plan.', code: 'billing.payer_required' });
    expect(s.wrapper.emitted('update:open')).toBeUndefined();
    expect(toastSuccess).not.toHaveBeenCalled();
  });

  it('the same business sent again by a live update keeps the refusal and the people it already said', async () => {
    const s = await setup({}, (call) => (call.path === '/api/billing/plan/cancel' ? apiError(409, 'billing.payer_required', 'Only the account that pays it.') : seats(5)));
    s.dialog().vm.$emit('confirm');
    await flush();
    const asked = s.calls().length;
    await s.wrapper.setProps({ target: { ...BAKERY } });
    await flush();
    expect(s.dialogProp('error')).toMatchObject({ code: 'billing.payer_required' });
    expect(s.calls()).toHaveLength(asked);
  });

  it('speaks Spanish', async () => {
    const s = await setup({ target: { ...BAKERY, modules: ['Reservas', 'Fidelización'] } }, () => seats(5), 'es');
    expect(s.dialogProp('title')).toBe('Cancelar el plan');
    expect(s.lines()).toEqual([
      'Sigue en Starter hasta el 1 nov 2026; después pasa a Gratis y no se vuelve a cobrar.',
      'Reservas y Fidelización se desactivan el 1 nov 2026. No se borra nada: si vuelves a un plan de pago, quedan como estaban.',
      'En Gratis caben 3 usuarios y 1 dispositivo a la vez. Panadería López tiene 5 personas: antes del 1 nov 2026 eliges quién sigue.',
      'Hasta entonces puedes deshacerlo con «Mantener el plan».',
    ]);
  });
});
