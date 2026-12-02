// `frontend/sdk-types` is written by hand from the schemas of the API: this guard reads both and fails when a
// field of a hubs schema the panel uses is missing from its TypeScript twin, the twin carries one the
// server no longer sends, or a field's type differs (pydantic's annotation translated to what its JSON is
// in TypeScript).
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

import { readSdkTypes } from './__tests__/sdk-types-source';

const HERE = dirname(fileURLToPath(import.meta.url));
const HUBS_SCHEMAS = join(HERE, '..', 'hubs', 'schemas');
// One module per entity: the guard reads them all as one source.
const PYTHON = readdirSync(HUBS_SCHEMAS)
  .filter((file) => file.endsWith('.py'))
  .sort()
  .map((file) => readFileSync(join(HUBS_SCHEMAS, file), 'utf8'))
  .join('\n');
// The types of a promo code live in their own file, next to the Store that uses them.
const PROMO_TYPES = ['../billing/frontend/promo-types.d.ts', '../billing/frontend/discount-types.d.ts'];
const TYPES = [readSdkTypes(), ...PROMO_TYPES.map((file) => readFileSync(join(HERE, file), 'utf8'))].join('\n');

const PAGE = ['rows', 'total', 'limit', 'offset'];
const PAGE_IN = ['limit', 'offset'];

/** The fields of a pydantic schema of hubs/schemas/ (or `source`), with what its base class adds (a schema of
 *  `parents` when it is one of them, as `base.AssistantReportIn` is the gateway's `ReportFields`). */
function pythonFields(name: string, source = PYTHON, parents = ''): string[] {
  const match = new RegExp(`^class ${name}\\(([^)]*)\\):\\n((?:(?:    .*)?\\n)*)`, 'm').exec(source);
  if (!match) throw new Error(`the schemas have no class ${name}`);
  const [, base, body] = match;
  const own = [...body.matchAll(/^ {4}(\w+): /gm)].map((m) => m[1]);
  const inherited = base.startsWith('Page[')
    ? PAGE
    : base === 'PageIn'
      ? PAGE_IN
      : parents.includes(`class ${base}(`)
        ? pythonFields(base, parents)
        : [];
  return [...inherited, ...own].sort();
}

/** The fields of an interface of frontend/sdk-types, with what `extends Page<…>`/`PageIn` adds. */
function typeFields(name: string): string[] {
  const match = new RegExp(`^export interface ${name}(?: extends ([\\w<>]+))? \\{\\n([\\s\\S]*?)^\\}`, 'm').exec(TYPES);
  if (!match) throw new Error(`frontend/sdk-types has no interface ${name}`);
  const [, base = '', body] = match;
  const own = [...body.matchAll(/^ {2}(\w+)\??: /gm)].map((m) => m[1]);
  const inherited = base.startsWith('Page<') ? PAGE : base === 'PageIn' ? PAGE_IN : [];
  return [...inherited, ...own].sort();
}

/** `name: annotation` of a pydantic schema (a multi-line `Field(...)` default is cut at `=`), with those of its base
 *  class when it is a schema of `parents`. */
function pythonTypes(name: string, source = PYTHON, parents = ''): Record<string, string> {
  const match = new RegExp(`^class ${name}\\(([^)]*)\\):\\n((?:(?:    .*)?\\n)*)`, 'm').exec(source);
  if (!match) throw new Error(`the schemas have no class ${name}`);
  const own = [...match[2].matchAll(/^ {4}(\w+): (.+?)(?: = .*)?$/gm)].map((m) => [m[1], m[2].trim()] as const);
  const inherited = parents.includes(`class ${match[1]}(`) ? pythonTypes(match[1], parents) : {};
  return { ...inherited, ...Object.fromEntries(own) };
}

/** `name: type` of an interface, with `?` kept on the name's side (`name?`). */
function typeTypes(name: string): Record<string, string> {
  const match = new RegExp(`^export interface ${name}(?: extends [\\w<>]+)? \\{\\n([\\s\\S]*?)^\\}`, 'm').exec(TYPES);
  if (!match) throw new Error(`frontend/sdk-types has no interface ${name}`);
  return Object.fromEntries([...match[1].matchAll(/^ {2}(\w+\??): (.+);$/gm)].map((m) => [m[1], m[2].trim()]));
}

