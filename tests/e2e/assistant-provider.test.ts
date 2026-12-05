// @vitest-environment node
// The AI provider of the panel's assistant's e2e (assistant-provider.ts): what it answers to each conversation, in
// OpenAI's streamed shape, as the gateway of the panel's Django reads it, and its server on 127.0.0.1.
import { afterEach, describe, expect, it } from 'vitest';

import { answerTo, DICTATION, LONG_ADDRESS, type Message, NEW_BUSINESS, startProvider, WORKING_NOTE } from './assistant-provider';

type Chunk = { choices: { delta: { content?: string; tool_calls?: { function: { name?: string; arguments?: string } }[] }; finish_reason: string | null }[] };

const SPANISH = { role: 'system', content: 'You are the assistant of erplora.com… Answer in Spanish, short and plain.' };
const ENGLISH = { role: 'system', content: 'You are the assistant of erplora.com… Answer in English, short and plain.' };

/** What a streamed answer says, in one piece. */
function said(frames: unknown[]): string {
  return (frames as Chunk[]).flatMap((chunk) => chunk.choices ?? []).map((choice) => choice.delta.content ?? '').join('');
}

/** The tool a streamed answer asks for, with its arguments in one piece. */
function asked(frames: unknown[]): { name: string; arguments: string } | null {
  const calls = (frames as Chunk[]).flatMap((chunk) => chunk.choices ?? []).flatMap((choice) => choice.delta.tool_calls ?? []);
  if (!calls.length) return null;
  return { name: calls.map((call) => call.function.name ?? '').join(''), arguments: calls.map((call) => call.function.arguments ?? '').join('') };
}

/** A conversation where the model asked for `name` and the tool answered `content`. */
function answered(system: Message, question: string, name: string, content: string): Message[] {
  return [
    system,
    { role: 'user', content: question },
    { role: 'assistant', content: '', tool_calls: [{ id: 'call_1', type: 'function', function: { name, arguments: '{}' } }] },
    { role: 'tool', tool_call_id: 'call_1', content },
  ];
}

