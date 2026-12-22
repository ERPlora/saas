// The AI provider of the panel's assistant's e2e (panel/assistant-panel.spec.ts, ASSISTANT-F25): a real HTTP server on
// 127.0.0.1 that speaks OpenAI's API (`/v1/models`, streamed `/v1/chat/completions`). The panel's
// Django calls it through the gateway in its own process, as the model the seed sets to answer
// (`assistant_seed.py panel http://127.0.0.1:<port>/v1`): no test reaches a real provider nor types a real key. What it
// answers depends on the conversation, as a model would, in the language the panel's instructions ask for:
// - «which businesses» (`negocios`, `businesses`): reads them (`hubs__business__list`), then names them and links
//   Businesses;
// - «create a business called <name>» (`crea`, `create`): asks for the write `hubs__business__create` with that name,
//   then says whether it ran (the person said no: nothing changed);
// - «cancel the plan of <business>» (`cancela el plan de`, `cancel the plan of`): reads the businesses for its id, then
//   asks for the write `billing__plan__cancel` (whose card first says what cancelling will do), and says when the
//   person said no;
// - one billing detail of a business (`correo de facturación de`, `billing email of`, `quita el NIF de facturación de`, `remove
//   the billing tax ID of`): reads the businesses for its id, then asks for `hubs__billing_profile__update` with it alone;
// - the time zone of a business (`pon <business> en hora de Canarias`, `put <business> on Canary time`), its web address
//   (`cambia la dirección web de <business> a`, `change the web address of <business> to`) or deleting it (`elimina
//   <business>`, `delete <business>`): reads the businesses for its id, then asks for that write
//   (assistant-card-business.spec.ts);
// - check a business and leave it running if it already is (`comprueba <business> y`, `check <business> and`): reads
//   the businesses with a working note in English beside the read (`WORKING_NOTE`, as the real model writes it whatever
//   the person's language), then says it is already created and running, changing nothing (assistant-read-only.spec.ts);
// - withdraw the invitation of a person (`quita la invitación de`, `withdraw the invitation of`): reads the businesses,
//   then the people of the first (`hubs__member__list`), and asks for `hubs__member__cancel` with that person's row;
// - the panel in the other language (`panel en inglés`, `panel to Spanish`): asks for `accounts__preferences__update`;
// - the surname of the account (`mi apellido es`, `my surname is`): asks for `accounts__profile__update` with it alone;
// - since when this session is open (`desde qué hora`, `since what time`): reads the sessions (`accounts__session__list`), then
//   says the hour of this one as the tool gives it (assistant-local-time.spec.ts);
// - what a currency is worth (`dólar`, `dollar`): asks for erplora.com's `currency_rate`, then gives it naming no source;
// - a law (`ley`, `law`): asks for erplora.com's `web_search`, then answers naming no source; a law and the businesses,
//   searches the web and then reads the businesses, so the turn goes on after the web (assistant-report.spec.ts);
// - anything else: a short greeting.
// It also plays the providers of those two tools, Frankfurter (`/v1/latest`) and Brave (`/res/v1/web/search`), for a panel whose
// `ASSISTANT_RATES_URL` and `ASSISTANT_SEARCH_URL` point here (panel/project.ts, `aiProviderPort`).
// Each answer comes in pieces, a little apart, so the panel paints the bubble «writing» before the first word.
import { createServer, type IncomingMessage, type Server, type ServerResponse } from 'node:http';

/** The business the spec asks the assistant to create (and declines). */
export const NEW_BUSINESS = 'E2E Panel Nuevo';

/** What the model writes beside the read of a check, in English also for a person in Spanish: never the answer. */
export const WORKING_NOTE = "The business is still in preparing status, so I'll check its real provisioning status.";

/** The one page the search finds: an address too long for a phone's width (panel/assistant-web-tools.spec.ts). */
export const LONG_ADDRESS =
  'https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-12345-una-direccion-muy-larga-que-no-cabe-en-la-pantalla-de-un-movil';

export interface Message {
  role: string;
  content?: unknown;
  tool_call_id?: string;
  tool_calls?: { id?: string; type?: string; function?: { name?: string; arguments?: string } }[];
}

export interface Seen {
  path: string;
  /** What the address carried after its `?`. */
  query: string;
  body: Record<string, unknown> | null;
}

