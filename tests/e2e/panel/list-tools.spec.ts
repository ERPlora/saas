// flow: HUBS-F40 BILLING-F22 BILLING-F23 HUBS-F09 HUBS-F29
// «Download» of the panel's lists against its own Django and the rows of billing_seed.py: Invoices filtered by its status
// in Excel, PDF and CSV, each file opened and read (the whole filtered list, in the account's language), and the four
// lists with their «Download» at the three sizes, captured in DT_TOOLBAR_SHOTS (`/tmp/dt-toolbar-saas-shots`).
import { execFileSync } from 'node:child_process';
import { mkdirSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import type { Page } from '@playwright/test';

import { panelAccount, qaAccount } from './accounts';
import { businessIdOf } from './businesses';
import { expect, seededAndSignedInWarm, test } from './fixtures';
import { downloadFrom, listToolsOpener } from './list-tools';
import { settled } from './screen';
import { apiPost } from './session';

const SAAS_DIR = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const SHOTS = process.env.DT_TOOLBAR_SHOTS ?? '/tmp/dt-toolbar-saas-shots';
mkdirSync(SHOTS, { recursive: true });
const SIZES = [
  { width: 390, height: 844 },
  { width: 820, height: 1180 },
  { width: 1280, height: 900 },
] as const;
/** The two paid invoices of billing_seed.py, with the status their pill shows: the second is still being issued. */
const PAID_STATUS = { 'ERP-2026-90071': 'Pagada', 'ERP-2026-90098': 'Emitiéndose' };
const PAID = Object.keys(PAID_STATUS);

const BILLING = qaAccount('BILLING', panelAccount('billing'));

seededAndSignedInWarm('billing_seed.py', BILLING);

/** What the SaaS's Python reads in the file at `path` with `script` (its `sys.argv[1]`), as JSON. */
function readWithPython(script: string, path: string): unknown {
  const output = execFileSync('uv', ['run', '--quiet', 'python', '-c', script, path], { cwd: SAAS_DIR });
  return JSON.parse(output.toString('utf8'));
}

/** The cells of the Excel at `path`, as a spreadsheet reads them. */
const excelRows = (path: string) =>
  readWithPython(
    'import json, sys, openpyxl\nprint(json.dumps([list(row) for row in openpyxl.load_workbook(sys.argv[1]).active.values], default=str))',
    path,
  ) as unknown[][];

/** The text of the PDF at `path`. */
const pdfText = (path: string) =>
  readWithPython('import json, sys, pypdf\nprint(json.dumps("\\n".join(p.extract_text() for p in pypdf.PdfReader(sys.argv[1]).pages)))', path) as string;

/** The file of `format` of the list `table` on screen, saved in SHOTS as `name.<format>`, with its path and name. */
async function downloaded(page: Page, table: string, format: 'xlsx' | 'pdf' | 'csv', name: string) {
  const answered = page.waitForResponse((response) => new URL(response.url()).pathname === '/api/lists/export');
  const file = await downloadFrom(page, table, format);
  const response = await answered;
  expect(response.status()).toBe(200);
  const path = join(SHOTS, `${name}.${format}`);
  await file.saveAs(path);
  return { path, name: file.suggestedFilename(), params: JSON.parse(new URL(response.url()).searchParams.get('params') ?? '{}') };
}

test('HUBS-F40 — Invoices filtered by status downloads the whole list in Excel, PDF and CSV, in the account’s words', async ({ page }) => {
  expect((await apiPost(page.request, '/api/accounts/preferences', { language: 'es' })).status()).toBe(200);
  await page.setViewportSize(SIZES[2]);
  await page.goto('/dashboard/billing/invoices?status=paid');
  await expect(page.getByTestId('invoices-row')).toHaveCount(2);

  const excel = await downloaded(page, 'invoices', 'xlsx', 'facturas-pagadas');
  expect(excel.params).toMatchObject({ status: 'paid' });
  expect(excel.name).toMatch(/^Facturas de ERPlora-\d{4}-\d{2}-\d{2}\.xlsx$/);
  const [header, ...rows] = excelRows(excel.path);
  expect(header).toEqual(['Factura', 'Fecha', 'Negocio', 'Importe', 'Estado']);
  expect(rows).toHaveLength(2);
  expect(Object.fromEntries(rows.map((row) => [row[0], row[4]]))).toEqual(PAID_STATUS);
  expect(rows.every((row) => typeof row[3] === 'number')).toBe(true);

  const pdf = await downloaded(page, 'invoices', 'pdf', 'facturas-pagadas');
  const text = pdfText(pdf.path);
  for (const said of ['Facturas de ERPlora', 'Descargado el', 'Estado: Pagadas', ...PAID, 'Pagada', 'Emitiéndose']) expect(text).toContain(said);

  const csv = await downloaded(page, 'invoices', 'csv', 'facturas-pagadas');
  expect(csv.name).toMatch(/^erplora-invoices-\d{4}-\d{2}-\d{2}\.csv$/);
  const content = readFileSync(csv.path, 'utf8');
  expect(content.startsWith('﻿')).toBe(true);
  const lines = content.slice(1).trim().split(/\r?\n/);
  expect(lines).toHaveLength(3);
  expect(lines[0]).toBe('Factura,Fecha,Negocio,Base imponible,IVA,Total,Moneda,Pago,Estado');
  const cells = lines.slice(1).map((line) => line.split(','));
  // The accountant's CSV says the payment and the fiscal status apart.
  expect(Object.fromEntries(cells.map((row) => [row[0], row.slice(-2)]))).toEqual({
    'ERP-2026-90071': ['Pagada', 'Aceptada'],
    'ERP-2026-90098': ['Pagada', 'Emitiéndose'],
  });
});

test('HUBS-F40 — Businesses, Members, Invoices and Subscriptions offer «Download» at every size', async ({ page }) => {
  const bakery = await businessIdOf(page.request, 'Panadería López');
  const lists = [
    { name: 'negocios', path: '/dashboard/businesses', table: 'businesses' },
    { name: 'miembros', path: `/dashboard/businesses/${bakery}/members`, table: 'members' },
    { name: 'facturas', path: '/dashboard/billing/invoices', table: 'invoices' },
    { name: 'suscripciones', path: '/dashboard/billing/subscriptions', table: 'subscriptions' },
  ];
  for (const list of lists) {
    await page.goto(list.path);
    for (const size of SIZES) {
      await page.setViewportSize(size);
      await expect(page.locator(`[data-testid="${list.table}-row"]:visible`).first()).toBeVisible();
      await expect(await listToolsOpener(page, list.table)).toBeVisible();
      await settled(page);
      await page.screenshot({ path: join(SHOTS, `${list.name}-${size.width}.png`) });
    }
  }
});
