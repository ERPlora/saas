// The sign-up of a business:
// name, country and an optional business type, the address the name proposes as it is typed
// (`hubs.address.propose`), and `hubs.business.create`. Shared by the launcher, the empty Businesses
// and the «Create business» dialog: in the dialog the dialog's own button submits (`submit()`).
import { afterEach, describe, expect, it, vi } from 'vitest';
import { h, ref } from 'vue';

vi.mock('@erplora/ui/shell', async (original) => (await import('../__tests__/module-mocks')).shellWithToastSpies(original));

import { toastSuccess } from '@erplora/ui/shell';

import { choose, typeInto } from '../../../accounts/frontend/__tests__/mount-panel';
import { apiError, type ApiCall, describeCall, flush, ionProps, mountHubs, optionValue } from '../__tests__/mount-hubs';
import BusinessCreateForm from './BusinessCreateForm.vue';

const TYPES = {
  business_types: [
    { code: 'bakery', name: 'Bakery and pastry', description: '', icon: '', color: '', sector: null, vertical: 'bakery', updated_at: '' },
    { code: 'salon', name: 'Hair salon', description: '', icon: '', color: '', sector: null, vertical: '', updated_at: '' },
  ],
};

const DETAIL = { id: 'h1', name: 'Pastelería Dulce', host: 'pasteleria-dulce.localhost:8000', status: 'preparing' };

type Handler = (call: ReturnType<typeof describeCall>) => Response | undefined;

/** Answers the catalogue and the address; anything else goes to `extra`. */
function server(extra: Handler = () => undefined) {
  return (call: ApiCall): Response => {
    const c = describeCall(call);
    const answer = extra(c);
    if (answer) return answer;
    if (c.path === '/api/catalog/business-types') return Response.json(TYPES);
    if (c.path === '/api/hubs/address') return Response.json({ slug: 'pasteleria-dulce', host: 'pasteleria-dulce.localhost:8000' });
    return Response.json({});
  };
}

afterEach(() => {
  vi.mocked(toastSuccess).mockClear();
  document.body.innerHTML = '';
});

async function setup(options: { props?: Record<string, unknown>; api?: Handler; locale?: 'en' | 'es' } = {}) {
  const created = vi.fn();
  const pending = ref(false);
  const form = ref<InstanceType<typeof BusinessCreateForm>>();
  const Host = {
    render: () =>
      h(BusinessCreateForm, {
        ref: form,
        ...options.props,
        onCreated: created,
        'onUpdate:pending': (value: boolean) => (pending.value = value),
      }),
  };
  const m = await mountHubs(Host, { api: server(options.api), locale: options.locale });
  await flush();
  const get = (id: string) => m.wrapper.get(`[data-testid="${id}"]`);
  const type = (id: string, value: string) => typeInto(get(id).element, value);
  const pick = (id: string, value: string) => choose(get(id).element, { value });
  /** The labels of the type's open list (Stencil's slot patch hides an ion-label's `textContent`: its markup is read). */
  const typeOptions = () =>
    m.wrapper.findAll('[data-stub="ion-popover"] [role="option"] ion-label').map((l) => l.element.innerHTML.replace(/<!--[\s\S]*?-->/g, '').trim());
  /** Opens the type's list, as a tap on the field does, and reads it. */
  async function openTypes() {
    await get('create-type').trigger('click');
    await flush();
    return typeOptions();
  }
  /** Opens the type's list and taps the option of `code` (`''`: «I don't know yet»). */
  async function chooseType(code: string) {
    await openTypes();
    await get(`create-type-option-${code}`).trigger('click');
    await flush();
  }
  return { ...m, created, pending, form, get, type, pick, typeOptions, openTypes, chooseType };
}

const props = ionProps;