/** What a pydantic annotation is once JSON reaches TypeScript. */
const SCALARS: Record<string, string> = {
  UUID: 'string',
  str: 'string',
  datetime: 'string',
  Decimal: 'string',
  int: 'number',
  bool: 'boolean',
  // The constrained strings of hubs/schemas/common.py.
  Name: 'string',
  Country: 'string',
  Email: 'string',
  LocalPath: 'string',
  TimeZone: 'string',
  // Same values, the TypeScript name.
  Role: 'HubRole',
  // billing/schemas/ and apps/schemas.py (the Store).
  Interval: 'BillingInterval',
  DiscountDuration: 'DiscountDuration',
  DiscountAppliesTo: 'DiscountAppliesTo',
  ModuleSlug: 'string',
  Category: 'string',
  // hubs/schemas/payers.py `BillingProfileIn.billing_postal_code`: a stripped string.
  'Annotated[str, StringConstraints(strip_whitespace=True)]': 'string',
  // billing/schemas/, the Billing section: a day travels as `YYYY-MM-DD`; the literal aliases keep
  // their name in TypeScript.
  date: 'string',
  InvoicePaymentStatus: 'InvoicePaymentStatus',
  InvoiceFiscalStatus: 'InvoiceFiscalStatus',
  InvoiceRectificationType: 'InvoiceRectificationType',
  VatStatus: 'VatStatus',
};

function toTypeScript(annotation: string): string {
  return annotation
    .split('|')
    .map((part) => part.trim())
    .map((part) => {
      if (part === 'None') return 'null';
      const literal = /^Literal\[(.+)\]$/.exec(part);
      if (literal) return literal[1].split(',').map((v) => v.trim().replace(/^"(.*)"$/, "'$1'")).join(' | ');
      const list = /^list\[(.+)\]$/.exec(part);
      if (list) return `${toTypeScript(list[1])}[]`;
      // A JSON object keyed by string (`StoreCatalogOut.sold_intervals`).
      const record = /^dict\[str, (.+)\]$/.exec(part);
      if (record) return `Record<string, ${toTypeScript(record[1])}>`;
      return SCALARS[part] ?? part;
    })
    .join(' | ');
}

const union = (type: string) => type.split('|').map((part) => part.trim()).sort().join(' | ');

/**
 * Fields TypeScript types narrower than the server on purpose: the server sends a plain `str` that
 * only ever holds these values (`Hub.Status`, `open_blocked_reason`).
 */
const NARROWED: Record<string, string> = {
  'BusinessRowOut.status': 'BusinessStatusCode',
  'BusinessRowOut.open_blocked_reason': 'OpenBlockedReason | null',
  'BusinessDetailOut.status': 'BusinessStatusCode',
  // `Country | Literal[""]`, `Email | Literal[""]`: the empty string is a string.
  'BillingProfileIn.billing_country': 'string',
  'BillingProfileIn.billing_email': 'string',
  // `CountryCode | Literal[""]` (billing/schemas/ `VatCheckIn.country`): a string.
  'VatCheckIn.country': 'string',
  // `list[Literal[…]]` of the row's actions: named in TypeScript (checked below against the literal).
  'InvoiceRowOut.actions': 'InvoiceAction[]',
  'SubscriptionRowOut.actions': 'SubscriptionAction[]',
  // `CustomDomain.State` / `CustomDomain.Reason` of hubs/models/custom_domains.py (checked below against the model).
  'CustomDomainOut.state': 'CustomDomainState',
  'CustomDomainOut.reason': 'CustomDomainReason',
};

/** Every schema of hubs the panel reads or sends, by its name on both sides. */
const SCHEMAS = [
  'HubRefOut',
  'PlanRefOut',
  'BusinessTypeOut',
  'PlanOut',
  'BusinessListIn',
  'BusinessRowOut',
  'InvitationOut',
  'OwnershipOfferOut',
  'BusinessListOut',
  'SeatsOut',
  'TransferRefOut',
  'BusinessRowCanOut',
  'BusinessCanOut',
  'BusinessDetailOut',
  'AddressProposeOut',
  'BusinessCreateIn',
  'BusinessUpdateIn',
  'BusinessDeleteIn',
  'BusinessOpenIn',
  'BusinessOpenOut',
  'MemberListIn',
  'MemberRowOut',
  'MemberListOut',
  'MemberInviteIn',
  'MemberRoleIn',
  'OwnershipTransferIn',
  'OwnershipTransferOut',
  'CustomDomainRequestIn',
  'DnsRecordOut',
  'CustomDomainOut',
  'CustomDomainStatusOut',
];