/** Milliseconds between two pieces of an answer. */
const PIECE_MS = 120;

function textOf(content: unknown): string {
  if (typeof content === 'string') return content;
  if (Array.isArray(content)) {
    return content.map((part) => (part && typeof part === 'object' && 'text' in part ? String(part.text) : '')).join(' ');
  }
  return '';
}

/** Whether the panel's instructions ask for Spanish (base/assistant.py `instructions`: «Answer in Spanish»). */
function spanish(messages: Message[]): boolean {
  const system = messages.find((message) => message.role === 'system');
  return /Answer in Spanish/.test(textOf(system?.content));
}

/** Whether a tool's result says it did not run: `{"error": {"code": …}}` (live.assistant `error_content`). */
function refused(result: string): boolean {
  try {
    const answer = JSON.parse(result) as { error?: { code?: unknown } } | null;
    return typeof answer?.error?.code === 'string';
  } catch {
    return false;
  }
}

/** The names of the businesses `hubs.business.list` answered, in its order. */
function businessNames(result: string): string[] {
  try {
    const answer = JSON.parse(result) as { rows?: { name?: unknown }[] };
    return (answer.rows ?? []).map((row) => String(row.name ?? '')).filter(Boolean);
  } catch {
    return [];
  }
}

/** The business whose plan the question asks to cancel («Cancela el plan de X», «Cancel the plan of X»), or null. */
function cancelOf(question: string): string | null {
  const match = /\b(?:cancela|cancel)\b.*?\bplan\s+(?:de|of)\s+«?([^»?.]+)»?/i.exec(question);
  return match ? match[1].trim() : null;
}

/** The business and the one billing detail the question asks to change or to clear, or null. */
function payerChangeOf(question: string): { business: string; change: Record<string, string> } | null {
  const email = /\b(?:correo de facturación de|billing email of)\s+(.+?)\s+(?:es|is)\s+(\S+@\S+)$/i.exec(question);
  if (email) return { business: email[1], change: { billing_email: email[2] } };
  const cleared = /\b(?:quita el NIF de facturación de|remove the billing tax ID of)\s+(.+)$/i.exec(question);
  return cleared && { business: cleared[1], change: { tax_id: '' } };
}

/** The write on one business the question asks for, with what goes beside its id, or null. */
function businessWriteOf(question: string): { business: string; tool: string; data: Record<string, string>; idKey?: string } | null {
  const payer = payerChangeOf(question);
  if (payer) return { business: payer.business, tool: 'hubs__billing_profile__update', data: payer.change, idKey: 'hub_id' };
  const zone = /\b(?:pon|put)\s+(.+?)\s+(?:en hora de Canarias|on Canary time)$/i.exec(question);
  if (zone) return { business: zone[1], tool: 'hubs__business__update', data: { timezone: 'Atlantic/Canary' } };
  const address = /\b(?:cambia la dirección web de|change the web address of)\s+(.+?)\s+(?:a|to)\s+(\S+)$/i.exec(question);
  if (address) return { business: address[1], tool: 'hubs__business__change_address', data: { slug: address[2] } };
  const deleted = /^(?:elimina|delete)\s+(.+)$/i.exec(question);
  return deleted && { business: deleted[1], tool: 'hubs__business__delete', data: { confirm_name: deleted[1] } };
}

/** The business the question asks to check («Comprueba X y déjalo funcionando», «Check X and leave it running»), or null. */
function checkOf(question: string): string | null {
  const match = /\b(?:comprueba|check)\s+«?(.+?)»?\s+(?:y|and)\s/i.exec(question);
  return match ? match[1].trim() : null;
}

/** The person whose invitation the question withdraws («Quita la invitación de Marina Soto»), or null. */
function invitationOf(question: string): string | null {
  const match = /\b(?:quita la invitación de|withdraw the invitation of)\s+(.+?)[.?]*$/i.exec(question);
  return match ? match[1].trim() : null;
}

/** The id of the row of `hubs.member.list` named `person` (by its name or its email), or null. */
function memberId(result: string, person: string): string | null {
  try {
    const answer = JSON.parse(result) as { rows?: { id?: unknown; name?: unknown; email?: unknown }[] };
    const named = (said: unknown) => String(said ?? '').toLowerCase() === person.toLowerCase();
    const row = (answer.rows ?? []).find((each) => named(each.name) || named(each.email));
    return row?.id ? String(row.id) : null;
  } catch {
    return null;
  }
}

