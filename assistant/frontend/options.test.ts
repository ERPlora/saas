// The panel's configuration of the shared assistant (`options.ts`): the same chat as the Hub's, wired to the SaaS's
// own routes and operations (base/api.py), the account's words for its writes and its screens, and nobody upgrading
// (an account has no plan for its 30 messages).
// clock: data only — no code under test compares these dates with now.
import { createShellSession, type SessionMe } from '@erplora/ui/shell';
import type { LiveClient } from '@erplora/ui/sdk';
import { describe, expect, it, vi } from 'vitest';
import { ref } from 'vue';

import en from '../../frontend/locale/en.json';
import es from '../../frontend/locale/es.json';
import { actionKey, ASK, PANEL_SCREENS, panelScreenKey, placeKey, SAAS_ASSISTANT } from './options';

type Catalogue = { [key: string]: string | Catalogue };

const ME: SessionMe = {
  user: { id: 'u1', label: 'Lena' },
  permissions: [ASK],
  menu: [],
  apps: [],
  language: 'en',
};

function sessionWith(permissions: string[]) {
  return createShellSession(ref<SessionMe | undefined>({ ...ME, permissions }), ref('live'));
}

function clientAnswering(answer: unknown) {
  const call = vi.fn().mockResolvedValue(answer);
  return { client: { api: { call } } as unknown as LiveClient, call };
}

/** The string at the dotted `key` of `catalogue`, or `undefined`. */
function lookup(catalogue: Catalogue, key: string): string | undefined {
  let node: string | Catalogue | undefined = catalogue;
  for (const part of key.split('.')) {
    if (node === undefined || typeof node === 'string' || !Object.hasOwn(node, part)) return undefined;
    node = node[part];
  }
  return typeof node === 'string' ? node : undefined;
}

/** Every operation named under `card.operations` (`<app>.<entity>.<action>`). */
function namedOperations(): string[] {
  const apps = en.saas.assistant.card.operations as unknown as Record<string, Record<string, Record<string, string>>>;
  return Object.entries(apps).flatMap(([app, entities]) =>
    Object.entries(entities).flatMap(([entity, actions]) => Object.keys(actions).map((action) => `${app}.${entity}.${action}`)),
  );
}

describe('SAAS_ASSISTANT', () => {
  it("posts a turn to base.assistant.turn's route; where nothing is sold the session says so, never the URL", () => {
    // `?surface=account` would stick to the session (base/surface.py) and hide the Store from the web too.
    expect(new URL(SAAS_ASSISTANT.turnUrl, 'https://erplora.com').pathname).toBe('/api/assistant/turn');
    expect(SAAS_ASSISTANT.turnUrl).not.toContain('surface');
  });

  it("each turn says the browser's time zone as it is when it goes out", () => {
    const zone = vi.spyOn(Intl.DateTimeFormat.prototype, 'resolvedOptions');
    const options = { locale: 'es', calendar: 'gregory', numberingSystem: 'latn' };
    zone.mockReturnValue({ ...options, timeZone: 'Europe/Madrid' });
    expect(SAAS_ASSISTANT.turnUrl).toBe('/api/assistant/turn?time_zone=Europe%2FMadrid');
    zone.mockReturnValue({ ...options, timeZone: 'Atlantic/Canary' });
    expect(SAAS_ASSISTANT.turnUrl).toBe('/api/assistant/turn?time_zone=Atlantic%2FCanary');
    zone.mockRestore();
  });

  it("reads the account's allowance with base.assistant.usage", async () => {
    const usage = { used: 3, limit: 30, resets_at: '2026-11-01T00:00:00Z', demo: false };
    const { client, call } = clientAnswering(usage);

    await expect(SAAS_ASSISTANT.usage!(client)).resolves.toEqual(usage);
    expect(call).toHaveBeenCalledWith('base.assistant.usage', {});
  });

  it('sends the report of an answer with base.assistant.report', async () => {
    const { client, call } = clientAnswering({ sent: true, duplicate: false });
    const report = { message_id: 'm1', reason: 'incorrect' as const, comment: '', question: 'Q', answer: 'A' };

    await SAAS_ASSISTANT.report!(client, report);

    expect(call).toHaveBeenCalledWith('base.assistant.report', report);
  });

  it('shows the button to whoever may ask the assistant (assistant.ask), to nobody else', () => {
    expect(SAAS_ASSISTANT.canUse!(sessionWith([ASK]))).toBe(true);
    expect(SAAS_ASSISTANT.canUse!(sessionWith(['accounts.view', 'hubs.view']))).toBe(false);
    expect(SAAS_ASSISTANT.canUse!(createShellSession(ref(undefined), ref('loading')))).toBe(false);
  });

  it("offers nobody «Upgrade plan»: the account's messages are not a plan's, not even a superuser's", () => {
    expect(SAAS_ASSISTANT.canUpgrade!(sessionWith(['*']))).toBe(false);
    expect(SAAS_ASSISTANT.planUrl).toBeUndefined();
  });

  it('under a spent allowance sends to the business, never to a plan nobody offers', () => {
    expect(SAAS_ASSISTANT.spentNoteKey).toBe('saas.assistant.errors.quotaSpentAccount');
    for (const catalogue of [en, es]) {
      const line = lookup(catalogue as unknown as Catalogue, SAAS_ASSISTANT.spentNoteKey!);
      expect(line).toBeTruthy();
      expect(line).not.toMatch(/plan/i);
    }
  });

  it("asks nobody's approval: the panel has no manager's approval (the Hub's)", () => {
    expect(SAAS_ASSISTANT.approval).toBeUndefined();
    expect(SAAS_ASSISTANT.elevationToken).toBeUndefined();
  });

  it("keeps as the answer only the model's last message: what it writes beside a tool, often in English, leaves the bubble", () => {
    expect(SAAS_ASSISTANT.lastMessageOnly).toBe(true);
  });

  it("names writes and screens with the panel's own keys", () => {
    expect(SAAS_ASSISTANT.verbKey).toBe(actionKey);
    expect(SAAS_ASSISTANT.placeKey).toBe(placeKey);
    expect(SAAS_ASSISTANT.screenKey).toBe(panelScreenKey);
  });
});

