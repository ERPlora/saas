# `hubs` — los negocios del SaaS

App de plataforma (`LiveAppConfig`, `kind = "platform"`) del plano de cuenta: los negocios de cada cuenta
(`Hub`), quién está en ellos y con qué rol (`HubMember`, cinco roles `hub_*`), los traspasos de propiedad
(`HubOwnershipTransfer`), quién paga (`BillingProfile`), qué plan y módulos tienen (`Subscription`,
`SubscriptionItem`), los planes (`Plan`) y la taxonomía (`Sector`, `BusinessType`).

- Operaciones en `queries/` (lecturas) y `services/` (escrituras), rutas en `api.py` bajo `/api/hubs/`
  (y `/api/plans`, `/api/catalog/*`, públicas); consultas vivas en `live.py`.
- Hacia el Hub: `hub_client.py` (llamadas firmadas a `/internal/*` del Hub), empuje tras el COMMIT
  (`services.hub_push.sync_hub`), `reconcile_hub_states` (cada 15 min en el proceso `saas-worker`,
  `services.reconciliation.reconcile_exclusively`, saas#305; el comando, a mano) y `push_hub_snapshots` (cada noche en `saas-cron`,
  todos los negocios; `--behind-only`, solo los atrasados).
- Del Hub: `POST /internal/hubs/{id}/ready` (`internal.py`).
- «Abrir» (`hubs.business.open`) ya no emite el código: comprueba el miembro y el estado del negocio, sella
  `last_opened_at` y devuelve `{url}`, el inicio del salto en el Hub (`https://<slug>.erplora.com/auth/login?next=/`;
  en local `http://<slug>.localhost:8000/…`). El Hub pone su `state` ligado al navegador y rebota a `/hub-login/`,
  que emite el código y pide el segundo factor si la cuenta lo tiene. La URL la arma
  `accounts.queries.hub_links.hub_start_url` (un solo sitio para el salto).
- Miembros (L1-B): `hubs.member.list` devuelve `seats: {used, limit}` (`limit: null` = sin tope) y, por fila,
  `is_me` y `actions` (lista en este orden: `change_role`, `remove`, `resend`, `cancel`, `transfer`), calculadas
  en el servidor con las mismas reglas que las escrituras: el panel no adivina. El tope de asientos es
  `Plan.max_users` del plan efectivo (la prueba de Starter no topa): invitar (y renovar una invitación
  caducada) gasta el asiento y una invitación viva lo ocupa; aceptar solo se frena si ya no cabe nadie más
  (invitaciones de la prueba aceptadas en Gratis). La negativa es el 409 `hubs.seat_limit` con `limit` y
  `used` en el sobre de error.
  La gestoría (`hub_accountant`) no ocupa asiento: `HubMember.FREE_ROLES` dice qué roles quedan fuera de la
  cuenta y `hubs.member.list` los devuelve en `free_roles`; invitarla, renovarla y aceptarla no piden asiento,
  y pasarla a otro rol sí (el mismo 409), salvo que su invitación haya caducado.
- Negocios: cada fila de `hubs.business.list` lleva `can: {open, manage, restore, delete}` y la página
  (`hubs.business.get`) las mismas claves en `can` más `country_locked`; el país no cambia desde `ready_at`
  (409 `hubs.country_locked`). Una negativa del Hub (o su arreglo) se graba con la operación de sistema
  `hubs.business.record_hub_error` y el evento `hubs.business.hub_error_changed`, que re-ejecuta la lista y la
  página en el canal del propietario.
- Taxonomía: `hubs.sector.list` ordena por `display_order` y luego `code`; `hubs.business_type.list`, por orden
  alfabético del nombre en el idioma de quien pide (`base.collation.collation_key`, la misma clave que `/compliance/`),
  en global (sin agrupar por sector), porque es una lista para elegir. El `display_order` de un tipo de negocio ya no
  se usa y su admin no lo ofrece; `?sector=` filtra.
- Los comandos de `saas-cron` toman el advisory lock `hashtext('erplora.saas.<comando>')` (el espacio de
  nombres de `base`), de sesión: la pasada abarca muchas transacciones y llamadas al Hub (ver
  `services.exclusive_runs.run_exclusively`).
- Personas en vivo (L1-A2): toda escritura de miembros, invitaciones o traspasos, además de su evento en el canal de
  quien la hace, anota `hubs.member.changed` u `hubs.ownership.changed` (`{business_id}`) en el canal del
  propietario, de cada administrador y de la cuenta afectada (`services.people_notices.notify_people` → la operación de sistema
  `hubs.business.notify_people`, una por canal, tras el COMMIT; nunca el del actor). `hubs.member.list`,
  `hubs.business.get`, `hubs.business.list` y `hubs.invitation.list_mine` se re-ejecutan con ellos: el propietario
  ve al momento que otro acepta, sin esperar los 300 s.

## Lo que añadió L1-A2 (2026-10-14)

