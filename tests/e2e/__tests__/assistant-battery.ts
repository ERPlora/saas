// What the tests of the assistant's QA battery share (assistant-battery.test.ts, assistant-battery.verdict.test.ts):
// an item of the battery and what the panel showed for it.
import { BATTERY_A, BATTERY_C, type Item, type Observed } from '../assistant-battery';

export function observed(overrides: Partial<Observed> = {}): Observed {
  return {
    asked: true,
    answer: '',
    links: [],
    receipts: [],
    notices: [],
    failures: [],
    footer: '',
    turns: { tools: [], cards: [], citations: [], errors: [] },
    usage: { before: 0, after: 1, limit: 30 },
    check: null,
    screenshot: '/tmp/x.png',
    ...overrides,
  };
}

export const item = (id: string): Item => {
  const found = [...BATTERY_A, ...BATTERY_C].find((entry) => entry.id === id);
  if (!found) throw new Error(`no item ${id}`);
  return found;
};