describe('actionKey', () => {
  it('gives every write the catalogue names its own verb, said in en and es', () => {
    const named = namedOperations();
    expect(named).toContain('hubs.business.create');
    for (const operation of named) {
      const key = actionKey(operation);
      expect(key, operation).toBe(`saas.assistant.card.operations.${operation}`);
      expect(lookup(en as unknown as Catalogue, key), `${key} (en)`).toBeTruthy();
      expect(lookup(es as unknown as Catalogue, key), `${key} (es)`).toBeTruthy();
    }
  });

  it("falls back to its action's verb for a write the catalogue does not name, then to «Do this»", () => {
    expect(actionKey('hubs.widget.create')).toBe('saas.assistant.card.actions.create');
    expect(lookup(en as unknown as Catalogue, actionKey('hubs.widget.create'))).toBe('Create');
    expect(actionKey('hubs.widget.frobnicate')).toBe('assistant.card.other');
    // Never a key of an object's own prototype.
    expect(actionKey('hubs.business.constructor')).toBe('assistant.card.other');
    expect(actionKey('toString')).toBe('assistant.card.other');
  });

  it('says the three cancels apart: an invitation, a plan and an offer of the ownership', () => {
    const verbs = ['hubs.member.cancel', 'billing.plan.cancel', 'hubs.ownership.cancel'].map((op) =>
      lookup(en as unknown as Catalogue, actionKey(op)),
    );
    expect(verbs).toEqual(['Cancel invitation', 'Cancel plan', 'Withdraw the offer']);
  });
});

describe('placeKey', () => {
  it("names the panel's screen a receipt names by the server's key (base/assistant.py SCREEN_OF_APP)", () => {
    for (const screen of ['businesses', 'store', 'billing', 'account']) {
      const key = placeKey(screen);
      expect(key).toBe(`saas.assistant.screens.${screen}`);
      expect(lookup(en as unknown as Catalogue, key!)).toBeTruthy();
      expect(lookup(es as unknown as Catalogue, key!)).toBeTruthy();
    }
  });

  it('names none it does not know, nor none at all', () => {
    expect(placeKey(undefined)).toBeNull();
    expect(placeKey('')).toBeNull();
    expect(placeKey('settings')).toBeNull();
    expect(placeKey('constructor')).toBeNull();
  });
});

describe('panelScreenKey', () => {
  it("names the menu's four screens by their path (base/navigation.py)", () => {
    expect(PANEL_SCREENS).toEqual({
      '/dashboard/businesses': 'businesses',
      '/dashboard/store': 'store',
      '/dashboard/billing': 'billing',
      '/dashboard/account': 'account',
    });
    expect(panelScreenKey('/dashboard/billing')).toBe('saas.assistant.screens.billing');
    expect(lookup(es as unknown as Catalogue, panelScreenKey('/dashboard/billing')!)).toBe('Facturación');
  });

  it('leaves any other path to the menu', () => {
    expect(panelScreenKey('/dashboard/businesses/x')).toBeNull();
    expect(panelScreenKey('/')).toBeNull();
    expect(panelScreenKey('/settings')).toBeNull();
  });
});