describe('BusinessCreateForm: the fields', () => {
  // flow: HUBS-F01: the country comes suggested by the browser's languages.
  it("picks the country the browser's languages suggest", async () => {
    vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['fr-BE', 'fr']);
    try {
      const s = await setup();
      expect((s.get('create-country').element as HTMLElement & { value?: string }).value).toBe('BE');
    } finally {
      vi.restoreAllMocks();
    }
  });

  it('asks the name, the country (Spain first picked) and an optional type, as outlined md fields', async () => {
    const s = await setup();
    const name = s.get('create-name');
    expect(name.element.tagName).toBe('ION-INPUT');
    expect(props(name, 'mode', 'fill', 'labelPlacement', 'autocomplete', 'label', 'required')).toEqual({
      mode: 'md',
      fill: 'outline',
      labelPlacement: 'floating',
      autocomplete: 'organization',
      label: 'Business name',
      required: true,
    });
    const country = s.get('create-country');
    expect(country.element.tagName).toBe('ION-SELECT');
    expect(props(country, 'mode', 'fill', 'interface', 'label')).toEqual({ mode: 'md', fill: 'outline', interface: 'popover', label: 'Country' });
    expect((country.element as HTMLElement & { value?: string }).value).toBe('ES');
    expect(country.findAll('ion-select-option')).toHaveLength(27);
    const type = s.get('create-type');
    expect(type.element.tagName).toBe('ION-INPUT');
    expect(props(type, 'mode', 'fill', 'labelPlacement', 'label', 'placeholder', 'name')).toEqual({
      mode: 'md',
      fill: 'outline',
      labelPlacement: 'floating',
      label: 'Business type (optional)',
      placeholder: 'Type to search',
      name: 'business_type',
    });
    expect(await s.openTypes()).toEqual(["I don't know yet", 'Bakery and pastry', 'Hair salon']);
    expect(s.get('create-type-hint').text()).toBe("We'll suggest a template on your business's Home; the type helps us choose it. You can leave it blank.");
  });

  // A business is born with every app off: the type only orders the templates its Home proposes.
  it.each([
    ['en', "We'll suggest a template on your business's Home; the type helps us choose it. You can leave it blank."],
    ['es', 'Te propondremos una plantilla en el Inicio de tu negocio; el tipo nos ayuda a elegirla. Puedes dejarlo en blanco.'],
  ] as const)('in %s, the type promises a template proposed on the Home, never modules installed', async (locale, hint) => {
    const s = await setup({ locale });
    expect(s.get('create-type-hint').text()).toBe(hint);
  });

  // Seventy types are too many to scroll through: written in, the list keeps only the types that match.
  it("starts with no type chosen, its list leading with \"I don't know yet\" and filtered by what is typed", async () => {
    const s = await setup();
    expect(props(s.get('create-type'), 'value')).toEqual({ value: '' });
    expect(await s.openTypes()).toEqual(["I don't know yet", 'Bakery and pastry', 'Hair salon']);
    await s.type('create-type', 'hair');
    expect(s.typeOptions()).toEqual(['Hair salon']);
  });

  it('keeps the order the server gives, by name in the person’s language', async () => {
    const reversed = { business_types: [...TYPES.business_types].reverse() };
    const s = await setup({ api: (c) => (c.path === '/api/catalog/business-types' ? Response.json(reversed) : undefined) });
    expect(await s.openTypes()).toEqual(["I don't know yet", 'Hair salon', 'Bakery and pastry']);
  });

  it('has no native select: only Ionic controls', async () => {
    const s = await setup();
    expect(s.wrapper.find('select').exists()).toBe(false);
    for (const input of s.wrapper.findAll('input:not([type="hidden"])')) {
      expect(input.element.closest('ion-input, ion-select')).not.toBeNull();
    }
  });

  it('keeps the form usable without the type catalogue, and says why it is missing', async () => {
    const s = await setup({ api: (c) => (c.path === '/api/catalog/business-types' ? apiError(503, 'unavailable', 'down') : undefined) });
    expect(await s.openTypes()).toEqual(["I don't know yet"]);
    expect(s.get('create-type-hint').text()).toBe('The business types could not be loaded right now. You can create the business without one.');
  });

  it('speaks Spanish, countries included', async () => {
    const s = await setup({ locale: 'es' });
    expect(props(s.get('create-name'), 'label')).toEqual({ label: 'Nombre del negocio' });
    expect(s.get('create-country').findAll('ion-select-option').find((o) => optionValue(o) === 'ES')?.text()).toBe('España');
    expect(s.get('create-submit').text()).toBe('Crear mi negocio');
    expect(props(s.get('create-type'), 'label', 'placeholder')).toEqual({ label: 'Tipo de negocio (opcional)', placeholder: 'Escribe para buscar' });
    expect((await s.openTypes())[0]).toBe('Todavía no lo sé');
  });
});

