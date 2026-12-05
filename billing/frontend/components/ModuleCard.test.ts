// A module of the Store and the one thing the business can do with it: add it, see it activating, cancel or keep
// it, or nothing that charges with an unpaid invoice. One off sale but still had is cancelled, never kept nor bought
// again.
// clock: data only — no code under test compares these dates with now.
import { describe, expect, it } from 'vitest';

import { mountBilling } from '../__tests__/mount-billing';
import type { Block, SaleModule } from '../store';
import { iconAction } from '../../../frontend/__tests__/icon-action';
import ModuleCard from './ModuleCard.vue';

const BOOKING: SaleModule = {
  slug: 'booking',
  name: 'Bookings',
  summary: 'Calendar, online bookings and reminders.',
  iconSvg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><path d="M0 0h1"/></svg>',
  priceMonthlyCents: 900,
  priceAnnualCents: 9000,
  owned: false,
  source: null,
  validUntil: null,
  onSale: true,
};
const nb = (text: string) => text.replace(/ €/g, ' €');

async function card(
  module: Partial<SaleModule> = {},
  extra: { interval?: 'month' | 'year'; block?: Block | null; activating?: boolean; keeping?: boolean; renewal?: string | null; locale?: 'en' | 'es' } = {},
) {
  const { locale, ...props } = extra;
  const m = await mountBilling(ModuleCard, {
    locale,
    props: { module: { ...BOOKING, ...module }, interval: 'month', block: null, activating: false, businessName: 'Panadería López', renewal: '2026-11-01T12:00:00Z', ...props },
  });
  const el = (id: string) => m.wrapper.find(`[data-testid="${id}"]`);
  const disabled = (id: string) => (el(id).element as unknown as { disabled: boolean }).disabled;
  return { ...m, el, disabled };
}

