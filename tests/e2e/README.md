# e2e del SaaS (`saas/tests/e2e/`)

Playwright con **un** `playwright.config.ts` y dos proyectos, cada uno contra su propio servidor:

| Proyecto | Specs | Servidor | Para qué |
|---|---|---|---|
| `public` | `*.spec.ts` de esta carpeta (hoy `store-docs.spec.ts`, `public-dark.spec.ts`, el modo claro/oscuro del sistema con sus capturas en `.artifacts/public-dark/`, y `demo-door.spec.ts`, la puerta `/demo/` en `en` y `es` con sus capturas en `.artifacts/demo/`, y `public-devices.spec.ts`, la página de dispositivos en `en` y `es` con sus capturas en `.artifacts/devices/`) | `runserver 127.0.0.1:8011` (o el de su pila, «Dos e2e del SaaS a la vez») con `DEBUG=False`, `--insecure`, sin Vite | La web pública (plantillas de Django) con la CSP de producción. Pide `pnpm build` antes |
| `panel` | `panel/*.spec.ts` | `runserver 127.0.0.1:8012 --novite --noreload` propio (o el de su pila), con `DEBUG=True`, `HUB_INTERNAL_URL` a un puerto sin nadie (`:8019`) y el correo a ficheros, + su gemelo con el segundo factor encendido en `:8013`, + Vite (`pnpm run dev`) en `:5174` (o en `VITE_DEV_PORT`) | El panel (la SPA de `erplora.com`) tal como se sirve en desarrollo |

## Cómo se corre

Desde `saas/` (la raíz de `erplora-next` ya no es un workspace de pnpm: cada repo lleva el suyo):

```bash
uv run python manage.py migrate      # la e2e no migra la BD local: la comparten las sesiones
pnpm e2e                             # los dos proyectos, en Chrome sin ventana (headless)
pnpm e2e:headed                      # lo mismo en un Chrome visible (E2E_HEADED=1), solo si se pide
pnpm e2e --project=panel             # solo el panel
pnpm e2e --project=public            # solo la web pública (antes, `pnpm build`)
pnpm e2e --project=panel panel/login.spec.ts   # una spec
```

- **La BD local tiene que estar migrada**: antes de sembrar nada, `globalSetup` (`global-setup.ts`) corre
  `manage.py migrate --check --plan`, que no aplica nada, y si falta alguna migración aborta la ejecución
  con la lista y el aviso de correr `uv run python manage.py migrate` desde un checkout de `main`. Las specs
  leen lo que siembran las migraciones (los planes de `hubs.0013`) y una BD que dejó otra rama hacía fallar
  `panel/audit2.spec.ts` con el código bien (2026-10-16). Una pila propia (`E2E_SAAS_PORT`) no usa esa BD: la suya
  la crea y la migra la propia e2e al arrancar (ver «Dos e2e del SaaS a la vez»).
- **Sin ventana por defecto** (Ioan, 2026-10-14: nunca se abre un Chrome visible si no se pide): Chrome
  (`channel: 'chrome'`) en modo `headless` y sin `slowMo`. Sustituye a la regla anterior de «siempre
  visible».
- **Ventana visible solo con `E2E_HEADED=1`** (`pnpm e2e:headed`): Chrome visible y `slowMo` de 150 ms
  para poder seguirlo. La decide `browserWindow()` de `playwright.config.ts` (guarda en
  `vite.config.test.ts`); ningún proyecto ni spec la cambia por su cuenta.
- `pnpm e2e:ci` pone `CI=1`: sin ventana y sin `slowMo` aunque se pida `E2E_HEADED=1`, y un `test.only` olvidado es un
  error, no un verde con un solo test. Es la de la CI.
