// An action button with an icon is the icon: its label is its accessible name and its title, never text beside it.
// Only an action whose icon does not say it alone paints its label, and a datum (a count, an amount, a price) stays
// beside its icon. These read the panel's sources: a DataTable row action that paints its text (`showLabel`) or an
// `ion-button` that paints text beside its icon fails here unless it is listed below with why, and so does an
// exception that is no longer used: the lists only shrink. Every icon-only `ion-button` holds its icon in the
// `icon-only` slot, which the shared theme makes a square; the panel's `icon-action` only lifts a small button that
// shows a datum beside its icon to the height of those squares.
//
// In the panel and in the public web, whatever is pressed and is only its icon (a button, a link, a tab of a segment, the
// menu button Ionic paints) carries its name and its title; the pieces of `@erplora/ui` check the same of themselves.
import { globSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

import { untitledIconButtons } from '@erplora/ui/testing';
import { describe, expect, it } from 'vitest';

import { SAAS_DIR } from './__tests__/public-entry';

/** `<file>#<action id>` → why its icon cannot stand alone. */
const SUBSCRIPTION_LEAD = 'no icon says a subscription’s leading step alone, nor tells it from «View invoices» or «Payment method»';
const LABELLED_ROW_ACTIONS: Record<string, string> = {
  'billing/frontend/components/InvoicesTab.vue#pay': 'a card is also the icon of «Payment method» on the same page',
  'billing/frontend/components/SubscriptionsTab.vue#change_plan': SUBSCRIPTION_LEAD,
  'billing/frontend/components/SubscriptionsTab.vue#keep_plan': SUBSCRIPTION_LEAD,
  'billing/frontend/components/SubscriptionsTab.vue#take_over': SUBSCRIPTION_LEAD,
  'billing/frontend/components/SubscriptionsTab.vue#view_invoice': SUBSCRIPTION_LEAD,
};

const RETRY = '«Retry» is the rule’s own example of a label no icon replaces';
const SUBMIT = 'the submit of a form or a dialog says its consequence';
const NAVIGATION = 'a link to another screen, not an action';
const DATUM = 'what it shows beside the icon is a datum, not a label';

/** `<file>#<data-testid, or the first i18n key>` → why that `ion-button` paints text beside its icon. */
const LABELLED_BUTTONS: Record<string, string> = {
  'accounts/frontend/components/NewKeyModal.vue#new-key-done': SUBMIT,
  'accounts/frontend/components/ProfileForm.vue#profile-save': SUBMIT,
  'accounts/frontend/components/SessionsTable.vue#sessions-close-others': 'its sign-out icon is each row’s «Sign out»',
  'accounts/frontend/components/SignInForm.vue#accounts.login.continueWithGoogle': `${SUBMIT}; the logo names Google, not signing in`,
  'accounts/frontend/components/TwoFactorRow.vue#two-factor-manage': 'the shield names two-step sign-in, not «Set up» or «Manage»',
  'billing/frontend/components/AnnualSwitchDialog.vue#annual-retry': RETRY,
  'billing/frontend/components/BillingProfileCard.vue#profile-retry': RETRY,
  'billing/frontend/components/CheckoutPayStep.vue#checkout-retry': RETRY,
  'billing/frontend/components/InvoicesTab.vue#invoices-empty-plans': NAVIGATION,
  'billing/frontend/components/InvoicesTab.vue#invoices-pdf-selected': DATUM,
  'billing/frontend/components/InvoicesTab.vue#invoices-show-all': 'an ✕ does not say «Show all»',
  'billing/frontend/components/ModuleCard.vue#module-add': DATUM,
  'billing/frontend/components/ModuleCard.vue#module-cancel': 'an ✕ reads as closing, not as cancelling the module',
  'billing/frontend/components/ModuleCard.vue#module-keep': 'no icon says «Keep · no charge today»',
  'billing/frontend/components/ModuleCard.vue#module-owned': 'a state, not an action',
  'billing/frontend/components/OrdersTab.vue#orders-businesses-retry': RETRY,
  'billing/frontend/components/PayInvoiceButton.vue#pay-invoice': DATUM,
  'billing/frontend/components/PaymentTab.vue#payment-retry': RETRY,
  'billing/frontend/components/PlanCard.vue#`plan-${action.kind}`': 'a change of plan says its consequence',
  'billing/frontend/components/PromoCodeField.vue#store-promo-apply': SUBMIT,
  'billing/frontend/components/PromoCodeField.vue#store-promo-toggle': 'a question that opens the field: no icon asks it',
  'billing/frontend/components/ProductsTab.vue#products-retry': RETRY,
  'billing/frontend/components/ProrationDialog.vue#proration-retry': RETRY,
  'billing/frontend/components/StoreShop.vue#store-retry': RETRY,
  'billing/frontend/components/StoreUnpaidNotice.vue#store-unpaid-billing': NAVIGATION,
  'billing/frontend/components/StoreUnpaidNotice.vue#store-unpaid-pay': 'the card is the notice’s own icon: alone it does not say «Pay»',
  'billing/frontend/components/SubscriptionsTab.vue#subscriptions-empty-plans': NAVIGATION,
  'fiscal/frontend/components/RepresentationCard.vue#representation-manage': 'no icon says «Manage in your business»',
  'frontend/LoadFailed.vue#retryTestid': RETRY,
  'hubs/frontend/components/BusinessCreateForm.vue#create-submit': SUBMIT,
  'hubs/frontend/components/BusinessCreateModal.vue#create-free-limit-store': 'no icon says «Change the plan of …»',
  'hubs/frontend/components/BusinessSettings.vue#settings-save': SUBMIT,
  'hubs/frontend/components/CustomDomainCard.vue#domain-connect': SUBMIT,
  'hubs/frontend/components/DeviceAccessCard.vue#device-android': 'the platform’s name tells the two downloads apart',
  'hubs/frontend/components/DeviceAccessCard.vue#device-windows': 'the platform’s name tells the two downloads apart',
  'hubs/frontend/components/LaunchInvitation.vue#launch-create-own': `${NAVIGATION}; a «+» alone does not say what it creates`,
  'hubs/frontend/components/MembersTab.vue#members-transfer-cancel': 'an ✕ reads as dismissing the notice, not as withdrawing the offer',
  'hubs/frontend/components/UnpaidActions.vue#unpaid-change-card': 'two card icons side by side: «Change card» and «Pay the invoice»',
  'hubs/frontend/components/UnpaidActions.vue#unpaid-pay': 'two card icons side by side: «Change card» and «Pay the invoice»',
  'hubs/frontend/pages/BusinessListPage.vue#businesses-show-all': 'an ✕ does not say «Show all»',
  'hubs/frontend/pages/InvitationPage.vue#invitation-create-own': `${NAVIGATION}; a «+» alone does not say what it creates`,
  'hubs/frontend/pages/InvitationPage.vue#invitation-panel': NAVIGATION,
  'hubs/frontend/pages/LaunchPage.vue#launch-create-another': `${NAVIGATION}; a «+» alone does not say what it creates`,
  'hubs/frontend/pages/LaunchPage.vue#launch-panel': NAVIGATION,
};

const sources = import.meta.glob<string>(['../*/frontend/**/*.{ts,vue}', './**/*.{ts,vue}', '!**/*.test.ts', '!**/__tests__/**'], {
  query: '?raw',
  import: 'default',
  eager: true,
});

const panelFiles = () =>
  Object.entries(sources).map(([path, source]) => ({ file: path.replace(/^\.\.\//, '').replace(/^\.\//, 'frontend/'), source }));

/** Each `showLabel:` of the panel's sources, as `<file>#<id>` with the nearest `id: '…'` before it. */
function labelledRowActions(): string[] {
  return panelFiles().flatMap(({ file, source }) =>
    [...source.matchAll(/\bshowLabel\s*:/g)].map((match) => {
      const id = [...source.slice(0, match.index).matchAll(/\bid:\s*'([^']+)'/g)].at(-1)?.[1] ?? '?';
      return `${file}#${id}`;
    }),
  );
}

interface IconButton {
  file: string;
  /** The opening tag's attributes. */
  attributes: string;
  /** What it paints besides its tags: empty for an icon-only button. */
  text: string;
  /** Its `data-testid` (bound or not), or the first i18n key it paints. */
  id: string;
  /** An icon in the `icon-only` slot: Ionic marks the button `button-has-icon-only`, squared by the shared theme. */
  iconOnlySlot: boolean;
}

/** Every `ion-button` of the panel's components that holds an icon. */
function iconButtons(): IconButton[] {
  return panelFiles()
    .filter(({ file }) => file.endsWith('.vue'))
    .flatMap(({ file, source }) =>
      [...source.matchAll(/<ion-button\b([^>]*)>([\s\S]*?)<\/ion-button>/g)]
        .filter((match) => /<(?:HubIcon|ion-icon)\b/.test(match[2]))
        .map((match) => ({
          file,
          attributes: match[1],
          text: match[2].replace(/<[^>]*>/g, '').trim(),
          id: /\bdata-testid="([^"]+)"/.exec(match[1])?.[1] ?? /\$t\('([^']+)'/.exec(match[2])?.[1] ?? '?',
          iconOnlySlot: /\bslot="icon-only"/.test(match[2]),
        })),
    );
}

/** Each button of `files` that is only its icon without its name or its title, as `<file>: <opening tag>`. */
const untitled = (files: { file: string; source: string }[]) =>
  files.flatMap(({ file, source }) => untitledIconButtons(source).map((tag) => `${file}: ${tag.replace(/\s+/g, ' ')}`));

/** A Django template as the markup it paints: `{% icon %}` is an icon, a tag that paints words is words, the rest is nothing. */
function painted(template: string): string {
  return template
    .replace(/\{% comment[^%]*%\}[\s\S]*?\{% endcomment %\}|\{#.*?#\}/g, '')
    .replace(/\{% icon [^%]*%\}/g, '<ion-icon></ion-icon>')
    .replace(/\{% (?:trans|translate|include|button|now|cycle) [^%]*%\}/g, 'words')
    .replace(/\{%[^%]*%\}/g, '');
}

describe('action buttons of the panel', () => {
  it('row actions paint their text (`showLabel`) only where the icon does not say it alone', () => {
    expect(Object.keys(sources).length).toBeGreaterThan(50);
    expect(labelledRowActions().sort()).toEqual(Object.keys(LABELLED_ROW_ACTIONS).sort());
  });

  it('paint text beside their icon only where the icon does not say it alone, or the text is a datum', () => {
    const labelled = iconButtons().filter((button) => button.text !== '');
    expect(labelled.length).toBeGreaterThan(20);
    expect([...new Set(labelled.map(({ file, id }) => `${file}#${id}`))].sort()).toEqual(Object.keys(LABELLED_BUTTONS).sort());
  });

  it('that are only their icon carry its name and its title', () => {
    expect(untitled(panelFiles())).toEqual([]);
  });

  it('that are only their icon hold it in the `icon-only` slot the theme squares', () => {
    const iconOnly = iconButtons().filter((button) => button.text === '');
    expect(iconOnly.length).toBeGreaterThan(5);
    const unslotted = iconOnly.filter(({ iconOnlySlot }) => !iconOnlySlot);
    expect(unslotted.map(({ file, id }) => `${file}#${id}`)).toEqual([]);
  });

  it('take `icon-action` only when small with a datum beside the icon, to stand as tall as the icon-only squares', () => {
    const marked = iconButtons().filter(({ attributes }) => /\bicon-action\b/.test(attributes));
    expect(marked.length).toBeGreaterThan(0);
    const needless = marked.filter(({ attributes, text }) => text === '' || !/\ssize="small"/.test(attributes));
    expect(needless.map(({ file, id }) => `${file}#${id}`)).toEqual([]);
  });
});

describe('action buttons of the public web', () => {
  const found = (source: string) => untitled([{ file: 'a.html', source: painted(source) }]);

  it('reads a Django template as the page paints it', () => {
    const burger = `<button type="button" aria-label="{% trans 'Menu' %}" aria-expanded="false"><span aria-hidden="true"></span></button>`;
    expect(found(burger)).toEqual(['a.html: <button type="button" aria-label="words" aria-expanded="false">']);
    expect(found(burger.replace('aria-expanded', `title="{% trans 'Menu' %}" aria-expanded`))).toEqual([]);
    expect(found(`<a href="{% url 'home' %}" aria-label="X">{% icon "logo-x" %}</a>`)).toEqual(['a.html: <a href="" aria-label="X">']);
    expect(found(`<a href="{% url 'home' %}">{% icon "home" %} {% trans "Home" %}</a>`)).toEqual([]);
    expect(found(`<ion-button{% if a == b %} data-current{% endif %}>{{ name }}</ion-button>`)).toEqual([]);
    expect(found(`<button{% if a == b %} data-current{% endif %}>{% icon "close" %}</button>`)).toEqual(['a.html: <button data-current>']);
    expect(found(`{% comment %}<button></button>{% endcomment %}{# <button></button> #}`)).toEqual([]);
  });

  it('that are only their icon carry its name and its title', () => {
    const templates = globSync('{*/templates,templates}/**/*.html', { cwd: SAAS_DIR });
    expect(templates.length).toBeGreaterThan(50);
    const files = templates.map((file) => ({ file, source: painted(readFileSync(join(SAAS_DIR, file), 'utf8')) }));
    expect(untitled(files)).toEqual([]);
  });
});