describe('BusinessCreateForm: the address it proposes', () => {
  it('asks for a free address 300 ms after the name stops changing, and shows it', async () => {
    const s = await setup();
    await s.type('create-name', 'Pastelería');
    await s.type('create-name', 'Pastelería Dulce');
    expect(s.get('create-address').text()).toBe('Finding a free address…');
    await s.clock.advance(300);
    await flush();
    const asked = s.calls().filter((c) => c.path === '/api/hubs/address');
    expect(asked.map((c) => c.query)).toEqual([{ name: 'Pastelería Dulce' }]);
    expect(s.get('create-address').text()).toBe('Your address will be pasteleria-dulce.localhost:8000');
  });

  // On a phone the proposed address once broke at the hyphen («pasteleria- / dulce.…»), as if it were two
  // addresses. Like the launcher's (HostName), it may break only after a dot, and it is one box: when it does
  // not fit after «Your address will be» it moves whole to the next line instead of leaving its first part behind.
  it('paints the address whole, breaking only after a dot and never at a hyphen', async () => {
    const s = await setup();
    await s.type('create-name', 'Pastelería Dulce');
    await s.clock.advance(300);
    await flush();
    const host = s.get('create-address').get('.host-name');
    expect(host.findAll('.host-name__part').map((part) => part.text())).toEqual(['pasteleria-dulce.', 'localhost:8000']);
    expect(host.findAll('wbr')).toHaveLength(1);
    expect(host.classes()).toEqual(expect.arrayContaining(['mono', 'ion-display-inline-block']));
  });

  it('shows no address without a name, nor when it could not be asked', async () => {
    const s = await setup({ api: (c) => (c.path === '/api/hubs/address' ? apiError(500, 'server_error', 'boom') : undefined) });
    expect(s.wrapper.find('[data-testid="create-address"]').exists()).toBe(false);
    await s.type('create-name', 'Bar');
    await s.clock.advance(300);
    await flush();
    expect(s.wrapper.find('[data-testid="create-address"]').exists()).toBe(false);
  });
});