/** The id of the business called `name` among those `hubs.business.list` answered, or null. */
function businessId(result: string, name: string): string | null {
  try {
    const answer = JSON.parse(result) as { rows?: { id?: unknown; name?: unknown }[] };
    const row = (answer.rows ?? []).find((each) => String(each.name ?? '').toLowerCase() === name.toLowerCase());
    return row?.id ? String(row.id) : null;
  } catch {
    return null;
  }
}

/** «A», «A y B», «A, B y C» (or «and»), each in bold. */
function listed(names: string[], and: string): string {
  const bold = names.map((name) => `**${name}**`);
  return bold.length > 1 ? `${bold.slice(0, -1).join(', ')} ${and} ${bold.at(-1)}` : (bold[0] ?? '');
}

const chunk = (delta: Record<string, unknown>, finish: string | null = null) => ({
  object: 'chat.completion.chunk',
  choices: [{ index: 0, delta, finish_reason: finish }],
});
const usage = { object: 'chat.completion.chunk', choices: [], usage: { prompt_tokens: 900, completion_tokens: 60 } };

export interface Answer {
  status: number;
  frames: unknown[];
  delayMs: number;
}

const text = (value: string): Answer => ({
  status: 200,
  delayMs: PIECE_MS,
  frames: [...value.match(/[\s\S]{1,24}/g)!.map((piece) => chunk({ content: piece })), chunk({}, 'stop'), usage],
});

/** A tool call in fragments, as OpenAI streams it. */
const call = (name: string, args: Record<string, unknown>): Answer => ({
  status: 200,
  delayMs: PIECE_MS,
  frames: [
    chunk({ tool_calls: [{ index: 0, id: `call_${Date.now().toString(36)}`, type: 'function', function: { name, arguments: '' } }] }),
    chunk({ tool_calls: [{ index: 0, function: { arguments: JSON.stringify(args) } }] }),
    chunk({}, 'tool_calls'),
    usage,
  ],
});

/** `answer`, a tool call, with `note` written before it, as a model writes what it is about to do. */
const noted = (note: string, answer: Answer): Answer => ({ ...answer, frames: [...text(note).frames.slice(0, -2), ...answer.frames] });

/** A question about the businesses, and one about a law. */
const BUSINESSES = /negocios|businesses/i;
const LAW = /\b(?:ley|law)\b/i;
/** The panel in the other language: «Ponme el panel en inglés», «Switch the panel to Spanish». */
const OTHER_LANGUAGE = /\bpanel (?:en inglés|to Spanish)/i;
/** The account's surname: «Mi apellido es Batería Llorente», «My surname is Battery-Lowe». */
const SURNAME = /\b(?:mi apellido es|my surname is)\s+(.+)/i;

/** Since when this session is open: «¿Desde qué hora tengo abierta esta sesión?», «Since what time is this session open?». */
const SINCE = /desde qué hora|since what time/i;

interface ToolTurn {
  /** What the tool answered. */
  result: string;
  question: string;
  es: boolean;
}

const lookUpFailed = (result: string): boolean => refused(result) || /"error"/.test(result);
const notLookedUp = (es: boolean): Answer => text(es ? 'No he podido consultarlo ahora.' : 'I could not look it up now.');

function afterRate({ result, es }: ToolTurn): Answer {
  if (lookUpFailed(result)) return notLookedUp(es);
  const { converted } = JSON.parse(result) as { converted?: string };
  return text(es ? `Hoy, 1 USD son ${converted} EUR.` : `Today, 1 USD is ${converted} EUR.`);
}

function afterSearch({ result, question, es }: ToolTurn): Answer {
  if (lookUpFailed(result)) return notLookedUp(es);
  if (BUSINESSES.test(question)) return call('hubs__business__list', {});
  return text(es ? 'La ley entra en vigor este mes.' : 'The law takes effect this month.');
}

const noBusinessCalled = (name: string, es: boolean): Answer =>
  text(es ? `No tienes ningún negocio llamado ${name}.` : `You have no business called ${name}.`);

/** How a business the reads found is, in Spanish as a model says it: «ya está creado» after a read, nothing changed. */
const stillRunning = (name: string, es: boolean): Answer =>
  text(es ? `${name} ya está creado y funcionando. Lo he comprobado ahora mismo.` : `${name} is already created and running. I have not changed anything.`);

