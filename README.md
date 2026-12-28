# saas

`erplora.com` de ERPlora Next (repo `ERPlora/saas`; en local, `http://localhost:8001`). Los hubs son `<slug>.erplora.com`
(en local, `a.localhost:8000`) y `hubs.erplora.com` es el admin del Hub para el personal (PLAN §18;
en local, `hubs.localhost:8000`): los sirve el Hub (`ERPlora/hub`), nunca el SaaS. Planes: `../PLAN-SAAS.md` (contrato con el Hub en §2, flujos en §3, qué se
porta en §6).

## Fase 1 (S1): entrar y saltar a un hub

Solo lo que necesita el salto al Hub (PLAN-SAAS §2.1 y §3.1, pasos 4–6; PLAN §16.12):

- **Entrada en `/launch`** (Ioan, 2026-10-15; ver «SPA Ionic Vue» abajo): sin sesión, el lanzador es el
  propio login, un único formulario (`accounts/frontend/components/SignInForm.vue`) sobre `allauth.headless`
  en modo solo headless (`HEADLESS_ONLY = True`, PLAN-SAAS §2): allauth no sirve ninguna plantilla. El mismo
  formulario da de alta (ADR-0154): un correo sin cuenta crea la suya.
- **Código por correo en cada inicio de sesión** (segundo factor por email): tras la contraseña, allauth
  manda siempre un código de 6 cifras a la cuenta y se teclea en `/verify-email`. Una cuenta nueva (o una
  dirección nunca probada) recibe el código que prueba el correo (`verify_email`); cualquier otra, el código
  de inicio de sesión (`login_by_code`, `ACCOUNT_LOGIN_BY_CODE_REQUIRED = {"password"}`). Nunca dos códigos.
  Valores de allauth: 3 intentos y 3 minutos; el de inicio de sesión no se reenvía (allauth solo lo reenvía
  con el login solo-con-código encendido, que dejaría entrar sin contraseña): se pide otro iniciando sesión
  de nuevo. Google no pide código (ya es un inicio de sesión fuerte y prueba el correo).
- Las direcciones de antes, `/login`, `/accounts/login/` y `/accounts/signup/`, redirigen para siempre (301)
  a `/launch` en un solo salto, conservando `next` y el resto de la query; el resto de `/accounts/…` da 404.
- **«Continuar con Google»** (`allauth.socialaccount`, portado del SaaS anterior; ver «Google» abajo).
- `/launch` (página Ionic Vue `hubs/frontend/pages/LaunchPage.vue`, lee `hubs.business.list`): sin sesión,
  el formulario de entrada en la tarjeta del login de siempre (`AuthShell`); con sesión, sus negocios (crear
  el primero, la invitación pendiente, abrir uno o elegir entre varios). Con sesión y un `next` del propio
  sitio, va directo a `next`, como el login de plantilla. `GET /launch/` (la dirección de antes) solo redirige a `/launch`.
- `/login/error?code=…` (página Ionic Vue `LoginErrorPage.vue`): todo inicio de sesión o salto
  rechazado (`invalid_hub`, `not_a_member`, `google_link_refused`, `authentication_error`), con los textos
  de las plantillas que sustituye.
- `GET /hub-login/?hub=<slug>&next=<ruta>`: slug no válido → `/login/error?code=invalid_hub` (regla
  compartida con el Hub, `live.slugs`: una etiqueta DNS de 3 a 63 caracteres —1 en local, por los
  hubs `a` y `b`— y nunca un nombre reservado como `hub`, `www` o `admin`, salvo `erp`, el del negocio propio de
  ERPlora, solo para sus miembros); sin sesión →
  `/launch?next=…` (también mientras el código del login sigue pendiente); sin ser miembro → `/login/error?code=not_a_member&hub=<slug>`; si no, acuña un `AuthExchangeCode` (32 bytes, guardado como SHA-256, audiencia
  `hub-session`, 60 s, un uso) y responde un formulario auto-enviado (`POST` a
  `HUB_CALLBACK_TEMPLATE`, campos `code` y `next`).
- `POST /internal/auth/redeem` (servidor a servidor, firmado): cuerpo `{"code", "hub", "audience"?}`,
  cabeceras `X-Erplora-Timestamp` y `X-Erplora-Signature` (v1: HMAC-SHA256 hex de `"{timestamp}.{cuerpo}"`)
  o, si viene, `X-Erplora-Signature-V2` (cubre también método y ruta; entonces decide solo ella; el Hub manda
  las dos, `base/signing.signed_headers`), con `INTERNAL_SHARED_SECRET` o, durante una rotación, `INTERNAL_SHARED_SECRET_PREVIOUS`, ±300 s
  (`accounts/signing.py`, L1-A2). Sin `audience` es `hub-session` (un miembro entra en su hub);
  con `"hub-admin"` canjea el salto del personal al admin del Hub (ronda 13, PLAN §18). 200 →
  `{user_id, email, name, first_name, last_name, locale, role}` (`name` es el nombre completo de la cuenta o, sin
  él, su correo; `first_name` y `last_name`, los suyos por separado, vacíos si no los tiene; `hub_*` del miembro, o
  `platform_admin`/`platform_support` con `hub-admin`); 401 `unauthorized`; 400 `invalid_code` (también si `hub` no es un slug válido,
  es reservado (salvo `erp`) o es `hubs`, o si el código es de la otra audiencia) o `invalid_request`.
- **«Abrir en el admin del Hub»** (admin del SaaS, ronda 13, PLAN §18.1.6): en cada fila de
  `/admin/hubs/hubmember/` y en la página «Hubs» (`/admin/accounts/hubs/`, un hub por fila). El botón abre
  `<HUB_ADMIN_ORIGIN>/auth/login?hub=<slug>&next=/admin/hub/<slug>/`: el Hub ata el salto al navegador con su cookie
  `state` y lo manda a `/hub-login/?audience=hub-admin`, que acuña un código `hub-admin` (solo personal activo con rol
  de plataforma; sin ser miembro del hub) y responde el mismo formulario auto-enviado: `POST` a
  `HUB_ADMIN_CALLBACK_URL` con `code` y `next=/admin/hub/<slug>/`. Con
  `ACCOUNTS_MFA_ENABLED` activo exige además el segundo factor en la sesión (ver «Segundo factor (2FA)»).
- Cierre de sesión: `DELETE /_allauth/browser/v1/auth/session` (allauth.headless; el menú de usuario y la
  tarjeta del lanzador), y después `/launch`.

## SPA Ionic Vue (ronda 11): login

El SaaS es también una SPA Ionic Vue, igual que el Hub (`base/`, `frontend/main.ts`,
`vite.config.ts`, `<app>/frontend/`). Sus apps (`accounts/` Cuenta, `hubs/` Negocios y uso, `billing/`
Tienda, Facturación y Stripe, `fiscal/` la documentación fiscal de VeriFactu, más `apps/`, el catálogo de
módulos de la ronda 16, `support/`, el chat de soporte, y `public/`, la web pública) viven en la raíz, junto a `base/`: el SaaS no tiene carpeta de módulos (PLAN §20.2), y cada app
con `frontend/` se nombra en los globs de `frontend/main.ts` y en `FRONTEND_APPS` de `vite.config.ts`
(guardarraíles en `frontend/main.guards.test.ts` y `vite.config.test.ts`). Todas las páginas de cuenta son
Vue, sobre `allauth.headless` (cliente `browser`, `/_allauth/browser/v1/…`), en modo solo headless
(`HEADLESS_ONLY = True`): el formulario de `/launch`, `/login/error`, `/verify-email`, `/password/reset`,
`/password/reset/key/<clave>`, `/2fa/authenticate`, `/2fa` y `/reauthenticate`
(`accounts/frontend/routes.ts`; `/login` solo redirige a `/launch`). `LOGIN_URL` es `/launch`.

