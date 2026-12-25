// The countries a business may be created in and the time zones its settings offer: the server's lists
// (hubs/schemas/common.py `COUNTRIES`, hubs/services/creation.py `TIME_ZONES`), named in the person's language: the
// countries by Intl, the zones by `formatTimeZone` of @erplora/ui, the name the Hub shows them by too.
// clock: data only — no code under test compares these dates with now.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { formatTimeZone } from '@erplora/ui/components';
import { describe, expect, it } from 'vitest';

import {
  COUNTRIES,
  countryName,
  countryOptions,
  DEFAULT_COUNTRY,
  suggestedCountry,
  timeZoneOptions,
} from './regions';

const HUBS = join(dirname(fileURLToPath(import.meta.url)), '..');

describe('countries', () => {
  it('are exactly the markets the server accepts (hubs/schemas/common.py COUNTRIES)', () => {
    const schemas = readFileSync(join(HUBS, 'schemas', 'common.py'), 'utf8');
    const listed = /COUNTRIES = frozenset\(\s*"([A-Z ]+)"\.split\(\)/.exec(schemas)?.[1].split(' ') ?? [];
    expect(listed.length).toBe(27);
    expect([...COUNTRIES].sort()).toEqual(listed.sort());
  });

  it('start on Spain, and are named in the language asked for', () => {
    expect(DEFAULT_COUNTRY).toBe('ES');
    expect(countryName('ES', 'es')).toBe('España');
    expect(countryName('ES', 'en')).toBe('Spain');
    expect(countryName('DE', 'es')).toBe('Alemania');
  });

  it('are offered by their name, in alphabetical order of that language', () => {
    const es = countryOptions('es');
    expect(es).toHaveLength(27);
    expect(es.find((option) => option.value === 'ES')?.label).toBe('España');
    const labels = es.map((option) => option.label);
    expect(labels).toEqual([...labels].sort((a, b) => a.localeCompare(b, 'es')));
    expect(countryOptions('en')[0]).toEqual({ value: 'AT', label: 'Austria' });
  });

  it('can be offered from a shorter list, in the same order of names', () => {
    expect(countryOptions('es', ['PT', 'ES'])).toEqual([
      { value: 'ES', label: 'España' },
      { value: 'PT', label: 'Portugal' },
    ]);
  });

  it('keep an unknown code as it came, never an empty label', () => {
    expect(countryName('XX', 'en')).toBe('XX');
  });

  it("are named as the server names them, the assistant's card and the admin (hubs/countries.py, its catalog)", () => {
    const server = readFileSync(join(HUBS, 'countries.py'), 'utf8');
    const catalog = readFileSync(join(HUBS, 'locale', 'es', 'LC_MESSAGES', 'django.po'), 'utf8');
    const names = [...server.matchAll(/"([A-Z]{2})": _\("([^"]+)"\)/g)].map(([, code, name]) => ({ code, name }));
    expect(names).toHaveLength(28); // COUNTRIES, and the UK of a payer
    for (const { code, name } of names) {
      const spanish = new RegExp(`msgid "${name}"\\nmsgstr "([^"]+)"`).exec(catalog)?.[1];
      expect([code, countryName(code, 'en'), countryName(code, 'es')]).toEqual([code, name, spanish]);
    }
  });
});

// flow: HUBS-F01: «the country comes suggested by the browser's language».
describe('the country the browser suggests', () => {
  it("is the region of the first language whose country ERPlora serves", () => {
    expect(suggestedCountry(['fr-BE', 'fr'])).toBe('BE');
    expect(suggestedCountry(['en-US', 'de-AT'])).toBe('AT');
  });

  it('reads a language without a region as its main country', () => {
    expect(suggestedCountry(['de'])).toBe('DE');
    expect(suggestedCountry(['it'])).toBe('IT');
  });

  it('is Spain when no language names a country ERPlora serves, or the tag is not one', () => {
    expect(suggestedCountry(['en-US', 'ja'])).toBe(DEFAULT_COUNTRY);
    expect(suggestedCountry([])).toBe(DEFAULT_COUNTRY);
    expect(suggestedCountry(['not a tag'])).toBe(DEFAULT_COUNTRY);
  });
});

describe('time zones', () => {
  const cities = (locale: string) => timeZoneOptions(locale).map((option) => option.label.replace(/ \(.*$/, ''));

  it("offer every country's starting zone (hubs/services/creation.py TIME_ZONES) and the Spanish and Portuguese islands", () => {
    const services = readFileSync(join(HUBS, 'services', 'creation.py'), 'utf8');
    const block = /TIME_ZONES = \{([^}]+)\}/.exec(services)?.[1] ?? '';
    const zones = [...block.matchAll(/"[A-Z]{2}": "([^"]+)"/g)].map((m) => m[1]);
    expect(zones.length).toBe(27);
    const offered = timeZoneOptions('en').map((option) => option.value);
    for (const zone of [...zones, 'Atlantic/Canary', 'Atlantic/Madeira', 'Atlantic/Azores']) {
      expect(offered, zone).toContain(zone);
    }
  });

  // flow: HUBS-F15
  it('are named by their city in the language of the person, and ordered by that name', () => {
    expect(cities('es')).toEqual([
      'Ámsterdam', 'Atenas', 'Azores', 'Berlín', 'Bratislava', 'Bruselas', 'Bucarest', 'Budapest', 'Canarias',
      'Copenhague', 'Dublín', 'Estocolmo', 'Helsinki', 'Lisboa', 'Liubliana', 'Luxemburgo', 'Madeira', 'Madrid',
      'Malta', 'Nicosia', 'París', 'Praga', 'Riga', 'Roma', 'Sofía', 'Tallin', 'Varsovia', 'Viena', 'Vilna', 'Zagreb',
    ]);
    expect(cities('en')).toEqual([
      'Amsterdam', 'Athens', 'Azores', 'Berlin', 'Bratislava', 'Brussels', 'Bucharest', 'Budapest', 'Canaries',
      'Copenhagen', 'Dublin', 'Helsinki', 'Lisbon', 'Ljubljana', 'Luxembourg', 'Madeira', 'Madrid', 'Malta', 'Nicosia',
      'Paris', 'Prague', 'Riga', 'Rome', 'Sofia', 'Stockholm', 'Tallinn', 'Vienna', 'Vilnius', 'Warsaw', 'Zagreb',
    ]);
  });

  it('are named as the Hub names them, by the shared formatter', () => {
    for (const locale of ['en', 'es']) {
      for (const { value, label } of timeZoneOptions(locale)) expect(label, value).toBe(formatTimeZone(value, locale));
    }
  });

  // flow: ASSISTANT-F25: the assistant's card says a zone as this screen does.
  it('are named as the server names them (hubs/time_zones.py, tests/time_zone_names.json)', () => {
    const server = JSON.parse(readFileSync(join(HUBS, 'tests', 'time_zone_names.json'), 'utf8')) as Record<string, Record<string, string>>;
    for (const locale of ['en', 'es']) {
      const offered = timeZoneOptions(locale).map(({ value, label }) => [value, label]);
      // The one name the two copies of CLDR write differently: «Ireland Time» in Intl, «Irish Time» in Babel.
      const said = locale === 'en' ? { 'Europe/Dublin': 'Dublin (Ireland Time)' } : {};
      expect(Object.fromEntries(offered)).toEqual({ ...server[locale], ...said });
    }
  });

  it("keep the business's own zone when it is not in the list, so a select never loses its value", () => {
    const options = timeZoneOptions('en', 'America/New_York');
    expect(options.map((option) => option.value)).toContain('America/New_York');
    expect(options.find((option) => option.value === 'America/New_York')?.label).toMatch(/^New York \(/);
  });

  it('keep a value that is no zone as it came, as the server and the Hub say it', () => {
    const options = timeZoneOptions('es', 'Mars/Olympus');
    expect(options.find((option) => option.value === 'Mars/Olympus')?.label).toBe('Mars/Olympus');
  });

  // flow: HUBS-F15
  it('take the name of every city from CLDR, also of a zone the list does not offer', () => {
    const options = timeZoneOptions('es', 'America/New_York');
    expect(options.find((option) => option.value === 'America/New_York')?.label).toMatch(/^Nueva York \(/);
  });
});