function afterBusinesses({ result, question, es }: ToolTurn): Answer {
  const cancelled = cancelOf(question);
  if (cancelled) {
    const id = businessId(result, cancelled);
    if (id) return call('billing__plan__cancel', { hub_id: id });
    return noBusinessCalled(cancelled, es);
  }
  const write = businessWriteOf(question);
  if (write) {
    const id = businessId(result, write.business);
    return id ? call(write.tool, { [write.idKey ?? 'id']: id, ...write.data }) : noBusinessCalled(write.business, es);
  }
  const checked = checkOf(question);
  if (checked) return businessId(result, checked) ? stillRunning(checked, es) : noBusinessCalled(checked, es);
  const names = businessNames(result);
  if (invitationOf(question) && names.length) return call('hubs__member__list', { hub_id: businessId(result, names[0]) });
  if (!names.length) return text(es ? 'Todavía no tienes ningún negocio.' : 'You have no business yet.');
  return text(
    es
      ? `Tienes ${names.length} ${names.length === 1 ? 'negocio' : 'negocios'}: ${listed(names, 'y')}. Los ves en [Negocios](/dashboard/businesses).`
      : `You have ${names.length} ${names.length === 1 ? 'business' : 'businesses'}: ${listed(names, 'and')}. See them in [Businesses](/dashboard/businesses).`,
  );
}

function afterCreate({ result, es }: ToolTurn): Answer {
  if (refused(result)) {
    return text(es ? 'No he creado el negocio: no ha cambiado nada.' : 'I did not create the business: nothing changed.');
  }
  const name = businessNames(JSON.stringify({ rows: [JSON.parse(result) as unknown] }))[0] ?? NEW_BUSINESS;
  return text(es ? `Hecho: ${name} está creado.` : `Done: ${name} is created.`);
}

function afterMembers({ result, question, es }: ToolTurn): Answer {
  const person = invitationOf(question) ?? '';
  const id = memberId(result, person);
  if (id) return call('hubs__member__cancel', { id });
  return text(es ? `${person} no tiene ninguna invitación.` : `${person} has no invitation.`);
}

/** The hour of this session as the tool wrote it: what a model repeats. */
function afterSessions({ result, es }: ToolTurn): Answer {
  const { rows } = JSON.parse(result) as { rows: { created_at: string; is_current: boolean }[] };
  const hour = rows.find((row) => row.is_current)?.created_at.slice(11, 16);
  return text(es ? `Desde las ${hour}.` : `Since ${hour}.`);
}

function afterAnyTool({ result, es }: ToolTurn): Answer {
  return text(refused(result) ? (es ? 'No lo he hecho.' : 'I did not do it.') : es ? 'Hecho.' : 'Done.');
}

function afterPlanCancel(turn: ToolTurn): Answer {
  if (!refused(turn.result)) return afterAnyTool(turn);
  return text(turn.es ? 'No he cancelado el plan: no ha cambiado nada.' : 'I did not cancel the plan: nothing changed.');
}

const AFTER_TOOL = new Map<string, (turn: ToolTurn) => Answer>([
  ['accounts__session__list', afterSessions],
  ['currency_rate', afterRate],
  ['web_search', afterSearch],
  ['hubs__business__list', afterBusinesses],
  ['hubs__member__list', afterMembers],
  ['billing__plan__cancel', afterPlanCancel],
  ['hubs__business__create', afterCreate],
]);

function answerToQuestion(question: string, es: boolean): Answer {
  const create = /\b(?:crea|create)\b.*?(?:llamado|called)\s+«?([^»?.]+)»?/i.exec(question);
  if (create) return call('hubs__business__create', { name: create[1].trim(), country: 'ES' });
  if (checkOf(question)) return noted(WORKING_NOTE, call('hubs__business__list', {}));
  if ([cancelOf, businessWriteOf, invitationOf].some((asks) => asks(question))) return call('hubs__business__list', {});
  if (OTHER_LANGUAGE.test(question)) return call('accounts__preferences__update', { language: es ? 'en' : 'es' });
  if (SINCE.test(question)) return call('accounts__session__list', {});
  const surname = SURNAME.exec(question);
  if (surname) return call('accounts__profile__update', { last_name: surname[1].trim() });
  // A law first: asked with the businesses too, the businesses come after the search (`afterSearch`).
  if (LAW.test(question)) return call('web_search', { query: question, language: es ? 'es' : 'en' });
  if (BUSINESSES.test(question)) return call('hubs__business__list', {});
  if (/d[oó]ll?ar/i.test(question)) return call('currency_rate', { from: 'USD', to: 'EUR' });
  return text(es ? 'Hola, soy el asistente de prueba.' : 'Hello, I am the test assistant.');
}