- Formulario de entrada (`accounts/frontend/components/SignInForm.vue`, dentro de `LaunchPage.vue` con el
  marco `AuthShell`): el de la plantilla de login del SaaS anterior (mismos msgids,
  `accounts/frontend/locale/{en,es}.json`). No pregunta si mantener la sesión: headless no recibe
  `remember` y toda sesión dura `SESSION_COOKIE_AGE`. Tras la contraseña va a `/verify-email` (el código
  por correo; la dirección viaja en el estado del historial, nunca en la URL) o a `/2fa/authenticate`; con
  sesión, vuelve a cargar `next` o el lanzador. «¿Olvidaste tu contraseña?» lleva a `/password/reset`, que
  manda por correo el enlace `/password/reset/key/<clave>` y vuelve con `?notice=password_reset`;
  «Continuar con Google» es un formulario `POST` normal al redirect de proveedor de headless
  (`/_allauth/browser/v1/auth/provider/redirect`, con el token CSRF de la cookie y `callback_url` =
  `next` o `/launch`), visible si `spa-config.googleEnabled`. Si Google vuelve con el login pendiente del
  segundo factor, el formulario sigue a `/2fa/authenticate` conservando `next`.
- `/verify-email`: la página de los dos códigos. Lee de la sesión cuál espera el login: `verify_email`
  (`POST …/auth/email/verify {key}`, con «Enviar un código nuevo») o `login_by_code`
  (`POST …/auth/code/confirm {code}`, sin reenvío: dice que se pide otro iniciando sesión de nuevo). Un
  código caducado o fallado tres veces (409) vuelve a `/launch?notice=code_expired`, que lo explica.