describe('frontend/sdk-types follows hubs/schemas/', () => {
  it.each(SCHEMAS)('%s has the same fields on both sides', (name) => {
    expect(typeFields(name)).toEqual(pythonFields(name));
  });

  it.each(SCHEMAS)('%s types each field as its JSON is', (name) => {
    const python = pythonTypes(name);
    const types = typeTypes(name);
    for (const [field, annotation] of Object.entries(python)) {
      const optional = `${field}?` in types;
      const ts = types[optional ? `${field}?` : field];
      let expected = NARROWED[`${name}.${field}`] ?? toTypeScript(annotation);
      // An input the SPA leaves out (`field?`) is never sent as null: the twin may drop `null`.
      if (optional && !ts.includes('null')) expected = expected.replace(/ \| null|null \| /g, '');
      expect(union(ts), `${name}.${field}: ${annotation}`).toBe(union(expected));
    }
  });

  it('types the actions of a member row as the server names them, in its order', () => {
    expect(/^MemberAction = Literal\[([^\]]+)\]/m.exec(PYTHON)?.[1]).toBe('"change_role", "remove", "resend", "cancel", "transfer"');
    expect(/^export type MemberAction = (.+);$/m.exec(TYPES)?.[1]).toBe("'change_role' | 'remove' | 'resend' | 'cancel' | 'transfer'");
  });
});

/** The Store's schemas, by their file: the same guard as hubs'. */
const STORE_SCHEMAS: Array<[file: string, names: string[]]> = [
  ['hubs/schemas/payers.py', ['BillingProfileGetIn', 'BillingProfileIn', 'BillingProfileOut']],
  ['billing/schemas/checkout.py', ['CheckoutStartIn', 'ChargePreviewOut', 'CheckoutStartOut', 'CheckoutConfirmIn']],
  ['billing/schemas/subscription_changes.py', ['PlanChangeIn', 'ModuleIn', 'SubscriptionModuleOut', 'SubscriptionOut']],
  ['billing/schemas/common.py', ['HubIn']],
  ['billing/schemas/store.py', ['StoreCatalogIn', 'StoreModuleOut', 'StoreSubscriptionOut', 'StoreCatalogOut']],
  ['billing/schemas/promo_codes.py', ['PromoCheckIn', 'PromoCheckOut']],
  ['billing/schemas/discounts.py', ['DiscountAppliesToOut', 'DiscountOut', 'SubscriptionDiscountOut']],
  ['apps/schemas.py', ['AppListIn', 'AppSummaryOut', 'AppListOut', 'AppByIdIn', 'RequiredAppOut', 'AppOut']],
];
const STORE_CASES = STORE_SCHEMAS.flatMap(([file, names]) => names.map((name) => [file, name] as const));

describe('frontend/sdk-types follows billing/schemas/, apps/schemas.py and the payer of hubs (the Store)', () => {
  const sources = new Map(STORE_SCHEMAS.map(([file]) => [file, readFileSync(join(HERE, '..', file), 'utf8')]));

  it.each(STORE_CASES)('%s %s has the same fields on both sides', (file, name) => {
    expect(typeFields(name)).toEqual(pythonFields(name, sources.get(file)));
  });

  it.each(STORE_CASES)('%s %s types each field as its JSON is', (file, name) => {
    const python = pythonTypes(name, sources.get(file));
    const types = typeTypes(name);
    for (const [field, annotation] of Object.entries(python)) {
      const optional = `${field}?` in types;
      const ts = types[optional ? `${field}?` : field];
      let expected = NARROWED[`${name}.${field}`] ?? toTypeScript(annotation);
      if (optional && !ts.includes('null')) expected = expected.replace(/ \| null|null \| /g, '');
      expect(union(ts), `${file} ${name}.${field}: ${annotation}`).toBe(union(expected));
    }
  });

  it('types the billing of a subscription as the server names it', () => {
    expect(/^Interval = Literal\[([^\]]+)\]/m.exec(sources.get('billing/schemas/common.py') ?? '')?.[1]).toBe('"month", "year"');
    expect(/^export type BillingInterval = (.+);$/m.exec(TYPES)?.[1]).toBe("'month' | 'year'");
  });

  it('types how long a discount lasts as the server names it', () => {
    expect(/^DiscountDuration = Literal\[([^\]]+)\]/m.exec(sources.get('billing/schemas/discounts.py') ?? '')?.[1]).toBe('"once", "repeating", "forever"');
    expect(/^export type DiscountDuration = (.+);$/m.exec(TYPES)?.[1]).toBe("'once' | 'repeating' | 'forever'");
  });
});