describe('BusinessCreateForm: creating', () => {
  it('without a name says so on the field and asks nothing', async () => {
    const s = await setup();
    await s.get('create-submit').trigger('click');
    await flush();
    const name = s.get('create-name');
    expect(props(name, 'errorText')).toEqual({ errorText: 'Write the name of your business.' });
    expect(name.classes()).toEqual(expect.arrayContaining(['ion-invalid', 'ion-touched']));
    expect(s.calls().filter((c) => c.path === '/api/hubs/businesses')).toEqual([]);
  });

  it('creates the business with the name, the country and the type, says so and hands the business over', async () => {
    const s = await setup({ api: (c) => (c.path === '/api/hubs/businesses' ? Response.json(DETAIL, { status: 201 }) : undefined) });
    await s.type('create-name', '  Pastelería Dulce ');
    await s.pick('create-country', 'PT');
    await s.chooseType('bakery');
    expect(props(s.get('create-type'), 'value')).toEqual({ value: 'Bakery and pastry' });
    await s.get('create-submit').trigger('click');
    await flush();
    const create = s.calls().find((c) => c.path === '/api/hubs/businesses');
    expect(create).toMatchObject({ method: 'POST', body: { name: 'Pastelería Dulce', country: 'PT', business_type: 'bakery' } });
    expect(s.created).toHaveBeenCalledWith(DETAIL, { typeName: 'Bakery and pastry' });
    expect(toastSuccess).toHaveBeenCalledWith('Business created: Pastelería Dulce');
  });

  it.each<[string, string[]]>([
    ['the person does not know it', []],
    ["the person goes back to \"I don't know yet\"", ['bakery', '']],
  ])('sends no type when %s', async (_when, picks) => {
    const s = await setup({ api: (c) => (c.path === '/api/hubs/businesses' ? Response.json(DETAIL, { status: 201 }) : undefined) });
    await s.type('create-name', 'Bar');
    for (const code of picks) await s.chooseType(code);
    await s.get('create-submit').trigger('click');
    await flush();
    expect(s.calls().find((c) => c.path === '/api/hubs/businesses')?.body).toEqual({ name: 'Bar', country: 'ES', business_type: null });
    expect(s.created).toHaveBeenCalledWith(DETAIL, { typeName: null });
  });

  it('sends no type once the chosen one is cleared', async () => {
    const s = await setup({ api: (c) => (c.path === '/api/hubs/businesses' ? Response.json(DETAIL, { status: 201 }) : undefined) });
    await s.type('create-name', 'Bar');
    await s.chooseType('salon');
    await s.get('create-type-clear').trigger('click');
    await flush();
    expect(props(s.get('create-type'), 'value')).toEqual({ value: '' });
    await s.get('create-submit').trigger('click');
    await flush();
    expect(s.calls().find((c) => c.path === '/api/hubs/businesses')?.body).toEqual({ name: 'Bar', country: 'ES', business_type: null });
  });

  it('is busy while it creates: the button spins and is disabled, and the parent is told', async () => {
    let answer!: (r: Response) => void;
    const s = await setup({
      api: (c) => (c.path === '/api/hubs/businesses' ? (new Promise<Response>((r) => (answer = r)) as unknown as Response) : undefined),
    });
    await s.type('create-name', 'Bar');
    await s.get('create-submit').trigger('click');
    await flush();
    expect(s.pending.value).toBe(true);
    expect(props(s.get('create-submit'), 'disabled')).toEqual({ disabled: true });
    expect(s.get('create-submit').find('ion-spinner').exists()).toBe(true);
    answer(Response.json(DETAIL, { status: 201 }));
    await flush();
    expect(s.pending.value).toBe(false);
  });

  // flow: HUBS-F01 «Si falla»: two presses in a row create one business (Enter twice, or the dialog's button).
  it('a second submit while the first is on its way sends nothing more', async () => {
    let answer!: (r: Response) => void;
    const s = await setup({
      api: (c) => (c.path === '/api/hubs/businesses' ? (new Promise<Response>((r) => (answer = r)) as unknown as Response) : undefined),
    });
    await s.type('create-name', 'Bar');
    void s.form.value!.submit();
    void s.form.value!.submit();
    await flush();
    expect(s.calls().filter((c) => c.path === '/api/hubs/businesses')).toHaveLength(1);
    answer(Response.json(DETAIL, { status: 201 }));
    await flush();
    expect(s.created).toHaveBeenCalledTimes(1);
  });

  it('hands the parent the business even when the parent took the form off the screen before the answer', async () => {
    let answer!: (r: Response) => void;
    const created = vi.fn();
    const shown = ref(true);
    const form = ref<InstanceType<typeof BusinessCreateForm>>();
    const Host = { render: () => (shown.value ? h(BusinessCreateForm, { ref: form, onCreated: created }) : null) };
    const m = await mountHubs(Host, {
      api: server((c) => (c.path === '/api/hubs/businesses' ? (new Promise<Response>((r) => (answer = r)) as unknown as Response) : undefined)),
    });
    await flush();
    await typeInto(m.wrapper.get('[data-testid="create-name"]').element, 'Bar');
    void form.value!.submit();
    await flush();
    shown.value = false;
    await flush();
    answer(Response.json(DETAIL, { status: 201 }));
    await flush();
    expect(created).toHaveBeenCalledWith(DETAIL, { typeName: null });
  });

  it("puts the server's field errors on their fields", async () => {
    const s = await setup({
      api: (c) =>
        c.path === '/api/hubs/businesses'
          ? apiError(422, 'invalid_payload', 'Invalid payload', {
              country: 'Choose one of the countries ERPlora serves.',
              business_type: 'Choose one of the business types.',
            })
          : undefined,
    });
    await s.type('create-name', 'Bar');
    await s.get('create-submit').trigger('click');
    await flush();
    expect(props(s.get('create-country'), 'errorText')).toEqual({ errorText: 'Choose one of the countries ERPlora serves.' });
    expect(s.get('create-country').classes()).toContain('ion-invalid');
    expect(props(s.get('create-type'), 'errorText')).toEqual({ errorText: 'Choose one of the business types.' });
    expect(s.get('create-type').classes()).toContain('ion-invalid');
    expect(s.created).not.toHaveBeenCalled();
  });

  it("says any other refusal above the button (one free business per account)", async () => {
    const s = await setup({
      api: (c) =>
        c.path === '/api/hubs/businesses'
          ? apiError(409, 'hubs.free_hub_limit', 'You already have a free business. Change its plan to create another one.')
          : undefined,
    });
    await s.type('create-name', 'Bar');
    await s.get('create-submit').trigger('click');
    await flush();
    expect(s.get('create-error').text()).toContain('You already have a free business. Change its plan to create another one.');
  });

  it('a lost connection is said in the person’s language', async () => {
    const s = await setup({ api: (c) => (c.path === '/api/hubs/businesses' ? (Promise.reject(new TypeError('Failed to fetch')) as never) : undefined) });
    await s.type('create-name', 'Bar');
    await s.get('create-submit').trigger('click');
    await flush();
    expect(s.get('create-error').text()).toContain('We could not reach ERPlora. Check your connection and try again.');
  });

  it('without its own button (inside a dialog) is submitted by the parent', async () => {
    const s = await setup({
      props: { submitButton: false },
      api: (c) => (c.path === '/api/hubs/businesses' ? Response.json(DETAIL, { status: 201 }) : undefined),
    });
    expect(s.wrapper.find('[data-testid="create-submit"]').exists()).toBe(false);
    await s.type('create-name', 'Bar');
    await s.form.value!.submit();
    await flush();
    expect(s.created).toHaveBeenCalledOnce();
  });
});
