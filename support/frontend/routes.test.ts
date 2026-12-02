// The routes of the support chat in the panel: its page, behind a session and loaded on demand.
import { describe, expect, it, vi } from 'vitest';

import { SUPPORT } from '../../accounts/frontend/paths';
import routes from './routes';

vi.mock('./pages/SupportPage.vue', () => ({ default: { name: 'SupportPage' } }));

describe('support routes.ts', () => {
  it('opens «Support» at its address, for whoever signed in', () => {
    expect(routes.map((route) => [route.path, route.meta])).toEqual([[SUPPORT, { auth: true }]]);
  });

  it('loads the page on demand', async () => {
    const load = routes[0].component as () => Promise<{ default: unknown }>;
    expect((await load()).default).toEqual({ name: 'SupportPage' });
  });
});