- `base`: `base.session.me` (ámbito = el usuario, `UserContextBuilder`), `GET /api/me`, el HTML de la
  SPA (`base/spa.py`, sobre `live.spa`) para toda ruta sin URL propia de Django y `/healthz` como
  primer middleware. Los iconos de la pestaña y de la pantalla de inicio del panel son los de la web pública
  (`img/favicon.ico` y `public/img/apple-touch-icon.png`), declarados en `LIVE["spa"]["icons"]`.
  Una ruta que nombra un fichero sin URL propia (`/favicon.ico`, `/wp-login.php`; `base.spa.NOT_A_FILE`) no es
  de la SPA: el 404 llano de Django, sin la SPA ni `csrftoken` (FIX-SAAS-SPA-STATIC-PROBES-SET-CSRF-COOKIE).
  Un stream vivo cuya sesión terminó (salir, «Cerrar las demás sesiones», contraseña nueva) acaba en su siguiente
  re-ejecución con `bye` (401 `base.session_ended`, el código del Hub) y la pestaña sale sola al login (ui#25).
- Los enlaces de los correos de allauth (`HEADLESS_FRONTEND_URLS`) son rutas de la SPA: `/password/reset`,
  `/password/reset/key/{key}` y `/launch` (el correo «no hay ninguna cuenta» de una recuperación invita a
  darse de alta, que es el mismo formulario). Sin `account_confirm_email`: el correo se confirma con un
  código, y allauth no construye ningún enlace.
- Vite en el puerto **5174** (el 5173 es del Hub; `VITE_DEV_PORT` lo mueve, para Django y Vite a la vez):
  `runserver` lo arranca (`--novite` lo omite). Dos SaaS a la vez: `tests/e2e/README.md`, «Dos SaaS a la vez».

## Segundo factor (2FA)

App autenticadora (TOTP) y códigos de recuperación con `allauth.mfa`, como el SaaS anterior
(`accounts/mfa.py`, tests en `accounts/tests/test_mfa.py` y, los de «Confiar en este navegador»,
en `accounts/tests/test_mfa_trusted_browsers.py`). `allauth.mfa` está siempre
instalado (su tabla existe siempre); lo enciende el flag `ACCOUNTS_MFA_ENABLED`, **apagado por
defecto en la fase 1**.

- **Encenderlo**: `ACCOUNTS_MFA_ENABLED=true` en `saas/.env` (o en el entorno del proceso) y
  reiniciar. Apagarlo es quitar la línea: las cuentas conservan sus autenticadores, pero ningún login
  pide el código.
- **Apagado** (por defecto): ningún login pide código, ni a una cuenta que ya tenga app
  (`MFAAdapter`). Los endpoints de 2FA responden 404: los de headless
  (`/_allauth/browser/v1/account/authenticators…` y `…/auth/2fa/…`) con el JSON `{"status": 404}`, que
  es como la SPA sabe que está apagado. El salto a un hub y el admin, como siempre.
- **Encendido**:
  - Una cuenta con app, tras la contraseña y el código por correo (o tras Google), queda pendiente del
    código de la app, en el orden de etapas de allauth: headless responde
    401 con el flujo `mfa_authenticate` pendiente y el código va a
    `POST /_allauth/browser/v1/auth/2fa/authenticate` (vale también un código de recuperación, de un
    solo uso). Una cuenta sin app entra como siempre.
  - «Segundo factor completado» (`mfa_completed`) = la cuenta tiene app **y** la sesión registra un
    código de uno de sus autenticadores, dado al entrar o al reautenticarse.
  - `/hub-login/`: si la cuenta tiene app y la sesión no completó el segundo factor (p. ej. entró por
    el `/admin/login/` de Django), no acuña código y redirige a
    `/reauthenticate?method=totp&flows=mfa_reauthenticate&next=<ruta y query>`, la página Vue que pide
    el código con `POST /_allauth/browser/v1/auth/2fa/reauthenticate` y vuelve a `next`. `flows` limita
    lo que ofrece: reautenticarse con la contraseña no completa el segundo factor. Una cuenta sin app
    salta como siempre.
  - «Abrir en el admin del Hub» (`hub-admin`) exige siempre el segundo factor completado: si no, no
    hay código, sale el mensaje «Activa la verificación en dos pasos y vuelve a iniciar sesión antes de
    abrir el admin del Hub.» y vuelve a la lista de pertenencias.
- `/admin/login/` nunca es el login de Django (no pediría ningún código), ni con el flag apagado: redirige a
  `/launch?next=…` (el formulario, con el código por correo en `/verify-email` y, encendido el flag, el de
  la app en `/2fa/authenticate`). No inicia sesión ni por `POST`; con sesión y sin permiso de admin, 403
  (el login devolvería a `/admin/` en bucle).
- **Activarlo un usuario** (con el flag encendido), en la SPA, `/2fa`: escanear el QR con la app (o
  teclear la clave manual), confirmar con un código y guardar los códigos de recuperación (10, de 8
  cifras, un uso cada uno). Al entrar, el código de la app o, sin el móvil, uno de recuperación. Para
  desactivarlo, `/2fa` pide antes reautenticarse. allauth no deja activarlo con un email sin verificar
  (409 `unverified_email`).
- Ajustes: `MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"]`, emisor `ERPlora`, ±1 periodo (30 s) de
  desfase del reloj del móvil; «Confiar en este navegador» 14 días con `MFA_TRUST_ENABLED`
  (`accounts/README.md`, «Segundo factor»); sin llaves de acceso (passkeys).

## Google

Mismo comportamiento que el SaaS anterior (ADR-0154; `accounts/{google,adapters}.py`, el botón en
`SignInForm.vue`), sobre allauth.headless. Google no pide el código por correo (`ACCOUNT_LOGIN_BY_CODE_REQUIRED`
solo cubre la contraseña):

- **Rutas**: `POST /_allauth/browser/v1/auth/provider/redirect` (el botón: `provider=google`,
  `process=login`, `callback_url` = la página a la que volver; un `GET` da 405, así que un enlace no
  inicia sesión a nadie) y `GET /auth/google/callback/`, con el nombre de allauth (`google_callback`)
  para que el `redirect_uri` de la autorización y el del canje del código sean los dos
  `/auth/google/callback/`. Ojo: en el SaaS anterior (allauth 65.18) la autorización salía con
  `/accounts/google/login/callback/` aunque la vista fijaba otra ruta.
- **Credenciales**: `GOOGLE_OAUTH_CLIENT_ID` y `GOOGLE_OAUTH_CLIENT_SECRET` (entorno o `saas/.env`,
  nunca una fila `SocialApp`). En local son opcionales: sin ellas el botón no aparece, las dos rutas
  dan 404 (el redirect, con el JSON de headless) y `check` lo avisa (`accounts.I001`). En producción (`DEBUG=False`) son obligatorias: sin
  ellas el proceso no arranca.
- **URI de redirección autorizadas** en Google Cloud Console (cliente OAuth «Aplicación web»):
  `https://erplora.com/auth/google/callback/` (producción) y
  `http://localhost:8001/auth/google/callback/` (local). No hace falta tocar `Site`: la URI se
  construye con el `Host` de la petición, y en producción con `https`
  (`ACCOUNT_DEFAULT_HTTP_PROTOCOL`). En local el SaaS vive en `localhost` y no en un subdominio
  porque Google rechaza las URI de subdominios de `.localhost` («must end with a public top-level
  domain»); como el login y `/hub-login/` comparten host, el salto a un hub local también se
  prueba entrando con Google.
- **Reglas**: ámbitos `profile email`, `access_type=online`, PKCE (`S256`), sin guardar tokens. Un
  Google cuyo email **verificado por Google** es el de una cuenta entra en ella y queda vinculado
  (se avisa al dueño por correo); si esa cuenta nunca verificó su email, allauth le borra la
  contraseña (defensa de allauth, igual que hoy: desde entonces, Google o «¿Has olvidado tu
  contraseña?»). Un email sin cuenta crea la suya y entra (alta abierta, ADR-0154), solo si Google lo
  verificó; si no, ninguna cuenta y `/login/error?code=authentication_error`, como cualquier otro fallo.
  allauth rechaza el proceso «conectar» con la sesión abierta (erplora-old/saas#2552): Google se vincula entrando con
  él. Cuenta → Seguridad no tiene botón «Conectar» (explica cómo se vincula), y un `process=connect` enviado
  igualmente acaba en `/login/error?code=google_link_refused`. Cancelar en Google vuelve al formulario de `/launch` conservando `next`, así que
  `/hub-login/?hub=…&next=…` sigue funcionando tras Google. «Confirma que eres tú» de una cuenta solo de
  Google es entrar otra vez con Google (el mismo redirect, de vuelta a la página).

## Protección contra bots: límites de intentos y reCAPTCHA (apagado por defecto, encendido en `prod`)

Ioan, 2026-10-22: «siempre que hay un form hay que meter recaptcha», «que no se vea en la pantalla» y «límites en
los registros de login para que no intenten sin parar». Vuelve reCAPTCHA, que ADR-0154 había retirado: ahora
**reCAPTCHA Enterprise por puntuación**, sin casilla ni puzle.

**reCAPTCHA nace APAGADO** (`RECAPTCHA_ENABLED` vale `False` por defecto) y se enciende por entorno: hoy está
encendido en `prod` y apagado en `pre` y en local: la QA de `pre` entra con navegadores ocultos y desde
servidores, que Google puntúa como programas. Se suma al
WAF del ALB (`ERPlora/aws`), que frena el tráfico sospechoso en el borde, y a los **límites de intentos** (abajo,
sin cambios), que frenan la fuerza bruta; no los sustituye.

- **Apagado** (`RECAPTCHA_ENABLED` ausente o `False`, lo normal en local): ningún formulario pide
  token ni se pregunta a Google; las páginas no cargan `enterprise.js` (no hay insignia) ni nombran a Google en la CSP
  ni en Trusted Types; `spa-config` no lleva `recaptchaSiteKey`. El
  registro avisa una vez por proceso (`recaptcha.disabled`).
- **Encenderlo**: `"RECAPTCHA_ENABLED": "true"` en la web (`saas`) de su entorno en `deploy/app-env.json` y
  desplegar; las dos claves (`RECAPTCHA_SITE_KEY` y `RECAPTCHA_API_KEY`) siguen en el secreto `erplora/<env>/saas`
  de Secrets Manager (`ERPlora/aws`). Solo la web pinta formularios: el worker y la migración lo dejan apagado.
  Encendido, sin alguna de las dos claves el proceso **no arranca**. En local, lo mismo en `.env`. Todo lo que sigue
  describe cómo funciona encendido.

- **Formularios cubiertos y su acción** (el token se pide para esa acción y el servidor la exige): entrar
  (`login`), crear cuenta (`signup`), «¿Has olvidado tu contraseña?» (`password_reset`), la nueva contraseña del
  enlace (`password_reset_confirm`), el código que confirma el correo (`verify_email`) y «Enviar un código nuevo»
  (`verify_email_resend`), el código de cada entrada (`login_code`), el de la app autenticadora
  (`mfa_authenticate`), el formulario de contacto (`contact`) y «Prueba la demo» (`demo_request`). Fuera, a
  propósito: «Continuar con Google» (lo comprueba Google), el selector de idioma y la búsqueda de la tienda (no
  crean nada) y los formularios del panel, que ya piden una sesión.
- **Cómo funciona**: la página carga `enterprise.js` de Google con la clave pública; al enviar, pide un token de
  la acción (el cargador y el token son de `@erplora/ui/sdk`, los mismos que usa el Hub; en la web pública los pide
  `frontend/recaptcha.ts` y en el panel los añade el `fetch` del cliente de allauth, `accounts/frontend/recaptcha.ts`)
  y lo manda en `recaptcha_token`. El servidor pregunta a Google con
  `live.recaptcha.verify_or_raise` antes de hacer nada: las puertas de allauth.headless en
  `accounts/bot_check.py` (400 `recaptcha_failed` en el sobre de allauth), contacto en `public/landing.py` y la demo
  en `public/demo.py` (`?state=unverified`). Se rechaza sin token, con un token no válido o de otro formulario y con
  puntuación por debajo de `RECAPTCHA_MIN_SCORE`. Quien bloquea Google con una extensión no puede enviar estos
  formularios: ve «No hemos podido comprobar que eres una persona. Vuelve a intentarlo.».
- **Si no se puede preguntar a Google** (tiempo agotado, red, 5xx o respuesta ilegible; un 4xx también): falla
  cerrado en todos los formularios **salvo** la entrada (`login`) y sus segundos factores (`login_code`,
  `mfa_authenticate`), que ya protegen la contraseña o el código y sus límites: pasan, con un ERROR
  `recaptcha.unavailable` (o CRITICAL `recaptcha.misconfigured` si Google contestó 4xx) y una cuenta por acción, para
  que una caída de Google no deje fuera a nadie, tampoco al personal (`fail_open_on_unavailable` de
  `live.recaptcha`). Un veredicto de Google (token no válido, de otra acción o puntuación baja) sigue rechazando ahí,
  y sin token tampoco se entra: si el navegador no puede cargar el script de Google, no hay token que mandar.
- **Runbook: salta `recaptcha.unavailable` o `recaptcha.misconfigured`** (CloudWatch, el registro de las tareas
  `saas*`; mientras dure, el alta, la contraseña olvidada, los códigos del correo, el contacto y la demo rechazan a
  todos). 1) `misconfigured` (4xx): la clave de la API (que exista, que esté restringida a «reCAPTCHA Enterprise API»
  y no a otra cosa), la facturación y la cuota del proyecto `erplora` en Google Cloud; con la clave mala o borrada,
  rotarla (abajo). 2) `unavailable` (tiempo, red, 5xx): el estado de Google Cloud (status.cloud.google.com,
  «reCAPTCHA Enterprise») y la salida a Internet de las tareas (NAT, grupos de seguridad); si es Google, esperar:
  la entrada sigue abierta. 3) Si el registro dice `let_through=True` durante mucho rato, la entrada funciona solo
  con contraseña, código y límites: vigilar `too_many_login_attempts` en el mismo registro. Nada de esto pide
  desplegar código.
- **Aviso**: el único aviso es la insignia que Google pinta abajo a la derecha (`.grecaptcha-badge`), sin frases,
  enlaces ni botones nuestros. Se ve solo donde hay un formulario protegido: en la web pública, el script se carga
  solo en la página que lo tiene; en el panel, `useRecaptcha` de `@erplora/ui/sdk` lo carga al mostrarse el
  formulario y oculta la insignia al pasar sin recargar a una pantalla sin formulario.
