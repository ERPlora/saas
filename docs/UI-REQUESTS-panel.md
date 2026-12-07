# Peticiones del panel del SaaS a `@erplora/ui`

Lo que el panel (`hubs/`, `billing/`, `accounts/` del SaaS) necesita de los componentes compartidos y que
hoy resuelve con un rodeo mínimo en su propio carril. `packages/ui` es de otra sesión: aquí solo se pide; cuando
el componente lo traiga, se quita el rodeo y se dice en la misma tarea.

Origen: pase de limpieza del panel del 2026-10-14 (Ioan: «no es solo un TPV, es un SaaS… la interfaz lo más
limpia posible… las tablas tienen que ocupar la altura de la página, el espacio entre topbar y tabbar»).

## 1. `DataTable`: los filtros dentro de un panel «Filtros»

- **Resuelto en `@erplora/ui`**: los filtros de la `DataTable` van siempre detrás del embudo de su barra, con el
  número de filtros activos, «Limpiar» y «Aplicar»; los que no son de una columna se declaran con `filterFields` (tipo
  `select` con sus opciones, también un año). Facturas declara así negocio, estado y año, guardados en la dirección,
  y el rodeo propio (`InvoiceFilters.vue`) ya no existe. Guardia: `tests/e2e/panel/fix-datatable.spec.ts` (el embudo
  filtra a 390, 834 y 1440 px).

## 2. `DataTable`: en el móvil, sin el título cuando hay buscador

- **Qué pasa**: a ≤640 px el buscador ocupa su línea (`flex-basis: 100%`) y el título va en otra: una lista con
  título y buscador gasta tres líneas de barra (título · buscador · resto). En el panel la topbar y la tabbar ya
  nombran la lista y el pie la cuenta.