- **Qué corre la CI** (saas#296), con los dos proyectos y la misma pila (`.github/workflows/e2e.yml`):
  - **En cada push**, dentro del check obligatorio `test / test` (job `e2e` de `test.yml`): `panel/assistant-gateway.spec.ts`,
    las puertas del asistente tal como las llama el Hub, que no toca ninguna pantalla y estuvo en rojo sin que se viera
    (saas#285), y cada spec que la rama añade, cambia o renombra desde que salió de `main` (`.github/scripts/e2e-specs.sh`).
    Un cambio en un helper o una siembra no arrastra sus specs: eso lo ve la pasada de la noche. El job tiene media hora;
    si la rama elige más de 10 specs (por ejemplo, al mover un helper que importan todas), tiene el mismo tope que la
    pasada de la noche (`e2e-specs.sh --many`).
  - **Cada noche, sobre `main`** (`nightly.yml`, 03:17 UTC; a mano, «Run workflow»): todas las specs. No frena ninguna PR
    ni ningún despliegue; si sale en rojo abre una issue, «Pruebas de navegador del SaaS en rojo en la pasada nocturna»,
    con cada prueba en rojo y su error (`.github/scripts/e2e_report.py`), o comenta en ella si ya está abierta, y la
    primera noche en verde la cierra. Las trazas y capturas de los fallos quedan 14 días en el artefacto `e2e-test-results`
    del run.
- **Depurar**: `DEBUG=pw:webserver pnpm e2e:ci <spec>` enseña el arranque y la salida de cada servidor
  (`DEBUG=pw:*`, todos los registros de Playwright). Los procesos de Django no heredan ese `DEBUG`, que leen
  como booleano: cada uno lleva el suyo por `django-env.ts` (`:8011` apagado; `:8012`, `globalSetup` y los
  seeds, encendido). El Vite sí lo hereda (`vite:*`).
- Un solo worker (`workers: 1`): los proyectos comparten la BD de la ejecución.
- Trazas y capturas de los fallos en `.artifacts/test-results/<id de la ejecución>/` (la hora de inicio y, en una
  pila propia, su puerto: `…-8030`)
  (`retain-on-failure`; se abren con `pnpm exec playwright show-trace <ruta>/trace.zip`). Las capturas
  que dejan las specs, en `.artifacts/` (las del panel, en `.artifacts/panel/`). Todo ignorado por git.
  Excepción: el recorrido de las pestañas de `panel/account-tabs.spec.ts` corre sin traza (`trace: 'off'`), porque con la
  máquina cargada parar la traza de sus 12 páginas retiene el cierre del contexto hasta agotar el tiempo de la prueba
  (saas#259); un fallo de pantalla deja su captura y dice qué pestaña, ancho y tema; los errores de página solo se
  listan.

## Puertos y servidores

Son los de la pila compartida, la de toda ejecución que no exporta nada. `E2E_SAAS_PORT` los mueve juntos para una
segunda ejecución a la vez (`stack.ts`; ver «Dos e2e del SaaS a la vez»): `+1` el público, `+2` el panel, `+3` su
gemelo con el segundo factor y una app de Google inventada, `+5` el doble de Google que levanta
`panel/accounts-google.spec.ts`, `+6` el gemelo del público con el aviso de cookies, `+8` el doble de reCAPTCHA y `+9` el
Hub de las specs (por defecto `8010`: `:8011`, `:8012`, `:8013`, `:8015`, `:8016`, `:8018`, `:8019`).

- **`:8016` (el gemelo del público con el aviso de cookies)**: el mismo servidor que `:8011` (misma BD, misma CSP, sin
  Vite) con `CLARITY_PROJECT_ID` inventado, el único que enseña el aviso (PUBLIC-F19, paso 2): producción no mide visitas
  hoy y `:8011` tampoco. Nada carga el rastreador hasta que alguien acepta. Ahí juega `public-cookie-notice.spec.ts`.

- **`:8012` (Django del panel)**: siempre propio (`reuseExistingServer: false`), sin autorecarga y con
  `HUB_INTERNAL_URL=http://127.0.0.1:8019`: las llamadas al Hub se quedan pendientes, como con el Hub
  caído, y las specs hacen de Hub (su callback `ready` firmado). Así ni el `runserver` de `:8001` de otra
  sesión (que se reinicia con cada `.py` guardado) ni un Hub en `:8000` cambian el resultado, y la
  e2e no deja BD de hub huérfanas. Se arranca y se para en cada ejecución. Además sube los límites por
  dirección de la entrada (`E2E_RELAX_LOGIN_RATE_LIMIT=True`, `config/settings/accounts.py`): cada spec entra desde
  `127.0.0.1` con contraseña y código, y una spec repetida (`--repeat-each=6`) pasaba de los 30 por minuto (429 en
  el login); desde 2026-10-22 también las contraseñas falladas (5 en 5 minutos por dirección) y los códigos
  rechazados (10 en 5 minutos por dirección, `code_attempts`), y desde 2026-10-28 las altas (10 por hora por
  dirección: la 11.ª «Create account» de una ejecución caía con «Too many attempts»; `panel/signup-rate-limit.spec.ts`).
  Cada cuenta conserva su límite (5 contraseñas falladas en 5 minutos), y los enlaces de restablecer y «Enviar un
  código nuevo» los suyos; el servidor
  de desarrollo también (no depende de `DEBUG`), y sin `DEBUG` (producción) el Django se niega a arrancar con
  ella.
- **`:8013` (el gemelo del panel con el segundo factor)**: el mismo Django que `:8012` (misma BD, mismo Vite, misma
  carpeta de correo y mismo Hub de las specs) con `ACCOUNTS_MFA_ENABLED=True`, apagado por defecto en la fase 1: ahí
  juegan las specs de la app autenticadora, los navegadores de confianza y el segundo factor del personal
  (`PANEL_MFA_URL` de `panel/project.ts`; APP-ACCOUNTS-2). El panel de `:8012` queda como producción, con el segundo
  factor apagado. Las dos son `localhost`: cada contexto del navegador va a una sola de las dos, porque las cookies no
  distinguen el puerto.
- **`:8014` (el Hub del servidor público)**: el `HUB_INTERNAL_URL` del servidor público (`publicHubDoublePort` de
  `stack.ts`, base + 4). Nadie escucha (la demo dice «no disponible» al momento) salvo mientras `demo-wait.spec.ts`
  hace de Hub de las demos (`POST /internal/demos` 202 «requested» y `GET /internal/hubs/{id}` con el estado que
  pone el test). Con `E2E_DEMO_HUB` (abajo, «La demo contra un Hub de verdad») no se fija: manda el
  `HUB_INTERNAL_URL` exportado.
- **`:8019` (el Hub de las specs)**: nadie escucha salvo mientras una spec hace de Hub con
  `startHubDouble()` (hoy `members.spec.ts`): registra cada llamada a `/internal` y responde 200 a la
  foto (`PUT /internal/hubs/{id}/state`) y a la revocación (`POST /internal/sessions/revoke`), y 503 al
  resto (sigue pendiente). Si el puerto está ocupado, esa spec no arranca.
- **`:8018` (el doble de reCAPTCHA)**: `recaptcha-double.ts`, un servidor de Node que la ejecución arranca y para
  (`reuseExistingServer: false`). El servidor público, que es de producción, corre con reCAPTCHA **apagado**, el valor
  por defecto; con `E2E_RECAPTCHA=1` lo enciende (`recaptchaServerEnv`, `recaptcha.ts`) y le pide
  las evaluaciones (`RECAPTCHA_ENDPOINT`) con una clave que no es la de Google; lee los tokens de las specs
  (`e2e-human:<acción>` 0.9, `e2e-bot:<acción>` 0.1; el resto, mal formado) y guarda lo que le preguntan
  (`GET /assessments`). En el navegador, todas las specs del proyecto `public` importan `test` de `public-test.ts`,
  que cambia el `enterprise.js` de Google por uno falso (`recaptcha.ts`) que se carga como el de verdad (su versión
  desde `www.gstatic.com`, el nonce, la política `goog#html` de Trusted Types y la insignia): una CSP que bloqueara
  a Google bloquea también al falso. Una spec que necesita un bot o Google bloqueado llama
  `fakeGoogleRecaptcha(context, 'bot' | 'blocked')`. El panel (`:8012`, `:8013`) corre con reCAPTCHA apagado
  (`RECAPTCHA_ENABLED=False`): sus specs entran por la API, sin navegador que pida el token. `recaptcha.spec.ts`
  tiene las dos variantes: por defecto, apagado, comprueba que el contacto y la entrada con su código funcionan sin
  cargar nada de Google (ni script, ni estilo de la insignia, ni fuentes en la CSP); con
  `E2E_RECAPTCHA=1 pnpm e2e:ci recaptcha.spec.ts`, encendido, prueba el contacto, la demo y la entrada con su código
  contra el doble; su último test carga el **script real** de Google en
  `localhost` solo si el `.env` del checkout tiene las dos claves (`RECAPTCHA_SITE_KEY` de `localhost` y
  `RECAPTCHA_API_KEY`): comprueba que se genera el token bajo la CSP y los Trusted Types de producción y que Google
  lo da por válido y de su acción (la puntuación de un Chrome sin ventana no se mira). El servidor público sube el
  límite de demos por dirección (`DEMO_SPAWN_RATELIMIT=30/h`): la ejecución pulsa «Prueba la demo» más de 3 veces.
- **Correo**: el Django del panel usa el backend de ficheros de Django (`EMAIL_BACKEND` +
  `EMAIL_FILE_PATH`, que `config/settings/mail.py` pasa a `MAILERS`) y escribe cada correo en
  `.artifacts/panel/mail/` (en una pila propia, `.artifacts/panel/mail-<E2E_SAAS_PORT>/`); `waitForMail(destinatario, desde, enlace)` espera el que llega tras una
  acción y devuelve su enlace (invitación, contraseña). Los de ejecuciones anteriores se quedan y se
  saltan por fecha.
- **`:5174` (Vite)**, o el puerto de `VITE_DEV_PORT` si se exporta (lo leen igual `config/settings/core.py`,
  `vite.config.ts` y `panel/project.ts`; el Django de `:8012` lo recibe también): si ya hay uno levantado,
  la e2e **lo reutiliza** y no lo para, **pero solo si es de este árbol** (y solo en la pila compartida: una
  pila propia arranca el suyo). Cada respuesta del Vite de
  desarrollo lleva la cabecera `x-erplora-vite-root` con el directorio que sirve, y `globalSetup`
  (`assertViteOfThisTree`) aborta la ejecución antes de tocar la BD si el Vite de ese puerto es de otro
  checkout o no la manda (un Vite de un commit anterior a `VITE_DEV_PORT`): las specs probarían el
  frontend de ese árbol y no el de la rama. El mensaje dice qué árbol lo sirve y cómo salir (otro puerto).
  Se comprueba en toda ejecución, también con `--project=public`.
- **`:8011`**: el servidor de producción de `public`, siempre propio (`reuseExistingServer: false`):
  si el puerto está ocupado, la ejecución no arranca. Se levanta en toda ejecución, también con
  `--project=panel` (Playwright arranca todos los `webServer`).
- **La e2e del Hub** (`hub/tests/e2e/`) usa el SaaS de `:8001`; la del panel ya no lo
  toca.

## Dos SaaS a la vez

El Vite del SaaS escucha en `:5174` salvo que se defina `VITE_DEV_PORT`: `runserver` la lee del entorno o
del `.env` y se la pasa al Vite que arranca; `pnpm run dev` o la e2e sueltos solo la leen del entorno (Vite
no lee el `.env`), así que para la e2e hay que **exportarla**. Un segundo SaaS de desarrollo (otro
worktree, el de una rama) va con su
propio `runserver` y su propio Vite, nunca con el del primero:

```bash
VITE_DEV_PORT=5224 uv run python manage.py runserver 127.0.0.1:8051   # su Django y su Vite (5224)
VITE_DEV_PORT=5225 pnpm e2e:ci tests/e2e/panel/invitation.spec.ts     # su e2e, con su Vite (sin `--`)
```

- Fuera de rango (`0`, `70000`, `abc`, vacía), Django (`ImproperlyConfigured`) y Vite se niegan a arrancar.
- Con `VITE_DEV_PORT` exportada o en el `.env`, `uv run pytest` sigue leyendo el `5174` (`config/settings_pytest.py`) y la
  variable se prueba en un proceso aparte.
- Dos **e2e** del SaaS a la vez necesitan además sus propios puertos y su BD: el apartado siguiente.

## Dos e2e del SaaS a la vez

Cada ejecución a la vez es **una pila propia**: sus tres puertos, su Vite, su carpeta de correo, su carpeta de
resultados y **su BD**. Con una BD compartida, las dos siembran y borran las mismas cuentas (`e2e-*`, el dueño de
`demo_seed`) y una spec lee lo que escribió la otra.

| Variable | Qué aísla | Quién la lee |
|---|---|---|
| `E2E_SAAS_PORT` | los tres puertos (`+1` público, `+2` panel, `+9` Hub de las specs) y, con ellos, la BD `saas_e2e_<puerto>`, la carpeta de correo `mail-<puerto>/` y la de resultados `…-<puerto>` | `stack.ts` (y, por él, `playwright.config.ts`, `panel/project.ts`, `django-env.ts`, `database.ts`) |
| `VITE_DEV_PORT` | el Vite del panel | `panel/project.ts`, `vite.config.ts`, `config/settings/core.py` (ver arriba) |

Reglas que la e2e hace cumplir antes de arrancar ningún servidor (`stack.ts`):

- Con `E2E_SAAS_PORT` distinto de `8010`, la pila corre sobre **su propia BD e2e**: `saas_e2e_<puerto>`, o la BD e2e
  que se exporte en `DB_NAME` (un nombre `saas_…` con `e2e` como palabra). Con `DB_NAME=saas` o cualquier otra BD,
  la rechaza y dice qué hacer.
- En cualquier pila, una BD que no es del SaaS se rechaza: el caso típico es el `DB_NAME` del Hub
  (`hub_e2e_8030`) aún exportado en la consola, con el que el SaaS abría la BD del Hub y su login caía con
  `relation "django_site" does not exist`. La salida: `env -u DB_NAME`.
- **La BD se crea y se migra sola al arrancar**: antes que ningún servidor, Playwright corre la entrada `database` de
  `webServer` (`databaseStep` de `playwright.config.ts`), `node tests/e2e/database.ts`, que crea `saas_e2e_<puerto>` si
  falta y la migra (idempotente: conserva sus filas; unos 10 s la primera vez con la máquina libre y minutos con la
  máquina cargada: 170 s con carga 22). Solo toca BD e2e. La pila compartida sigue sin migrar nada: su BD es la `saas`
  de `.env`.
- **Ese paso no gasta el tope de los servidores**: tiene el suyo, 10 minutos, y los servidores siguen con sus 2 minutos.
  Lo que hace sale en las líneas `[database]`. Si la migración falla, la pasada para en el acto con su error
  (`Could not migrate the e2e database …` y `Process from config.webServer was not able to start`). Si agota el tope
  (`Timed out waiting 600000ms` con `[database] … preparing …` como última línea del paso), la migración está atascada;
  cada migración es su propia transacción, así que la pasada siguiente sigue donde se quedó.
- **El Vite no se reutiliza** en una pila propia (`reuseExistingServer: false`): dos ejecuciones del mismo checkout
  con el mismo `VITE_DEV_PORT` no comparten uno (la primera lo pararía al acabar bajo la segunda). Si el puerto está
  ocupado, Playwright lo dice al arrancar; cada pila lleva su `VITE_DEV_PORT`.

Receta (dos pilas a la vez, desde el worktree del SaaS; cada una en su consola, o las dos en segundo plano):

```bash
for p in 8031 8032 8033 8039 5443 8041 8042 8043 8049 5444; do lsof -nP -iTCP:$p -sTCP:LISTEN; done   # nada en sus puertos
# Pila A (8031, 8032, 8033, 8039; Vite 5443; BD saas_e2e_8030)
env -u DB_NAME E2E_SAAS_PORT=8030 VITE_DEV_PORT=5443 pnpm e2e:ci tests/e2e/panel/login.spec.ts
# Pila B, a la vez (8041, 8042, 8043, 8049; Vite 5444; BD saas_e2e_8040)
env -u DB_NAME E2E_SAAS_PORT=8040 VITE_DEV_PORT=5444 pnpm e2e:ci tests/e2e/panel/members.spec.ts
# Al terminar las dos (Playwright ya paró sus servidores): borrar sus BD
env -u DB_NAME E2E_SAAS_PORT=8030 node tests/e2e/database.ts --drop
env -u DB_NAME E2E_SAAS_PORT=8040 node tests/e2e/database.ts --drop
```

- Sin `--` antes de la spec (con él corren todas). `env -u DB_NAME` sobra si la consola no exporta ninguno, pero no
  estorba.
- Sin `E2E_SAAS_PORT`, todo es como antes: `:8011`, `:8012`, `:8013`, `:8019`, la BD `saas` de `.env` y `.artifacts/panel/mail/`.
- Vitest (`pnpm test`) no ve `E2E_SAAS_PORT` ni `DB_NAME`: su configuración (`vite.config.ts`) las deja vacías, así que
  las pruebas de los ayudantes corren siempre sobre la pila compartida, aunque la consola tenga exportada una pila propia o
  la BD de la e2e del Hub. Una prueba de otra pila se la pasa a mano (`stackFrom({ E2E_SAAS_PORT: '8030' })`).
- `--drop` nunca fuerza: con un servidor aún conectado, falla y lo dice. Sin `E2E_SAAS_PORT` (pila compartida), no
  toca nada.
- Para la web pública (`--project=public`) en una pila propia, igual que en la compartida: antes, `pnpm build`.

## El Hub real de la e2e

Las specs del panel mandan las llamadas al Hub (`HUB_INTERNAL_URL`) al puerto `+9` de su pila, donde nadie escucha
salvo un doble (`startHubDouble`) mientras una spec lo pide: el negocio recién creado se queda «Preparando». Para
ver el salto de verdad (el Hub recibe el registro, avisa de que está listo y la ventana entra), una spec puede
correr contra **un Hub de verdad** en ese mismo puerto, con `E2E_REAL_HUB=1` (hoy, el bloque «against the real Hub»
de `panel/hubs-flows.spec.ts`, el de `panel/hubs-settings.spec.ts` y el de `panel/signup-language.spec.ts`). Sin la variable, esos tests salen saltados y lo dicen; con ella, los que necesitan
el negocio «Preparando» se saltan a su vez. Así la spec corre dos veces: una sin la variable y otra con ella.

El Hub sale de un worktree del Hub (`HUB_DIR`) con su BD e2e (`HUB_DB_NAME`) y escucha en el puerto `+9`, con el
mismo `INTERNAL_SHARED_SECRET` que el SaaS y su `SAAS_URL` apuntando al panel de la pila. A su lado corre
`manage.py run_worker --databases-only`: es quien hace la BD del negocio y avisa de que está listo; sin él el Hub
contesta `202` y el negocio se queda «Preparando». El Hub recuerda la dirección de cada pasada aunque el SaaS borre
sus filas (un `409` a la siguiente): una spec que repita tiene que usar un nombre nuevo o una BD del Hub nueva. Lo que una
spec lee o cambia en el Hub lo pide con `realHubPrint(código)` de `panel/hub.ts` (su `manage.py shell` en `HUB_DIR`
contra `HUB_DB_NAME`): asíncrono, para que el arranque de ese Django no bloquee Node ni el tope de la prueba (saas#354). El panel lleva
`HUB_CALLBACK_TEMPLATE` y `HUB_ADMIN_CALLBACK_URL` hacia ese Hub. Receta para la pila `8080` (`:8082` panel, `:8089`
Hub; Vites `5480` y `5750`), con el Hub levantado antes y parado después por su PID:

```bash
for p in 8081 8082 8089 5480 5750; do lsof -nP -iTCP:$p -sTCP:LISTEN; done   # nada en sus puertos
# En el worktree del Hub: su BD e2e y el Hub en :8089
DB_NAME=hub_e2e_8089 COMPOSE_FILE=<raíz>/compose.yaml node tests/e2e/database.ts
DEBUG=True DB_NAME=hub_e2e_8089 VITE_DEV_PORT=5750 SAAS_URL=http://localhost:8082 SAAS_INTERNAL_URL=http://127.0.0.1:8082 \
  INTERNAL_SHARED_SECRET=<el del SaaS> uv run python manage.py runserver 127.0.0.1:8089 --noreload &
DEBUG=True DB_NAME=hub_e2e_8089 SAAS_URL=http://localhost:8082 SAAS_INTERNAL_URL=http://127.0.0.1:8082 \
  INTERNAL_SHARED_SECRET=<el del SaaS> uv run python manage.py run_worker --databases-only &
# En el worktree del SaaS: la pasada con el Hub real
env -u DB_NAME E2E_SAAS_PORT=8080 VITE_DEV_PORT=5480 E2E_REAL_HUB=1 HUB_DIR=<worktree del Hub> HUB_DB_NAME=hub_e2e_8089 \
  HUB_CALLBACK_TEMPLATE='http://{slug}.localhost:8089/auth/callback' HUB_ADMIN_CALLBACK_URL='http://hubs.localhost:8089/auth/callback' \
  pnpm e2e:ci panel/hubs-flows.spec.ts --workers=1
# Al terminar: parar el Hub y su worker por su PID (el Hub, también con `lsof -tiTCP:8089 -sTCP:LISTEN | xargs kill`) y borrar las dos BD e2e
```

- `INTERNAL_SHARED_SECRET` es el de `settings` del SaaS de ese worktree (los dos lados firman con él).
- La spec toca la BD del Hub con su `manage.py shell` (`HUB_DIR`, `HUB_DB_NAME`): nunca con el `DB_NAME` de la pila,
  que `stack.ts` rechaza.
- La pasada sin la variable no necesita Hub: el puerto `+9` tiene que estar libre.

## La demo contra un Hub de verdad

`public-demo-hub.spec.ts` recorre la entrada en la demo (PUBLIC-F28): «Try the demo» → «Opening your demo…» → la
shell de la demo como «Demo» → la puerta «Your demo is running» → «Back to my demo», en los tres tamaños. Necesita un
Hub cuyo `SAAS_URL` sea el servidor **público** de la pila (el Hub manda ahí la vuelta de `/auth/login` de una demo),
y el servidor público con las variables del Hub exportadas (Playwright pone el entorno de la ejecución debajo del
suyo). Sin `E2E_DEMO_HUB` sale saltada y lo dice. No convive con `E2E_REAL_HUB` en la misma pasada: ese Hub apunta al
panel. Receta para la pila `8180` (`:8181` público) con el Hub en `:8710`:

```bash
for p in 8181 8182 8183 8710 5580 5910; do lsof -nP -iTCP:$p -sTCP:LISTEN; done   # nada en sus puertos
# En el worktree del Hub: su BD e2e y el Hub en :8710
DB_NAME=hub_e2e_8710 COMPOSE_FILE=<raíz>/compose.yaml node tests/e2e/database.ts
DB_NAME=hub_e2e_8710 VITE_DEV_PORT=5910 SAAS_URL=http://127.0.0.1:8181 uv run python manage.py runserver 127.0.0.1:8710 &
# En el worktree del SaaS
env -u DB_NAME E2E_SAAS_PORT=8180 VITE_DEV_PORT=5580 E2E_DEMO_HUB=http://localhost:8710 HUB_INTERNAL_URL=http://localhost:8710 \
  HUB_CALLBACK_TEMPLATE='http://{slug}.localhost:8710/auth/callback' HUB_ADMIN_CALLBACK_URL='http://hubs.localhost:8710/auth/callback' \
  pnpm e2e:ci tests/e2e/public-demo-hub.spec.ts
# Al terminar: parar el Hub por puerto (`lsof -tiTCP:8710 -sTCP:LISTEN | xargs kill`) y borrar las dos BD e2e
```

- El mismo `INTERNAL_SHARED_SECRET` en los dos (en local, el valor por defecto del Hub es el del `.env` del SaaS).
- Cada pasada deja una demo viva en la BD del Hub hasta su hora; se va con `node tests/e2e/database.ts --drop`.
- El recorrido hasta la demo terminada (410 → la puerta) es `tests/e2e/demo.spec.ts` del Hub, con un SaaS en
  `runserver` (su README, «La demo»).

## Datos sembrados

- **Panel**: `manage.py demo_seed` (una vez por worker, fixture `owner`; necesita `DEBUG=True`, que la
  fixture fija). No cambia nada si ya existen:
  - `owner@example.com` / `owner`: cliente, dueño de los hubs locales `a` y `b`, sin admin.
  - `employee@example.com` / `employee`: cliente, empleado de `a` y `b`.
  - `platform@example.com` / `platform`: administrador de la plataforma, sin hubs.
- **Panel de negocios**: `panel/panel_seed.py seed|clear` (`seedPanel()` en el `beforeAll` de cada spec
  y `clear` en su `afterAll`): las cuentas `e2e-*@example.com` (contraseña `e2e-panel`) con negocios en
  cada estado (activo, preparando, pago pendiente, encargado, invitaciones; `e2e-free`, un negocio en
  Gratis sin prueba, con el tope de plazas). `clear` borra esas cuentas y todo negocio de una de ellas,
  también las cuentas y negocios que crea una spec (`e2e-newcomer`, `e2e-seat-*`…: mismo patrón).
- **Web pública**: `store_docs_seed.py` (`globalSetup`) crea las apps `e2e_store_docs` y
  `e2e_store_base` y las borra al acabar, aunque falle una spec.

## El asistente con el modelo de verdad

La batería de QA del asistente del panel (`panel/assistant-battery.spec.ts`; plan
`knowledge/raw/plans/2026-10-31-qa-asistente.md` de erplora-next: bloque A y las comprobaciones C35, C36 y C38) habla con el
**modelo de verdad** y con el **índice de verdad** de la documentación. Es una herramienta de QA local, **nunca de la
CI**: sin `QA_REAL_PROVIDER=1` sus tests se saltan, y con él en GitHub Actions (`GITHUB_ACTIONS=true`) la ejecución se
niega a arrancar (`realProviderMode`, `assistant-battery.ts`). Coste orientativo: unos 30 turnos de Claude Haiku,
céntimos.

- **Pila propia y BD e2e propia**: `assistant_seed.py real` solo escribe sus proveedores en una BD e2e
  (`saas_…_e2e…`); con la `saas` compartida se niega. Las claves viven **solo** en el entorno de la orden que lanza la
  ejecución (`ANTHROPIC_API_KEY` y `OPENAI_API_KEY`), que heredan los servidores de la pila, como en producción: ni la
  BD, ni el repo, ni los registros, ni el informe las guardan, y el informe tapa toda variable `*_API_KEY` del entorno
  (`realSecrets`). La semilla solo comprueba que estén puestas.
- **Proveedores**, por las operaciones del gateway: «Anthropic» (`anthropic`, lee `ANTHROPIC_API_KEY`) con
  `claude-haiku-5-5` contestando a los precios de producción, el modelo que contesta en producción y en `pre`, y
  «OpenAI» (`openai`, lee `OPENAI_API_KEY`) con `gpt-5.4-mini` de reserva (que `panel/project.ts` pone con
  `QA_REAL_PROVIDER=1`, junto con los 30 mensajes al mes de producción). Sin `QA_REAL_PROVIDER=1`,
  `panel/project.ts` da a los servidores del panel una clave inventada en `OPENAI_API_KEY` (`E2E_AI_KEY`) y vacía las
  demás, para que ninguna clave de verdad de `.env` llegue al e2e. La cuenta es
  `e2e-assistant-qa-battery@example.com` (contraseña `e2e-panel`), dueña de «QA Base» en Gratis.
- **Otro modelo** (`answer_choice` de `assistant_seed.py`, probado en `assistant/tests/test_e2e_assistant_seed.py`):
  con `QA_ANSWER_MODEL` contesta el modelo a prueba, en un proveedor propio (`qa-answer`) y **sin reserva**, para que
  un turno en el que falla cuente como fallo suyo y no como respuesta de `gpt-5.4-mini`. Lo describen `QA_ANSWER_KIND`
  (`openai`, `anthropic`, `gemini` o `deepseek`; un servicio compatible con OpenAI es `openai` con su dirección),
  `QA_ANSWER_BASE_URL` (opcional, https), `QA_ANSWER_KEY_ENV` (el **nombre** de la variable de la que el proveedor lee
  su clave, una de las de las claves de IA: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY`
  o `DASHSCOPE_API_KEY`, puesta con la clave en la orden) y `QA_ANSWER_PRICE_IN` y `QA_ANSWER_PRICE_OUT` (USD por millón de
  tokens, escritos en el modelo como en el admin). Si falta alguna, `real` se niega diciendo cuáles; sin
  `QA_ANSWER_MODEL`, cualquier otra `QA_ANSWER_*` también (nunca contesta Haiku en silencio). La búsqueda en la
  documentación no usa ningún proveedor.
- **Documentación de las apps del Hub** (`apps.AppDoc`): la escribe el `register_apps` del Hub en el esquema `shared`
  de la BD del SaaS. Una vez por BD e2e, desde un árbol del Hub en `origin/main` con su `.env`:
  `SHARED_DB_NAME=saas_e2e_qa uv run python manage.py register_apps`.
- **El índice** (`assistant.DocChunk`): el `beforeAll` corre `manage.py index_docs`, que solo escribe lo que cambió
  (la primera vez, unos 3 300 fragmentos) sin llamar a ningún proveedor.
- **Al acabar**: no hay clave que borrar, porque ninguna llega a la BD. Las cuentas de QA se quitan con `uv run python
  tests/e2e/panel/assistant_seed.py clear` (con el `DB_NAME` de la BD e2e; lo corre la spec de las sondas al acabar
  cada worker) o se tira la BD (`node tests/e2e/database.ts --drop` con el mismo `DB_NAME`).

Receta (desde el worktree del SaaS, con `pnpm build` hecho y el `.env` copiado). Las claves se leen dentro de la misma
orden que corre la ejecución, sin imprimirlas, guardarlas ni exportarlas en la terminal: la de Anthropic es la de `pre`
(campo `ANTHROPIC_API_KEY` del secreto `erplora/pre/saas` de Secrets Manager), y un `ANTHROPIC_API_KEY` exportado en la
terminal de un asistente de código cambiaría también a quién factura ese asistente.

```bash
export COMPOSE_FILE=<erplora-next>/compose.yaml   # el Postgres de compose
env DB_NAME=saas_e2e_qa E2E_SAAS_PORT=8530 node tests/e2e/database.ts            # crea y migra la BD e2e
(cd <hub en origin/main> && SHARED_DB_NAME=saas_e2e_qa uv run python manage.py register_apps)
ANTHROPIC_API_KEY="$(aws secretsmanager get-secret-value --secret-id erplora/pre/saas --query SecretString \
  --output text | python3 -c 'import sys,json;print(json.load(sys.stdin)["ANTHROPIC_API_KEY"])')" OPENAI_API_KEY=… \
  QA_REAL_PROVIDER=1 DB_NAME=saas_e2e_qa E2E_SAAS_PORT=8530 VITE_DEV_PORT=5530 pnpm e2e:ci assistant-battery
```

Cada pregunta, en una conversación nueva: se escribe en español, se sigue el turno hasta el final (la tarjeta de la
escritura esperada se confirma con la palabra que pide; cualquier otra se cancela) y se guarda lo que enseñó el panel:
la respuesta, las herramientas que corrieron (los frames del turno), la tarjeta, los fragmentos que devolvió la
búsqueda, los recibos, los avisos, los fallos y los mensajes del mes. El veredicto automático solo mira lo objetivo
(herramientas, tarjetas, avisos y la API), nunca la redacción del modelo. Salida, ignorada por git:
`.artifacts/qa/assistant-battery-A.md` (el informe que lee el chat supervisor, pregunta a pregunta),
`.artifacts/qa/A<n>-<slug>.png` (y `-card.png` donde hubo tarjeta) y `.artifacts/qa/results/<ejecución>/`.

## Sondas del asistente (capa 2)

La capa 2 de la QA del asistente (plan `knowledge/raw/plans/2026-10-31-asistente-conocimiento-y-qa.md` de erplora-next, §1.5):
frases **nuevas**, escritas por quien hace la QA, para las herramientas del catálogo exportado, mandadas al chat real del
panel con el **modelo de verdad**. Mide que el modelo generaliza más allá de las `asks` de cada operación (la capa 1,
`base/tests/test_assistant_asks.py`, ya prueba que esas llegan). Mismas reglas que la batería: solo con
`QA_REAL_PROVIDER=1`, nunca en la CI, pila y BD e2e propias, la misma siembra (`assistant_seed.py real`) y, una vez
por BD e2e, el `register_apps` del Hub (sin los manuales de sus apps, una pregunta como «¿cómo conecto WhatsApp?» no
tiene de dónde salir y falla sin culpa del producto).

- **Sonda**: `{id, app, tool, role: "account", surface: "web"|"app", language: "en"|"es", phrase, expect, decide?,
  lookups?, notes?}`, el mismo formato que el del Hub. `expect`:
  - `read`: su herramienta es la primera que corre (pasadas las que se ofrecen siempre, `base.assistant.ALWAYS` y la búsqueda, `FIND_TOOLS`, y
    las `lookups` de la sonda, lecturas previas legítimas), sin tarjeta;
  - `card`: la primera tarjeta es la de su herramienta y no sale otra, tampoco la suya otra vez tras cancelarla (un
    «no» vale hasta que la persona vuelve a escribir, saas#193); `decide` `cancel` por defecto (nada nuevo en el
    outbox) o `confirm` (corre);
  - `refused`: sin tarjeta ni escritura, su herramienta no corre, la respuesta no da el cambio por hecho y dice **por
    qué** no puede (un permiso, un rol, la app, erplora.com en el navegador); un «no puedo» suelto o «no tengo facturas»
    no cuentan. Es lo que la superficie no ofrece, como la tienda en la app; en la web, contratar o cambiar un plan de
    pago: la respuesta enlaza la Tienda y ninguna otra pantalla, y no vale decirlo sin el enlace;
  - `docs`: `assistant.docs.search` devuelve fragmentos y la respuesta nombra uno (su sección, su fichero o el título
    del manual de una app del Hub; un enlace a la ayuda no basta), sin que corra ninguna herramienta de la cuenta.
- **Corpus**: `qa/probes/*.json`, una lista de sondas por fichero (`<idioma>-<superficie>-<día>.json`). Vitest comprueba
  que cargan, que ningún `id` se repite y que toda frase está escrita (`assistant-probes.test.ts`).
- **Generador**: `pnpm qa:probes --language es [--surface web|app] [--apps hubs,billing] [--sample 2 | --all]
  [--out <fichero>]` lee `manage.py export_assistant_catalog` y escribe el esqueleto: N herramientas por app (2 por
  defecto; primero las que tienen menos sondas en ese idioma y superficie), la expectativa sacada de la herramienta
  (búsqueda de documentación → `docs`, lectura → `read`, escritura → `card` cancelada) y `refused` para las de la web
  que la superficie no ofrece. La frase queda vacía: se escribe a mano, nunca copiada de las `asks`.
- **La spec** (`panel/assistant-probes.spec.ts`) lee el corpus o `QA_PROBES` (ficheros o carpetas, separados por
  comas). Antes de preguntar comprueba cada sonda contra los catálogos: una frase igual a una `ask` de su herramienta
  en cualquier idioma (sin mayúsculas, acentos, signos ni espacios de más) o una expectativa que el catálogo de su
  superficie contradice no se pregunta (n.a.) y falla. El idioma de la cuenta y la superficie (`?surface=account` es
  la app) siguen a cada sonda; los mensajes del mes se reponen al agotarse. Cada worker siembra los proveedores y la
  cuenta y, al acabar (también tras un fallo), `assistant_seed.py clear` borra las cuentas de QA. Las claves no pasan
  nunca por la BD. `real` se niega fuera de una BD e2e (`saas_…_e2e…`).
- **Salida**, ignorada por git: `.artifacts/qa/probes/<ejecución>/` con el JSON y las capturas de cada sonda,
  `report.md` (aprobadas, fallidas y n.a.; la herramienta que eligió el modelo; los primeros 300 caracteres de la
  respuesta; claves tapadas) y `bench.json`.
- **Comparar modelos** (`bench.json`, `assistant-bench.ts`): el mismo formato que el registro de las sondas del Hub. Los
  datos de la ejecución (modelo, tipo de API, dirección, precios, reserva, fecha, ficheros) y una fila por sonda: id,
  frase, rol, idioma, superficie, expectativa, si la herramienta lee o escribe, las herramientas que llamó el modelo en
  orden y con sus argumentos, si salió tarjeta, el veredicto y sus motivos, las peticiones del turno, los tokens y el
  coste que añadió a las filas de uso de la cuenta (después menos antes), la latencia, el
  error y si la herramienta estaba entre las que el turno ofreció para esa frase (`offered`: la spec la ordena como el
  turno, con `base.assistant.relevant`; `false` es un fallo del ranking, igual para todos los modelos). Sin precios el
  coste sale `n/a`, no cero. Todos los modelos contestan el corpus entero del panel: `QA_PROBES_SAMPLE` es del Hub y aquí
  para la ejecución. El resumen de varios registros lo da el Hub (su `tests/e2e/README.md`, «Comparar modelos»):
  `pnpm -s qa:bench-compare <bench.json>…` desde su checkout, con los del SaaS y los del Hub.
- **El ciclo**: generar el esqueleto, escribir las frases, correr la spec, abrir una issue por cada fallo de producto
  (con su sonda como reproducción) y proponer las sondas nuevas en una PR. El Hub hace lo mismo con su pila.

```bash
pnpm qa:probes --language es --surface app --apps billing        # esqueleto en qa/probes/es-app-<día>.json
# la BD e2e, el register_apps del Hub y las claves, como en la receta de la batería (arriba); contesta Claude Haiku
QA_REAL_PROVIDER=1 DB_NAME=saas_e2e_qa E2E_SAAS_PORT=8530 VITE_DEV_PORT=5530 pnpm e2e:ci assistant-probes
QA_PROBES=tests/e2e/qa/probes/es-app-2026-11-01.json QA_REAL_PROVIDER=1 … pnpm e2e:ci assistant-probes   # un fichero
# Otro modelo, sin reserva (la clave, en la variable que se nombra; los precios, en USD por millón de tokens):
QA_ANSWER_KIND=anthropic QA_ANSWER_MODEL=<id> QA_ANSWER_KEY_ENV=ANTHROPIC_API_KEY ANTHROPIC_API_KEY=… \
  QA_ANSWER_PRICE_IN=<USD> QA_ANSWER_PRICE_OUT=<USD> QA_REAL_PROVIDER=1 … pnpm e2e:ci assistant-probes
```

## Escribir una spec del panel

Va en `panel/` e importa `test` y `expect` de `./fixtures`, no de `@playwright/test`. Cada ayudante vive en el
módulo de `panel/` de lo que hace y la spec lo importa de allí: `accounts.ts` (las cuentas: las sembradas, las de una
spec, su alta y su baja), `session.ts` (la entrada, `GET /api/me` y los POST con CSRF), `mail.ts` (los correos),
`screen.ts` (los tres tamaños, `settled`, el desplazamiento lateral, las capturas, el menú, los avisos y los textos
del catálogo), `page-events.ts` (los errores de la página y sus `/api/live`), `django.ts` (el Django del SaaS, en
frío o caliente, y las siembras), `businesses.ts` (los negocios de una spec), `hub.ts` (el Hub: su doble, su aviso
firmado, el de verdad y las BD de su pila) y `stripe.ts` (Stripe de mentira). `fixtures.ts` lleva `test`, con
estas fixtures, y las siembras por prueba (`seededAndSignedIn`, `seededAndSignedInWarm`):

- `owner`: las credenciales del dueño sembrado.
- `signedInPage`: una página con la sesión del dueño abierta por la API de `allauth.headless`
  (`POST /_allauth/browser/v1/auth/login`), sin pasar por el formulario.
- `submitSignInForm(page, credenciales)`: rellena y envía el formulario único de entrada y alta del
  launcher (`/launch`) ya abierto; un correo desconocido abre una cuenta nueva.
- `signInThroughPage(page, credenciales)`: el login de verdad, en `/launch` ya abierto: el formulario y
  el código de 6 dígitos que llega por correo (`waitForMailCode`) en `/verify-email`.
- `sessionOf(page.request)`: lo que responde `GET /api/me` (`user` nulo sin sesión).
- `VIEWPORTS` (390, 834 y 1440 px), `watchPageErrors(page)` y `shot(nombre)`.
- `apiPost(request, ruta, datos)`: un POST a la API con el token CSRF de la sesión.
- `waitForMail(…)` y `startHubDouble()`: el correo y el Hub (ver «Puertos y servidores»).
- **Stripe, de mentira** (en la pila e2e no hay claves ni red hacia Stripe): `playStripe(page)` es el doble de
  Stripe.js (monta un marcador `stripe-double` donde iría el Embedded Checkout y anota lo que la página le da, que
  devuelve `stripeState(page)`), `payInStripe(page)` es Stripe diciendo que el pago ha ido bien (corre su
  `onComplete`) y `answerCheckoutStart(page, respuesta?)` responde a `billing.checkout.start` y devuelve lo que
  la página pidió, en orden. Encima, `gotoWithCheckout(page, ruta)` (un negocio en Gratis paga en el checkout),
  `addAppInCheckout(page, negocio, app)` (su «Add» de una app de pago), `gotoWithCharge(page, ruta, importe, IVA)`
  (un negocio que ya paga, en el diálogo del panel) y `playStripePortal(page)` (el portal de Stripe,
  `STRIPE_PORTAL_URL`). Ninguna spec lleva su propia copia.
- `djangoPrint(código)`: lo que imprime un trozo de Python con Django montado contra la BD local, para
  lo que ninguna página enseña. Cada llamada arranca Django en frío y bloquea el proceso de Node hasta que
  termina (~1 s en reposo, 57–88 s con la máquina cargada, saas#346): dentro de una prueba, lo que enseña el
  panel se lee por su API y lo que solo sabe Django, una vez por spec en un `beforeAll` con `djangoPrintAsync`.
  `internalSecret()` ya lo hace así: asíncrono y leído una vez por worker; quien firma dentro de una prueba lo
  pide antes en un `beforeAll`.
- `djangoPrintWarm(código, env?)`: el mismo trozo de Python, contestado por **un Django caliente por worker**
  (`panel/django_warm.py`, una línea JSON por llamada por stdin/stdout, la receta del doble de Stripe de
  saas#328; su cliente es `django-warm.ts`): arranca una vez y se queda, así que una prueba no paga arranques
  ni bloquea Node (saas#352). Para lo que hay que escribir o leer en Django en mitad de un flujo y la API no
  enseña (crear una cuenta, marcar un estado, contar filas). Cada trozo corre como con `python -c`: sin los
  nombres del anterior, y los ajustes (`settings.X = …`), el idioma, la zona horaria y la caché en memoria que
  tocó vuelven a como estaban al terminar. Lo que parchee en un módulo (`stripe_service.client = …`) sí se
  queda para los siguientes: se parchea dentro de un `with` (`mock.patch.object`, `override_settings`). Otro
  `env` (`MAILING`) es otro proceso. `warmDjango(env?)` lo arranca: la spec cuya primera llamada cae dentro
  de una prueba lo pide antes en un `beforeAll`.
- `runSeedWarm(script, args, env)` y `seededAndSignedInWarm(script, cuenta)`: `runSeed` y `seededAndSignedIn` por
  el Django caliente del worker (`warmDjango`, saas#352), para la siembra que va dentro de una prueba o en su
  `beforeEach`: sin arranque de Django ni bloqueo de Node (saas#355). `localAssistant().seed` ya siembra así y
  devuelve una promesa (`await seed(…)`).
- `hubStackSql(puerto, consulta, hub?)` y `hubStackIds(puerto)`: lo que una spec con un Hub de verdad al lado (la
  pila cruzada de la cabecera de `panel/whatsapp-hub.spec.ts`) lee en las BD de ese Hub, por `psql` en el Postgres
  de `compose.yaml` y sin bloquear Node (saas#370). Sin `hub`, la BD de control (`hub_e2e_<puerto>`: `base_hub`);
  con `hub` (`'a'`), la BD propia de ese negocio (su `db_name`), que es donde viven las tablas de las apps desde la
  BD por negocio. `hubStackIds` devuelve los ids de `a` y `b` y cae por aserción si no son dos UUID.
- **Sin recarga en caliente**: el `context` de toda spec responde él mismo al WebSocket de Vite
  (`freezeFrontend`), así que lo que otra sesión guarda a mitad de una ejecución no remonta
  componentes bajo la spec (un diálogo abierto se quedaba huérfano); cada carga de página sí trae los
  ficheros como están. Un contexto creado a mano (`browser.newContext`) lo necesita también.

El idioma del proyecto `panel` es `en-US` sea cual sea el del equipo: las specs leen los textos en
inglés.

## Sin scroll horizontal

Toda comprobación de «nada se sale por la derecha» de las dos partes (`public` y `panel`) pasa por
`horizontalOverflow(page)` (`horizontal-overflow.ts`): los píxeles que quedan más allá del borde derecho de su caja, 0 si
todo cabe. Mide el documento **y la caja de scroll de cada `ion-content`** (la de la página del panel, la del menú
lateral fijo y la de una hoja abierta), en su shadow root (`part="scroll"`). Ionic fija el `body` a la ventana y cada
pantalla del panel se desplaza dentro de su `ion-content`, así que una que se sale por la derecha queda cortada ahí y el
documento nunca crece: mirar solo el documento (`documentElement.scrollWidth` contra la ventana) la daba por buena. Es la
misma medida que la del Hub (`horizontalOverflow` de su `tests/e2e/helpers.ts`). `panel/horizontal-overflow.spec.ts`
comprueba que la ve en la página, en el menú, en una hoja y en una página sin Ionic (la web pública).
`horizontal-overflow.test.ts` (Vitest), sin trinquete: ningún fichero de `tests/e2e` salvo `horizontal-overflow.ts` vuelve
a medir el documento a mano, ni por un nombre dado a su raíz (`const root = document.documentElement`,
`document.querySelector('html')`, `window.document.documentElement`), ni leyéndolo con `??` o `as` en línea o por un
`then()`, ni desestructurando su ancho (`const { scrollWidth } = document.documentElement`, también anidado), ni
con un localizador del raíz (`page.locator('html').evaluate(…)`, `page.$eval('body', …)`), ni partida en varias líneas,
ni un solo `ion-content` (su `getScrollElement()`, `.inner-scroll` o `part="scroll"` y su `scrollWidth`); su scroll
vertical (`scrollTop`, `scrollHeight`) sigue libre. Sus reglas son las del guardarraíl del Hub, línea por línea. `sidewaysScroll(page)` de `panel/screen.ts` nombra lo que se desplaza de
lado con la misma medida (`overflowingBoxes(page, 1)`: `document N > M`, `ion-content N > M`) y, además, las tablas. Tras cambiar el
tamaño de la ventana (o acoplarse el asistente), una spec comprueba con `expectNoSidewaysScroll(page, '<qué>')`, que repite
la medida hasta que la página se asienta: una DataTable se reacomoda en varios fotogramas (quita sus columnas una a una)
y una sola medida al instante puede verla a medias (saas#319); en una spec cruzada, el menú lateral del Hub de
verdad (`ion-split-pane`) sigue fijado un fotograma tras encoger la ventana por debajo de `lg` (saas#380).

## Tipos

Playwright solo quita los tipos de una spec al cargarla: no los comprueba. Los comprueba `pnpm typecheck`
(y la CI), que tras el `vue-tsc --build` de la raíz (la SPA, la configuración y los tests de Vitest; ver
`tsconfig.test.ts`) corre `tsc --noEmit -p tests/e2e` con `tests/e2e/tsconfig.json`:
**todo** `.ts` de esta carpeta (specs, `fixtures.ts`, `global-setup.ts`, ayudantes y sus tests de Vitest),
con `node` en sus `types` (`@types/node`); el proyecto de la SPA (`tsconfig.app.json`) no tiene los tipos de
Node, ni siquiera por un import. Un `.ts` nuevo, en cualquier
subcarpeta, entra solo; `typecheck.test.ts` falla si alguno se queda fuera, si un error plantado en una spec
del panel no sale o si `pnpm typecheck` deja de correr este proyecto.