/** The Billing section's schemas (invoices, subscriptions, payment details), by their file. */
const BILLING_SCHEMAS: Array<[file: string, names: string[]]> = [
  [
    'billing/schemas/invoices.py',
    [
      'InvoiceFilterIn',
      'InvoiceListIn',
      'InvoiceCanOut',
      'InvoiceRectificationOut',
      'InvoiceRowOut',
      'InvoiceListOut',
      'InvoiceByIdIn',
      'InvoiceLineOut',
      'InvoiceRecipientOut',
      'InvoiceRefOut',
      'InvoiceDetailOut',
    ],
  ],
  ['billing/schemas/common.py', ['InvoiceBusinessOut']],
  ['billing/schemas/stripe_pages.py', ['InvoicePayIn', 'InvoicePayOut', 'PortalOpenIn', 'PortalOpenOut']],
  [
    'billing/schemas/subscriptions.py',
    [
      'SubscriptionListIn',
      'SubscriptionPlanOut',
      'SubscriptionModuleRowOut',
      'NextInvoiceOut',
      'SubscriptionCanOut',
      'SubscriptionRowOut',
      'SubscriptionListOut',
    ],
  ],
  ['billing/schemas/payment_methods.py', ['PaymentMethodIn', 'CardOut', 'LastFailureOut', 'PaymentMethodRowOut', 'PaymentMethodOut']],
  ['billing/schemas/tax.py', ['VatCheckIn', 'VatCheckOut']],
  ['billing/schemas/subscription_changes.py', ['ScheduledChangeOut']],
];
const BILLING_CASES = BILLING_SCHEMAS.flatMap(([file, names]) => names.map((name) => [file, name] as const));

describe('frontend/sdk-types follows billing/schemas/ (the Billing section)', () => {
  const sources = new Map(BILLING_SCHEMAS.map(([file]) => [file, readFileSync(join(HERE, '..', file), 'utf8')]));
  // The literal aliases and the row schemas below are each named once across these modules.
  const allSources = [...sources.values()].join('\n');

  it.each(BILLING_CASES)('%s %s has the same fields on both sides', (file, name) => {
    expect(typeFields(name)).toEqual(pythonFields(name, sources.get(file)));
  });

  it.each(BILLING_CASES)('%s %s types each field as its JSON is', (file, name) => {
    const python = pythonTypes(name, sources.get(file));
    const types = typeTypes(name);
    for (const [field, annotation] of Object.entries(python)) {
      const optional = `${field}?` in types;
      const ts = types[optional ? `${field}?` : field];
      let expected = NARROWED[`${name}.${field}`] ?? toTypeScript(annotation);
      if (optional && !ts.includes('null')) expected = expected.replace(/ \| null|null \| /g, '');
      expect(union(ts), `${file} ${name}.${field}: ${annotation}`).toBe(union(expected));
    }
  });

  it.each([
    ['InvoicePaymentStatus', '"open", "paid", "void"', "'open' | 'paid' | 'void'"],
    [
      'InvoiceFiscalStatus',
      '"", "issuing", "issued", "accepted", "accepted_with_errors", "rejected"',
      "'' | 'issuing' | 'issued' | 'accepted' | 'accepted_with_errors' | 'rejected'",
    ],
    ['VatStatus', '"verified", "invalid", "unavailable", "national", "outside_vies"', "'verified' | 'invalid' | 'unavailable' | 'national' | 'outside_vies'"],
    ['InvoiceRectificationType', '"R1", "R2", "R3", "R4"', "'R1' | 'R2' | 'R3' | 'R4'"],
  ])('types %s as the server names its values', (alias, python, typescript) => {
    expect(new RegExp(`^${alias} = Literal\\[([^\\]]+)\\]`, 'm').exec(allSources)?.[1]).toBe(python);
    expect(new RegExp(`^export type ${alias} = (.+);$`, 'm').exec(TYPES)?.[1]).toBe(typescript);
  });

  it.each([
    ['InvoiceRowOut', 'InvoiceAction', '"pay", "pdf"', "'pay' | 'pdf'"],
    [
      'SubscriptionRowOut',
      'SubscriptionAction',
      '"take_over", "change_plan", "keep_plan", "view_invoice", "cancel_plan", "view_invoices"',
      "'take_over' | 'change_plan' | 'keep_plan' | 'view_invoice' | 'cancel_plan' | 'view_invoices'",
    ],
  ])('types the actions of a %s row (%s) as the server names them, in its order', (schema, alias, python, typescript) => {
    const annotation = pythonTypes(schema, allSources).actions;
    expect(annotation).toBe(`list[Literal[${python}]]`);
    expect(new RegExp(`^export type ${alias} = (.+);$`, 'm').exec(TYPES)?.[1]).toBe(typescript);
  });
});

