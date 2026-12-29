# `public` — la web pública de erplora.com

App de plataforma (`LiveAppConfig`, `kind = "platform"`) que sirve la web pública con plantillas de Django (sin Vue
ni SSR; ronda 16 y spec `knowledge/raw/superpowers/specs/2026-10-13-saas-public-web-and-app-catalog-design.md`
§8). Es la excepción de PLAN-SAAS §6 «Rutas con vistas»: tiene `urls.py` y vistas, montadas en la raíz por
`config/urls.py` delante de la SPA; sus primeros segmentos son `PUBLIC_PREFIXES`.

- Flujos y comportamiento: `WORKBOOK.md` (y su traducción `WORKBOOK.en.md`, con el hash de la parte de usuario en la
  cabecera, el mismo esquema que `translate_workbooks` del Hub). El SaaS no tiene ese comando: la traducción se
  escribe a mano y la cabecera la calcula `assistant.knowledge.en_header` (el sha256 del primer `## ` a «Para quien lo
  mantiene», sin los comentarios HTML). `assistant/tests/test_knowledge.py` la exige en todo `WORKBOOK.en.md` del
  repo: tras un cambio por encima del corte falla y enseña la cabecera que toca, que se pega con la traducción.
  La lee el asistente del panel (`assistant/knowledge.py`, `WORKBOOK_APPS`).
- Un módulo por área: `landing.py` (portada y contacto), `pricing.py` (planes), `industries.py` (sectores),
  `product.py`, `company.py`, `compliance.py`, `resources.py`, `help.py`, `legal.py`, `declaracion.py`, `store.py`
  (tienda `/apps/` y redirecciones viejas), `appdist.py`/`downloads.py` (la app y descargas), `demo.py`, `devices.py` (F39),
  `language.py`, `seo.py` (robots y `llms.txt`), `sitemaps.py`, `structured_data.py` y `indexnow.py`.
- Datos: ninguna vista importa modelos; lee por operaciones (`hubs.plan.list`, `hubs.sector.list`,
  `hubs.business_type.list`, `apps.app.list`…) con `run_operation_sync`.
- Idioma: catálogo propio en `public/locale/es/` (inglés fuente). El `.po` se mantiene a mano por secciones:
  `makemessages` lo reordena entero, así que se usa para descubrir los `msgid` nuevos y se añaden a mano antes de
  compilar (`msgfmt --check`).
  Los nombres de Cookie consent en el admin (la sección, sus grupos y su registro; el paquete no trae español) se
  traducen aquí con los `msgid` del propio paquete (`cookie consent`, `Cookie Group(s)`, `Log item(s)`):
  `makemessages` no los ve, así que se conservan a mano.
- Estilos: CSS propio en `public/static/public/` (con tokens `--ep-*`) y las utilidades que generan las plantillas
  (`scripts/build_ionic_utilities.py`, cuyo test falla si una plantilla gana una clase sin regenerar).

## Decisiones

- **Precios (PUBLIC-F02–F04):** el ahorro anual sale de los dos precios del plan (`annual_months_free`), nunca de un
  «2 meses gratis» escrito; el año de Colabora vale el precio anual. El precio pintado es el del `Plan` y el cobro
  usa el mismo (`billing.services.stripe_sales.plan_sale`); el admin rechaza un precio de Stripe que no case (BILLING-F28).
- **Promesas (PUBLIC-F07, F08):** solo lo que hacen hoy las apps del Hub y la infraestructura de ERPlora/aws; las
  listas de frases vetadas viven en `tests/test_product.py`.
- **Cumplimiento (PUBLIC-F09, APP-PUBLIC-1, 2026-10-21):** vuelve `/compliance/`, que la spec aplazó (§11.1). Decidido
  con el mercado (Odoo y Business Central publican su lista de países con el producto; Lightspeed, Holded, fiskaly y
  Mollie dicen el sistema fiscal concreto de cada país; Shopify POS y Zettle limitan por país): una lista fija en el
  código, que se publica con las apps que describe. Los países son los del alta (`hubs.schemas.common.COUNTRIES`) y el
  sistema conectado, hoy solo VeriFactu en España; el País Vasco (TicketBAI) y Navarra se dicen fuera y no se nombran
  normativas extranjeras que nadie ha comprobado. Sustituye al `CountryCompliance` del SaaS viejo, que una persona
  marcaba «Cubierto» en el admin.
- **Idioma (PUBLIC-F13):** selector en el pie de todas las páginas, un formulario POST por idioma a
  `/set-language/` (como Stripe, Shopify o Square), que vuelve a la misma página en la dirección del idioma elegido.
