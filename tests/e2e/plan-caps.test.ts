// flow: none — tooling of the e2e harness: how a spec words a plan's cap of apps against the catalogue of its run
import type { APIRequestContext } from '@playwright/test';
import { describe, expect, it } from 'vitest';

import { capCell, capLine, capsEveryApp, catalogueSize } from './plan-caps';

/** A request that answers `/llms.txt` with `body`. */
function answering(body: string): APIRequestContext {
  return { get: async (url: string) => ({ text: async () => (url === '/llms.txt' ? body : '') }) } as unknown as APIRequestContext;
}

describe('a plan’s cap of apps against the catalogue of the run', () => {
  it('0, or a cap the catalogue does not reach, is every app', () => {
    expect(capsEveryApp(0, 32)).toBe(true);
    expect(capsEveryApp(40, 32)).toBe(true);
    expect(capsEveryApp(32, 32)).toBe(true);
    expect(capsEveryApp(20, 32)).toBe(false);
  });

  it('an empty catalogue leaves the plan’s own number', () => {
    expect(capsEveryApp(20, 0)).toBe(false);
    expect(capsEveryApp(0, 0)).toBe(true);
  });

  it('words the card line and the table cell as the screens do', () => {
    expect([capLine(20, 32), capLine(40, 32)]).toEqual(['Up to 20 apps turned on at once', 'All the apps turned on at once']);
    expect([capCell(20, 32), capCell(40, 32)]).toEqual(['20', 'Unlimited']);
  });

  it('reads the size of the catalogue from llms.txt, 0 without it', async () => {
    expect(await catalogueSize(answering('# ERPlora\n\nThe catalog below is the live one (32 listed apps).\n'))).toBe(32);
    expect(await catalogueSize(answering('# ERPlora\n'))).toBe(0);
  });
});