- **Claves** (proyecto de Google Cloud `erplora`, tipo «puntuación»): `RECAPTCHA_SITE_KEY` (pública; la de
  producción vale para `erplora.com`, `erplora.es` y sus subdominios, y hay otra para `localhost`) y
  `RECAPTCHA_API_KEY` (secreta, la de la API de evaluaciones). En `prod` y `pre` viven en Secrets Manager y la
  definición de tarea las pasa a **todas** las tareas `saas*`; solo se leen con `RECAPTCHA_ENABLED=true`. En local,
  en `.env` (ver `.env.example`): tener las claves ya no lo enciende, hace falta `RECAPTCHA_ENABLED=true`; encendido,
  el login local también pasa por Google, y un `runserver` que automatiza un navegador (la e2e del Hub contra
  `:8001`) lo deja apagado, porque Google puntúa bajo a un Chrome sin ventana. Los tests lo apagan siempre
  (`config/settings_pytest.py`) y el fixture `recaptcha` hace de Google; la e2e corre apagada, el valor por defecto, y
  con `E2E_RECAPTCHA=1` lo enciende contra su doble (`tests/e2e/README.md`, `:8018`).
- **`RECAPTCHA_MIN_SCORE`**: 0.5 por defecto (el umbral de Google: 1.0 casi seguro una persona, 0.0 casi seguro un
  bot); se sube o se baja por entorno sin desplegar código. Una clave nueva da 0.9 las primeras 48 horas.
  `RECAPTCHA_PROJECT` (`erplora`) y `RECAPTCHA_ENDPOINT` (la e2e lo apunta a su doble) completan los ajustes.
- **Rotar la clave de la API**: crear una clave nueva en Google Cloud (API keys, restringida a «reCAPTCHA
  Enterprise API»), ponerla en Secrets Manager (`RECAPTCHA_API_KEY`), forzar un despliegue nuevo de las tareas
  `saas*` y, cuando estén sanas, borrar la vieja en Google Cloud. La clave del sitio no se rota: si hiciera falta,
  se crea otra, se cambia `RECAPTCHA_SITE_KEY` igual y se borra la vieja tras el despliegue.
- **CSP** (solo encendido; apagado, ninguna nombra a Google): la del panel y la de la web pública admiten
  `script-src` `https://www.google.com/recaptcha/` y
  `https://www.gstatic.com/recaptcha/`, `frame-src` `https://www.google.com/recaptcha/` y
  `https://recaptcha.google.com/recaptcha/` y `connect-src` `https://www.google.com/recaptcha/`
  (`live.recaptcha.with_recaptcha`); el panel mantiene nonce, `'strict-dynamic'` y Trusted Types, con la política
  `goog#html` que crea el script de Google y, en la política `default`, solo sus dos rutas
  `https://www.google.com/recaptcha/` y `https://www.gstatic.com/recaptcha/` (`RECAPTCHA_SCRIPT_ORIGINS` de
  `@erplora/ui/sdk`, que `frontend/main.ts` da al shell; el resto de esos orígenes, no).
- **Límites de intentos** (`ACCOUNT_RATE_LIMITS`, `config/settings/accounts.py`; por dirección de red, la que el ALB vio,
  `public.client_ip`, y por cuenta, en la caché compartida): 30 entradas por minuto por dirección; 5 contraseñas
  equivocadas en 5 minutos por dirección y por cuenta (la buena devuelve su intento); 10 altas por hora por
  dirección; 10 enlaces de restablecer por hora por dirección y 5 por cuenta; 20 envíos por minuto del formulario
  del enlace; un código nuevo cada 10 s; y 10 códigos rechazados en 5 minutos por dirección (uno bueno no gasta:
  `code_attempts`, `accounts/bot_check.py`; además de los 3 intentos de cada código). El contacto (10 por hora) y
  la demo (3 demos nuevas por hora) siguen con su límite por dirección, que va antes que reCAPTCHA: lo frenado no
  gasta evaluaciones. Solo el Django del panel de la e2e sube los límites por dirección de la entrada y del alta
  (`E2E_RELAX_LOGIN_RATE_LIMIT`: todas sus specs entran y dan de alta sus cuentas desde `127.0.0.1`); producción no
  arranca con él.

## Panel único (ronda 17): Stripe, facturas y uso

El panel de `erplora.com` (Negocios · Tienda · Facturación · Cuenta; plan
`../knowledge/raw/plans/2026-10-13-panel-saas-unificado.md`, PLAN-SAAS §3.6). Detalle por app en
`accounts/README.md`, `hubs/README.md` y `billing/README.md`.

- **Variables nuevas** (todas con valor por defecto; en AWS, las claves de Stripe vienen de Secrets
  Manager): `STRIPE_SECRET_KEY` (en producción, **restringida** `rk_live_…`; con `sk_live_…`
  `check --deploy` falla con `billing.E001`), `STRIPE_PUBLISHABLE_KEY`, `STRIPE_WEBHOOK_SECRET`,
  `STRIPE_TIMEOUT_SECONDS`, `STRIPE_PORTAL_CONFIGURATION` (`bpc_…`; vacía, el portal no abre),
  `PLATFORM_INVOICING_ENABLED` (por defecto `false`: ninguna clave live cobra hasta que el hub de
  plataforma emite las facturas), `VIES_ENDPOINT`, `VIES_CONNECT_TIMEOUT_SECONDS`, `VIES_TIMEOUT_SECONDS`,
  `VAT_CHECK_RATE`, `VAT_CHECK_GLOBAL_RATE`, `PROMO_CHECK_RATE`, `INTERNAL_SHARED_SECRET_PREVIOUS` y el dominio propio de
  un negocio (`CUSTOM_DOMAINS_ENABLED`, `CUSTOM_DOMAINS_LISTENER_ARN`, `CUSTOM_DOMAINS_TARGET_TEMPLATE`,
  `CUSTOM_DOMAINS_MAX_CERTIFICATES`).
