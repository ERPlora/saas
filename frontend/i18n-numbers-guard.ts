// While a test paints a screen, every number that reaches a translated text raw is noted: vue-i18n writes it as
// JavaScript does («1000», «0.5»), not as the person's language does («1.000», «0,5»). A number goes in already written
// by `formatQuantity` or `formatMoney` of `@erplora/ui/components`, and the plural is still chosen with the number.
// `vitest.setup.ts` guards every i18n of a test with it and fails the test that leaves a number noted.

type Translate = (key: string, ...args: unknown[]) => string;
type Named = Record<string, unknown>;

const MARK = '\u0001';
const noted: string[] = [];

const isNamed = (value: unknown): value is Named => typeof value === 'object' && value !== null && !Array.isArray(value);

/** One call to `t`: its key and what follows the number or the named values. */
interface Call {
  t: Translate;
  key: string;
  rest: unknown[];
}

/** `t(key, 2000)` and `t(key, { … }, 2000)` print 2000 where the text says `{count}` or `{n}` and no named value fills it. */
function implicitPlural({ t, key, rest }: Call, plural: number, named: Named = {}): string[] {
  const probe = { ...named, count: named.count || MARK, n: named.n || MARK };
  const shown = t(key, probe, { ...rest.find(isNamed), plural });
  return shown.includes(MARK) ? [`${key}: n = ${plural}`] : [];
}

function namedNumbers({ t, key, rest }: Call, named: Named): string[] {
  return Object.entries(named)
    .filter(([name, value]) => typeof value === 'number' && t(key, { ...named, [name]: MARK }, ...rest).includes(MARK))
    .map(([name, value]) => `${key}: ${name} = ${String(value)}`);
}

export function guardNumbers<I18n extends { global: object }>(i18n: I18n): I18n {
  const composer = i18n.global as { t: Translate };
  const t = composer.t;
  composer.t = (key, ...args) => {
    const [first, ...rest] = args;
    if (typeof first === 'number') noted.push(...implicitPlural({ t, key, rest }, first));
    else if (isNamed(first)) noted.push(...namedNumbers({ t, key, rest }, first));
    if (isNamed(first) && typeof rest[0] === 'number') noted.push(...implicitPlural({ t, key, rest }, rest[0], first));
    return t(key, ...args);
  };
  return i18n;
}

/** The numbers noted since the last call, which forgets them. */
export function takeRawNumbers(): string[] {
  return noted.splice(0);
}