- **El acceso son los miembros** (saas#199): el salto (`issue_code`/`redeem_code`) entra a quien es miembro respondido
  de un negocio que aún abre (`queries.membership.access_of`, fuera `deleting` y `deleted`). `accounts` nunca importa `hubs`: lo
  pregunta por su nombre, `hubs.member.list_mine` (`accounts.queries.account_hubs.hub_roles_of`), sin ruta ni herramienta del
  asistente. La copia que leía antes (`accounts.HubMembership`) salió del código en `accounts/0011` y su tabla, de la
  base de datos en `accounts/0012` (saas#220). El salto se queda en `accounts`: moverlo (`/hub-login/`,
  `/internal/auth/redeem`, `AuthExchangeCode`) no quitaba ninguna copia. Guardarraíl AST: `tests/test_access.py`.
- **El negocio propio de ERPlora** (`Hub.is_platform`, HUBS-F39): su fila solo guarda sus personas y su WhatsApp. La crea
  `manage.py create_platform_business`, con el id que ya tiene en el Hub; al Hub solo va su foto, `{hub_id, slug, version,
  members, whatsapp}`, y nunca `PUT`, `DELETE` ni `restore`. Las puertas que cambian o cobran un negocio la rechazan
  (`services.refusals.refuse_platform_business`); las que el Hub llama no la conocen.
- **Personal en un negocio** (`hubs.W002`, W11b): el personal de ERPlora (`is_staff` o `is_superuser`) y los clientes
  nunca comparten cuenta. Las puertas lo impiden (`hubs.business.create`, `hubs.member.invite`/`resend` e
  `hubs.invitation.accept` responden 409 `hubs.platform_account`; `create_platform_user` y `User.clean`, es decir el
  formulario del admin, no hacen personal a quien está en un negocio). Lo que quede de antes lo nombra el check
  `hubs.W002` (`queries.system_checks.staff_on_businesses`: miembro de un negocio no borrado, también en recuperación, o con una
  invitación pendiente), de base de datos y aviso (`manage.py check --database default` y `migrate`; calla mientras
  falten migraciones), para no parar `migrate` ni el despliegue
  (`--fail-level WARNING` lo vuelve fallo). Nada se apaga solo; se arregla a mano, cuenta por cuenta: si es del
  personal, se le quitan «Es del equipo» y «Estado de superusuario» en su página del admin (`/admin/accounts/user/<id>/change/`;
  bajar los flags siempre se guarda); si es cliente, se la saca del negocio (quitar al miembro o retirar la
  invitación desde el panel; si es la dueña, primero traspasa la propiedad) y el personal usa otra cuenta.
- **Migración de datos `0006_adopt_seed_hubs`**: cada slug de `HubMembership` sin `Hub` (los hubs del seed de la
  fase 1) pasa a negocio **adoptado**, tal como ya corre en el Hub: `active`, `ready_at` = ahora, nada debido al
  Hub (`pending_hub_call` vacío y `pushed_state_version` = `state_version` = 1, así que no se registra ni se sondea
  otra vez), `provision_requested_at` vacío (el SaaS nunca pidió aprovisionarlo), nombre = slug, país `ES`, idioma
  del propietario y suscripción Gratis si el plan está sembrado. Propietario: su `hub_owner` (el más antiguo; los
  demás pasan a `hub_admin`) o, si no hay, la pertenencia más antigua, ascendida. Un slug que no es de hub
  (`live.slugs`) no abría nada: sus filas se borran. Después, la copia de todos los negocios quedaba igual a sus
  miembros. Idempotente; la vuelta atrás conserva los negocios (son filas válidas del esquema anterior).
- **`demo_seed` vive en `hubs`** (`management/commands/demo_seed.py`): crea las cuentas
  (`accounts.services.demo_accounts.seed_demo_customer`, `seed_demo_platform_admin`) y adopta `a` y `b` con
  `services.demo_businesses.seed_demo_business`, igual que la migración.
- **`SessionRevocation`** (`models/session_revocations.py`, migración `0005`): quitar a un miembro, aceptar un
  traspaso (los dos lados) o liberar una cuenta no verificada (todos sus negocios) la encola en la transacción; se
  entrega tras el COMMIT (`POST /internal/sessions/revoke`) y, si el Hub no está o la rechaza, `reconcile_hub_states`
  la reintenta cuando vence su espera (15 min, doblando, tope 6 h; `sessions_ended`/`sessions_pending`, y la pasada
  falla con alguna pendiente). Una entregada no se reenvía; la de un negocio purgado se da por entregada sin llamar.
  Sobrevive al borrado de la cuenta (`user` sin restricción de BD). La siguiente foto ya no lista al miembro quitado.
- **Firma de `/internal`** (`accounts/signing.py`): dos secretos vivos (`INTERNAL_SHARED_SECRET` e
  `INTERNAL_SHARED_SECRET_PREVIOUS`, vacío fuera de una rotación; se firma con el actual) y, además de la v1 de solo
  cuerpo (`X-Erplora-Signature`), la v2 `X-Erplora-Signature-V2`, HMAC de
  `v2\n{ts}\n{MÉTODO}\n{ruta?query}\n{cuerpo}`. El SaaS firma toda llamada con las dos; al verificar, una llamada
  con v2 se juzga solo por v2 (sin degradar a v1) y una sin v2, por v1. Rotación en tres pasos y paso a solo v2:
  docstring de `accounts/signing.py`.
- **Admin** de `Hub` (con sus miembros), `HubMember`, `HubOwnershipTransfer`, `BillingProfile`, `Subscription`,
  `SubscriptionItem` y `SessionRevocation`: de solo lectura (las escrituras son las operaciones), con las acciones
  de superusuario «Enviar al Hub el estado más reciente», «Reintentar lo que el Hub tiene pendiente» y «Cerrar ya
  las sesiones en el Hub»; `support` los ve (migración `0007`) y no actúa.
- **Invitar una cuenta que nunca verificó su correo** (erplora-old/saas#2541, `tests/test_invite_unverified_account.py`):
  `accounts.queries.ways_in.email_is_proven` decide; si no, `accounts.services.mailbox_proof.release_unproven_account` le quita
  contraseña (y con ella las sesiones del SaaS), segundo factor y Google, y se encolan los cierres de sesión de
  todos sus negocios; el correo de la invitación lleva el camino para reclamar la cuenta
  (`accounts.queries.ways_in.has_no_way_in`). Aceptar exige el correo verificado: 403 `hubs.email_unverified`.

Plan: `knowledge/raw/plans/2026-10-13-panel-saas-unificado.md` (lotes L1-A, L1-B y L1-A2).

- Panel (`frontend/`, L1-C): las acciones de fila de Negocios y Miembros son solo icono, con nombre accesible y `title` que incluyen la fila («Abrir Panadería López», «Quitar a Marta Gil»), como pide la regla de la DataTable de SaaS y Hub (2026-10-14); las maquetas, que las pintan con texto, no obligan en esto.

## Lo que añadió APP-HUBS-1 (2026-10-21): crear, esperar, la lista, entrar y el QR

Flujos en `WORKBOOK.md` (`HUBS-F01`…`HUBS-F14`, parte 1 de 4 de la migración; las partes siguientes añaden los suyos).

- **«… ya está listo»** (`emails.send_ready`): el aviso `POST /internal/hubs/{id}/ready` que pasa un negocio de
  preparándose a activo manda al propietario, una sola vez y tras el COMMIT, el correo con la entrada al negocio
  (`accounts.queries.hub_links.hub_start_url`) y su página en el panel.
- **La app instalada** (`ERPlora/app`) arranca en `/shell/`, que es el lanzador (alias de `/launch` en
  `frontend/routes.ts`); su «Abrir» pide `hubs.business.open` con `shell: true` y el salto lleva `&shell=1`, la marca
  con la que la app enlaza el terminal al negocio. `GET /shell/open/<id>/` (`shell.py`) es la misma puerta para un
  enlace: sin sesión, al inicio de la app; negocio ajeno o desconocido, 404; uno que no abre ahora, vuelta al lanzador.
- **El panel bajo `/dashboard/`** (FIX-SAAS-PANEL-UNDER-DASHBOARD-PREFIX): Negocios es `/dashboard/businesses` (y
  `/dashboard/businesses/<id>/<sección>`), como la Tienda, Facturación, Cuenta, Soporte y «Reportar un
  problema»; `/dashboard` y `/dashboard/` abren Negocios. La Entrada (`/launch`, `/shell`) y las invitaciones siguen en la raíz. Las rutas se
  nombran en `base/navigation.py` (servidor) y `accounts/frontend/paths.ts` (páginas). Las de la raíz de antes
  (`/businesses…`, `/account…`, `/billing…`, `/store…`, `/report-a-problem`) son 301 a la misma página bajo `/dashboard/`
  con su consulta (`config/urls.py`, `MovedToPanel`): el Hub enlaza aún a ellas.
- **Direcciones viejas** (`redirects.py`, 301 en un salto): `/dashboard/`, `/dashboard/hubs/{,active/,inactive/}` →
  `/dashboard/businesses`; `/dashboard/hubs/create/` → `/dashboard/businesses?create=1`; `/dashboard/hubs/<id>/qr/` → el
  Resumen del negocio («En tus dispositivos»). Los filtros de las viejas se descartan.
- **El país del alta** sale sugerido por los idiomas del navegador (`frontend/regions.ts`, `suggestedCountry`), entre
  los países que ERPlora sirve; si ninguno encaja, España.
- **El nombre de un país en el servidor** son las `choices` de `Hub.country` y de `BillingProfile.billing_country`
  (`countries.py`: `COUNTRY_NAMES` y `PAYER_COUNTRY_NAMES`, que suma el Reino Unido de un pagador; sin ORM, para que la web pública los lea): las leen la tarjeta del
  asistente (`live.assistant.choice_label`, saas#217), el admin y `/compliance/`, con su español en el catálogo de `hubs`.
  Las pantallas los nombran con `Intl`; `frontend/regions.test.ts` exige que ambos digan lo mismo.
- **Planes**: los textos de cada plan (nombre, descripción, características, etiqueta) se escriben en inglés y en
  español en el admin. No hay API de escritura de planes para el personal: el admin es su única escritura (decisión
  de APP-HUBS-1, propuesta como ronda de PLAN-SAAS).

## Lo que añadió APP-HUBS-2 (2026-10-22): ajustes, dirección, baja, suspendidos, uso y admin

Flujos `HUBS-F15`…`HUBS-F23` del `WORKBOOK.md` (parte 2 de 4).

- **Cambiar la dirección web** (F16; PLAN-SAAS §1.1, ronda 2026-10-15b): `hubs.business.change_address`
  (`POST /api/hubs/businesses/address`, solo el propietario, `can.change_address`), validada como la valida el Hub
  (`live.slugs`). Sube `registry_version` (el Hub la registra con `PUT /internal/hubs/{id}`) y `state_version` (la
  foto lleva el `slug`); el salto sigue al negocio porque lee a sus miembros. La dirección que deja queda
  en `Hub.previous_slug` (migración `0015`): `queries.addresses.slug_taken`/`free_slug` la dan por cogida para los demás, así
  que nadie recibe los enlaces y QR viejos; se libera cuando la dirección vuelve a cambiar. Evento
  `hubs.business.address_changed`. Panel: «Cambiar dirección» en Ajustes (`AddressDialog.vue`).
- **Suspendidos por impago** (F20; PLAN-SAAS §1.1, «dentro de `sweep_unpaid`»): `Hub.suspended_at`,
  `suspension_warned_at`, `suspension_final_notice_at` (migración `0016`, que pone en marcha el reloj de los que
  ya estaban suspendidos el día del despliegue). `_apply_standing` fecha la suspensión y la
  olvida al pagar. `services.suspensions.age_suspended()` (lo llama `billing.services.unpaid_sweep.sweep_unpaid`, cada hora; sus cuentas
  `warned`, `final_notice`, `expired`, `undated` se suman a las de la pasada) corre por negocio la operación de
  sistema `hubs.business.age_suspension`: aviso a los 30 días, último a los 150 (`emails.send_suspension_notice`, al
  propietario, solo marcado si el correo salió) y, con el último enviado, la baja a los 180 por `_delete_business`,
  el mismo camino que `hubs.business.delete` (90 días para recuperarlo). Una suspensión sin fecha no se borra: log
  `hubs.suspension.undated`.
- **Admin** (F23): las acciones de plataforma llevan `@traced`, que deja en el historial del admin de cada fila
  quién ejecutó qué («Ran «…»» / «Ejecutó «…»»).
- **Eliminar** (F18): el texto ya no promete el enlace de descarga de los datos, que el correo no lleva: llega con
  el export por negocio de la fase 2 (PLAN-DB «Exports»). → **Tenencia (2026-10-30):** el correo de la baja ya lleva
  el camino a la copia de los datos (abajo, «Lo que añadió la tenencia»).
- **Dominio propio** (F17): `hecho`; abajo, «Lo que añadió saas#195».

## Lo que añadió APP-HUBS-3 (2026-10-23): las personas de cada negocio

Flujos `HUBS-F24`…`HUBS-F30` del `WORKBOOK.md` (parte 3 de 4): invitar, aceptar o rechazar, cambiar el rol, quitar,
traspasar la propiedad, la pestaña «Miembros» y los accesos en el admin. El código ya estaba (L1-B, L1-A2); esta parte
lo revisa flujo a flujo con su e2e en 3 tamaños (`tests/e2e/panel/hubs-people.spec.ts` y, F28,
`hubs-people-ownership.spec.ts`) y arregla lo que no cuadraba:

- **El correo de la oferta de propiedad** enlazaba a `/ownership/<id>`, una página que el panel no tiene: ahora lleva a
  `/dashboard/businesses`, donde está la tarjeta «… te ofrece …» con «Aceptar la propiedad». El de la aceptación, que
  mandaba a los Ajustes del negocio (donde el pagador no se cambia), lleva a `/dashboard/businesses/<id>` y, con un plan
  de pago, dice
  que la tarjeta del saliente ya no lo renueva y hasta cuándo está pagado (F28; `hubs/tests/test_emails.py`).
- **El pie de «Te han invitado»** prometía «Podrás salir de un negocio cuando quieras desde el panel.» y no hay forma de
  salir uno mismo (como en Square, Toast o Shopify: quita el propietario o un administrador); ahora dice quién puede
  quitar el acceso (`InvitationPage.test.ts`).
- **El Hub cierra las sesiones** (hub, `MIGRATION-TASK: APP-HUBS-3`, BASE-F13): quitar y aceptar un traspaso encolan
  `POST /internal/sessions/revoke` tras el COMMIT y lo reintentan (`SessionRevocation`); el Hub borra esas sesiones
  por su índice (`base.SessionOwner`), su pestaña abierta deja de recibir y la foto aplica `members` (rol al día, baja
  fuera). Un cambio de rol no encola nada: viaja solo en la foto. e2e de los dos juntos:
  `tests/e2e/base-session-revoke.spec.ts` del Hub.
- **Mover el pagador** (F28, decisión de mercado: Wix, Shopify, Lightspeed, Squarespace, Fresha): el plan es del negocio
  y la tarjeta no. `hubs.ownership.accept` llama a `billing.end_renewal_after_hand_over` en su transacción: el plan que
  aún cobra la tarjeta de otra cuenta deja de renovarse (Stripe `cancel_at_period_end`; Stripe caído = 503 y el
  negocio no cambia de manos). El nuevo propietario lo mantiene con su tarjeta en Facturación › Suscripciones
  (`billing.plan.take_over`: Embedded Checkout con los mismos precios, `billing_cycle_anchor` = fin del periodo pagado
  y sin prorrateo); el webhook pasa el negocio a la suscripción nueva y termina la anterior sin reembolso. Un cliente de
  Stripe enviado sin su suscripción ya no pisa el de una suscripción viva (`hubs.subscription.apply`), el que llega con
  una suscripción nunca se apunta en el pagador del negocio (solo el que se crea para él, `ensure_customer`), y
  `retax_subscription` no recalcula el impuesto de un plan que cobra otra cuenta. Tests:
  `billing/tests/test_plan_take_over.py`; e2e: `tests/e2e/panel/hubs-people-ownership.spec.ts` («HUBS-F28»).
- **Sin página global de personas** (G86, G34, G115 del SaaS viejo): ronda 17, cada negocio enseña las suyas en
  «Miembros». «Usuarios del Terminal» (G24) era esa misma página del SaaS viejo, no los empleados con PIN del Hub.

## Lo que añadió APP-HUBS-4 (2026-10-23): el plan, los derechos, quién llama y la taxonomía

Flujos `HUBS-F31`…`HUBS-F37` del `WORKBOOK.md` (parte 4 de 5; la revisión flujo a flujo de los `hecho`, en la 5).

- **VeriFactu en todos los planes** (F31; PLAN §30, ronda 2026-10-22b): el bloque `verifactu` de la foto lleva solo
  `representation`; no depende de un plan de pago ni del módulo `verifactu`. `live_paid` salió de la foto cuando el Hub
  retiró esa condición (FIX-HUB-VERIFACTU-RETIRE-LIVE-PAID: sin 409 `verifactu.live_option_unpaid`); el Hub acepta y
  no lee el campo si aún le llega de un SaaS anterior.
- **Lo que da un plan, cambiado en el admin** (F31; trampa de SAAS_DASHBOARD-F53/F54): los campos de `plan` de la foto
  son `queries.hub_sync.SNAPSHOT_PLAN_FIELDS` (una sola lista para la foto y el admin). Al guardar un `Plan` con alguno cambiado,
  `PlanAdmin.save_model` llama a `services.subscription_sync.owe_plan_rights(plan)`: por cada negocio vivo con ese plan o con su prueba,
  `sync_plan_modules` y, si su foto cambia, `bump_state`. No empuja en la petición (un plan puede tener miles de
  negocios): lo entrega la siguiente pasada de `reconcile_hub_states` (15 min), y el admin dice cuántos negocios lo
  reciben («… negocios con este plan reciben el cambio en los próximos 15 minutos.»). Textos, orden o precio no deben
  nada. Tests: `tests/test_plan_rights_reach_businesses.py`.
- **Guardarraíl de `/internal`** (F35): `tests/test_internal_doors.py` recorre el resolver de URLs y comprueba que cada
  puerta `internal/…` (entonces 14, de `accounts`, `hubs`, `fiscal`, `fiscal_gateway` y `whatsapp`; el 2026-11-11, 23,
  con las de `assistant`) contesta 401 o 405 sin
  firma, con la firma de otro secreto, con una marca de hace 10 minutos o con la sesión de un superusuario. Una puerta
  nueva que se salte `accounts.signing` lo rompe.
- **Taxonomía en el admin, en el idioma del personal** (F36): los campos de `Sector` y `BusinessType` (`code`, `icon`,
  `color`, `display_order`, `is_active`, `created_at`, `updated_at`, `sector`, `vertical`) tienen nombre traducible
  (migración `0017`, solo de estado, sin SQL); antes la lista decía «Code» y «Por is active».
- **Un módulo nuevo, o que cambia de nivel, en el admin** (F34; era una línea FIX de esta parte): `apps.admin.ModuleAdmin.
  save_model` llama a `services.subscription_sync.owe_module_rights(tier, previous_tier)`: `sync_plan_modules` de cada negocio vivo cuyo plan
  o prueba alcanza el nivel nuevo o el anterior y `bump_state` si cambian; el admin dice cuántos lo reciben. Antes no
  llegaba a nadie hasta el siguiente aviso de Stripe de cada negocio.
- **El admin de Planes en el idioma del personal** (F31, pantalla de F05; era una línea FIX de esta parte): nombres
  traducibles en los campos de `Plan` (migración `0018`, solo de estado), `__str__` en el idioma activo («Starter · 29,99
  €/mes») y el nivel y el soporte por sus nombres traducidos en `PlanForm`. Antes, «PRICE MONTHLY» y «Por is active».
- **Descartado** (G23, G105, G106): el Hub no da de alta, comprueba ni quita personas en el SaaS. El SaaS es la fuente
  de quién tiene cuenta y acceso (PLAN-SAAS §2, «Quién sabe qué»), lo empuja en `members` de la foto y el Hub lo aplica
  (BASE-F13); los empleados con PIN viven en la BD del hub; «Invitar desde el Hub» sigue en PLAN-SAAS §8.
- **Lo que falta en el Hub** (F32 y F34, `parcial`): aplicar `max_devices`/`max_users` (llega con `DeviceSession`, fase 2)
  y frenar una app `premium` sin derecho en `modules[]` (402 `app_entitlement_blocked`). El SaaS ya los manda en la foto.
  → **CLOSE-HUBS (2026-11-01):** ya lo hace el Hub desde el 2026-10-24: `plan.max_devices` al entrar (BASE-F57, hub#232),
  las plazas de `plan.max_users` en su personal (BASE-F77, hub#244; sus personas son las `members` de la foto, así que el
  tope lo aplica el SaaS al invitar) y el 402 con el origen de cada app en su página de apps (BASE-F20 y F27, hub#229).
  F32 y F34, `hecho`.
  Los mensajes del asistente (F33, `hecho`) los cuenta y los frena el turno de `assistant` (ASSISTANT-F18).
- e2e: `tests/e2e/panel/hubs-rights.spec.ts` (la ficha del plan y su aviso, la entrega al Hub doble tras la pasada, y
  las listas y fichas de la taxonomía; en `en` y `es`, a 390, 834 y 1440).

## Lo que revisó APP-HUBS-5 (2026-10-23): los 30 flujos `hecho`, uno a uno

Parte 5 de 5: cada flujo `hecho` contra su código, con mutantes ejecutados; los que sobrevivían tienen ahora su test.

- **Cada escritura anota su evento** (F01, F11, F15, F19, F24–F28): `tests/test_events.py` comprueba que cada una lo
  anota una sola vez y para su negocio; antes, quitar un `record_event` solo lo notaba el meta-test.
- **La fila propia tiene su código** (F26, F27): cambiar el rol o quitarse a uno mismo es 403 `hubs.own_membership`
  (antes, el mismo `permission_denied` que «rango igual o superior», y la comprobación no se distinguía).
- **El Hub, al momento**: aceptar una invitación (F25) o un traspaso (F28) empuja la foto tras el COMMIT; quitar a
  alguien (F27) retira su oferta de propiedad pendiente. Ya lo hacían; ahora lo caza un test (`test_members.py`,
  `test_ownership.py`).
- e2e: `tests/e2e/panel/hubs-review.spec.ts` (cada pantalla de los flujos en `en` y `es`, a 390, 834 y 1440: sin inglés
  en español, sin desbordes, sin etiquetas de campo cortadas y sin errores de consola). Cazó la etiqueta de confirmar el
  traspaso, cortada a 390 en español: ahora «Nombre del negocio».

## Cierre (CLOSE-HUBS, 2026-11-01): la app completa

- **F18, F20, F21 y F22**, `hecho`: la copia de los datos al recibir la baja y la medición nocturna llegaron con la
  tenencia S2b del Hub (hub#580, en prod el 2026-11-01) sobre lo que ya hacía el SaaS (saas#168). La pasada
  nocturna del SaaS (`hub-usage-daily`) quedó encendida en prod el 2026-11-03 (aws#35, ver «Pendiente tras L4-A»).
- **F32 y F34**, `hecho`: lo que les faltaba era del Hub y ya lo aplicaba (APP-BASE-3, -4 y -5; arriba, en APP-HUBS-4).
- **F17**, `hecho`: abajo, «Lo que añadió saas#195».
- **La poda de `HubUsageDaily`** que PLAN-SAAS §1.1 dejaba a `hubs` y no existía: `hubs.usage.prune`, al final de
  `collect_hub_usage` (arriba, en L4-A, y PLAN-SAAS §27).
- Lo que queda fuera, con su issue: `WORKBOOK.md`, «Lo que queda fuera».

## Lo que añadió saas#195 (2026-11-04): el dominio propio, el servidor

Lo que hace y por qué, en `WORKBOOK.md` (HUBS-F17 y «Para quien lo mantiene»). Lo que hay que saber para tocarlo:

- `hubs.custom_domain.request` y `.remove` (solo el propietario), `.get` (administrador; también la API de claves), y
  `.record`, sin herramienta, lo único por donde escribe la comprobación. Rutas: `GET`/`POST /api/hubs/businesses/custom-domain`
  y `POST …/custom-domain/remove`. Códigos: `hubs.custom_domains_off`, `hubs.custom_domain_not_in_plan` y
  `_exists`/`_taken` (409); `_invalid`, `_ours`, `_apex`, `_unregistered` (422, con el campo `domain`).
- **Variables** (`config/settings/aws.py`; las da `aws`, `custom_domains.tf`): `CUSTOM_DOMAINS_ENABLED`, `CUSTOM_DOMAINS_LISTENER_ARN`,
  `CUSTOM_DOMAINS_TARGET_TEMPLATE` y `CUSTOM_DOMAINS_MAX_CERTIFICATES`. Ausente o en `false`: ninguna llamada a AWS ni al
  DNS, sin métrica, y un dominio que hubiera se queda como está; encendida sin las otras, no arranca.
- **`check_custom_domains`** corre cada hora en `saas-cron`. Sale con error solo si un dominio rompe o la métrica no se
  publica: AWS, el DNS o el Hub caídos no son error, porque vuelven y la siguiente pasada reintenta.
- **Pedir el dominio llama a AWS dentro de la transacción**, para que dominio y certificado lleguen juntos. Si hace
  rollback, queda en ACM un certificado gratis, etiquetado y en ningún listener.
- **En los tests**, AWS es el `Stubber` de botocore por `aws_edge` (`tests/conftest.py`): sus errores son `BotoCoreError` y
  `edge_client` los convierte en `EdgeUnavailable`, así que `StrictStubber` los recuerda y hace caer el test. Sin eso, una
  llamada inesperada pasaría por AWS caído.

## Lo que añadió saas#195 (2026-11-05): la pantalla de Ajustes

- **`CustomDomainCard`** (`frontend/components/`), entre «General» y la «Zona de peligro» de Ajustes. Su
  `hubs.custom_domain.get` vivo va en el primer flujo de `/api/live` con `hubs.business.get` (se monta con la página y se
  enseña cuando llega el negocio; FIX-SAAS-BUSINESSES-LIVE-DOUBLE-OPEN). Lo que responden `.request` y `.remove` se pinta
  al momento y lo sustituye la siguiente respuesta viva. Los textos de estado y de motivo son los del servidor
  (`state_label`, `reason_label`); el resto, `hubs.domain.*` del catálogo del panel.
- Un plan sin dominio propio nombra el primero a la venta que lo incluye: `hubs.plan.list` lleva `includes_custom_domain`
  (saas#301) y la tarjeta lo pide solo cuando enseña ese aviso; sin respuesta, dice «un plan que lo incluya».
- Solo el propietario (`role === 'hub_owner'`) ve el formulario y «Quitar dominio»: no hay un `can.*` propio, y el
  servidor lo vuelve a comprobar. Con `available` en `false`, ni formulario ni botones (las dos escrituras darían 409).
- **e2e** `tests/e2e/panel/hubs-domain.spec.ts`: el Django del panel conecta dominios y manda ACM, el ALB y CloudWatch al
  puerto del doble del Hub con claves inventadas (`tests/e2e/panel/project.ts`); la spec juega allí ACM y los acuses del
  Hub. Fuera de ella nadie escucha y las llamadas fallan al momento, como con AWS caído.

## Pendiente (lotes siguientes)

- El Hub (carril Hub): verificar la v2 y los dos secretos en su `/internal`, firmar con v2 su canje, y adoptar por
  `id` los negocios que le llegan en la foto (los `a`/`b` adoptados aquí traen un UUID nuevo). Cuando los dos lados
  firmen v2, dejar de aceptar llamadas solo v1. `ERPlora/aws`: añadir `INTERNAL_SHARED_SECRET_PREVIOUS` (vacío) al
  secreto `erplora/prod/internal` y a las tres tareas para poder rotar sin despliegue de código.
  → Hechos los dos secretos en `erplora/prod/internal` (2026-10-14) y la v2 con los dos secretos en el `/internal` del
  Hub (`base/signing.py`); dejar de aceptar solo v1 sigue para cuando los dos lados firmen v2.
  → Leído el 2026-11-11: los dos lados ya firman con v1 y v2 (el Hub, `base/signing.signed_headers`). Dejar de
  aceptar las llamadas solo v1 sigue sin hacer y sin issue.
- El SDK (`@erplora/ui`, `ApiError`) solo conserva `code`, `message` y `fields` del sobre de error: para pintar
  `limit` y `used` de `hubs.seat_limit` el panel (L1-D) necesita que los conserve; hoy los tiene en `seats` de la
  lista y en el mensaje. → Hecho: `ApiError.details` conserva el resto del sobre (`@erplora/ui`, `src/sdk/errors.ts`).
- ~~Los usuarios solo con PIN del Hub no pasan por el SaaS: el tope de `max_users` de la foto lo aplica el Hub en
  sus propias altas.~~ → **CLOSE-HUBS (2026-11-01):** el Hub no tiene usuarios solo con PIN: toda persona es una de
  `members` de la foto, con su cuenta (para volver, se la invita otra vez: BASE-F80), así que el tope de `max_users` lo
  aplica solo el SaaS al invitar y el Hub enseña las plazas (BASE-F77).
- Mover el pagador de Stripe en un traspaso (L2): hecho en HUBS-F28 (`billing.plan.take_over`). Cancelar la suscripción de Stripe al eliminar un negocio lo
  hace `billing` en su siguiente `sweep_unpaid` (L2-B), no `hubs.business.delete` en el acto.

## Lo que añadió L2-B (2026-10-14)

- `hubs.subscription.apply` (operación de sistema, la llama `billing`): escribe lo que dice la suscripción
  **viva** de Stripe (plan, periodicidad, estado, ids, periodo, prueba, módulos comprados y su `valid_until`,
  y el motivo del impago). Un campo que no se envía no se toca. Lo que ve el Hub (plan efectivo, estado
  comercial, `modules[]` y el plazo de un pago pendiente) sube `state_version` y se empuja tras el COMMIT;
  cualquier cambio anota `hubs.subscription.changed`, que re-ejecuta la lista y la página. `standing` mueve el negocio (`good` →
  `active`, `grace` → `past_due`, `suspended`); uno eliminado no se mueve. Pagar un plan acaba con la prueba de
  Starter del alta; comprar solo módulos la conserva. → Desde el 2026-10-15 ningún plan trae prueba
  (`hubs/0013_plans_in_the_database`): el mecanismo queda dormido.
- `Subscription.unpaid_reason` / `unpaid_since` / `unpaid_invoice_url` (migración `0008`): la fila de
  Negocios y la página dan `unpaid_reason`, `unpaid_since` y `pay_url` (este, solo al propietario).
- **El plazo de un pago pendiente**: `models.subscriptions.grace_end(unpaid_since)` es el único sitio que lo calcula
  (`UNPAID_PLAN_GRACE`, 7 días desde la factura impagada más antigua). Lo usan la suspensión de `billing`
  (`live_subscriptions.unpaid_state`: suspende pasado ese momento, no en él), el correo de impago y la foto. Mientras el
  negocio está en `past_due` con `unpaid_since`, la foto lleva `suspends_on`, ese momento en ISO 8601 con zona
  (`2026-11-28T09:00:00+00:00`); en cualquier otro estado la clave no va, y para el Hub eso es «sin plazo». Una fecha
  nueva sin cambio de estado (otra factura pasa a ser la más antigua) también sube `state_version`. El panel aún
  suma sus 7 días en el navegador (`graceEnd` de `billing/frontend/invoices.ts` y `unpaidDeadline` de
  `hubs/frontend/business-status.ts`) a partir de `unpaid_since`.
- `hubs.billing_profile.update` escribe el NIF con la puerta de `billing` (`validate_vat_for_profile`: forma
  de facturación y veredicto de VIES anotado; uno que VIES no conoce se guarda como identificación) y exige
  cinco dígitos al código postal español (`schemas.postal_code_problem`). Sin país del pagador, el NIF se lee
  en el del negocio. Solo cambia lo que se manda: lo omitido (o nulo) se queda y lo vacío se borra; se comprueba el
  pagador que resulta, y el de otra cuenta se lee vacío.

## Lo que añadió L4-A (2026-10-14): uso de cada negocio

- **`HubUsageDaily`** (migración `0010`): una fila por negocio y día, tal como lo midió el Hub esa noche
  (PLAN-SAAS §5): `s3_bytes` (sus ficheros en S3), `db_bytes` (su BD; solo para el admin), `active_users_1d` y
  `active_users_30d`, más `collected_at`; desde hub#603 (migración `0023`, PLAN-SAAS §28), también `requests`,
  `peak_connections` y `busy_requests`, solo para el admin y `null` si el Hub no las midió. Única escritora: la
  operación de sistema `hubs.usage.record`; volver a recoger un día sustituye sus cifras y, si son las mismas, las
  tres últimas incluidas, no escribe ni avisa.
- **`manage.py collect_hub_usage [--day AAAA-MM-DD]`** (`saas-cron`, cada noche): por defecto, el día de **ayer en
  UTC**; `--day` recoge otro (relleno), nunca uno que no ha acabado en UTC. Lee todas las páginas de
  `GET /internal/usage`; una fila rota o que falla no para la pasada. Termina, con el Hub caído o sin él, olvidando los
  días de más de `services.usage_collection.USAGE_RETENTION_DAYS` (400, unos 13 meses: el reloj del producto viejo y el rango del mercado;
  más que los 365 que lee `hubs.usage.series`, y un test los ata) con la operación de sistema `hubs.usage.prune`, que
  conserva el día justo en el corte y anota `hubs.usage.pruned` si borró algo. Sin programación propia en `aws`; si falla
  (`services.usage_collection.prune_usage`, log `hubs.usage.prune_failed`), lo recogido se queda y se dice, y la pasada termina con error.
  Lock `hashtext('erplora.saas.collect_hub_usage')`
  (`services.exclusive_runs.run_exclusively`: una segunda pasada sale al momento). Sale con error **después** de la pasada si el
  Hub no contestó o se negó (`unreachable`, `refused`), si respondió fuera del contrato (`invalid`: fila, página,
  otro día o un cursor repetido) o si una fila reventó (`failed`). Un hub que el SaaS no vendió (el de plataforma, aunque
  tenga fila, y las plantillas) cuenta como `unknown`, en el log, sin error.
- **Evento `hubs.business.usage_collected`** (`{business_id}`), en el canal del propietario y de cada administrador
  (`notify_people`), solo cuando el día es nuevo o cambia: re-ejecuta `hubs.business.get`, `hubs.usage.get` y
  `hubs.usage.series` (no la lista de negocios). `hubs.subscription.changed` también re-ejecuta las dos de uso (el
  espacio depende del plan).
- **`hubs.usage.get {business_id}`** → `{day, storage: {used_bytes, limit_bytes|null, percent|null},
  active_users: {on_day, last_30_days}, stale}`: el último día medido. `used_bytes` = `s3_bytes` (el cliente ve
  ficheros en porcentaje, nunca la BD); `percent` redondeado (mitad hacia arriba) y por encima de 100 si se pasa;
  `stale` = el día no es el de ayer en UTC (también en el rato entre medianoche UTC y la pasada nocturna). Sin
  ningún día medido: 404 `hubs.usage_not_collected`. `hubs.business.get` lleva lo mismo en `usage` (`null` hasta
  la primera noche). **Cambio de nombre frente al encargo**: `active_users.on_day` en vez de `today`, porque la
  cifra es del día medido (ayer), como dice la maqueta («Activos ayer»).
- **`hubs.usage.series {business_id, days=30}`** (1–365) → `{business_id, limit_bytes, points: [{day, storage,
  active_users}]}`: los días medidos de la ventana que acaba ayer (UTC), del más antiguo al más reciente, contra el
  espacio del plan de hoy; los huecos no se rellenan (para la gráfica que vendrá).
- Las dos de uso: propietario y administradores (como la página del negocio; matriz de
  `tests/test_permission_matrix.py`), vivas, en `/api/hubs/usage` y `/api/hubs/usage/series`, y abiertas a una
  clave de API con `hubs.read`.
- **Admin**: `HubUsageDaily` de solo lectura (superusuarios y, desde la migración `0024`, `support`), con los tamaños
  legibles, la BD incluida, búsqueda por dirección o nombre y navegación por días. Enseña además «Peticiones», «Pico
  de conexiones» y «Peticiones sin hueco» (hub#603): «—» si el Hub no las midió, nunca un 0; el primer clic en su
  columna ordena de mayor a menor, con las sin medir al final.
- **Panel** (`frontend/components/BusinessSummary.vue`): la tarjeta «Uso» de la maqueta, con
  `UsageMeter` (almacenamiento en %, con aviso desde el 80 % y al llenarse) y dos `UsageCounter` (activos ayer o
  ese día, últimos 30 días), y «Datos de ayer: se actualizan cada noche» o «Datos del <día>»; sin datos, «Sin
  datos todavía». Las personas frente a las plazas siguen siendo una línea de la tarjeta del plan.

### Espacio incluido en cada plan (decisión de L4-A)

PLAN-SAAS §1 quitó de `Plan` los límites de tamaño (`max_database_size_gb`) y §5 enseña al cliente un
porcentaje «del espacio de su plan» sin decir de cuánto. Para no reabrir §1 (y su guardarraíl
`test_a_plan_sizes_no_infrastructure`), el espacio sale del **nivel de módulos del plan** (`Plan.included_level`,
`queries.hub_usage.STORAGE_LIMIT_GIB`): Gratis 1 GiB, Básico 5 GiB (Starter y Standard), Pro 20 GiB, Enterprise 50 GiB
(también Max, que en el SaaS antiguo no tenía tope de BD). Solo cuentan los ficheros (S3), no la BD. No se aplica
ningún tope: es un aviso. Un espacio por plan editable en el admin sería una columna `Plan.storage_limit_gb` (y una
nota que corrija PLAN-SAAS §1); la ronda de cierre de `hubs` (PLAN-SAAS, 2026-11-01) deja la decisión como está.

### Contrato para el Hub (carril Hub): `GET /internal/usage`

```
GET /internal/usage?day=YYYY-MM-DD[&cursor=<opaco>]
X-Erplora-Timestamp, X-Erplora-Signature (v1) y X-Erplora-Signature-V2 (cubre método y ruta con la query)

200 {"day": "2026-10-13",
     "hubs": [{"id": "<UUID del hub>", "s3_bytes": 0, "db_bytes": 0,
               "active_users_1d": 0, "active_users_30d": 0,
               "requests": 0, "peak_connections": 0, "busy_requests": 0}],
     "next_cursor": "<opaco>" | null}
```

- `day`: el día en **UTC** que se pide; la respuesta lo repite (otro día = fuera de contrato).
- Una fila por hub y día, como mucho, en todas las páginas: `s3_bytes` (los objetos del prefijo `hub-{id}/`, del
  inventario de S3 de ese día), `db_bytes` (`pg_database_size` de `hub_<hex>`), `active_users_1d` (personas
  distintas con sesión o PIN usado ese día) y `active_users_30d` (en los 30 días que acaban ese día; nunca menos
  que `active_users_1d`). Enteros ≥ 0. Un hub sin medir ese día no sale.
- `requests` (las peticiones de ese día), `peak_connections` (el máximo de transacciones a la vez contra su BD ese
  día) y `busy_requests` (las veces que una petición se quedó sin hueco ese día), de hub#603 y BASE-F40: enteros ≥ 0
  (hasta 2^63−1; `peak_connections`, hasta 2^31−1) o `null`. `null` o sin el campo, como en la fila de un Hub anterior,
  es «sin medir»: se guarda `null`, nunca 0. Otro valor deja la fila `invalid`. Son solo para el admin
  (PLAN-SAAS §28): `hubs.usage.get`, `hubs.usage.series` y `hubs.business.get` no las dan.
- El SaaS ignora los campos de una fila que no conoce: el Hub puede añadir uno y desplegarse antes de que el SaaS lo lea.
- Paginación por cursor: `next_cursor` opaco (1–512 caracteres) que el SaaS devuelve tal cual; `null` en la última
  página. Tamaño de página a elección del Hub (se recomienda ≤ 500). Repetir un cursor es un error.
- Un día que el Hub aún no ha medido: 409 `usage_not_ready` (el SaaS falla la pasada y avisa; se rellena con
  `--day`). Sin `day` o con un día mal escrito: 422. Firma mala: 401, como el resto de `/internal`.
- Doble del Hub en los tests: `tests/hub_double.py` (`usage[day]`, `usage_page_size`).

### Pendiente tras L4-A

- ~~**Carril Hub**: implementar `GET /internal/usage`.~~ → Hecho con la tenencia S2b (hub#580): el worker del Hub mide
  cada noche a las 00:15 UTC (`base/usage.py`; `db_bytes` es el tamaño de la BD propia del negocio).
- **`aws`**: `collect_hub_usage` está programado en `stacks/prod/scheduler.tf` (`hub-usage-daily`, 01:15 UTC). Estuvo
  apagado en prod desde el 2026-10-15 (`schedules_disabled`, mientras el Hub no servía su medición) hasta el 2026-11-03
  a las 07:08 UTC, cuando pasó de `DISABLED` a `ENABLED` (aws#35; `terraform.yml`, plan 41594080235 y apply 41594250082).
  Leído el 2026-11-11: la programación `hub-usage-daily` (grupo `erplora-prod`) está `ENABLED`, y las pasadas del
  9, 10 y 11 de noviembre en `/ecs/erplora-prod-saas-cron` registraron 4 negocios, 1 `unknown` y ningún fallo.
- La gráfica del panel con `hubs.usage.series` (bloque 8 de PLAN-SAAS; no está en la maqueta): fuera de esta versión,
  ningún flujo la pide (HUBS-F21 enseña la última noche medida).

## Lo que añadió la tenencia (2026-10-30): alta y demo asíncronas, y las copias de los datos

Plan: `knowledge/raw/plans/2026-10-22-fase-2-tenencia.md`; PLAN-DB, ronda 2026-10-30 (propuestas (a), (e), (j), (k), (l) y (m),
decididas). Cada negocio nace con su BD propia, clonada de la plantilla de su vertical: el Hub ya no tiene el negocio
listo al responder, y lo dice.

- **Alta asíncrona** (HUBS-F01…F04): `PUT /internal/hubs/{id}` responde 202 `{status: "requested"}` (ya lo trataba
  así el SaaS) y el Hub avisa después con `POST /internal/hubs/{id}/ready`. El sondeo de las altas atascadas
  (`reconcile_hub_states`, más de 2 minutos sin el aviso) entiende cada estado: `requested`, `creating`, `migrating` y
  `seeding` siguen «preparando» (`preparing`); `ready` lo abre; `failed` graba el error `hubs.provision_failed`
  (`services.hub_callbacks.PROVISION_FAILED`, por `hubs.business.record_hub_error`, con su evento) y el panel dice «No hemos podido
  prepararlo. Seguimos reintentándolo; si sigue fallando, avísanos.» en vez de «preparando» para siempre (el Hub lo
  reintenta solo: 1 min, 5 min, 15 min, 1 h). La misma respuesta trae `maintenance`: durante `control.freeze.set` el SaaS guarda
  `{frozen, reason, since}` en `Hub.maintenance` y lo muestra como pausa, nunca como fallo; al descongelar llega `null` y se borra.
  La operación `hubs.business.record_maintenance` emite `hubs.business.maintenance_changed` en el canal del propietario para actualizar
  la lista y la ficha, sin cambiar `state_version` ni la foto monótona. `hubs.business.check` (POST `/api/hubs/businesses/check`)
  ejecuta el mismo sondeo al momento para la acción «Comprobar ahora», con los permisos de cualquier miembro. `cancelled`, `archiving`, `dropping`, `expired`, `purged` o un estado fuera del contrato se
  registran (`hubs.reconcile.unexpected_status`) y hacen fallar la pasada (`unexpected`), igual que `failed`
  (`provision_failed`). El aviso `ready` (o el sondeo que lo oye) borra ese error; una llamada entregada después no
  lo borra (la preparación sigue debida). Los estados viven en `hub_client` (`PREPARING_STATUSES`, `FAILED_STATUS`,
  `ENDED_STATUSES`).
- **Mantenimiento programado** (HUBS-F09, HUBS-F21): el mismo sondeo trae `move_scheduled_for`, cuándo empieza el
  traslado del negocio a otro servidor que el personal pidió para su madrugada (UTC; `null` sin él, una vez arrancado
  o cancelado; opcional: un Hub que no lo manda cuenta como `null`). A un negocio listo (activo, con el pago pendiente
  o suspendido) solo se le pregunta por eso, y no por la petición de una persona: lo hace el `saas-worker` en cada
  vuelta (`services.scheduled_moves`, cerrojo `check_scheduled_moves`). `hubs.business.record_scheduled_move` lo
  guarda en `Hub.move_scheduled_for` y emite `hubs.business.move_scheduled_changed` en el canal del propietario, sin
  tocar `state_version`; la lista y la ficha lo dicen mientras ese instante está por llegar.
- **Demo asíncrona** (PUBLIC-F28; `public/demo.py`): `POST /internal/demos` responde 202 con `status: "requested"`.
  `/demo/start/` guarda la demo con `ready: false` y vuelve a la puerta, que dice «Preparando tu demo…»
  (`data-testid="demo-state-preparing"`, `role="status"`) mientras su página pregunta `GET /demo/status/` cada segundo
  durante 30 s como mucho (`frontend/demo-wait.ts`). `/demo/status/` (JSON, sin caché ni índice) solo pregunta al Hub
  (`GET /internal/hubs/{id}`) por una demo que se está preparando: `ready` → la recuerda lista y da el salto a su
  `/auth/login`; los cuatro de preparación (o el Hub caído un momento) → sigue esperando; `failed` → la puerta
  `?state=not_ready`; `expired`/`cancelled`/`archiving`/`dropping`/`purged` (hub#471: la demo de salida) o 404/410 → la olvida y `?state=expired`; cualquier otra
  respuesta → `?state=unavailable`. Cada navegador tiene un tope en el servidor (`demo.STATUS_RATE`, 90 por
  minuto, por su token de demo): pasado, responde «sigue preparando» sin preguntar al Hub. Sin respuesta en 30 s, `not_ready`: «Tu demo aún no está lista. Vuelve a
  intentarlo en un momento.» con «Volver a intentarlo», que espera otra vez a la misma demo (o pide una si el
  navegador no tiene ninguna). El código de entrada (`POST /internal/demos/{slug}/codes`) solo se pide para una demo
  lista: `/demo/enter/` con una que aún se prepara vuelve a la puerta. Una sesión de antes (sin `id` ni `ready`) es
  una demo lista. Ningún texto nombra bases de datos.
- **Las copias de los datos** (HUBS-F18, HUBS-F20; propuesta (k)): el Hub copia la BD del negocio (`pg_dump -Fc`) al
  recibir la baja (`offboarding`) y antes de restablecerlo (`reset`) y guarda cada copia 90 días. El panel las pide en
  `hubs.data_copy.list` (`GET /api/hubs/data-copies?business_id=`: `id`, `kind`, `created_at`, `bytes`, de más nueva
  a más vieja, sin enlace) y cada clic pide el enlace al Hub en `hubs.data_copy.link` (`GET
  /api/hubs/data-copies/link?business_id=&copy_id=` → `{url}`, el prefirmado de 15 min del Hub; 404
  `hubs.data_copy_gone` si ya no está, 503 `hubs.data_copy_unavailable` con el Hub caído, rechazando o un enlace que
  no es una dirección web). Solo un 404 del Hub es «sin copias»: un negocio `cancelled` responde 200 en `/internal`
  (el 410 es de la puerta de su host), así que cualquier otro rechazo (401, 403, 410…) es un fallo: la lista responde
  503 `hubs.data_copy_unchecked` («No se ha podido consultar la copia de los datos ahora mismo…») y la pasada de
  `reconcile_hub_states` cuenta `unreachable` (revisión de saas#168). La lista lleva `available`: falso cuando el negocio no tiene BD propia y nunca tendrá copia (ruling del
  2026-10-30); un Hub que no lo dice cuenta como `true`. Solo el propietario (`can.download_data`; matriz de `tests/test_permission_matrix.py`); la lista
  está abierta a una clave de API con `hubs.read`, el enlace no (`expose_api` apagado: una copia completa de los datos
  de todas las personas del negocio pide la sesión del propietario, como eliminarlo). Con el Hub caído o sin copias,
  la lista sale vacía, nunca un 500.
- **Panel** (`frontend/components/DataCopyCard.vue`, al final del Resumen): «Descargar los datos», qué es (la copia
  completa, para restaurar: formato de PostgreSQL, `pg_restore`; propuesta (l)), y por fila fecha, tipo («Al
  eliminarlo», «Antes de restablecer sus datos») y tamaño, con «Descargar». En un negocio eliminado sale siempre:
  sin copia, «La copia todavía no está lista. Te avisaremos por correo cuando lo esté.»; sin BD propia
  (`available: false`), «Este negocio no tiene copia de datos.», sin prometer nada; un error del panel, con
  «Reintentar». En uno vivo, solo si tiene alguna copia (lo restablecieron).
- **Correos**: el de la baja (`send_deletion`, F18 y el del día 180 de F20) añade «Descarga una copia completa de
  sus datos: <página del negocio>», salvo que el Hub diga `available: false` al enviarlo (`services.deletion._send_deletion`
  pregunta `/dumps` antes; con el Hub caído o rechazando, el párrafo se queda) (el panel, nunca el fichero: así el enlace del correo no caduca). «Te avisaremos»
  se cumple en `reconcile_hub_states`: por cada negocio eliminado sin avisar, pregunta las copias y, con la de esta
  baja (`offboarding` no anterior a `deletion_requested_at`, un minuto de holgura entre relojes), manda
  `send_data_copy_ready` una vez (`Hub.data_copy_mailed_at`, migración `0022`; se vuelve a avisar si se recupera y
  se elimina otra vez). Con `available: false` no hay aviso que mandar (`data_copy_none`, no falla). No se pregunta
  por un negocio sin propietario (su cuenta se borró después: `HubMember.user` en cascada). El Hub caído o rechazando
  cuenta `unreachable` y hace fallar la pasada; un correo que no sale se registra (`data_copy_unsent`, sin fallar la
  pasada) y se reintenta en las pasadas siguientes hasta `DATA_COPY_MAIL_ATTEMPTS` (6) veces
  (`Hub.data_copy_mail_attempts`, a 0 en cada baja; al rendirse, log `hubs.data_copy.mail_given_up`).
- **Uso nocturno** (F21, F22; propuesta (j)): sin cambios en el SaaS. Un hub que aún comparte la BD de control no se
  mide y no sale en `GET /internal/usage` (desde el corte de la tenencia del 2026-11-01 el Hub ya no tiene modo compartido): la pasada guarda el resto y termina bien (test de contrato en
  `tests/test_collect_hub_usage.py`).

### Contrato para el Hub (carril Hub): alta, demo y copias

Firmado como todo `/internal` (v1 + v2). El doble de los tests es `tests/hub_double.py`.

```
PUT  /internal/hubs/{id}            → 202 {"status": "requested"} (alta nueva) · 200 (ya lo conocía)
POST /internal/hubs/{id}/ready      ← el Hub, cuando el negocio está listo (ya existía)
GET  /internal/hubs/{id}            → 200 {"status": "requested" | "creating" | "migrating" | "seeding" | "ready"
                                             | "failed" | "cancelled" | "archiving" | "dropping" | "expired"
                                             | "purged"} · 404 desconocido
                                       (nunca datos de conexión)
POST /internal/demos                → 202 {"id", "slug", "status": "requested", "expires_at", "created": true}
                                       · 200 la viva de ese navegador con su "status" ("created": false)
                                       · 503 base.demo_full
GET  /internal/hubs/{id}/dumps      → 200 {"available": true | false,
                                        "dumps": [{"id": "<clave S3>", "kind": "offboarding" | "reset",
                                             "created_at": "<ISO 8601 con zona>", "bytes": <int ≥ 0>,
                                             "url": "<prefirmado de 15 min>"}]}
                                       de más nueva a más vieja; [] sin copias; "available": false si el negocio
                                       no tiene BD propia (nunca tendrá copia); 404 hub desconocido. Un hub
                                       cancelled responde 200 (el 410 es solo de la puerta de host, nunca de
                                       /internal): otro rechazo es un fallo para el SaaS
```

- Una demo `failed` no es «la viva» de su navegador (ruling del 2026-10-30, lo aplica el Hub): «Volver a intentarlo»
  de la puerta espera a la misma demo mientras el Hub la dé, y si no, pide otra.
- La copia que el usuario descarga es la del `DELETE`; la del día 90, antes del `DROP`, es de la plataforma (ruling
  del 2026-10-30).
- Una fila de `dumps` fuera del contrato (otro `kind`, fecha sin zona, `bytes` negativo o no entero, `id` vacío o de
  más de 512) se deja fuera y se registra; un `url` que no es `http(s)://` no se da nunca. El SaaS no guarda ni
  registra los enlaces.

## Demo (ronda 2026-10-17; PLAN-SAAS §3.5)

Plan: `knowledge/raw/plans/2026-10-17-demo-hubs-fase-1.md` (§1.6 y §1.8). Una demo es un hub **vacío** del Hub
(`demo-<8 hex>`, 60 minutos); el SaaS **no guarda ninguna fila**: solo la sesión del navegador sabe cuál es
(`session["demo"] = {slug, expires_at}`). El código vive en `public/demo.py` (sin ORM) y en dos llamadas de
`hub_client.py`.

- **Entrada**, el mismo salto con `state` que un negocio (§2.1), sin cuenta del SaaS: `/demo/` (GET, **nunca
  crea**) → botón → `/demo/start/` (POST con CSRF) → `hub_client.create_demo` → 302 a
  `accounts.queries.hub_links.hub_start_url(slug)` (`/auth/login?next=/` del hub demo) → el Hub pone su cookie de `state` y
  vuelve a `/demo/enter/?hub&next&state` → si la sesión es dueña de esa demo, `hub_client.create_demo_code` →
  formulario auto-enviado `accounts/hub_login_form.html` («Opening your demo…», variable `demo_jump`) al
  `/auth/callback` de la demo (el código nunca va en una URL). Sin `state` → 302 a `hub_start_url` (empieza el baile); un `state` de más de 128 caracteres →
  `/demo/?state=failed`; otra demo o ninguna en la sesión → `/demo/`.
- **Quién es el navegador para el Hub** (`session_key` del contrato): el sha256 hex de un token aleatorio que se
  guarda en la sesión (`session["demo_owner"]`), nunca la cookie. **Cambio frente al plan** (que decía el sha256
  de la clave de sesión): la clave rota al iniciar sesión en el SaaS (`cycle_key`) y el visitante perdería su
  demo con un 403; el token viaja con los datos de la sesión y la conserva (test
  `test_the_demo_survives_signing_in_to_the_saas`).
- **Contrato con el Hub** (firmado v1 + v2, como todo `/internal`):

  | Llamada | Cuerpo | Respuesta |
  |---|---|---|
  | `POST /internal/demos` (`create_demo`) | `{session_key, vertical: null, language}` | 202 `{id, slug, status: "requested", expires_at, created: true}` (→ tenencia, 2026-10-30; antes 201 lista al momento, que se sigue aceptando: sin `status` = lista); 200 la viva de ese navegador con su `status` (`created: false`); 503 `base.demo_full` |
  | `GET /internal/hubs/{id}` (`get_hub`) | — | 200 `{status}` (abajo, «Lo que añadió la tenencia»); 404/410: la demo ya no existe |
  | `POST /internal/demos/{slug}/codes` (`create_demo_code`) | `{session_key, language}` | 201 `{code, expires_at}`; 404; 410 `base.hub_gone`; 403 `base.demo_not_owner` |

  `503 base.demo_full` es el **único 5xx** que el cliente trata como negativa (`HubRefused`, por
  `hub_client.DEMO_REFUSALS`) y solo en `create_demo`; el resto de 5xx siguen siendo `HubUnavailable`. Una
  respuesta que no nombra un hub `demo-…` con su `expires_at` (con zona) no se sigue nunca: estado `unavailable`.
- **Estados de `/demo/`** (siempre 200, `data-testid="demo-state-<estado>"`): `off` (`DEMO_ENABLED=False`),
  `idle`, `ready` (demo viva: «Back to my demo» y los minutos que le quedan), `expired` (la sesión guardaba una
  vencida, que se borra al decirlo, el Hub respondió 410/404, o se llega desde la página 410 de una demo sin tener
  otra en marcha), `full`,
  `throttled`, `unavailable` (Hub caído u otra negativa, que se registra en el log) y `failed` (el callback del Hub
  no aceptó el código: `/demo/?state=failed`). El `?state=` de la dirección solo elige uno de esos mensajes; nunca
  hace pasar por `ready` a quien no tiene demo.
- **La página 410 de una demo terminada** enlaza a `/demo/?state=expired`, que no dice cuál terminó: puede ser la de
  este navegador, antes de su hora (`demo_expire`, «Expire now» del admin del Hub; la sesión solo sabe `expires_at`),
  u otra. Si la sesión guarda una viva, se pregunta por ella al Hub (`GET /internal/hubs/{id}`): terminada
  (`ENDED_STATUSES`, 404 o 410) → **borra** `session["demo"]` y pinta `expired`; si no, o si el Hub no contesta, se
  conserva y se pinta `ready` o `preparing`. Es la única visita de `/demo/` que consulta al Hub: es una página pública
  (rastreadores, recargas), y quien vuelve directo a `/demo/` y pulsa «Back to my demo» ya aterriza en `expired`
  (`/demo/enter/` oye el 410).
- **Límites**: `DEMO_ENABLED` (interruptor único) y `DEMO_SPAWN_RATELIMIT` (`3/h` por dirección, django-ratelimit
  sobre la caché como el formulario de contacto, y **solo demos nuevas**: la función de la tasa devuelve `None`
  si el navegador ya tiene una viva). El tope global de demos vivas y «una por navegador» los aplica el Hub. El
  WAF limita además `/demo` por IP.
- **CSP**: `/demo/` y `/demo/enter/` fijan su propia política (la pública con
  `form-action 'self' <HUB_ORIGIN_PATTERN>`) y `PublicCSPMiddleware` la respeta: el formulario de `/demo/enter/` va
  al origen de los hubs, y el de `/demo/` va a `/demo/start/`, que responde con un 302 al host de la demo, y Chrome
  aplica `form-action` también a esa redirección (con `'self'` solo, el botón no hacía nada; visto en prod el
  2026-10-17). El resto de la web pública sigue con `form-action 'self'`.
- **SEO**: `/demo/` está en el sitemap (0.6) y es indexable (su GET no crea nada); `/demo/enter/` lleva `noindex`
  (meta y `X-Robots-Tag`) y `no-store`.
- **Direcciones `demo-`**: `live.slugs` (≥ `cc36065`) reserva el prefijo para los clientes, así que un slug elegido
  `demo-…` es 409 `hubs.slug_reserved`, y `queries.addresses.base_slug` quita el guion del prefijo al proponer
  (`Demo Bar` → `demobar`, `Demo` → `demostore`) en vez de caer en `my-business`.
- **CTA**: «Try the demo» en el hero, en la banda final de la portada y en la barra para el visitante sin sesión.

### e2e

La de punta a punta es la del Hub (`hub/tests/e2e/demo.spec.ts`, cómo correrla en `hub/tests/e2e/README.md`, «La
demo»): necesita este SaaS con su `HUB_INTERNAL_URL` en el Hub de la pila. La del SaaS
(`tests/e2e/demo-door.spec.ts`) cubre la puerta sin Hub.
