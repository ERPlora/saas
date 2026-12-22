// The Summary of a business: its plan (what it
// covers, the trial; changing it is the Store's, web only) with its people against the places of the
// plan, the usage the Hub measured last night (storage against the plan, the people active),
// «On your devices» and its details. Deleted, only the plan (cancelled) and the details.
import { UsageCounter, UsageMeter } from '@erplora/ui/components';
import { applySurface } from '@erplora/ui/shell';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { flush, mountHubs } from '../__tests__/mount-hubs';
import BusinessSummary from './BusinessSummary.vue';
import DeviceAccessCard from './DeviceAccessCard.vue';

// The plan travels with the business, with what it covers: 0 is unlimited, and so is a cap of apps the catalogue does
// not reach (Starter's 40 against the 32 apps it lists): the server says it with `all_apps_at_once`.
const FREE = { slug: 'free', name: 'Free', price_monthly: '0.00', max_devices: 1, max_apps: 20, max_apps_label: '20', all_apps_at_once: false };
const STARTER = { slug: 'starter', name: 'Starter', price_monthly: '19.00', max_devices: 0, max_apps: 0, max_apps_label: 'Unlimited', all_apps_at_once: true };
/** Not on sale: only the business ERPlora's staff marks may buy it (BILLING-F27). */
const PAYMENT_TEST = {
  slug: 'payment-test',
  name: 'Payment Test (internal)',
  price_monthly: '1.00',
  max_devices: 0,
  max_apps: 40,
  max_apps_label: '40',
  all_apps_at_once: false,
};
const BUSINESS = {
  id: 'h1',
  slug: 'bakery',
  name: 'Panadería López',
  host: 'bakery.erplora.com',
  country: 'ES',
  timezone: 'Europe/Madrid',
  language: 'es',
  business_type: { code: 'bakery', name: 'Bakery and pastry' },
  status: 'active',
  status_label: 'Active',
  hub_error: null,
  ready_at: '2026-03-02T10:00:00Z',
  created_at: '2026-03-02T10:00:00Z',
  deletion_requested_at: null,
  purge_after: null,
  role: 'hub_owner',
  role_label: 'Owner',
  plan: FREE,
  trial_plan: null,
  trial_end: null,
  seats: { used: 2, limit: 3 },
  pending_transfer: null,
  can: { open: true, manage_members: true, manage_settings: true, manage_billing: true, transfer: true, delete: true },
  usage: null,
};
/** What the Hub measured yesterday (the clock is 2026-10-14 below). */
const USAGE = {
  day: '2026-10-13',
  storage: { used_bytes: 128_849_019, limit_bytes: 1_073_741_824, percent: 12 },
  active_users: { on_day: 3, last_30_days: 4 },
  stale: false,
};

beforeEach(() => {
  // Only the date: the timers stay real.
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(new Date(2026, 9, 14, 10, 0));
});

afterEach(() => {
  vi.useRealTimers();
  applySurface('web');
  document.body.innerHTML = '';
});

async function setup(business: Record<string, unknown> = {}, locale: 'en' | 'es' = 'en') {
  const m = await mountHubs(BusinessSummary, {
    props: { business: { ...BUSINESS, ...business } },
    locale,
    api: () => Response.json({}),
  });
  await flush();
  const card = (id: string) => m.wrapper.find(`[data-testid="${id}"]`);
  const kv = (id: string) => Object.fromEntries(card(id).findAll('.kv > div').map((d) => [d.get('dt').text(), d.get('dd').text()]));
  return { ...m, card, kv };
}

