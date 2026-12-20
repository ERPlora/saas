// erplora.com's Spanish addresses the person as «tú», never as «usted». The server's catalogues have the same guard,
// with why each form counts and «su» alone does not, in `base/tests/test_locale_informal.py`; this one reads every
// catalogue of the SPA: the panel's and each app's.
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { describe, expect, it } from 'vitest';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');

/** The commands a screen gives, in the form that addresses the person as «usted». */
const FORMAL_COMMANDS = [
  'introduzca', 'pulse', 'haga', 'seleccione', 'escriba', 'compruebe', 'revise', 'vuelva', 'contacte', 'espere', 'consulte',
  'indique', 'elija', 'acepte', 'confirme', 'añada', 'rellene', 'cambie', 'elimine', 'abra', 'guarde', 'descargue', 'suba',
  'inicie', 'cancele', 'verifique', 'recuerde', 'tenga', 'utilice', 'siga', 'copie', 'pegue', 'conecte', 'desconecte',
  'proporcione', 'ingrese', 'especifique', 'corrija',
];

/** Any of `forms` as a whole word. JavaScript's `\b` knows no accented letter: a word ends where no letter follows. */
const anyWord = (forms: readonly string[]): string => String.raw`(?<!\p{L})(?:${forms.join('|')})(?!\p{L})`;

/** «usted», the counter's thanks and a command with its pronoun at the end, anywhere and in any case. */
const ALWAYS_FORMAL = new RegExp(
  anyWord([
    'ustede?s?',
    'gracias por sus?',
    String.raw`por favor,?\s+(?:${FORMAL_COMMANDS.join('|')})`,
    'asegúrese', 'inténtelo', 'introdúzcal[oa]s?', 'póngase', 'diríjase', 'regístrese', 'contáctenos', 'escríbanos', 'llámenos',
    'disculpen?', 'perdone',
  ]),
  'iu',
);

/** A command that opens a sentence: its capital is what tells it from the third person of the same verb. */
const COMMAND_AT_START = new RegExp(anyWord(FORMAL_COMMANDS.map((verb) => verb.charAt(0).toUpperCase() + verb.slice(1))), 'u');

type Catalogue = { [key: string]: string | Catalogue };

function flatten(catalogue: Catalogue, prefix = ''): Map<string, string> {
  const out = new Map<string, string>();
  for (const [key, value] of Object.entries(catalogue)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === 'string') out.set(path, value);
    else for (const [k, v] of flatten(value, path)) out.set(k, v);
  }
  return out;
}

/** Every message of `messages` that addresses the person as «usted», as «key: message». */
function formalMessages(messages: ReadonlyMap<string, string>): string[] {
  return [...messages].filter(([, message]) => ALWAYS_FORMAL.test(message) || COMMAND_AT_START.test(message)).map(([key, message]) => `${key}: ${message}`);
}

/** The Spanish catalogue of the panel and of each app that has one. */
function spanishCatalogues(): string[] {
  const apps = readdirSync(ROOT, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && !['node_modules', 'packages', 'frontend'].includes(entry.name))
    .map((entry) => join(ROOT, entry.name, 'frontend', 'locale', 'es.json'));
  return [join(ROOT, 'frontend', 'locale', 'es.json'), ...apps].filter((path) => existsSync(path));
}

describe('the Spanish of the SPA', () => {
  it('reads the panel’s catalogue and every app’s', () => {
    const read = spanishCatalogues().map((path) => relative(ROOT, path));
    expect(read).toEqual(expect.arrayContaining(['frontend/locale/es.json', 'accounts/frontend/locale/es.json', 'billing/frontend/locale/es.json', 'hubs/frontend/locale/es.json']));
  });

  it('addresses the person as «tú» in every catalogue, never «usted»', () => {
    const found = spanishCatalogues().flatMap((path) =>
      formalMessages(flatten(JSON.parse(readFileSync(path, 'utf8')) as Catalogue)).map((said) => `${relative(ROOT, path)} ${said}`),
    );
    expect(found).toEqual([]);
  });

  it('catches «usted» in any message', () => {
    const formal = new Map(
      Object.entries({
        a: 'Gracias por su compra',
        b: '¿Está usted seguro?',
        c: 'Asegúrese de que la dirección es correcta.',
        d: '- Seleccione una opción -',
        e: 'Por favor, introduzca el código.',
        f: 'Te queda {n} intento | Quedan {n} intentos. Vuelva a intentarlo.',
      }),
    );
    expect(formalMessages(formal).map((said) => said.slice(0, 1))).toEqual(['a', 'b', 'c', 'd', 'e', 'f']);
  });

  it('leaves «tú», «su» of a thing or of someone else, the same verb in the third person and «Pulsera» alone', () => {
    const informal = new Map(
      Object.entries({
        a: 'Gracias por tu compra',
        b: 'Di qué negocio: su nombre.',
        c: 'Permitir que la clienta cancele su cita',
        d: 'Cuenta igual, elija lo que elija.',
        e: 'Pulsera de evento',
        f: 'Asegúrate de que la dirección es correcta y pulsa «Reintentar».',
      }),
    );
    expect(formalMessages(informal)).toEqual([]);
  });
});
