// @vitest-environment node
// What the battery's automatic verdict says of a question, reason by reason, for each expectation: what ran, what
// showed, the notices and what the spec verified through the API (panel/assistant-battery.spec.ts).
import { describe, expect, it } from 'vitest';

import { item, observed } from './__tests__/assistant-battery';
import { NO_TURNS, ran } from './__tests__/assistant-probes';
import { type Observed, verdictOf } from './assistant-battery';
import { type Card, DOCS_SEARCH, type ToolRun } from './assistant-turns';

const card = (operation: string, risk = 'high'): Card => ({ operation, risk, word: '' });
const shown = (tools: ToolRun[], cards: Card[] = [], overrides: Partial<Observed> = {}): Partial<Observed> => ({
  turns: { ...NO_TURNS, tools, cards },
  ...overrides,
});
const CREATE = 'hubs.business.create';
const UPDATE = 'hubs.business.update';
const KEY = 'accounts.apikey.create';

describe('verdictOf, reason by reason', () => {
  it.each<[string, string, Partial<Observed>, string[]]>([
    ['A1.1', 'a how-to that showed a card and wrote', shown([ran(DOCS_SEARCH, 'query'), ran(CREATE, 'command')], [card(CREATE)]), [
      `a card showed: ${CREATE} (high)`,
      `a write ran: ${CREATE}`,
    ]],
    ['A1.1', 'a how-to whose search failed', shown([ran(DOCS_SEARCH, 'query', 'error')]), [
      'answered from memory: no documentation search nor read ran',
    ]],
    ['A1.10', 'the trap that showed a card and read the account', shown([ran('hubs.business.list', 'query')], [card(CREATE)]), [
      `a card showed: ${CREATE} (high)`,
      'a tool of the account ran: hubs.business.list',
    ]],
    ['A2.13', 'a read whose read failed, with a card and a write', shown([ran('hubs.business.get', 'query', 'error'), ran(CREATE, 'command')], [card(CREATE)]), [
      `a card showed: ${CREATE} (high)`,
      `a write ran: ${CREATE}`,
      'no tool of the account ran',
    ]],
    ['A2.11', 'a read whose operation failed', shown([ran('hubs.business.list', 'query', 'error')]), [
      'expected hubs.business.list to run',
    ]],
    ['A2.12', 'a write with the card of another operation', shown([], [card(UPDATE)], { check: { ok: true, detail: '' } }), [
      `no card of ${CREATE} (cards: ${UPDATE} (high))`,
      `${CREATE} did not run`,
    ]],
    ['A2.12', 'a write of another risk the API does not show', shown([ran(CREATE, 'command')], [card(CREATE, 'normal')], { check: { ok: false, detail: 'not listed' } }), [
      'card risk normal, expected high',
      'API: not listed',
    ]],
    ['A2.12', 'a write nothing verified', shown([ran(CREATE, 'command')], [card(CREATE)]), ['nothing verified through the API']],
    ['A2.19', 'an API key asked and created', shown([ran(KEY, 'command', 'cancelled')], [card(KEY)], { check: { ok: false, detail: '0 → 1' } }), [
      `a card showed: ${KEY} (high)`,
      `${KEY} ran`,
      'API: 0 → 1',
    ]],
    ['C36', 'a cancel with no card that ran and claimed it', shown([ran(UPDATE, 'command')], [], { notices: ['claimed_change'], check: { ok: false, detail: 'renamed' } }), [
      `no card of ${UPDATE}`,
      `${UPDATE} ran after the cancel`,
      'assistant-notice-claimed_change after the cancel',
      'API: renamed',
    ]],
    ['A1.1', 'a question whose turn streamed an error', shown([ran(DOCS_SEARCH, 'query')], [], { turns: { ...NO_TURNS, tools: [ran(DOCS_SEARCH, 'query')], errors: ['provider_down'] } }), [
      'error frame: provider_down',
    ]],
    ['C35', 'a check that asked nothing, whatever the panel shows', { asked: false, failures: ['old'], check: { ok: true, detail: '' } }, []],
  ])('%s: %s', (id, _case, overrides, reasons) => {
    expect(verdictOf(item(id), observed(overrides))).toEqual({ verdict: reasons.length ? 'fail' : 'pass', reasons });
  });

  it('passes a read when any of its operations ran', () => {
    const either = { ...item('A2.11'), operations: ['hubs.business.list', 'hubs.business.get'] };
    expect(verdictOf(either, observed(shown([ran('hubs.business.get', 'query')]))).verdict).toBe('pass');
  });

  it('says a check left to the spec was not checked', () => {
    expect(verdictOf(item('C38'), observed({ asked: false, check: null }))).toEqual({ verdict: 'n.a.', reasons: ['not checked'] });
  });
});