/** The usage of a business: `hubs.usage.get`, `hubs.usage.series` and `usage` of the business's page. */
const USAGE_SCHEMAS = ['StorageUsageOut', 'ActiveUsersOut', 'UsageOut', 'UsageGetIn', 'UsageSeriesIn', 'UsagePointOut', 'UsageSeriesOut'];

describe('frontend/sdk-types follows the usage schemas of hubs/schemas/hub_usage.py', () => {
  it.each(USAGE_SCHEMAS)('%s has the same fields on both sides', (name) => {
    expect(typeFields(name)).toEqual(pythonFields(name));
  });

  it.each(USAGE_SCHEMAS)('%s types each field as its JSON is', (name) => {
    const python = pythonTypes(name);
    const types = typeTypes(name);
    for (const [field, annotation] of Object.entries(python)) {
      const optional = `${field}?` in types;
      const ts = types[optional ? `${field}?` : field];
      let expected = NARROWED[`${name}.${field}`] ?? toTypeScript(annotation);
      if (optional && !ts.includes('null')) expected = expected.replace(/ \| null|null \| /g, '');
      expect(union(ts), `${name}.${field}: ${annotation}`).toBe(union(expected));
    }
  });

  it('the page of a business carries the last day measured, or null', () => {
    expect(typeTypes('BusinessDetailOut').usage).toBe('UsageOut | null');
  });
});

/** The signed authorisation of a business: `fiscal.representation.status`, its card on the business's page. */
const FISCAL_SCHEMAS = ['RepresentationStatusIn', 'RepresentationDocumentsOut', 'RepresentationHistoryOut', 'RepresentationStatusOut'];

describe('frontend/sdk-types follows the schemas of fiscal/schemas.py', () => {
  const source = readFileSync(join(HERE, '..', 'fiscal', 'schemas.py'), 'utf8');

  it.each(FISCAL_SCHEMAS)('%s has the same fields on both sides', (name) => {
    expect(typeFields(name)).toEqual(pythonFields(name, source));
  });

  it.each(FISCAL_SCHEMAS)('%s types each field as its JSON is', (name) => {
    const python = pythonTypes(name, source);
    const types = typeTypes(name);
    for (const [field, annotation] of Object.entries(python)) {
      expect(union(types[field]), `${name}.${field}: ${annotation}`).toBe(union(toTypeScript(annotation)));
    }
  });

  it('names the states of an authorisation as the server does, «none» included', () => {
    const python = /^RepresentationState = (Literal\[[^\]]+\])/m.exec(source)?.[1] ?? '';
    expect(python).toBe('Literal["none", "submitted", "approved", "returned", "revoked"]');
    expect(/^export type RepresentationState = (.+);$/m.exec(TYPES)?.[1]).toBe(toTypeScript(python));
  });

  it('types the operation of the card with its input and output', () => {
    expect(TYPES).toContain(
      "'fiscal.representation.status': { input: RepresentationStatusIn; output: RepresentationStatusOut };",
    );
  });
});

/** The support chat: `support.message.*`, the page «Support». */
const SUPPORT_SCHEMAS = ['FileIn', 'MessageSendIn', 'SupportAttachmentOut', 'SupportMessageOut', 'MessageListIn', 'MessageListOut'];

describe('frontend/sdk-types follows the schemas of support/schemas.py', () => {
  const source = readFileSync(join(HERE, '..', 'support', 'schemas.py'), 'utf8');

  it.each(SUPPORT_SCHEMAS)('%s has the same fields, each typed as its JSON is', (name) => {
    expect(typeFields(name)).toEqual(pythonFields(name, source));
    const types = typeTypes(name);
    for (const [field, annotation] of Object.entries(pythonTypes(name, source))) {
      expect(union(types[field] ?? types[`${field}?`]), `${name}.${field}: ${annotation}`).toBe(union(toTypeScript(annotation)));
    }
  });

  it('types the operations of the chat with their input and output', () => {
    expect(TYPES).toContain("'support.message.list': { input: MessageListIn; output: MessageListOut };");
    expect(TYPES).toContain("'support.message.send': { input: MessageSendIn; output: SupportMessageOut };");
  });
});

