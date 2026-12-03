// The countries a business may be created in and the time zones its settings offer. Both lists are the
// server's: `COUNTRIES` mirrors hubs/schemas/common.py (the EU-27 ERPlora serves) and the zones are each
// country's starting zone of hubs/services/creation.py `TIME_ZONES` plus the Atlantic islands of Spain and
// Portugal (guard: regions.test.ts). Names come from Intl in the person's language, except the cities of the
// zones: Intl does not name them, so they are in our catalogue, as CLDR writes them.

/** The markets ERPlora serves (hubs/schemas/common.py `COUNTRIES`). */
export const COUNTRIES = [
  'AT', 'BE', 'BG', 'HR', 'CY', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE', 'GR', 'HU', 'IE',
  'IT', 'LV', 'LT', 'LU', 'MT', 'NL', 'PL', 'PT', 'RO', 'SK', 'SI', 'ES', 'SE',
] as const;

/** Where a new business starts: most of ERPlora's customers are in Spain. */
export const DEFAULT_COUNTRY = 'ES';

/** The country the browser's languages suggest (`fr-BE` → BE, `de` → DE, its main country): the first that
 *  ERPlora serves, else Spain. Only a suggestion: the person picks another in the form. */
export function suggestedCountry(languages: readonly string[]): string {
  const served: readonly string[] = COUNTRIES;
  for (const tag of languages) {
    let region: string | undefined;
    try {
      region = new Intl.Locale(tag).maximize().region;
    } catch {
      continue;
    }
    if (region && served.includes(region)) return region;
  }
  return DEFAULT_COUNTRY;
}

/** Each country's starting zone (hubs/services/creation.py `TIME_ZONES`) and the Atlantic islands. */
const TIME_ZONES = [
  'Europe/Vienna', 'Europe/Brussels', 'Europe/Sofia', 'Europe/Zagreb', 'Asia/Nicosia', 'Europe/Prague',
  'Europe/Copenhagen', 'Europe/Tallinn', 'Europe/Helsinki', 'Europe/Paris', 'Europe/Berlin',
  'Europe/Athens', 'Europe/Budapest', 'Europe/Dublin', 'Europe/Rome', 'Europe/Riga', 'Europe/Vilnius',
  'Europe/Luxembourg', 'Europe/Malta', 'Europe/Amsterdam', 'Europe/Warsaw', 'Europe/Lisbon',
  'Europe/Bucharest', 'Europe/Bratislava', 'Europe/Ljubljana', 'Europe/Madrid', 'Europe/Stockholm',
  'Atlantic/Canary', 'Atlantic/Madeira', 'Atlantic/Azores',
];

export interface Option {
  value: string;
  label: string;
}

/** The person's language and its texts: what `useI18n` gives. */
export interface Words {
  locale: string;
  t: (key: string) => string;
  te: (key: string) => boolean;
}

const regionNames = new Map<string, Intl.DisplayNames>();

/** The country's name in `locale` (`ES` → «España»); an unknown code as it came. */
export function countryName(code: string, locale: string): string {
  let names = regionNames.get(locale);
  if (!names) {
    names = new Intl.DisplayNames([locale, 'en'], { type: 'region', fallback: 'code' });
    regionNames.set(locale, names);
  }
  return names.of(code) ?? code;
}

const byLabel = (locale: string) => (a: Option, b: Option) => a.label.localeCompare(b.label, locale);

/** The countries as select options, by name in `locale`: every market, or the shorter list `codes`. */
export function countryOptions(locale: string, codes: readonly string[] = COUNTRIES): Option[] {
  return codes.map((code) => ({ value: code, label: countryName(code, locale) })).sort(byLabel(locale));
}

/** The zone's city in the person's language; one we do not offer, as its identifier says it. */
function cityName(zone: string, { t, te }: Words): string {
  const city = zone.slice(zone.lastIndexOf('/') + 1);
  const key = `hubs.settings.timezones.${city}`;
  return te(key) ? t(key) : city.replace(/_/g, ' ');
}

/** «Madrid (Central European Time)»: the zone's city and its time's generic name, true all year (an offset,
 *  «GMT+2», stops being true when the clocks change). `at` only picks the name where it has several. */
export function timeZoneLabel(zone: string, words: Words, at: Date = new Date()): string {
  const city = cityName(zone, words);
  let name = '';
  try {
    const parts = new Intl.DateTimeFormat(words.locale, { timeZone: zone, timeZoneName: 'longGeneric' }).formatToParts(at);
    name = parts.find((part) => part.type === 'timeZoneName')?.value ?? '';
  } catch {
    // An unknown zone keeps its name alone.
  }
  return name ? `${city} (${name})` : city;
}

/** The zones as select options, by label; `current` (the business's own) is kept when not listed. */
export function timeZoneOptions(words: Words, current?: string): Option[] {
  const zones = current && !TIME_ZONES.includes(current) ? [...TIME_ZONES, current] : TIME_ZONES;
  return zones.map((zone) => ({ value: zone, label: timeZoneLabel(zone, words) })).sort(byLabel(words.locale));
}