/** The answer to a conversation, as the frames of a stream. */
export function answerTo(messages: Message[]): Answer {
  const es = spanish(messages);
  const question = textOf([...messages].reverse().find((message) => message.role === 'user')?.content);
  const last = messages.at(-1);
  if (last?.role !== 'tool') return answerToQuestion(question, es);
  const asked = messages
    .flatMap((message) => message.tool_calls ?? [])
    .find((toolCall) => toolCall.id === last.tool_call_id)?.function?.name;
  return (AFTER_TOOL.get(asked ?? '') ?? afterAnyTool)({ result: textOf(last.content), question, es });
}

function read(request: IncomingMessage): Promise<Record<string, unknown> | null> {
  return new Promise((resolve) => {
    const parts: Buffer[] = [];
    request.on('data', (part: Buffer) => parts.push(part));
    request.on('end', () => {
      const raw = Buffer.concat(parts).toString('utf8');
      if (!raw) return resolve(null);
      try {
        resolve(JSON.parse(raw) as Record<string, unknown>);
      } catch {
        resolve({ raw: raw.slice(0, 200) });
      }
    });
  });
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export interface Provider {
  /** Its API's base address, `/v1` included (the provider's `base_url`). */
  url: string;
  seen: Seen[];
  close(): Promise<void>;
}

const MODELS = { object: 'list', data: [{ id: 'gpt-e2e-large', object: 'model' }, { id: 'gpt-e2e-mini', object: 'model' }] };
const RATES = { amount: 1, base: 'USD', date: '2026-11-04', rates: { EUR: 0.88755 } };
const SEARCH = {
  type: 'search',
  web: {
    type: 'search',
    results: [{ title: 'BOE', url: LONG_ADDRESS, description: 'La ley entra en vigor este mes.', page_age: '2026-11-01T08:00:00' }],
  },
};

/** What a route other than the chat answers; `undefined` for a path it does not serve. */
function routeAnswer(method: string | undefined, path: string): unknown {
  if (method === 'GET' && path === '/v1/models') return MODELS;
  if (path === '/v1/latest') return RATES;
  if (method === 'GET' && path === '/res/v1/web/search') return SEARCH;
  return undefined;
}

function json(response: ServerResponse, status: number, value: unknown): void {
  response.writeHead(status, { 'Content-Type': 'application/json' });
  response.end(JSON.stringify(value));
}

async function stream(response: ServerResponse, answer: Answer): Promise<void> {
  response.writeHead(200, { 'Content-Type': 'text/event-stream' });
  for (const frame of answer.frames) {
    response.write(`data: ${JSON.stringify(frame)}\n\n`);
    if (answer.delayMs) await sleep(answer.delayMs);
  }
  response.end('data: [DONE]\n\n');
}

/** Starts the provider on `port` (0: any free one). */
export async function startProvider(port: number): Promise<Provider> {
  const seen: Seen[] = [];
  const server: Server = createServer(async (request: IncomingMessage, response: ServerResponse) => {
    const [path, query = ''] = (request.url ?? '').split('?', 2);
    const body = await read(request);
    seen.push({ path, query, body });
    if (path === '/v1/chat/completions') return stream(response, answerTo((body?.messages as Message[] | undefined) ?? []));
    const answer = routeAnswer(request.method, path);
    if (answer === undefined) return json(response, 404, { error: { message: `No route ${request.method} ${path}` } });
    json(response, 200, answer);
  });
  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, '127.0.0.1', () => resolve());
  });
  const address = server.address();
  const bound = typeof address === 'object' && address ? address.port : port;
  return {
    url: `http://127.0.0.1:${bound}/v1`,
    seen,
    close: () =>
      new Promise((resolve) => {
        server.closeAllConnections();
        server.close(() => resolve());
      }),
  };
}