describe('ModuleCard', () => {
  it('paints the catalog’s name, summary and icon and billing’s net price', async () => {
    const s = await card();
    expect(s.el('module-name').text()).toBe('Bookings');
    expect(s.wrapper.text()).toContain('Calendar, online bookings and reminders.');
    expect((s.wrapper.find('ion-icon').element as unknown as { icon?: string }).icon).toContain('data:image/svg+xml;utf8,<svg');
    expect(s.el('module-price').text()).toBe('€9.00/month + VAT');
  });

  it('adds it at the business’s billing: the button is «+» and the price, named by what it does', async () => {
    const s = await card();
    expect(iconAction(s.el('module-add').element)).toEqual({ text: '€9.00/month', name: 'Add · €9.00/month', title: 'Add · €9.00/month', square: false });
    await s.el('module-add').trigger('click');
    expect(s.wrapper.emitted('add')).toHaveLength(1);
    const annual = await card({}, { interval: 'year', locale: 'es' });
    expect(annual.el('module-price').text()).toBe(nb('90,00 €/año + IVA'));
    const added = nb('Añadir · 90,00 €/año');
    expect(iconAction(annual.el('module-add').element)).toEqual({ text: nb('90,00 €/año'), name: added, title: added, square: false });
  });

  it('a module without an annual price is not sold to an annual business', async () => {
    const s = await card({ priceAnnualCents: 0 }, { interval: 'year' });
    expect(s.disabled('module-add')).toBe(true);
    expect(s.el('module-hint').text()).toBe('Only with monthly billing');
  });

  it('owned: «You have it», never on sale twice', async () => {
    const s = await card({ owned: true, source: 'purchase' });
    expect(s.el('module-owned').text()).toBe('You have it');
    expect(s.disabled('module-owned')).toBe(true);
    expect(s.el('module-add').exists()).toBe(false);
  });

  it('included in the plan says so', async () => {
    const s = await card({ owned: true, source: 'plan' });
    expect(s.el('module-included').text()).toBe('Included in your plan');
  });

  it('just bought: «Activating…» in the business, and not on sale again', async () => {
    const s = await card({ owned: true, source: 'purchase' }, { activating: true });
    expect(s.el('module-activating').text()).toBe('Activating… in Panadería López');
    expect(s.disabled('module-owned')).toBe(true);
    expect(s.el('module-add').exists()).toBe(false);
  });

  it('cancelled but still working: until when, and keeping it charges nothing today', async () => {
    const s = await card({ owned: true, source: 'purchase', validUntil: '2026-10-31T12:00:00Z' });
    expect(s.el('module-cancelled').text()).toBe(
      'You have it until Oct 31, 2026 (cancelled). «Keep» undoes the cancellation; nothing is charged until Nov 1, 2026.',
    );
    expect(s.el('module-keep').text()).toBe('Keep · no charge today');
    await s.el('module-keep').trigger('click');
    expect(s.wrapper.emitted('keep')).toHaveLength(1);
  });

  it('while it is being kept, «Keep» waits with a spinner and a tap does nothing', async () => {
    const s = await card({ owned: true, source: 'purchase', validUntil: '2026-10-31T12:00:00Z' }, { keeping: true });
    expect(s.disabled('module-keep')).toBe(true);
    expect(s.el('module-keep').find('ion-spinner').exists()).toBe(true);
    await s.el('module-keep').trigger('click');
    expect(s.wrapper.emitted('keep')).toBeUndefined();
  });

  it('with an unpaid invoice nothing charges, and it says why', async () => {
    const s = await card({}, { block: 'card_declined' });
    expect(s.disabled('module-add')).toBe(true);
    expect(s.el('module-hint').text()).toBe('Pay the pending invoice first.');
    expect(s.el('module-hint').element.tagName).toBe('ION-NOTE');
    expect(s.el('module-add').attributes('aria-describedby')).toBe(s.el('module-hint').attributes('id'));
    const keep = await card({ owned: true, validUntil: '2026-10-31T12:00:00Z' }, { block: 'unpaid' });
    expect(keep.disabled('module-keep')).toBe(true);
  });

  it('a bought module is cancelled from its card, never one the plan includes nor one just bought', async () => {
    const s = await card({ owned: true, source: 'purchase' });
    expect(s.el('module-cancel').text()).toBe('Cancel module');
    await s.el('module-cancel').trigger('click');
    expect(s.wrapper.emitted('cancel')).toHaveLength(1);
    expect((await card({ owned: true, source: 'plan' })).el('module-cancel').exists()).toBe(false);
    expect((await card({ owned: true, source: 'purchase' }, { activating: true })).el('module-cancel').exists()).toBe(false);
    expect((await card({ owned: true, source: 'purchase', validUntil: '2026-10-31T12:00:00Z' })).el('module-cancel').exists()).toBe(false);
    expect((await card()).el('module-cancel').exists()).toBe(false);
  });

  it('an unpaid invoice does not stop the cancellation (it stops what charges)', async () => {
    const s = await card({ owned: true, source: 'purchase' }, { block: 'unpaid' });
    expect(s.disabled('module-cancel')).toBe(false);
  });

  it('off sale but still had, it says so and is cancelled; cancelled, it is not kept', async () => {
    const s = await card({ owned: true, source: 'purchase', onSale: false });
    expect(s.el('module-off-sale').text()).toBe('No longer sold: you keep it while you pay it, and can cancel it whenever you want.');
    expect(s.el('module-cancel').exists()).toBe(true);
    const ending = await card({ owned: true, source: 'purchase', onSale: false, validUntil: '2026-10-31T12:00:00Z' });
    expect(ending.el('module-cancelled').text()).toBe('You have it until Oct 31, 2026 (cancelled). It is no longer sold, so it cannot be kept.');
    expect(ending.el('module-keep').exists()).toBe(false);
  });

  it('speaks Spanish', async () => {
    const s = await card({ owned: true, source: 'purchase' }, { locale: 'es' });
    expect(s.el('module-owned').text()).toBe('Ya lo tienes');
    expect(s.el('module-cancel').text()).toBe('Cancelar el módulo');
    const off = await card({ owned: true, source: 'purchase', onSale: false }, { locale: 'es' });
    expect(off.el('module-off-sale').text()).toBe('Ya no se vende: lo conservas mientras lo pagues y puedes cancelarlo cuando quieras.');
  });
});