- **Resuelto en `@erplora/ui`** (ui#4, 070e74f; rodeo `frontend/panel-fill.css` retirado en FIX-DATATABLE-SAAS):
  `packages/ui/src/shell/theme/polish.css`, en `@media (max-width: 640px)`, solo bajo el `.panel-fill` del SaaS
  (las listas del Hub conservan su título): `.panel-fill .data-table__bar-main:has(> .data-table__search) >
  .data-table__title-wrap { display: none }`. Guardia: `AppPage.test.ts` de ui.

## 3. `DataTable`: «Columnas» y «Filas por página» solo cuando hacen falta

- **Qué pasa**: la regla de las maquetas (`mockups/saas-panel/README.md` §3b; esa carpeta ya no está en ningún repo) dice «Columnas» y «Filas por
  página» solo desde 1024 px y **cuando hacen falta** (más de 4 columnas; más filas que la página más corta).
  `DataTable` enseña «Filas por página» siempre que `pageSizeChooser` sea `true`.
- **Rodeo hoy**: una sola pieza del panel, `useServerTable` (`frontend/server-table.ts`), que llevan todas las listas
  que pagina el servidor (Negocios, Miembros, Facturas, Suscripciones y Sesiones): su `pageSizeChooser(total)` enseña
  el selector solo cuando el total pasa de la página más corta (Sesiones no ofrece elegir).
- **Propuesta**: que `DataTable` oculte el selector cuando `total` no pasa de la página más corta (y el de
  columnas con 4 o menos), sin que el panel lo calcule.

## 4. `AppPage` `detail-fill`: la cadena de altura del contenido de la página

- **Qué pasa**: `detail-fill` da altura a `.hub-detail-shell--fill`, pero lo que la página pone dentro (avisos,
  cabecera del negocio, la tabla y lo que va debajo) necesita su propia cadena flex para que la tabla se quede
  con el resto sin aplastarse ni empujar la página.
- **Resuelto en `@erplora/ui`** (ui#4, 070e74f; rodeo `frontend/panel-fill.css` retirado en FIX-DATATABLE-SAAS):
  la cadena vive en `packages/ui/src/shell/theme/polish.css` (la carga `createShell`) para `.page-fill` (la pila
  de `AppPage` `content-layout="fill"`, del Hub) y `.panel-fill` (la del panel, con `detail-fill`): pila en
  columna a `height: 100%`; lo que no es la lista conserva su alto; la lista (`.data-table--fill` o una pila
  anidada) se queda el resto, con un suelo de `20rem` en escritorio y tableta (`--panel-list-min`) para que los
  avisos de arriba empujen la página antes que dejar la lista en nada. En el móvil sigue el `fill` propio de
  `DataTable` (crece con sus filas desde la altura de la página, un solo scroll). Guardias: `AppPage.test.ts` de
  ui, `frontend/main.guards.test.ts` (el panel no lleva copia propia), `tests/e2e/panel/viewports.spec.ts` (mide la
  cadena a 390, 834 y 1440 px) y `tests/e2e/panel/fix-datatable.spec.ts` (Facturas: llena la página sin doble
  scroll y, sin la cadena, deja de llenar).

## 5. Estados de una consulta viva: cargando, error, vacío (auditoría 2026-10-14, R-04/R-08)

- **Qué pasa**: `useLive` da `status` del stream (`loading`, `live`, `error`, `reconnecting`), no lo que la
  página puede afirmar: con `/api/live` en 503 o sin red, `data` queda `undefined`, el estado es `reconnecting`
  para siempre y las páginas pintaban «vacío» («Crea tu primer negocio») o un spinner eterno.
- **Rodeo hoy**: `frontend/live-state.ts` (`useLiveState(live)` → `loading | error | empty | ready`, con
  tiempo máximo de 10 s y `retry()`) y `frontend/LoadFailed.vue` (aviso con «Reintentar»). Guardarraíl:
  `frontend/panel-controls.test.ts` (todo componente con `useLive` usa `useLiveState`).
- **Propuesta**: ese estado en el SDK (`useLive(...).view` o un `useLiveState` exportado) para el Hub y el SaaS.

## 6. Descargar un fichero por el SDK (auditoría R-05)

- **Qué pasa**: `api.call` solo lee JSON; un PDF/CSV pedido con un enlace guardaba el JSON de error como
  `pdf.json`.
- **Rodeo hoy**: `billing/frontend/browser.ts` hace un `fetch` con `Accept` (única excepción de
  `no-restricted-globals`, comentada).
- **Propuesta**: `api.download(op, input, { accept })` en `@erplora/ui/sdk` que devuelva el `Blob` y el nombre,
  o el `ApiError` del sobre.
- **Resuelto en `@erplora/ui`** (ui#18; rodeo de `billing/frontend/browser.ts` retirado en
  FIX-SAAS-BILLING-INVOICE-DOWNLOAD-NETWORK-ERROR-ENGLISH): `fetchFile(url, accept)` de `@erplora/ui/sdk` pide el
  fichero con su `Accept` y la cookie de sesión y devuelve `{ blob, name }` solo si la respuesta es ese fichero;
  otra respuesta es el `ApiError` del sobre y, sin red (o si se corta a medias), `network_error` con la frase del
  SDK en el idioma de la persona. `browser.download` solo guarda lo que devuelve: el SaaS ya no tiene ninguna
  excepción de `no-restricted-globals`. Guardias: `src/sdk/download.test.ts` de ui y `billing/frontend/browser.test.ts`.

## 7. El marco del shell: «Saltar al contenido», objetivos de 44 px y ☰ con ← (auditoría R-11, R-13, R-20)

- **Qué pasa**: el shell no tiene enlace de salto; botones, segmentos, ☰, ← y ✕ miden 28–40 px a 390; en una
  página de detalle salen ☰ y ← juntos.
- **Rodeo hoy**: `frontend/skip-link.ts` (enlace al principio de `<body>` que lleva el foco al `ion-content` de
  la página visible) y `frontend/panel-chrome.css` (44 px en táctil y ≤640 px; sin ☰ cuando la topbar tiene
  `topbar-back`). Medido en `tests/e2e/panel/chrome.spec.ts`.
- **Propuesta**: enlace de salto en `App.vue`, `min-height: 44px` táctil en el tema y `AppTopbar` sin ☰ cuando
  hay `backHref`.

## 8. `DataTable`: la barra en una fila de 834 a 1180 px (auditoría R-14)

- **Qué pasa**: el buscador pide `flex-basis: 22rem` y una fila que se parte decide por la base, así que la
  barra saltaba a dos filas antes de encoger el buscador.
- **Resuelto en `@erplora/ui`** (ui#4, 070e74f; rodeo `frontend/panel-fill.css` retirado en FIX-DATATABLE-SAAS):
  `packages/ui/src/shell/theme/polish.css`, en escritorio y solo bajo el `.panel-fill` del SaaS: `.panel-fill
  .data-table .data-table__search { flex: 1 1 11rem; min-width: 9rem; max-width: 22rem }`. Guardia:
  `AppPage.test.ts` de ui.