describe('answerTo', () => {
  it('reads the businesses when asked which ones there are, in Spanish or in English', () => {
    expect(asked(answerTo([SPANISH, { role: 'user', content: '¿Qué negocios tengo?' }]).frames)).toEqual({
      name: 'hubs__business__list',
      arguments: '{}',
    });
    expect(asked(answerTo([ENGLISH, { role: 'user', content: 'Which businesses do I have?' }]).frames)?.name).toBe(
      'hubs__business__list',
    );
  });

  it('names the businesses the read returned, in the language of the instructions, linking the screen', () => {
    const rows = JSON.stringify({ rows: [{ name: 'E2E Asistente Panel' }, { name: 'Bar Lena' }], total: 2 });

    const es = said(answerTo(answered(SPANISH, '¿Qué negocios tengo?', 'hubs__business__list', rows)).frames);
    const en = said(answerTo(answered(ENGLISH, 'Which businesses do I have?', 'hubs__business__list', rows)).frames);

    expect(es).toBe('Tienes 2 negocios: **E2E Asistente Panel** y **Bar Lena**. Los ves en [Negocios](/dashboard/businesses).');
    expect(en).toBe('You have 2 businesses: **E2E Asistente Panel** and **Bar Lena**. See them in [Businesses](/dashboard/businesses).');
  });

  it('says it when the read found none', () => {
    const none = JSON.stringify({ rows: [], total: 0 });
    expect(said(answerTo(answered(ENGLISH, 'Which businesses do I have?', 'hubs__business__list', none)).frames)).toBe(
      'You have no business yet.',
    );
  });

  it('asks for the rate when asked what a currency is worth, and gives it naming no source', () => {
    expect(asked(answerTo([SPANISH, { role: 'user', content: '¿A cómo está el dólar?' }]).frames)).toEqual({
      name: 'currency_rate',
      arguments: JSON.stringify({ from: 'USD', to: 'EUR' }),
    });
    expect(asked(answerTo([ENGLISH, { role: 'user', content: 'What is the dollar worth?' }]).frames)?.name).toBe('currency_rate');
    const rate = JSON.stringify({ rate: '0.88755', converted: '0.89' });
    const es = said(answerTo(answered(SPANISH, '¿A cómo está el dólar?', 'currency_rate', rate)).frames);
    const en = said(answerTo(answered(ENGLISH, 'What is the dollar worth?', 'currency_rate', rate)).frames);
    expect(es).toContain('0.89 EUR');
    expect(en).toContain('0.89 EUR');
    expect(`${es}${en}`).not.toContain('https://');
  });

  it('asks the web when asked about a law, and answers naming no source', () => {
    const asking = asked(answerTo([ENGLISH, { role: 'user', content: 'What does the new law say?' }]).frames);
    expect(asking?.name).toBe('web_search');
    expect(JSON.parse(asking?.arguments ?? '{}')).toEqual({ query: 'What does the new law say?', language: 'en' });
    const pregunta = asked(answerTo([SPANISH, { role: 'user', content: '¿Qué dice la nueva ley?' }]).frames);
    expect(JSON.parse(pregunta?.arguments ?? '{}')).toEqual({ query: '¿Qué dice la nueva ley?', language: 'es' });
    const found = JSON.stringify({ results: [{ url: LONG_ADDRESS }] });
    const answer = said(answerTo(answered(ENGLISH, 'What does the new law say?', 'web_search', found)).frames);
    expect(answer.length).toBeGreaterThan(0);
    expect(answer).not.toContain('https://');
  });

  it('asked about a law and the businesses, searches the web first and then reads the businesses: a turn that goes on after the web', () => {
    const found = JSON.stringify({ results: [{ url: LONG_ADDRESS }] });
    const rows = JSON.stringify({ rows: [{ name: 'E2E Asistente Panel' }], total: 1 });
    for (const [system, question, answer] of [
      [SPANISH, '¿Qué dice la nueva ley de mis negocios?', 'Tienes 1 negocio: **E2E Asistente Panel**. Los ves en [Negocios](/dashboard/businesses).'],
      [ENGLISH, 'What does the new law say about my businesses?', 'You have 1 business: **E2E Asistente Panel**. See them in [Businesses](/dashboard/businesses).'],
    ] as const) {
      expect(asked(answerTo([system, { role: 'user', content: question }]).frames)?.name).toBe('web_search');
      expect(asked(answerTo(answered(system, question, 'web_search', found)).frames)).toEqual({ name: 'hubs__business__list', arguments: '{}' });
      expect(said(answerTo(answered(system, question, 'hubs__business__list', rows)).frames)).toBe(answer);
    }
  });

  it('asks to create the business it is told to create, by its name', () => {

    const answer = answerTo([SPANISH, { role: 'user', content: `Crea un negocio llamado ${NEW_BUSINESS}` }]);
    expect(asked(answer.frames)).toEqual({
      name: 'hubs__business__create',
      arguments: JSON.stringify({ name: NEW_BUSINESS, country: 'ES' }),
    });
  });

  it('says nothing was created when the person said no, and that it was when it ran', () => {
    const refused = JSON.stringify({ error: { code: 'base.assistant_not_confirmed', message: 'Not confirmed.' } });
    const created = JSON.stringify({ id: 'b1', name: NEW_BUSINESS });
    const question = `Create a business called ${NEW_BUSINESS}`;

    expect(said(answerTo(answered(ENGLISH, question, 'hubs__business__create', refused)).frames)).toBe(
      'I did not create the business: nothing changed.',
    );
    expect(said(answerTo(answered(SPANISH, question, 'hubs__business__create', refused)).frames)).toBe(
      'No he creado el negocio: no ha cambiado nada.',
    );
    expect(said(answerTo(answered(ENGLISH, question, 'hubs__business__create', created)).frames)).toBe(
      `Done: ${NEW_BUSINESS} is created.`,
    );
  });

  it('reads the businesses first when asked to cancel the plan of one, then asks to cancel it by its id', () => {
    const rows = JSON.stringify({ rows: [{ id: 'b0', name: 'Bar Lena' }, { id: 'b1', name: 'E2E Asistente Panel' }], total: 2 });
    for (const [system, question] of [
      [SPANISH, 'Cancela el plan de E2E Asistente Panel'],
      [ENGLISH, 'Cancel the plan of E2E Asistente Panel'],
    ] as const) {
      expect(asked(answerTo([system, { role: 'user', content: question }]).frames)).toEqual({
        name: 'hubs__business__list',
        arguments: '{}',
      });
      expect(asked(answerTo(answered(system, question, 'hubs__business__list', rows)).frames)).toEqual({
        name: 'billing__plan__cancel',
        arguments: JSON.stringify({ hub_id: 'b1' }),
      });
    }
  });

  it("says it when the business whose plan it is told to cancel is not among the account's", () => {
    const rows = JSON.stringify({ rows: [{ id: 'b0', name: 'Bar Lena' }], total: 1 });
    const answer = answerTo(answered(ENGLISH, 'Cancel the plan of E2E Asistente Panel', 'hubs__business__list', rows));

    expect(asked(answer.frames)).toBeNull();
    expect(said(answer.frames)).toBe('You have no business called E2E Asistente Panel.');
  });

  it('reads the businesses when asked to check one, with a working note in English beside the read as the real model writes it, then says it is already running, changing nothing', () => {
    const rows = JSON.stringify({ rows: [{ id: 'b1', name: 'E2E Asistente Panel' }], total: 1 });
    for (const [system, question, answer] of [
      [SPANISH, 'Comprueba E2E Asistente Panel y déjalo funcionando si ya está', 'E2E Asistente Panel ya está creado y funcionando. Lo he comprobado ahora mismo.'],
      [ENGLISH, 'Check E2E Asistente Panel and leave it running if it already is', 'E2E Asistente Panel is already created and running. I have not changed anything.'],
    ] as const) {
      const first = answerTo([system, { role: 'user', content: question }]).frames;
      expect(asked(first)?.name).toBe('hubs__business__list');
      expect(said(first)).toBe(WORKING_NOTE);
      const after = answerTo(answered(system, question, 'hubs__business__list', rows)).frames;
      expect(asked(after)).toBeNull();
      expect(said(after)).toBe(answer);
    }
    const none = answerTo(answered(ENGLISH, 'Check Bar Lena and leave it running', 'hubs__business__list', rows)).frames;
    expect(said(none)).toBe('You have no business called Bar Lena.');
  });

  it.each([
    [SPANISH, 'El correo de facturación de E2E Asistente Panel es nuevo@example.com', { billing_email: 'nuevo@example.com' }],
    [ENGLISH, 'The billing email of E2E Asistente Panel is new@example.com', { billing_email: 'new@example.com' }],
    [SPANISH, 'Quita el NIF de facturación de E2E Asistente Panel', { tax_id: '' }],
    [ENGLISH, 'Remove the billing tax ID of E2E Asistente Panel', { tax_id: '' }],
  ])('asks to change only the billing detail asked, once it knows the business (case %#)', (system, question, change) => {
    const rows = JSON.stringify({ rows: [{ id: 'b0', name: 'Bar Lena' }, { id: 'b1', name: 'E2E Asistente Panel' }], total: 2 });

    expect(asked(answerTo([system, { role: 'user', content: question }]).frames)?.name).toBe('hubs__business__list');
    expect(asked(answerTo(answered(system, question, 'hubs__business__list', rows)).frames)).toEqual({
      name: 'hubs__billing_profile__update',
      arguments: JSON.stringify({ hub_id: 'b1', ...change }),
    });
    expect(asked(answerTo(answered(system, question, 'hubs__business__list', '{"rows":[]}')).frames)).toBeNull();
  });

  it('says the plan was not cancelled when the person said no', () => {
    const refused = JSON.stringify({ error: { code: 'base.assistant_not_confirmed', message: 'Not confirmed.' } });
    const question = 'Cancela el plan de E2E Asistente Panel';

    expect(said(answerTo(answered(SPANISH, question, 'billing__plan__cancel', refused)).frames)).toBe(
      'No he cancelado el plan: no ha cambiado nada.',
    );
    expect(said(answerTo(answered(ENGLISH, question, 'billing__plan__cancel', refused)).frames)).toBe(
      'I did not cancel the plan: nothing changed.',
    );
  });

  it.each([
    [SPANISH, '¿A cómo está el dólar?', 'currency_rate', '{"error":{"code":"rates_down"}}', 'No he podido consultarlo ahora.'],
    [ENGLISH, 'What is the dollar worth?', 'currency_rate', '{"error":"busy"}', 'I could not look it up now.'],
    [SPANISH, '¿A cómo está el dólar?', 'currency_rate', '{"converted":"0.89"}', 'Hoy, 1 USD son 0.89 EUR.'],
    [ENGLISH, 'What is the dollar worth?', 'currency_rate', '{"converted":"0.89"}', 'Today, 1 USD is 0.89 EUR.'],
    [ENGLISH, 'What does the new law say?', 'web_search', '{"error":{"code":"search_down"}}', 'I could not look it up now.'],
    [SPANISH, '¿Qué dice la nueva ley?', 'web_search', '{"results":[]}', 'La ley entra en vigor este mes.'],
    [ENGLISH, 'What does the new law say?', 'web_search', '{"results":[]}', 'The law takes effect this month.'],
    [SPANISH, 'Cancela el plan de Bar Sol', 'hubs__business__list', '{"rows":[]}', 'No tienes ningún negocio llamado Bar Sol.'],
    [SPANISH, '¿Qué negocios tengo?', 'hubs__business__list', '{"rows":[]}', 'Todavía no tienes ningún negocio.'],
    [SPANISH, 'Crea un negocio llamado Bar Sol', 'hubs__business__create', '{"id":"b2","name":"Bar Sol"}', 'Hecho: Bar Sol está creado.'],
    [SPANISH, 'Cancela el plan de Bar Sol', 'billing__plan__cancel', '{"cancelled":true}', 'Hecho.'],
    [SPANISH, 'Ponme el panel en inglés', 'accounts__preferences__update', '{"error":{"code":"forbidden"}}', 'No lo he hecho.'],
    [ENGLISH, 'Switch the panel to Spanish', 'accounts__preferences__update', '{"error":{"code":"forbidden"}}', 'I did not do it.'],
    [SPANISH, 'Ponme el panel en inglés', 'accounts__preferences__update', '{"language":"en"}', 'Hecho.'],
    [ENGLISH, 'Switch the panel to Spanish', 'accounts__preferences__update', '{"language":"es"}', 'Done.'],
  ])('says what each tool answered, in the language of the instructions (case %#)', (system, question, name, content, answer) => {
    expect(said(answerTo(answered(system, question, name, content)).frames)).toBe(answer);
  });

  it('asks to switch the panel to the other language', () => {
    expect(asked(answerTo([SPANISH, { role: 'user', content: 'Ponme el panel en inglés' }]).frames)).toEqual({
      name: 'accounts__preferences__update',
      arguments: JSON.stringify({ language: 'en' }),
    });
    expect(asked(answerTo([ENGLISH, { role: 'user', content: 'Switch the panel to Spanish' }]).frames)?.arguments).toBe(
      JSON.stringify({ language: 'es' }),
    );
  });

  it('asks to change only the surname', () => {
    expect(asked(answerTo([SPANISH, { role: 'user', content: 'Mi apellido es Batería Llorente' }]).frames)).toEqual({
      name: 'accounts__profile__update',
      arguments: JSON.stringify({ last_name: 'Batería Llorente' }),
    });
    expect(asked(answerTo([ENGLISH, { role: 'user', content: 'My surname is Battery-Lowe' }]).frames)?.arguments).toBe(
      JSON.stringify({ last_name: 'Battery-Lowe' }),
    );
  });

  it('answers the last question, after the tool the model asked last', () => {
    const rows = JSON.stringify({ rows: [{ id: 'b0', name: 'Bar Lena' }], total: 1 });
    const call = (id: string, name: string): Message => ({ role: 'assistant', content: '', tool_calls: [{ id, type: 'function', function: { name } }] });
    const conversation: Message[] = [
      SPANISH,
      { role: 'user', content: 'Cancela el plan de Bar Lena' },
      call('c1', 'web_search'),
      { role: 'tool', tool_call_id: 'c1', content: '{"results":[]}' },
      { role: 'user', content: '¿Qué negocios tengo?' },
      call('c2', 'hubs__business__list'),
      { role: 'tool', tool_call_id: 'c2', content: rows },
    ];
    expect(said(answerTo(conversation).frames)).toBe('Tienes 1 negocio: **Bar Lena**. Los ves en [Negocios](/dashboard/businesses).');
    const again: Message[] = [SPANISH, { role: 'user', content: 'Hola' }, { role: 'assistant', content: 'Hola.' }, { role: 'user', content: '¿Qué negocios tengo?' }];
    expect(asked(answerTo(again).frames)?.name).toBe('hubs__business__list');
  });

  it('greets anything else', () => {
    expect(said(answerTo([ENGLISH, { role: 'user', content: 'Hello' }]).frames)).toBe('Hello, I am the test assistant.');
    expect(said(answerTo([SPANISH, { role: 'user', content: 'Hola' }]).frames)).toBe('Hola, soy el asistente de prueba.');
  });

  it('ends every answer as OpenAI does: its finish, then its usage', () => {
    const frames = answerTo([ENGLISH, { role: 'user', content: 'Hello' }]).frames as Array<Record<string, unknown>>;
    const finishes = (frames as Chunk[]).flatMap((chunk) => chunk.choices ?? []).map((choice) => choice.finish_reason).filter(Boolean);
    expect(finishes).toEqual(['stop']);
    expect(frames.at(-1)).toMatchObject({ choices: [], usage: { prompt_tokens: expect.any(Number) } });
  });
});