describe('BusinessSummary', () => {
  it('the plan: its name and what it covers, all from the business (never the plans on sale)', async () => {
    const s = await setup();
    expect(s.calls()).toEqual([]);
    expect(s.card('summary-plan').get('.card-title').text()).toBe('Free');
    expect(s.kv('summary-plan')).toEqual({ Devices: '1', 'Apps turned on at once': '20', Users: '2 of 3' });
  });

  it.each(['web', 'desktop'] as const)('ERPlora’s own business has neither plan nor usage, on %s', async (surface) => {
    applySurface(surface);
    const s = await setup({ is_platform: true, plan: null, seats: { used: 2, limit: null } });
    for (const absent of ['summary-plan', 'summary-plan-store', 'summary-usage']) expect(s.card(absent).exists()).toBe(false);
    expect(s.card('summary-facts').exists()).toBe(true);
    expect(s.wrapper.findComponent(DeviceAccessCard).exists()).toBe(true);
  });

  it('the apps it turns on at once, from the plan it uses: a cap that does not bind is unlimited, never its number', async () => {
    const trying = await setup({ trial_plan: STARTER, trial_end: '2026-10-30T10:00:00Z' });
    expect(trying.kv('summary-plan')).toMatchObject({ 'Apps turned on at once': 'Unlimited' });
  });

  it('in Spanish: «Apps activadas a la vez», and «Ilimitadas» without a cap', async () => {
    const free = await setup({}, 'es');
    expect(free.kv('summary-plan')).toMatchObject({ 'Apps activadas a la vez': '20' });
    document.body.innerHTML = '';
    const trying = await setup({ trial_plan: STARTER, trial_end: '2026-10-30T10:00:00Z' }, 'es');
    expect(trying.kv('summary-plan')).toMatchObject({ 'Apps activadas a la vez': 'Ilimitadas' });
  });

  // saas#436: the plans on sale are the public ones, so an internal plan was not among them and read «—».
  it('an internal plan, not on sale, says what it covers, and is changed in the Store', async () => {
    const s = await setup({ plan: PAYMENT_TEST, seats: { used: 2, limit: null } });
    expect(s.card('summary-plan').get('.card-title').text()).toBe('Payment Test (internal)');
    expect(s.kv('summary-plan')).toEqual({ Devices: 'Unlimited', 'Apps turned on at once': '40', Users: 'Unlimited' });
    expect(s.card('summary-plan').get('[data-testid="summary-plan-store"]').text()).toBe('Change plan');
    document.body.innerHTML = '';
    const es = await setup({ plan: { ...PAYMENT_TEST, name: 'Prueba de pago (interno)' } }, 'es');
    expect(es.kv('summary-plan')).toMatchObject({ Dispositivos: 'Ilimitados', 'Apps activadas a la vez': '40' });
  });

  it('without a plan, what a plan covers reads «—» and the people stay the business’s', async () => {
    const s = await setup({ plan: null });
    expect(s.kv('summary-plan')).toEqual({ Devices: '—', 'Apps turned on at once': '—', Users: '2 of 3' });
  });

  it('says when the account pays for the business («You pay»), and nothing otherwise', async () => {
    const payer = await setup({ is_payer: true });
    expect(payer.card('summary-plan').get('[data-testid="summary-payer"]').text()).toBe('You pay');
    document.body.innerHTML = '';
    const other = await setup({ is_payer: false });
    expect(other.card('summary-plan').find('[data-testid="summary-payer"]').exists()).toBe(false);
  });

  it('a paid plan or a trial covers everyone: unlimited, and the trial says until when', async () => {
    const s = await setup({ trial_plan: STARTER, trial_end: '2026-10-30T10:00:00Z', seats: { used: 2, limit: null } });
    expect(s.kv('summary-plan')).toEqual({ Devices: 'Unlimited', 'Apps turned on at once': 'Unlimited', Users: 'Unlimited' });
    expect(s.card('summary-plan').get('[data-testid="summary-trial"]').text()).toMatch(/^Trying Starter until Oct 30, 2026/);
  });

  it('inside the app, says where the plan is changed, without a link', async () => {
    applySurface('desktop');
    const s = await setup();
    expect(s.card('summary-plan').text()).toContain('To change your plan or add modules, go to erplora.com in your browser.');
    expect(s.card('summary-plan').find('a').exists()).toBe(false);
  });

  // BILLING-F07: a business is born on Free and its plan is paid from the Store, with that business chosen.
  it('on the web, its owner on Free is led to the Store to upgrade it', async () => {
    const s = await setup();
    const store = s.card('summary-plan').find('[data-testid="summary-plan-store"]');
    expect(store.text()).toBe('Upgrade plan');
    expect(store.attributes('routerlink')).toBe('/dashboard/store/plans?business=h1');
  });

  it('a paid plan is changed in the Store', async () => {
    const s = await setup({ plan: STARTER }, 'es');
    expect(s.card('summary-plan').find('[data-testid="summary-plan-store"]').text()).toBe('Cambiar plan');
  });

  it('whoever does not handle the billing, inside the apps or once deleted, has no way to the Store', async () => {
    const member = await setup({ can: { ...BUSINESS.can, manage_billing: false } });
    expect(member.card('summary-plan').find('[data-testid="summary-plan-store"]').exists()).toBe(false);
    member.wrapper.unmount();
    const removed = await setup({ status: 'deleting', purge_after: '2027-01-11T10:00:00Z' });
    expect(removed.card('summary-plan').find('[data-testid="summary-plan-store"]').exists()).toBe(false);
    removed.wrapper.unmount();
    applySurface('desktop');
    const app = await setup();
    expect(app.card('summary-plan').find('[data-testid="summary-plan-store"]').exists()).toBe(false);
  });

  it('before the first night, the usage says there is no data yet', async () => {
    const s = await setup();
    const usage = s.card('summary-usage');
    expect(usage.get('.card-title').text()).toBe('How your business is doing in ERPlora');
    expect(usage.get('[data-testid="summary-usage-empty"]').text()).toBe(
      'No data yet. The figures arrive every night, from the first one after the business is created.',
    );
    expect(usage.findComponent(UsageMeter).exists()).toBe(false);
    expect(usage.findAllComponents(UsageCounter)).toHaveLength(0);
  });

  it("the storage against the plan and the people active, from yesterday's measure", async () => {
    const s = await setup({ usage: USAGE });
    const usage = s.card('summary-usage');
    expect(usage.getComponent(UsageMeter).props()).toMatchObject({
      label: 'Storage',
      percent: 12,
      hint: 'Of the space included in your plan: photos, documents and copies.',
    });
    // A percentage, never the bytes.
    expect(usage.getComponent(UsageMeter).props('value')).toBeUndefined();
    expect(usage.findAllComponents(UsageCounter).map((c: { props: (k: string) => unknown }) => [c.props('label'), c.props('value')])).toEqual([
      ['Active yesterday', 3],
      ['Last 30 days', 4],
    ]);
    expect(usage.get('[data-testid="summary-usage-day"]').text()).toBe("Yesterday's data: updated every night.");
    expect(usage.find('[data-testid="summary-usage-empty"]').exists()).toBe(false);
  });

  it('the people stay a line of the plan: the usage card is not about the places', async () => {
    const s = await setup({ usage: USAGE });
    expect(s.kv('summary-plan')).toMatchObject({ Users: '2 of 3' });
    expect(s.card('summary-usage').text()).not.toContain('Places on the plan');
  });

  it('close to the space of the plan, says it is running out; past it, that it is used up', async () => {
    const low = await setup({ usage: { ...USAGE, storage: { ...USAGE.storage, percent: 82 } } });
    expect(low.card('summary-usage').getComponent(UsageMeter).props('hint')).toBe('You are running out of space on the Free plan.');
    document.body.innerHTML = '';
    const full = await setup({
      trial_plan: STARTER,
      trial_end: '2026-10-30T10:00:00Z',
      usage: { ...USAGE, storage: { ...USAGE.storage, percent: 104 } },
    });
    expect(full.card('summary-usage').getComponent(UsageMeter).props()).toMatchObject({
      percent: 104,
      hint: 'You have used all the space included in the Starter plan.',
    });
  });

  it('an older measure says its day, on the counter and below', async () => {
    const s = await setup({ usage: { ...USAGE, day: '2026-10-09', stale: true } });
    const usage = s.card('summary-usage');
    expect(usage.findAllComponents(UsageCounter).map((c: { props: (k: string) => unknown }) => c.props('label'))).toEqual([
      'Active on Oct 9',
      'Last 30 days',
    ]);
    expect(usage.get('[data-testid="summary-usage-day"]').text()).toBe('Data from Oct 9: updated every night.');
  });

  it('without a plan to measure against there is no bar, only the people', async () => {
    const s = await setup({ plan: null, usage: { ...USAGE, storage: { used_bytes: 10, limit_bytes: null, percent: null } } });
    expect(s.card('summary-usage').findComponent(UsageMeter).exists()).toBe(false);
    expect(s.card('summary-usage').findAllComponents(UsageCounter)).toHaveLength(2);
  });

  it('in Spanish, as the mockup says it', async () => {
    const s = await setup({ usage: USAGE }, 'es');
    const usage = s.card('summary-usage');
    expect(usage.get('.card-title').text()).toBe('Cómo va tu negocio en ERPlora');
    expect(usage.getComponent(UsageMeter).props('label')).toBe('Almacenamiento');
    expect(usage.findAllComponents(UsageCounter).map((c: { props: (k: string) => unknown }) => c.props('label'))).toEqual([
      'Activos ayer',
      'Últimos 30 días',
    ]);
    expect(usage.get('[data-testid="summary-usage-day"]').text()).toBe('Datos de ayer: se actualizan cada noche.');
    document.body.innerHTML = '';
    const older = await setup({ usage: { ...USAGE, day: '2026-10-09' } }, 'es');
    expect(older.card('summary-usage').get('[data-testid="summary-usage-day"]').text()).toBe('Datos del 9 oct: se actualizan cada noche.');
    document.body.innerHTML = '';
    const empty = await setup({}, 'es');
    expect(empty.card('summary-usage').get('[data-testid="summary-usage-empty"]').text()).toMatch(/^Sin datos todavía\./);
  });

  it('«On your devices» with the address, and the details', async () => {
    const s = await setup();
    expect(s.wrapper.getComponent(DeviceAccessCard).props('host')).toBe('bakery.erplora.com');
    expect(s.kv('summary-facts')).toMatchObject({ Type: 'Bakery and pastry', Country: 'Spain', Members: '2' });
    expect(s.kv('summary-facts').Created).toMatch(/^Mar 2, 2026/);
  });

  it('without a type, says it is not set; in Spanish, the country too', async () => {
    const s = await setup({ business_type: null }, 'es');
    expect(s.kv('summary-facts')).toMatchObject({ Tipo: 'Sin indicar', País: 'España' });
  });

  it('deleted: the plan was cancelled, no usage nor devices', async () => {
    const s = await setup({ status: 'deleting', purge_after: '2027-01-11T10:00:00Z' });
    expect(s.card('summary-plan').text()).toContain('It was cancelled when the business was deleted. If you recover it, it comes back on Free.');
    expect(s.card('summary-usage').exists()).toBe(false);
    expect(s.wrapper.findComponent(DeviceAccessCard).exists()).toBe(false);
    expect(s.card('summary-facts').exists()).toBe(true);
  });
});