- **Una dirección por idioma, el español por defecto (PUBLIC-F13, F14):** los buscadores rastrean sin
  `Accept-Language` y guardan un idioma por dirección, así que las páginas van en `i18n_patterns` de Django con
  prefijo en los dos idiomas: `/es/…` y `/en/…`, con las palabras de cada ruta traducidas (`path(_("pricing/"), …)` y
  su `es` en `public/locale/es`: `/es/precios/` ↔ `/en/pricing/`). `public/tests/test_i18n.py` falla si una ruta nueva
  no trae sus palabras en español. `LANGUAGE_CODE` sigue en `en`: el panel, el alta, la API y los correos siguen con
  la cookie y, si no, el navegador, y sin ninguno, en inglés. `public/i18n.py` hereda el `LocaleMiddleware` de Django
  para que la dirección decida el idioma en la web pública y para que una dirección pública sin prefijo (`/pricing/`)
  lleve con un 302 a la misma página en el idioma de la cookie, del navegador o, sin ninguno, en español, traduciendo
  sus palabras con `in_language` (`public/language.py`, que lee la dirección sin prefijo con las palabras inglesas).
  La redirección propia del `LocaleMiddleware` de Django para un 404 sin prefijo queda apagada: solo antepone el
  prefijo, sin traducir las palabras, y también redirigiría un formulario. El selector y los ficheros para máquinas
  (`robots.txt`, `llms.txt`, `sitemap.xml`, la clave de IndexNow) y las direcciones viejas que solo redirigen se quedan
  fuera, en `unprefixed_urlpatterns` y sin espacio de nombres. El mapa del sitio usa el `i18n` de los sitemaps de
  Django (`alternates` y `x_default`, que con los dos idiomas prefijados escribe la dirección sin prefijo).
- **Datos estructurados (PUBLIC-F14):** `OPERATING_SYSTEMS` = los sistemas que se distribuyen (web, Windows, Linux y
  Android). La organización de la portada lleva `legalName`, `taxID` y `sameAs` de `identity.py`, de donde leen también
  el aviso legal (razón social y CIF) y el pie (los perfiles oficiales): se escriben una sola vez.
- **IndexNow (PUBLIC-F14, 2026-10-23):** `manage.py indexnow_submit` corre cada día en la tarea `saas-cron` de
  ERPlora/aws, cuya única alarma (`task_failed`) es salir con ≠ 0. Solo manda lo que el protocolo pide: las direcciones
  nuevas, las que cambiaron y las que salieron del mapa del sitio desde el último envío aceptado. De cada dirección
  guarda en la base del SaaS (`IndexNowSubmission`, escrita por `services.record_indexnow_submission` solo tras un 200
  o 202 y leída por `queries.indexnow_fingerprints`) la huella de su página (`fingerprints.py`): el sha256 de lo que
  lee un buscador en el HTML servido en el propio proceso (título, descripción, `robots`, canónica y `hreflang`, datos
  estructurados, texto, destino de los enlaces y `alt` de las imágenes), sin clases, estilos, scripts, hojas de estilo
  ni los nombres con hash de los ficheros estáticos: un cambio de diseño o de compilación no reenvía la web entera.
  Cada huella guarda la receta que la calculó (`recipe`, `fingerprints.RECIPE`); al cambiar la forma de leer una
  página se sube `RECIPE`, y la siguiente pasada sustituye las huellas viejas por las de hoy sin enviarlas
  (`services.record_indexnow_fingerprints`).
  Cuatro finales: enviado (0); nada cambió (0, sin llamar a IndexNow); nada que intentar, sin `INDEXNOW_KEY` (lo normal
  en desarrollo) o sin URL en el mapa del sitio (0, con aviso y el motivo en el log); y rechazado (4xx o 5xx) o sin
  respuesta (tiempo agotado o red), que `indexnow.SubmissionFailed` convierte en `CommandError` con el estado HTTP o el
  tipo de error, sin dar nada por enviado. Una página que no contesta 200 queda fuera del envío y del registro, con un
  error en el log, y se vuelve a leer al día siguiente. La clave nunca va al log ni al mensaje, aunque la respuesta o la
  librería la devuelvan. Sin `PUBLIC_INDEXING_ENABLED` (en `pre` y en desarrollo) se niega con ≠ 0 (PLAN-SAAS §43).
- **Ayuda y documentación (PUBLIC-F15, APP-PUBLIC-2):** `/documentation/` deja de ser «Muy pronto» y es un 301 a
  `/help/`, como `/company/` → `/about/`: la documentación que existe son las guías y la pestaña de cada app. Soporte
  ya no manda a «Ayuda y soporte › Reportar un problema» del Hub, que no existe.
- **Contacto (PUBLIC-F16–F18, APP-PUBLIC-2):** el correo al buzón de soporte lleva «Reply-To» la persona; un mensaje
  rechazado o que falla vuelve con lo escrito (borrador en la sesión, se enseña una vez); `?subject=<tema>` de
  `CONTACT_TOPICS` (`collaborate`, `security`) viaja al asunto y cualquier otro se ignora. El correo, el chat y el
  plazo (`SUPPORT_EMAIL`, `SUPPORT_WHATSAPP_URL`, `SUPPORT_REPLY_HOURS`) salen del procesador de contexto: ni
  «info@» ni «4 horas» escritos a mano. Como Intercom, HubSpot o Zendesk.
