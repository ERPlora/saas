// Routes → pages of the support app, and nothing else. Types only: `main.ts` globs this file eagerly and Vite hoists
// that glob above the shell's boot hooks, so a runtime import here would load `@ionic/vue` too early.
import type { RouteRecordRaw } from 'vue-router';

const routes: RouteRecordRaw[] = [
  {
    path: '/dashboard/support',
    component: () => import('./pages/SupportPage.vue'),
    meta: { auth: true },
  },
];

export default routes;