describe("frontend/sdk-types follows the panel's assistant schemas of base/schemas.py", () => {
  const source = readFileSync(join(HERE, '..', 'base', 'schemas.py'), 'utf8');
  const gateway = readFileSync(join(HERE, '..', 'assistant', 'schemas.py'), 'utf8');
  const ASSISTANT_SCHEMAS = ['AssistantUsageOut', 'AssistantReportIn', 'AssistantReportOut'];

  it.each(ASSISTANT_SCHEMAS)('%s has the same fields on both sides', (name) => {
    expect(typeFields(name)).toEqual(pythonFields(name, source, gateway));
  });

  it.each(ASSISTANT_SCHEMAS)('%s types each field as its JSON is', (name) => {
    const python = pythonTypes(name, source, gateway);
    const types = typeTypes(name);
    for (const [field, annotation] of Object.entries(python)) {
      const optional = `${field}?` in types;
      expect(union(types[optional ? `${field}?` : field]), `${name}.${field}: ${annotation}`).toBe(
        union(toTypeScript(annotation)),
      );
    }
  });

  it('types the allowance and the report with their input and output', () => {
    expect(TYPES).toContain("'base.assistant.usage': { input: AssistantUsageIn; output: AssistantUsageOut };");
    expect(TYPES).toContain("'base.assistant.report': { input: AssistantReportIn; output: AssistantReportOut };");
    expect(TYPES).toContain("'base.assistant.transcribe': { input: AssistantTranscribeIn; output: AssistantTranscribeOut };");
  });

  it('types the reading aloud with its input and no JSON output: its route answers with the mp3 itself', () => {
    expect(TYPES).toContain("'base.assistant.speak': { input: AssistantSpeakIn; output: never };");
    // `base.AssistantSpeakIn` = `assistant.SpeechIn` with the language optional (empty: the account's).
    expect(typeTypes('AssistantSpeakIn')).toEqual({ text: 'string', 'language?': "'' | 'es' | 'en'", 'voice?': 'string' });
  });
});

/** The values of a `TextChoices` class of `CustomDomain` (hubs/models/custom_domains.py), as the API sends them. */
function customDomainChoices(name: 'State' | 'Reason'): string {
  const models = readFileSync(join(HERE, '..', 'hubs', 'models', 'custom_domains.py'), 'utf8');
  const model = models.slice(models.indexOf('class CustomDomain(models.Model):'));
  const block = new RegExp(`^ {4}class ${name}\\(models\\.TextChoices\\):\\n((?: {8}.*\\n)+)`, 'm').exec(model)?.[1] ?? '';
  return [...block.matchAll(/^ {8}[A-Z_]+ = "([^"]*)"/gm)].map((m) => `'${m[1]}'`).join(' | ');
}

describe('frontend/sdk-types follows the own domain of a business (HUBS-F17)', () => {
  it('names its states and the reasons it is stuck as hubs/models/custom_domains.py does', () => {
    expect(customDomainChoices('State')).toBe("'pending' | 'active' | 'lapsed' | 'removing'");
    expect(/^export type CustomDomainState = (.+);$/m.exec(TYPES)?.[1]).toBe(customDomainChoices('State'));
    expect(customDomainChoices('Reason').split(' | ')).toHaveLength(13);
    const reasons = /^export type CustomDomainReason =((?:.|\n)+?);$/m.exec(TYPES)?.[1] ?? '';
    expect(
      reasons
        .split('|')
        .map((part) => part.trim())
        .filter(Boolean)
        .join(' | '),
    ).toBe(customDomainChoices('Reason'));
  });

  it('types its three operations with their input and output', () => {
    expect(TYPES).toContain("'hubs.custom_domain.get': { input: ByIdIn; output: CustomDomainStatusOut };");
    expect(TYPES).toContain("'hubs.custom_domain.request': { input: CustomDomainRequestIn; output: CustomDomainOut };");
    expect(TYPES).toContain("'hubs.custom_domain.remove': { input: ByIdIn; output: CustomDomainStatusOut };");
  });
});