- **Cookies (PUBLIC-F19, APP-PUBLIC-2):** el aviso solo sale si hay un rastreador opcional configurado
  (`GA_MEASUREMENT_ID` o `CLARITY_PROJECT_ID`); sin ninguno (producción hoy) la web solo pone cookies técnicas, que
  no piden consentimiento (AEPD, ICO, CNIL; GitHub retiró su aviso por lo mismo). Los grupos de `init_cookie_groups`
  y `/cookies/` siguen: son la política y la elección el día que se mida.
- **Desde la app instalada (PUBLIC-F26, APP-PUBLIC-2):** los textos legales que enlaza la entrada de la SPA llevan
  `?surface=desktop|mobile|account` y se ven en modo aplicación (barra «Volver», sin menú, pie, aviso de cookies ni
  analítica), guardado en la sesión; como el visor in-app de Shopify POS o Square POS. Sin tocar ERPlora/app.
- **Correo de soporte (PUBLIC-F18):** también las páginas de error (`{% support_email %}`) y la SPA (`support-email`).
- **Descargas (PUBLIC-F24):** los dispositivos y usuarios del hub gratis de `/download/` son los del plan Gratis
  (`pricing.free_plan` y el parcial `pricing/_plan_limits.html`, el de la tabla de precios); sin plan Gratis, ninguno.
- **Demo (PUBLIC-F27–F37, APP-PUBLIC-3, 2026-10-22):** la demo de la fase 1 (ronda 2026-10-17) se queda como está:
  la puerta pide pulsar (el GET nunca crea) y la demo está lista al momento, sin pantalla de espera. → **Tenencia
  (2026-10-30):** la demo nace con su BD y el Hub la prepara después (202 «requested»): la puerta dice «Preparando tu
  demo…» y su página pregunta `/demo/status/` cada segundo durante 30 s (`frontend/demo-wait.ts`), con `not_ready`
  si no llega. Si el Hub responde `maintenance`, muestra la pausa real y sigue sondeando sin aplicar ese límite; al descongelar
  vuelve a «Preparando…», con sus 30 s contados desde la última respuesta `maintenance`, o entra si ya está lista.
  Detalle en `hubs/README.md`, «Lo que añadió la tenencia». `/try/` vuelve como
  la misma vista con canónica `/demo/` (la dirección que repartía el stack viejo, erplora-old/saas#1164), fuera del mapa del
  sitio. La puerta JSON (`/api/demo/spawn/`) queda descartada: nadie la llamaba y la demo solo se abre en el
  navegador que la pide. Los datos de una demo se borran con ella: al retirarla, el Hub borra
  su BD propia entera (`purge_demo_data`, tenencia S2a, hub#471; PUBLIC-F34 `hecho` desde CLOSE-PUBLIC, 2026-11-01).
  Y después sus ficheros del almacén, su prefijo `hub-<hex>/` y ningún otro (hub#613). El SaaS no interviene: no guarda
  filas de demo.
- **Sin comparativas (PUBLIC-F01, PUBLIC-F02, PUBLIC-F07):** la web pública habla solo de ERPlora: no nombra productos
  de la competencia ni da sus precios, porque escritos a mano caducan sin que nadie lo note. Lo comprueba
  `public/tests/test_site_consistency.py`, que lee todas las páginas ya pintadas en los dos idiomas.
- **Orden de la portada (PUBLIC-F01):** las cabeceras de sección van centradas y salen de un solo parcial
  (`partials/section_head.html`); el héroe y el contacto, de dos columnas, no son cabeceras. Las apps son una sola
  rejilla de doce, con el ancla vieja `#modulos`: la de seis repetía las mismas tarjetas más abajo. Las tarjetas de
  plan de una fila miden lo mismo y llevan el botón al pie, en la portada y en Planes y precios, como Stripe, Shopify o
  Square. Lo comprueban `public/tests/test_landing_templates.py` y la e2e de PUBLIC-F01 y PUBLIC-F02.

## Pruebas

- `uv run pytest -q public` (y `public/tests/test_<módulo>.py` por módulo).
- e2e: `tests/e2e/public-web.spec.ts` (parte 1, con `public-web-buttons.spec.ts` y `public-web-menu.spec.ts`) y
  `public-web-2.spec.ts` (parte 2; flujo a flujo, tres tamaños,
  CSP sin violaciones; los correos del formulario van a `.artifacts/public/mail*/`), `public-dark.spec.ts`,
  `demo-door.spec.ts`, `public-demo.spec.ts` (parte 3: la puerta de la demo en todos sus estados, tres tamaños) y
  `store-docs.spec.ts`; antes, `pnpm build` (el proyecto `public` sirve el build). El recorrido de la demo contra un
  Hub de verdad es `tests/e2e/demo.spec.ts` del Hub, con este SaaS como su SaaS.