- **Proceso `saas-worker`** (`python manage.py run_worker`, `base/worker.py`; saas#305, servicio de `ERPlora/aws`
  aws#59, una tarea, sin balanceador): siempre encendido y de un hilo. Entrega al Hub lo de WhatsApp en cuanto vence
  su espera (lo despierta el `NOTIFY whatsapp_delivery` tras el COMMIT, o la hora del siguiente reintento) y corre
  `reconcile_hub_states` y `reconcile_platform_invoices` cada 15 minutos (:00, :15, :30, :45 UTC), cada pasada bajo
  su lock. Entre despertares no consulta la base de datos (Aurora puede bajar a su mínimo). Usa 2 conexiones: la de
  Django y la de su `LISTEN`. Una pasada que revienta, o una reconciliación que deja algo pendiente, escribe una línea
  ERROR que empieza por `saas.worker.pass_failed task=<nombre>` (el filtro de métrica de `aws` la busca) y el proceso
  sigue; `SIGTERM` acaba la llamada en curso y sale con 0. Cada reconciliación tiene 50 s por ronda
  (`base.worker.ROUND_BUDGET`) y oye la parada entre dos negocios: lo que no entra va en la ronda siguiente (línea INFO
  `saas.worker.pass_cut`, no un error). Señal de vida: `saas.worker.alive` (INFO) al arrancar y en cada ronda de 15
  minutos, para la alarma de ausencia de logs de `aws`. Los comandos `whatsapp_deliver`, `reconcile_hub_states` y
  `reconcile_platform_invoices` siguen para lanzarlos a mano y comparten la pasada con el proceso. En local:
  `uv run python manage.py run_worker` (Ctrl-C para). Lleva además el correo del **chat de soporte**: envía cada mensaje en
  cuanto se escribe (`NOTIFY support_queue`) y avisa al Hub de cada respuesta, y durante sus esperas mira cada minuto el
  buzón del chat, sin consultar la base mientras no haya un correo que conteste a algo (`support/WORKBOOK.md`, «Para quien
  lo mantiene»). Los dos fallos que necesitan a alguien salen con la misma línea: `task=support_deliver` (un correo que no
  sale) y `task=support_mailbox` (un buzón que no contesta o un correo que no se pudo leer).
- **Buzón del chat de soporte** (`SUPPORT_CHAT_EMAIL`, `SUPPORT_CHAT_EMAIL_PASSWORD`, `SUPPORT_CHAT_SMTP_HOST`/`_PORT`,
  `SUPPORT_CHAT_IMAP_HOST`/`_PORT`): las pone Terraform (`ERPlora/aws`) en `saas` y `saas-worker`. Sin dirección o sin
  contraseña, el correo del chat sale por el de la plataforma y no se lee ningún buzón. Para probarlo entero en local basta
  un servidor de correo propio con STARTTLS e IMAPS; nunca el buzón de producción, porque quien lo lee se lleva sus
  respuestas.
- **Tareas programadas** (`saas-cron`, `stacks/prod/scheduler.tf` de `ERPlora/aws`, horas en UTC): `sweep_unpaid`
  (cada hora, :05), `check_custom_domains` (cada hora, :25; con `CUSTOM_DOMAINS_ENABLED` apagada no hace nada),
  `push_hub_snapshots` (00:30), `collect_hub_usage` (01:15) y `report_seal_expiry` (07:00); las demás de cada app,
  en su README. En `saas-migrate`, tras `migrate`: `seed_taxonomy`, `init_cookie_groups`
  y `check --database default` (`stacks/prod/apps.tf`); `sync_hub_plans` ya no se llama (ERPlora/aws#4, mergeada el
  2026-10-15). Las cinco de arriba y `seed_taxonomy`, idempotentes y con advisory lock (una segunda ejecución vuelve
  al momento).
- **Planes**: viven solo en la base de datos y se mantienen en el admin de Django (`/admin/hubs/plan/`). La
  siembra inicial es la migración `hubs/0013_plans_in_the_database` (siete planes: Free, Starter y Standard
  en venta, Pro, Enterprise y Max `upgrade_only`, y `payment-test` interno), sin periodo de prueba; ningún
  despliegue los vuelve a escribir. `sync_hub_plans` es desde el 2026-10-15 un comando vacío (no siembra ni toca la
  BD; `--update` se acepta y se ignora). Se quedó porque la tarea `saas-migrate` lo llamaba hasta ERPlora/aws#4; desde
  entonces ninguna tarea lo llama (revisiones activas de `erplora-prod-saas-migrate` y `erplora-pre-saas-migrate`,
  leídas el 2026-11-11) y el comando vacío sigue en el repo, por borrar.
- **Local**: con claves de prueba de Stripe en `.env` y `stripe listen --forward-to
  localhost:8001/webhooks/stripe/` (su `whsec_…` en `STRIPE_WEBHOOK_SECRET`); sin clave, la Tienda dice que
  los pagos no están disponibles (503 `billing.payments_unavailable`).

## Documentación fiscal (VeriFactu): `fiscal/`

La autorización que firma un negocio para que ERPlora remita sus registros VeriFactu a la AEAT (Anexo I del
convenio 017, representación directa; plan `../knowledge/raw/plans/2026-10-15-saas-revision-documentacion-fiscal.md`).
El cliente la sube desde el módulo VeriFactu de su Hub, que la envía firmada a
`POST /internal/hubs/{id}/representation` (hasta cuatro PDF de 5 MB en base64; el cuerpo lo lee la propia
vista, con su tope de 32 MB, y el resto del sitio conserva el de Django); `GET /internal/representation/model`
sirve el modelo, relleno con los datos del negocio que el Hub manda en la consulta (`taxpayer_tax_id`,
`taxpayer_name`, `municipality`, `street`, `number`; `fiscal/schemas.py`) y en blanco sin ellos. El staff la revisa en `/admin/fiscal/representationgrant/` (aprobar, devolver o
retirar, siempre con motivo para el cliente, por los servicios de `fiscal/services/`); el grupo `support`
solo la ve. El estado viaja al Hub en la foto (`verifactu.representation` de `PUT /internal/hubs/{id}/state`)
y el panel lo enseña en la ficha del negocio (`fiscal.representation.status`).

- **Variable**: `FISCAL_DOCUMENTS_KEY`, clave Fernet con la que se cifran los documentos en la BD
  (`fiscal/crypto.py`). Obligatoria en producción (Secrets Manager): un documento guardado con una clave
  perdida se pierde; `check` avisa si no es una clave Fernet (`fiscal.E001`). Con `DEBUG` hay una clave local
  fija.

## Entornos y ramas: `prod` y `pre`

Las políticas del SaaS son explícitas (PLAN-SAAS, ronda 2026-11-09b), no se deducen del nombre
del entorno ni de la rama:

- `CACHE_KEY_PREFIX`: `saas` en prod, `pre-saas` en pre; obligatorio sin `DEBUG`.
- `STRIPE_EXPECTED_MODE`: `live` en prod, `test` en pre; obligatorio sin `DEBUG`, solo admite esos
  dos valores. Las claves secretas y públicas deben coincidir con el modo; live exige `rk_live_`.
  `DEBUG` no evita esta comprobación. Se mantienen `billing.E001`, `billing.E002` y `billing.E003`.
- `PUBLIC_INDEXING_ENABLED`: `true` en prod, `false` en pre; ausente, `false`.
- `AEAT_PRODUCTION_ENABLED`: `true` en prod, `false` en pre; ausente, `false`. Solo permite el destino
  `production`, no lo selecciona ni cambia el destino `testing` de las demos.

Con `DEBUG=True` basta el entorno local habitual: los defaults son `local-saas`, `test`, `false` y
`false`, sin necesitar las cuatro variables. Sin claves Stripe los pagos siguen no disponibles.
Los valores inválidos impiden arrancar; no hay fallback ante una errata.

`ERPLORA_ENVIRONMENT` se conserva únicamente como etiqueta `prod`/`pre` de la métrica CloudWatch
`ERPlora/CustomDomains CertificatesAttached`: la alarma existente busca `Environment=prod`.
No decide ninguna de las cuatro políticas. El Hub conserva su variable y comportamiento.

**Orden de transición** (PLAN-AWS, ronda 2026-11-09b): primero el `apply` de ERPlora/aws#66, que da las
cuatro variables a todas las tareas del SaaS (web, worker, migración y, en prod, `saas-cron`) de prod y pre;
después el despliegue de este código. Fuera de `DEBUG`, sin prefijo o modo no arranca, así que
`docker/image.test.sh` comprueba la imagen con ellos y sin cada uno. Sin uno de los dos booleanos sí
arranca, con él en `false` y sin avisar: en prod, cada registro de los hubs para la AEAT de producción
recibiría el 409 `environment_not_allowed` y erplora.com saldría de los buscadores. Por eso
`.github/scripts/ecs_deploy.py` rechaza, sin registrar nada, una revisión cuyo contenedor del SaaS se quede
sin `CACHE_KEY_PREFIX` o sin una de las otras tres, en `environment` o en `secrets`.

**Los ajustes viajan con el código** (`deploy/app-env.json`). Los ajustes del SaaS que no son secretos van en
ese fichero, por entorno y por familia de tareas (`saas`, `saas-cron`, `saas-migrate` y `saas-worker`; `pre` no
tiene `saas-cron`): `STRIPE_EXPECTED_MODE`, `PUBLIC_INDEXING_ENABLED`, `AEAT_PRODUCTION_ENABLED` y
`PLATFORM_INVOICING_ENABLED` en todas, y en la web (`saas`) `MICROSOFT_STORE_APP_ID`, `WHATSAPP_WEBHOOK_OVERRIDE_URL`
(hoy solo en `pre`: la dirección propia de los avisos de WhatsApp), `RECAPTCHA_ENABLED` (`true` en `prod` y
`false` en `pre`: la comprobación de reCAPTCHA de los formularios públicos) y, solo en prod, `GA_MEASUREMENT_ID`. Cambiar
uno es cambiar el fichero y desplegar. `CACHE_KEY_PREFIX`, las direcciones y los
secretos siguen en `ERPlora/aws`. El despliegue (`ecs_deploy.py`, con `.github/scripts/app_env.py`) lee el
fichero **del commit que despliega** y, antes de registrar nada, rechaza:

- un entorno, una familia o una variable que no conoce, un valor que no es texto o no es de su tipo y un nombre
  con pinta de secreto (ningún mensaje repite el valor: el repositorio es público);
- en `pre`, cualquier cosa que no sea `STRIPE_EXPECTED_MODE=test` y las otras tres en `false`, y Analytics fuera
  de la web de prod; las cuatro, explícitas en cada familia y con el mismo valor en todas las de un entorno;
- una variable del fichero que `ERPlora/aws` da como secreto a esa familia (un solo dueño por variable: fuera de los
  secretos, `ERPlora/aws` no fija ninguno de estos ajustes, solo pasa a sus revisiones los del `app_env` vigente,
  `/erplora/<entorno>/saas/app_env`);
- en prod, cambiar `PLATFORM_INVOICING_ENABLED`, `AEAT_PRODUCTION_ENABLED` o `STRIPE_EXPECTED_MODE` respecto al
  `app_env` vigente sin confirmarlo: un push así no despliega, y se despliega a mano (`deploy.yml`,
  `workflow_dispatch`) con `confirm_protected` = `VAR=valor` de cada cambio, separados por comas;
- en prod, cobrar de verdad (`PLATFORM_INVOICING_ENABLED=true`) si la última revisión de `erplora-prod-hub` o de
  `erplora-prod-worker` no lleva `VERIFACTU_PRODUCTION_ENABLED=true`.

Después aplica a cada familia los ajustes del fichero (quita de la revisión todo ajuste que el fichero ya no trae,
también uno que el `app_env` vigente no nombra porque lo dejó una vuelta atrás o un despliegue que falló después de
registrar) y, cuando los servicios corren las revisiones nuevas, escribe los ajustes en `app_env` y la imagen en
`image_tag`: Terraform relee los dos, así que sus revisiones, y con ellas las tareas programadas, los conservan.
Un commit anterior al fichero (una release antigua que se vuelve a desplegar) se despliega con los ajustes vigentes, y
el despliegue lo avisa.

**Volver atrás** (`rollback.yml`, `ecs_rollback.py` con `.github/scripts/app_env_rollback.py`) pone `saas` y
`saas-worker` en su revisión anterior, que corre con los ajustes con los que se registró, no con el fichero. Por eso,
antes de mover nada, lee esos ajustes del contenedor de la app de cada revisión de destino y les pasa las mismas
comprobaciones que el despliegue al fichero: las de `pre`, Analytics solo en la web de prod, el mismo valor de cada
política en las familias que vuelven y, en prod, cobrar de verdad solo con el Hub registrando en producción y
`confirm_protected` para cada protegido que cambie respecto al `app_env` vigente. Si algo no pasa, no cambia nada.
Cuando los servicios corren las revisiones anteriores, escribe en `app_env` los ajustes de las familias que volvieron
(las demás, `saas-cron` y `saas-migrate`, siguen en su revisión y conservan los suyos) y después la imagen en
`image_tag`.

En `pre` (`pre.erplora.com`, cluster `erplora-pre`, mismo ALB, Aurora y Valkey que prod):

- la caché de Valkey usa el prefijo `pre-saas` (prod, `saas`): no comparten límites ni claves;
- nada se indexa: `robots.txt` responde `Disallow: /` sin `Sitemap`, toda respuesta lleva `X-Robots-Tag:
  noindex, nofollow, noarchive` e `indexnow_submit` falla;
- Stripe va solo en modo test: una clave live (`sk_live_`, `rk_live_` o `pk_live_`) falla `check --deploy`
  (`billing.E002`) y la pasarela no la usa (503, como sin clave). Detalle en `billing/README.md`;
- las direcciones son las de pre, por entorno (las pone `ERPlora/aws`, `stacks/prod/pre_apps.tf`): `PUBLIC_HOST`
  (`pre.erplora.com`), `HUB_CALLBACK_TEMPLATE` (`https://{slug}.pre.erplora.com/auth/callback`),
  `HUB_ADMIN_CALLBACK_URL` y `HUB_STATIC_BASE_URL` (`hubs.pre.erplora.com`), `HUB_INTERNAL_URL`
  (`http://hub-pre.erplora.internal:8000`), BD `pre_saas` con los roles `pre_saas_app` y `pre_saas_migrator`,
  y HSTS de un día.

**Flujo de ramas** (CI/CD):

1. Se trabaja en una rama propia; cada push corre `test / test` (`ci.yml`, que llama a `test.yml`).
2. Si `pre` avanzó, se integra `origin/pre` en la rama y se empuja otra vez.
3. Con el check en verde, `git push origin <rama>:pre` (fast-forward). `deploy.yml` prueba, construye la imagen
   en `erplora/saas-pre` y despliega `saas-pre` y `saas-worker-pre` (`ecs_deploy.py` con `ENVIRONMENT=pre`: cluster
   `erplora-pre`, familias `erplora-pre-saas`, `erplora-pre-saas-migrate` y `erplora-pre-saas-worker`, sin
   `saas-cron`; `/erplora/pre/saas/image_tag`). Si pre estaba apagado, lo enciende. Sin release. Si no existiera la
   familia `erplora-<entorno>-saas-worker`, el despliegue (y `rollback.yml`) la saltaría con un `::warning::` y
   seguiría; cualquier otro error al leerla lo para. Desde aws#59 (mergeada el 2026-11-05) existen las dos,
   `erplora-prod-saas-worker` y `erplora-pre-saas-worker`.
4. Probado, PR `pre` → `main` con «Create a merge commit»: despliega prod como siempre, con su release
   `saas-v…`.
5. Después, `git push origin main:pre` (fast-forward) para que `pre` no se separe de `main`.

Relanzar pre: `gh workflow run deploy.yml --repo ERPlora/saas --ref pre -f environment=pre`. Volver a la revisión
anterior: `gh workflow run rollback.yml --repo ERPlora/saas --ref pre -f environment=pre -f confirm=ROLLBACK`
(en prod, `--ref main -f environment=prod` y, si la vuelta atrás cambia un protegido,
`-f confirm_protected=PLATFORM_INVOICING_ENABLED=false`, por ejemplo). Una ejecución manual tiene que nombrar el entorno de su rama, y
las releases solo se redespliegan en prod (`.github/scripts/deploy-env.sh`). prod y pre no se esperan entre
sí: el grupo de concurrencia es por rama.

**Desplegar desde el Mac.** Cuando las máquinas de GitHub no arrancan los trabajos (el presupuesto de Actions de la
organización, agotado), `.github/scripts/local_deploy.py` hace el mismo despliegue que `deploy.yml`, con los mismos
scripts y las mismas guardas:

```bash
python3 .github/scripts/local_deploy.py prod --dry-run   # ensayo: dice qué haría y qué lo impide, sin escribir nada
python3 .github/scripts/local_deploy.py prod             # la cabeza de main en producción, con su release
python3 .github/scripts/local_deploy.py pre              # la cabeza de pre en pre.erplora.com
```

- **Qué necesita:** `git`, `gh` con la sesión iniciada, Docker en marcha y el perfil de la CLI de AWS del entorno,
  `local-deploy-saas` (prod) o `local-deploy-saas-pre`. Cómo se crean los dos perfiles, en
  [`docs/local-deploy.md` de `ERPlora/aws`](https://github.com/ERPlora/aws/blob/main/docs/local-deploy.md). Cada uno
  tiene los permisos del rol con el que GitHub despliega ese entorno, y ninguno más. La sesión se llama
  `deploy-<commit>`, que es lo que enseña CloudTrail.
- **Qué despliega:** un commit que ya está en `origin/main` (prod) o en `origin/pre` (pre), en un clon limpio que borra
  al acabar; nada de la copia local entra. Tras el entorno se puede nombrar un commit anterior de la rama. Las variables
  del repo las lee de GitHub en el momento.
- **Las pruebas:** igual que el workflow, no despliega un commit sin el check `test / test` en verde. Con el
  repositorio privado no hay cola de fusión, y el commit que deja una fusión en `main` no lo trae: se crea una rama en ese
  commit, `ci.yml` lo prueba en el runner propio y, en verde, la rama se borra. El propio aviso da la orden que la crea.
- **Un despliegue cada vez:** no empieza si en GitHub corre un despliegue o una vuelta atrás de esa rama, ni si en el Mac
  ya hay otro del mismo entorno. GitHub no ve el del Mac: mientras dure, no se lanza ninguno allí.
- **Congelar:** con `deploy.yml` desactivado en GitHub tampoco se despliega desde el Mac.
- **Un ajuste protegido** de `deploy/app-env.json` se confirma con `--confirm-protected VAR=valor`, como en `deploy.yml`.
- **Cuando falla,** sale con un código distinto de cero y la línea `::error::` dice en qué paso. Se puede repetir: la
  imagen que ya está en ECR y la release del commit se conservan. Volver a una release o a la revisión anterior sigue
  siendo de `deploy.yml` y `rollback.yml`.

**Guarda de entorno.** `ecs_deploy.py` y `ecs_rollback.py` solo copian o restauran revisiones con la etiqueta
`Environment=<entorno>` y los roles `erplora-<entorno>-*`; si no, fallan sin registrar ni cambiar nada (el rol
de despliegue de un entorno puede registrar revisiones en cualquier familia: `ecs:RegisterTaskDefinition` no
admite recurso). Por eso el primer despliegue de prod con esta CI exigió antes el `apply` de `ERPlora/aws` que
etiqueta las revisiones de prod (paso H1 del plan).

**Variables del repo:** `AWS_REGION`, `ALB_DNS_NAME` (el mismo ALB para los dos), `AWS_DEPLOY_ROLE_ARN`
(`gha-deploy-saas`, confía en `main`), `AWS_DEPLOY_ROLE_ARN_PRE` (`gha-deploy-saas-pre`, confía en `pre`) y,
opcional, `BUILD_RUNNER`. Sin la variable del entorno, el despliegue falla; nunca toma la del otro.

## Operación

### Primer indexado de la documentación del asistente del panel (`index_docs`)

El asistente del panel busca en la documentación de ERPlora (`assistant.docs.search`, ASSISTANT-F27) sobre el
índice que llena `index_docs` (`assistant/README.md`). Se programa a diario a las 06:50 UTC en `saas-cron`
(`index-docs-daily`, ERPlora/aws#28); siempre tras el
primer despliegue con la migración `assistant/0004_doc_chunks`, se lanza una vez a mano como tarea suelta de
`erplora-prod-saas-cron` (la imagen desplegada, con la red del servicio `saas`). No llama a ningún proveedor ni
necesita una clave: la búsqueda es la de texto completo de Postgres. Es idempotente (solo escribe lo que cambió) y toma
el advisory lock de su nombre. Tiene que acabar con `exitCode` 0; la salida, una línea por fuente con lo escrito y lo
borrado (`assistant.index_docs source=… chunks=… written=… deleted=…`), queda en `/ecs/erplora-prod-saas-cron`:

```bash
NET=$(aws ecs describe-services --cluster erplora-prod --services saas --region eu-west-1 --query 'services[0].networkConfiguration' --output json)
OVR='{"containerOverrides":[{"name":"saas-cron","command":["python","manage.py","index_docs"]}]}'
TASK=$(aws ecs run-task --cluster erplora-prod --launch-type FARGATE --task-definition erplora-prod-saas-cron --network-configuration "$NET" --overrides "$OVR" --started-by manual --region eu-west-1 --query 'tasks[0].taskArn' --output text)
aws ecs wait tasks-stopped --cluster erplora-prod --tasks "$TASK" --region eu-west-1
aws ecs describe-tasks --cluster erplora-prod --tasks "$TASK" --region eu-west-1 --query 'tasks[0].containers[0].exitCode'
aws logs tail /ecs/erplora-prod-saas-cron --since 30m --region eu-west-1 | grep assistant.index_docs
```

**Requisito en un entorno nuevo**: la extensión `vector` tiene que existir antes de `saas-migrate`, porque las
migraciones `assistant/0004_doc_chunks` y `0005_drop_doc_chunk_hnsw` la usan aunque la búsqueda ya no lo haga. En Aurora no es de
confianza (solo `rds_superuser`; el rol de `saas-migrate` no puede, «permission denied to create extension "vector"»):
la crea, como usuario maestro, el arranque de plataforma del Hub (`bootstrap_databases`, PR
`fix/bootstrap-saas-vector-extension`) en `saas` y `pre_saas`, desplegado antes que la migración
`assistant/0004_doc_chunks`.

`--dry-run` cuenta lo que escribiría y borraría sin escribir nada. En pre no hay `saas-cron`: lo mismo con el cluster `erplora-pre`, la familia
`erplora-pre-saas-migrate` (contenedor `saas-migrate`) y la red de su servicio `saas-pre`.

### Lo que la gente pide al asistente del panel y su catálogo para la QA (`export_assistant_catalog`)

Cada herramienta del asistente del panel dice en `ai=AI(…, asks={"en": (…), "es": (…)})` cómo la pediría una persona
en el chat («créame otro negocio en Valencia», «¿cuánto pago al mes?», «download last invoice»), nunca con el nombre
de la operación ni de la pantalla (plan del asistente de 2026-10-31, §3). `LIVE_ASSISTANT_ASKS_REQUIRED` lista todas
las apps con herramientas (`accounts`, `apps`, `assistant`, `billing`, `hubs`): `manage.py check` falla (`live.E020`)
si una herramienta suya no dice al menos dos frases por idioma. La capa 1 de la QA
(`base/tests/test_assistant_asks.py`, sin modelo ni red) pasa cada frase por la selección de un turno con el catálogo
real de la cuenta (dueño y empleado, en la web y en la superficie de cuenta de la app) y exige que su herramienta salga
entre las 10 primeras; una frase natural que no llega se arregla en su causa (la descripción, las palabras de la app o
`SYNONYMS`/`VERBS` de `live`), nunca retorciendo la frase. El panel tiene un solo rol, `account`: quién puede actuar
sobre un negocio lo decide cada operación, así que el catálogo del dueño y el del empleado son el mismo.

El turno y la capa 1 ordenan con lo mismo, de `base/assistant.py`: `ALWAYS`, las palabras de pantalla del panel,
`SYNONYMS` (lo que una palabra nombra solo en el panel: «mi tienda», «otra tienda», «la tienda vieja» y «shop» son un
negocio; «la tienda» a secas es la pantalla Tienda; «cuenta» ya es la pantalla Cuenta y no lleva grupo) y `HOWTO` (una
pregunta de «cómo se hace» va a la búsqueda en la documentación, `assistant.docs.search`). La capa 1 avisa
(`AsksReach`, solo información) de cuántas frases de cada app e idioma llegan a su herramienta sin contarse a sí mismas
(`own_asks=False`, como llegaría la frase nueva de una persona), y exige que lleguen así las que solo llegan por lo
que `live` lee desde live#22 o por las palabras del panel (`REACH_ON_OTHERS`; diez se quedaron fuera de las frases
hasta entonces).

La capa 2 (QA con el modelo real) lee el catálogo de un rol en JSON:

```bash
uv run python manage.py export_assistant_catalog --language es                      # la cuenta en la web
uv run python manage.py export_assistant_catalog --language en --surface app        # sin la Tienda
uv run python manage.py export_assistant_catalog --language es --apps hubs,billing
```

## Arrancar en local

Postgres del `compose.yaml` raíz (BD `saas`). El SaaS lee solo el entorno del proceso y
`saas/.env`, nunca el `.env` raíz (su `DB_NAME` es el del Hub). `DEBUG` está apagado por defecto
(producción): en local, `cp .env.example .env`, que lo enciende (`DEBUG=True`); `demo_seed` se niega a
correr sin él. Los tests no lo necesitan: `pytest.ini` usa `config/settings_pytest.py`. Variables propias:
`INTERNAL_SHARED_SECRET` (por defecto local, la misma que el Hub; `INTERNAL_SHARED_SECRET_PREVIOUS`, vacía
salvo durante una rotación), `HUB_CALLBACK_TEMPLATE`
(`http://{slug}.localhost:8000/auth/callback`), `HUB_ADMIN_CALLBACK_URL`
(`http://hubs.localhost:8000/auth/callback`; en producción `https://hubs.erplora.com/auth/callback`),
`FISCAL_DOCUMENTS_KEY` (con `DEBUG`, una clave local; ver «Documentación fiscal») y, para ver el botón de
Google,
`GOOGLE_OAUTH_CLIENT_ID`/`GOOGLE_OAUTH_CLIENT_SECRET`; ver `.env.example`. El
segundo factor se enciende con `ACCOUNTS_MFA_ENABLED=true` en `saas/.env` (por defecto `false`;
ver «Segundo factor (2FA)»).

**Correo en local**: con `DEBUG`, cada correo del SaaS queda en un fichero de `saas/.mail/` (fuera de
git; `EMAIL_FILE_PATH` cambia la carpeta y `EMAIL_BACKEND` el backend, p. ej. la consola). El código de
login se lee de ahí: el fichero más reciente para esa dirección, con las 6 cifras solas en su línea. Las
e2e (también las del Hub) lo leen con `readMailCode({ dir, to, since })` de `@erplora/ui/testing/mail`.

**Usuarios QA**: el `.env` raíz de erplora-next los lista (`QA_OWNER_*`, `QA_EMPLOYEE_*`,
`QA_PLATFORM_*` de `demo_seed`; `QA_BILLING_*`, `QA_STORE_*` y `QA_PANEL_PASSWORD` de las semillas de
`tests/e2e/panel/`), con los mismos valores que las semillas usan por defecto. Exportados
(`set -a; . ../.env; set +a`), las semillas y las e2e los usan; sin exportar, valen esos mismos.

Todo se corre dentro de este repo (`saas/`), que monta `ERPlora/live` y `ERPlora/ui` como submódulos en
`packages/`:

```bash
git submodule update --init && uv sync && pnpm install   # tras clonar o cambiar de rama
cp .env.example .env                     # la primera vez: DEBUG=True y los valores locales
uv run python manage.py migrate
uv run python manage.py demo_seed        # (de hubs) negocios a y b adoptados; owner@example.com / owner (hub_owner de a y b, sin admin), employee@example.com / employee (hub_employee de a y b: solo ve Demo, DEMO-F06) y platform@example.com / platform (superusuario, sin hubs)
uv run python manage.py create_platform_user <email> --role admin|support [--password …]   # staff de plataforma
uv run python manage.py create_platform_business <id en el Hub> --owner <email> [--execute]   # el negocio propio de ERPlora, para sus personas (HUBS-F39)
uv run python manage.py runserver 127.0.0.1:8001   # también Vite (`pnpm run dev`) en :5174 (`--novite` lo omite)
VITE_DEV_PORT=5224 uv run python manage.py runserver 127.0.0.1:8051   # un segundo SaaS (otro worktree): su Vite en :5224 (runserver se lo pasa a su Vite; vale también en .env)
# http://localhost:8001/launch   (el código de cada login, en saas/.mail/)
# Admin del Hub de un hub: http://localhost:8001/admin/ con platform@example.com / platform → Hubs
# → «Abrir en el admin del Hub» → http://hubs.localhost:8000/admin/hub/a/ (el admin del Hub de la pila
# local; en producción, hubs.erplora.com/admin)
uv run pytest -q
pnpm test     # y typecheck, lint, build
pnpm e2e --project=panel   # e2e del panel, sin ventana (`pnpm e2e:headed` la abre)
```

## Comprobaciones antes de subir

```bash
git config core.hooksPath .githooks   # una vez por clon, cuando su HEAD ya trae .githooks/
scripts/checks.sh fast                # lo mismo que corre el gancho, a mano, sobre el árbol de trabajo
```

`scripts/checks.sh fast` pasa primero, en unos segundos y sin red ni base de datos, los tests de guardarraíles del
tamaño de cada fichero, de ruff (los límites de función y los errores probables de las familias `E4`, `E7`, `E9`, `F`,
`B` y `DJ`, como un import sin usar), del contrato de imports (import-linter: ningún módulo importa a un hermano en
círculo) y de la complejidad cognitiva (complexipy: ninguna función pasa de 15), con sus listas de excepciones, que
solo encogen (`.file-size-allow`, las marcas `# noqa`, `eslint-suppressions.json`, las entradas de un fichero en
`[tool.ruff.lint.per-file-ignores]`, los `ignore_imports` de `[tool.importlinter]` y `complexipy-snapshot.json`).
`uv run lint-imports` y `uv run complexipy` corren las dos herramientas a mano. Después comprueba lo que toca el cambio: lo que
difiere de donde la rama salió de `origin/main` (en `origin/main`, del commit anterior) o del commit que se le pase
(`scripts/checks.sh fast <commit>`), con lo no commiteado y los ficheros nuevos.

- ESLint sobre sus ficheros TypeScript, JavaScript y Vue y, si toca alguno, la comprobación de tipos (`pnpm typecheck`)
  y las pruebas de Vitest relacionadas (`vitest related`).
- pytest sobre sus ficheros de prueba y sobre el `test_<módulo>.py` de cada módulo tocado (también
  `test_<paquete>_<módulo>.py`, para un módulo de un paquete como `services/`) en la carpeta `tests/` más cercana,
  contra el Postgres de `compose.yaml` y en una base de pruebas propia de cada checkout (`TEST_DB_NAME` la cambia).

Corren todas, y cualquier rojo hace fallar el comando; su salida dice qué fichero incumple y por qué. La pasada completa
(la suite entera, el build y las pruebas de navegador) la hace la CI.

El gancho `.githooks/pre-push` corre primero el `pre-push` global de la máquina, con los mismos argumentos y la misma
entrada, y después `scripts/checks.sh fast` sobre cada commit que se sube, sacado en un worktree temporal en la carpeta
de caché del usuario (`${XDG_CACHE_HOME:-~/.cache}/saas-pre-push`), nunca en `TMPDIR`: pnpm guarda un almacén por
disco, y en un `/tmp` de otro disco, como el tmpfs de Linux, usaría uno que el sistema limpia a medias; dentro de `.git`
Vite no carga los ficheros. Corre con el entorno de Python de este checkout (`.venv`, o el de `UV_PROJECT_ENVIRONMENT`),
que además le presta su `node_modules` y `packages/ui` (en el commit que registra lo que se sube): se comprueba lo que
se sube, nunca el árbol de trabajo. Un rojo para el push, y no hay variable para saltárselo; sin el entorno (`uv sync`)
también se para, y si a ESLint, a los tipos o a Vitest les falta `node_modules` o `packages/ui`, el comando lo dice
(`pnpm install`, `git submodule update --init`) y falla.
`commit-msg`, `pre-commit` y `applypatch-msg` pasan el turno a los ganchos globales del mismo nombre, que
`core.hooksPath` dejaría de correr. La suite de la CI vuelve a pasar estos tests al fusionar, así que un clon sin el
gancho no se salta nada. Sus tests: `tests/test_githooks.py` y `tests/test_checks.py`.

El ajuste vale para todos los worktrees del clon, y la ruta es relativa a cada uno: en un worktree cuya rama aún no
trae `.githooks/`, git no corre ningún gancho, tampoco los globales. Una rama que no trae `scripts/checks.sh` no se
puede subir hasta que se le mergea `origin/main`.

## Fuera de la fase 1

Cada punto tiene su borrador de issue en `docs/issues/` (pendiente de abrir en `ERPlora/saas`):

- Del segundo factor, las llaves de acceso (WebAuthn/passkeys). Sin borrador de issue todavía. («Confiar en este
  navegador» 14 días ya no está fuera: `MFA_TRUST_ENABLED`, ACCOUNTS-F05.)
- Que cinco contraseñas falsas de otra persona no dejen fuera al dueño de la cuenta durante 5 minutos
  (`login-lockout.md`; los límites ya están escritos y el WAF del ALB frena a los bots, «Protección contra bots») y la
  sesión que no se renueva con el uso (`remember-me-not-sliding.md`).

Ya no están fuera (PLAN-SAAS §1.1, ronda 2026-10-15b): el selector con el último negocio abierto primero
(`HubMember.last_opened_at`, que sella `hubs.business.open` y ordena `hubs/queries/businesses.py`) y el cierre de las sesiones
del Hub al cerrar sesión, poner o restablecer la contraseña o eliminar la cuenta (`accounts.signals.sessions_ended`
→ `hubs.services.account_changes.end_account_sessions`, con los reintentos de `hubs.SessionRevocation`). Lo que la ronda añade al
SaaS (asistente, WhatsApp, correos HTML, RGPD, operación y admin) son los bloques 11–15 de PLAN-SAAS §7.