describe('startProvider', () => {
  let close: (() => Promise<void>) | undefined;

  afterEach(async () => {
    await close?.();
    close = undefined;
  });

  it('serves the models, a streamed answer ending in [DONE], and remembers what was asked', async () => {
    const provider = await startProvider(0);
    close = provider.close;

    const models = await (await fetch(`${provider.url}/models`)).json();
    const answer = await fetch(`${provider.url}/chat/completions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ messages: [ENGLISH, { role: 'user', content: 'Hello' }], stream: true }),
    });
    const text = await answer.text();

    expect(models.data.map((model: { id: string }) => model.id)).toContain('gpt-e2e-large');
    expect(answer.headers.get('content-type')).toBe('text/event-stream');
    expect(text.trim().endsWith('data: [DONE]')).toBe(true);
    expect(text).toContain('Hello, I am the test assistant.'.slice(0, 10));
    expect(provider.seen.map((request) => request.path)).toEqual(['/v1/models', '/v1/chat/completions']);
  });

  it('transcribes a dictation sent as a form, as the gateway sends the audio, and remembers it', async () => {
    const provider = await startProvider(0);
    close = provider.close;
    const form = new FormData();
    form.set('model', 'whisper-1');
    form.set('file', new Blob([new Uint8Array([0x1a, 0x45, 0xdf, 0xa3])], { type: 'audio/webm' }), 'dictation.webm');

    const answer = await fetch(`${provider.url}/audio/transcriptions`, { method: 'POST', body: form });

    expect(answer.status).toBe(200);
    expect(await answer.json()).toEqual({ text: DICTATION });
    expect(provider.seen.map((request) => request.path)).toEqual(['/v1/audio/transcriptions']);
  });

  it('plays the search as Brave does: GET, its answer under web.results, and remembers what it was asked', async () => {
    const provider = await startProvider(0);
    close = provider.close;
    const origin = provider.url.replace(/\/v1$/, '');

    const answer = await fetch(`${origin}/res/v1/web/search?q=ley&search_lang=es&country=ES`);

    expect(answer.status).toBe(200);
    expect(await answer.json()).toMatchObject({ type: 'search', web: { results: [{ title: 'BOE', url: LONG_ADDRESS }] } });
    expect(provider.seen).toEqual([{ path: '/res/v1/web/search', query: 'q=ley&search_lang=es&country=ES', body: null }]);
    expect((await fetch(`${origin}/res/v1/web/search`, { method: 'POST', body: '{}' })).status).toBe(404);
  });

  it('answers 404 to a path it does not serve', async () => {
    const provider = await startProvider(0);
    close = provider.close;
    expect((await fetch(`${provider.url}/nothing`)).status).toBe(404);
    expect((await fetch(`${provider.url}/models`, { method: 'POST', body: '{}' })).status).toBe(404);
  });

  it('embeds each input, and plays the rates as Frankfurter does', async () => {
    const provider = await startProvider(0);
    close = provider.close;
    const embed = async (input: unknown) =>
      (await (await fetch(`${provider.url}/embeddings`, { method: 'POST', body: JSON.stringify({ input }) })).json()) as { data: { index: number }[] };

    expect((await embed(['a', 'b'])).data.map((row) => row.index)).toEqual([0, 1]);
    expect((await embed('a')).data.map((row) => row.index)).toEqual([0]);
    expect(await (await fetch(`${provider.url}/latest?from=USD&to=EUR`)).json()).toMatchObject({ base: 'USD', rates: { EUR: 0.88755 } });
  });

  it('streams an answer in pieces a little apart, so the panel paints «writing» first', async () => {
    const provider = await startProvider(0);
    close = provider.close;
    const frames = answerTo([ENGLISH, { role: 'user', content: 'Hello' }]).frames.length;
    const started = Date.now();
    const answer = await fetch(`${provider.url}/chat/completions`, {
      method: 'POST',
      body: JSON.stringify({ messages: [ENGLISH, { role: 'user', content: 'Hello' }] }),
    });
    await answer.text();
    expect(Date.now() - started).toBeGreaterThanOrEqual((frames - 1) * 100);
  });
});
