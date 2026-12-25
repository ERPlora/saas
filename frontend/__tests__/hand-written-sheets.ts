// Where the SaaS writes styles by hand, for the guardrails that read its sheets (brand-colour.test.ts,
// text-contrast.test.ts): the panel's entry (not `frontend/dist`, where the build leaves its sheets), the frontend of
// every app, the public web and the shared sheets. Globs relative to `SAAS_DIR`.
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { FRONTEND_APPS } from '../../vite.config';

export const SAAS_DIR = join(dirname(fileURLToPath(import.meta.url)), '..', '..');

export const SHEETS = [
  'frontend/{*,!(dist)/**/*}.css',
  `{${FRONTEND_APPS.join(',')}}/frontend/**/*.{vue,css}`,
  'public/static/public/**/*.css',
  'static/css/*.css',
];
