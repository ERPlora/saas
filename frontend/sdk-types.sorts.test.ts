// The sorts a list of the panel takes are a closed set (`<Name>Sort = sorts(…)` of the schemas, each column both ways):
// their twins in frontend/sdk-types list the same values, so the panel can only ask for a sort the server takes.
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

import { readSdkTypes } from './__tests__/sdk-types-source';

const SAAS_DIR = join(dirname(fileURLToPath(import.meta.url)), '..');
const SCHEMA_FILES = [
  ...['hubs', 'billing'].flatMap((app) =>
    readdirSync(join(SAAS_DIR, app, 'schemas'))
      .filter((file) => file.endsWith('.py'))
      .map((file) => join(app, 'schemas', file)),
  ),
  join('accounts', 'schemas.py'),
];
const PYTHON = SCHEMA_FILES.map((file) => readFileSync(join(SAAS_DIR, file), 'utf8')).join('\n');
const TYPES = readSdkTypes();

/** Every `<Name>Sort = sorts("a", "b")` of `source`, as the values the server takes: `'a' | '-a' | 'b' | '-b'`. */
function serverSorts(source: string): Record<string, string> {
  return Object.fromEntries(
    [...source.matchAll(/^(\w+Sort) = sorts\(([^)]*)\)$/gm)].map(([, name, keys]) => [
      name,
      [...keys.matchAll(/"(\w+)"/g)].flatMap(([, key]) => [`'${key}'`, `'-${key}'`]).join(' | '),
    ]),
  );
}

const typeOf = (name: string, types = TYPES) => new RegExp(`^export type ${name} = (.+);$`, 'm').exec(types)?.[1];

describe('frontend/sdk-types takes the sorts the server takes', () => {
  const sorts = serverSorts(PYTHON);

  it('reads each sort of the schemas, each column both ways', () => {
    expect(serverSorts('Sorting = sorts("a")\nInvoiceSort = sorts("number", "date")\n')).toEqual({
      InvoiceSort: "'number' | '-number' | 'date' | '-date'",
    });
    expect(Object.keys(sorts).sort()).toEqual(['BusinessSort', 'InvoiceSort', 'MemberSort', 'SessionSort', 'SubscriptionSort']);
  });

  it.each(Object.keys(serverSorts(PYTHON)))('%s has the same values on both sides', (name) => {
    expect(typeOf(name)).toBe(sorts[name]);
  });

  it('a twin that misses one is seen', () => {
    expect(typeOf('InvoiceSort', "export type InvoiceSort = 'number' | '-number';")).not.toBe(sorts.InvoiceSort);
  });
});
