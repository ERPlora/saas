# `whatsapp` — la mitad de erplora.com de la bandeja de WhatsApp del Hub

App de plataforma del SaaS (`LiveAppConfig`, `kind = "platform"`, siempre activa), en la raíz junto a `billing/` y
`fiscal_gateway/`. Es la cuenta de WhatsApp Business de cada negocio ante Meta: su número y su permiso (Embedded
Signup), el webhook de Meta, la entrega al Hub con reintento, los envíos con el cupo del plan, las plantillas y los
adjuntos. **Sin pantallas en el panel** (PLAN-SAAS, bloque 12): la bandeja y sus ajustes son del Hub
(`hub/apps/whatsapp_inbox/`); por eso no hay `frontend/` ni `UI-REQUESTS.md`. Manual y flujos: `WORKBOOK.md`
(`WHATSAPP-Fnn`). Porte de `erplora-old/saas` `apps/whatsapp_inbox/` (`origin/develop`) y del inventario
`fi:saas/auth-services` (MIGRATION-TASK APP-WHATSAPP, con FIX-SAAS-WHATSAPP-GATEWAY-DOORS).

**Estado: completa (2026-10-30)**: los 18 flujos `hecho` (WHATSAPP-F01…F18; F16, la muestra de la cabecera de una
plantilla, desde saas#154 + hub#398). Lo decidido al migrarla está en `PLAN-SAAS.md`, ronda «cierre de `whatsapp`».

## El contrato manda

Las puertas 1–12 son las del `WORKBOOK.md` de `whatsapp_inbox` del Hub, «Contrato con el SaaS», y **no se
renombran** (el Hub ya está en producción con ellas; las 10–12 nacieron aquí, saas#63, y el Hub las recoge desde
hub#151). Firma de todo `/internal`, en los dos sentidos:
`X-Erplora-Timestamp` + `X-Erplora-Signature` = HMAC-SHA256 de `f"{timestamp}.{cuerpo}"` con
`INTERNAL_SHARED_SECRET` (±300 s; `accounts.signing`, v1 o v2, secreto actual o el previo).

| Puerta | Sentido | Qué | Aquí |
|---|---|---|---|
| 1 `POST /internal/whatsapp/inbound` | SaaS → Hub | un mensaje, eco o historial | `hub_client.post_inbound`, desde `gateway.deliveries.deliver` |
| 2 `POST /internal/whatsapp/status` | SaaS → Hub | un estado con su `client_message_id`; sin ella, el de una respuesta del dueño desde el móvil ya entregada por la puerta 1 | `hub_client.post_status` |
| 3 `PUT /internal/whatsapp/channel` | SaaS → Hub | el canal | **no se usa**: va en la foto (puerta 4) |
| 4 clave `whatsapp` de `PUT /internal/hubs/{id}/state` | SaaS → Hub | el canal con la versión de la foto | `queries.channel_block` en `hubs.queries.hub_sync.hub_snapshot`; `services.channel_snapshot.announce_channel` sube la versión y empuja tras el COMMIT (también el rechazo por tope, una vez por cifra) |
| 5 `POST /internal/whatsapp/send` + `Idempotency-Key` | Hub → SaaS | enviar; el 409 `whatsapp.reconnect_needed` (Meta dijo 190: el permiso caducó o se retiró; el número queda «Hay que reconectar»), distinto de `not_connected`, ya en el contrato del Hub; una plantilla con foto, vídeo o documento en la cabecera lleva su archivo (`header_format` + `header_sample`), que se sube al número (`meta.upload_media`) antes de enviarla; el 409 `whatsapp.cap_reached` no cambia, pero empuja la foto con el consumo real del mes si no se había avisado esa cifra (WHATSAPP-F05; `WORKBOOK.md`, «Para quien lo mantiene») | `internal.send` → `gateway.sending.send` |
| 6 `POST /internal/whatsapp/erase` | Hub → SaaS | olvidar un número de cliente | `gateway.deliveries.erase` |
| 7 | — | envío de estados (obligación de la 2) | el webhook los aparca y `deliver` los empuja |
| 8 `POST /internal/whatsapp/templates` + `Idempotency-Key` | Hub → SaaS | registrar una plantilla (con una cabecera de foto, vídeo o documento, su muestra en base64, que se sube antes a Meta: cuerpo hasta `MAX_TEMPLATE_BODY_BYTES`, WHATSAPP-F16); a un 190 de Meta, 409 `whatsapp.reconnect_needed` y el número «Hay que reconectar», como en la 5 (el Hub ya lo entiende, hub#245) | `gateway.message_templates.submit_template` |
| 9 `POST /internal/whatsapp/templates/delete` | Hub → SaaS | borrar una plantilla en un idioma; a un 190 de Meta, 409 `whatsapp.reconnect_needed`, como en la 8 | `gateway.message_templates.delete_template` |
| 10 `POST /internal/whatsapp/config` | Hub → SaaS | lo público para abrir la ventana de Meta, con `redirect_uri` (la página de vuelta) | `gateway.number_connection.config` |
| 11 `POST /internal/whatsapp/connect` | Hub → SaaS | conectar el número que dio la ventana | `gateway.number_connection.connect` |
| 12 `POST /internal/whatsapp/disconnect` | Hub → SaaS | desconectar | `gateway.number_connection.disconnect` |

Respuestas y códigos de cada puerta: el docstring de `internal.py` (comunes: 401 `unauthorized`, 405, 413, 422
`invalid_payload` con `fields`, 404 `hub_unknown`, también para una demo) y el de cada función de `gateway/`.
Las puertas 10–12 y la página de vuelta de la ventana de Meta (`GET /whatsapp/return`) están escritas en el
`WORKBOOK.md`, «Para quien lo mantiene»; el Hub las llama desde sus ajustes de la bandeja (hub#151).

## Qué hay

| Pieza | Qué hace |
|---|---|
| `models.py` | `PhoneNumber` (número de un negocio, permiso y PIN cifrados; uno activo por negocio, un dueño por número), `Template` (espejo de las plantillas de Meta), `TemplateSubmission` (clave de cada registro de la puerta 8), `Send` (clave de cada envío de la puerta 5), `Usage` (contador del mes, UTC, y la cifra que el rechazo por tope ya avisó al Hub), `Delivery` (lo que espera al Hub: mensaje o estado) |
| `crypto.py` + `fields.py` | Fernet (`FERNET_KEY` + `FERNET_KEY_PREVIOUS`, `MultiFernet`) y el campo cifrado: lo que no se descifra se lee vacío y queda en el registro como error |
| `meta.py` | Cliente de la API Graph (httpx, 5 s/15 s, 30 s al enviar): token en cabecera, sin redirecciones, `MetaRefused` (código, subcódigo, `error_user_msg`) y `MetaUnreachable(sent)` (también, con `sent=False`, un servidor que no puede cargar sus certificados de confianza: `base.tls`); adjuntos solo de hosts de Meta por https (un 4xx de la descarga es `MetaRefused` con el error de Meta, leído hasta 16 KiB); `redirect_uri` (la página de vuelta válida, o `""`), `exchange_code` (con esa `redirect_uri`), `exchange_token`, `token_expiry`; `upload_sample` (la *Resumable Upload API*: la muestra de una cabecera con archivo → su `header_handle`, 60 s), `upload_media` (el archivo de la cabecera de un envío → su id en el número, 60 s) |
| `parse.py` | Lectura pura del aviso de Meta: mensajes, ecos, historial y su continuación, estados, veredictos de plantillas |
| `webhooks.py` | `GET/POST /webhooks/whatsapp/`: verificación (`hub.verify_token`) y firma `X-Hub-Signature-256`; 503 sin configurar, 403, 413, 400 |
| `hub_client.py` | Las puertas 1 y 2, firmadas; `Unreachable` sin respuesta o sin los certificados de confianza del servidor (`base.tls`) |
| `internal.py` | Las puertas 5, 6, 8, 9 y 10–12 (`_door`: firma, tamaño, esquema, `Idempotency-Key`) |
| `gateway/` | Los pasos de cada puerta alrededor de las operaciones: nunca una transacción esperando a Meta o al Hub. Sin ORM. Un módulo por tarea, sin reexportar nada desde el paquete: `deliveries` (lo que avisa Meta, empujado al Hub, y la puerta 6), `sending` (la 5), `message_templates` (la 8, la 9 y la relectura de la lista de Meta), `token_renewal` (la renovación diaria del permiso), `number_connection` (las 10–12) y `answers` (el sobre de error y los códigos de Meta según lo que se le dice al Hub) |
| `services/` | Los comandos, las únicas escrituras de la app. Un módulo por entidad o caso de uso, sin reexportar nada desde el paquete: `platform_actor` (el permiso y el contexto de plataforma), `channel_snapshot` (el canal en la foto del Hub), `meta_webhook` (lo que avisa Meta), `delivery_queue` (lo que espera al Hub, «Entregar al Hub ahora» y la puerta 6), `message_sends` (la 5), `template_mirror` (la 8, la 9 y el espejo de las plantillas), `phone_numbers` (el número, las puertas 11 y 12 y la renovación del permiso) y `retention` (el olvido diario) |
| `templates.py` | Las reglas de Meta de una plantilla antes de llamarla (`check`), sus componentes y la lectura de la lista de Meta (`from_meta`) |
| `signup_return.py` | `GET /whatsapp/return`: la vuelta de la ventana de Meta; devuelve el código (o el motivo de Meta) por `postMessage` solo al origen del hub que nombra el `state` y se cierra; COOP `unsafe-none` solo aquí, el dato en `json_script` y el script con el nonce de la CSP; plantilla `templates/whatsapp/signup_return.html` |
| `media.py` | `GET /whatsapp/media/<id de la entrega>`: el adjunto de un cliente con la sesión de erplora.com y miembro aceptado del negocio, en streaming desde Meta, sin caché; lo que no es imagen, audio o vídeo se descarga con CSP `sandbox`; a un 190 de Meta, al pedir el adjunto o al descargarlo, 409 `whatsapp.reconnect_needed` y el número «Hay que reconectar» (sin número, 409 `whatsapp.not_connected`) |
| `emails.py` | «Vuelve a conectar WhatsApp», en el idioma del propietario |
| `admin.py` | Números, plantillas, entregas, envíos y consumo: solo lectura; acciones de superusuario (desconectar, volver a leer las plantillas, entregar ahora). `support` solo mira (`0002`) |
| `checks.py` | `whatsapp.E001` (`FERNET_KEY` no es una clave Fernet) y `whatsapp.I001` (WhatsApp apagado, informativo; también con una `WHATSAPP_REDIRECT_URI` no válida) |

## Operaciones (`@operation`, permiso `whatsapp.manage`, contexto de plataforma)

- Comandos (`services/`): `whatsapp.webhook.ingest`, `whatsapp.delivery.claim|record|hold|due_now`,
  `whatsapp.message.claim|record|erase`, `whatsapp.template.claim|record|forget|sync`,
  `whatsapp.number.connect|disconnect|reconnect_needed|renewal|alerted`, `whatsapp.retention.purge`.
- Consultas (`queries.py`): `whatsapp.template.account`, `whatsapp.number.renewal_due`,
  `whatsapp.number.connecting`, `whatsapp.media.locate`; y las funciones `known_hub` y `channel_block` (la foto).
- Eventos (`events.py`, outbox en la misma transacción): `whatsapp.webhook.ingested`, `whatsapp.delivery.recorded`,
  `whatsapp.message.recorded|erased`, `whatsapp.template.registered|forgotten|synced`,
  `whatsapp.number.reconnect_needed|connected|disconnected`, `whatsapp.retention.purged`. Sin `live.py`: no hay
  consultas vivas (no hay pantalla).

## Datos

- **Cupo**: `Plan.whatsapp_messages_per_month` (`hubs/0012`: Gratis 30, Starter 150, Standard 300; 0 = ninguno).
  Reserva atómica al aceptar (`UPDATE … WHERE used < limit`); `Idempotency-Key` repetida = la misma respuesta, sin
  segundo envío ni segundo consumo; Meta 2xx sin id = enviado para siempre (erplora-old/saas#2653).
- **Retención** (`whatsapp_purge`): entregado > 30 días, estados > 30 días, no recogido > 30 días (con aviso en el
  registro por negocio, erplora-old/saas#1930) y claves de envíos y registros > 30 días (erplora-old/saas#2662).
- Nada de lo que envía el negocio se guarda, salvo la clave; los adjuntos nunca.

## La entrega al Hub (`saas-worker`, saas#305)

Lo que espera al Hub lo entrega el proceso `saas-worker` (`manage.py run_worker`, `base/worker.py`; su servicio lo
crea el repo `aws`, aws#59), no una tarea por minuto. Se despierta con lo primero de: el `NOTIFY whatsapp_delivery`
que `services.delivery_queue.wake_the_worker` manda tras el COMMIT de lo que deja una entrega pendiente o mueve su espera, la hora
del siguiente reintento (`whatsapp.delivery.next_due`) y el siguiente cuarto de hora; entre despertares no consulta la
base de datos (su espera es un `select` sobre el socket de su conexión `LISTEN`, `base/listener.py`).

- Cada pasada es `gateway.deliveries.deliver_pass`: bajo el lock de `whatsapp_deliver` (una a la vez, también con el comando) y
  de 50 s como mucho (`gateway.deliveries.PASS_BUDGET`): cada lote reserva solo las entregas cuyas llamadas al Hub caben en lo
  que le queda (10 s cada una en el peor caso: 5 s para conectar y 5 s para responder). Así nada reservado (5 min; el
  webhook, 20 llamadas = 200 s) se vuelve a reservar mientras aún se empuja. Si queda más, la siguiente empieza ya.
- Orden por negocio: un mensaje no sale antes que otro más antiguo de su negocio que aún espera (como mucho
  `queries.IN_ORDER_ATTEMPTS` = 8 intentos, una hora; al llegar al tope, WARNING `saas.worker.order_released hub=…
  delivery=… attempts=8`); los estados no esperan; los demás negocios siguen. Cada reclamación (el worker, el webhook,
  «Entregar al Hub ahora») guarda hasta su COMMIT el lock de los negocios que reclama (`services.delivery_queue.CLAIM_LOCK`,
  `pg_try_advisory_xact_lock`): otra no empuja un mensaje mientras uno anterior de su negocio está reservado sin
  COMMIT.
- `SIGTERM` (un despliegue) acaba la llamada en curso, devuelve lo reservado sin empujar (vence ya, para el proceso
  siguiente) y sale con 0.
- Una pasada que revienta escribe una línea ERROR `saas.worker.pass_failed task=whatsapp_deliver` (la alarma de `aws`
  filtra ese texto) y el proceso sigue; tras un fallo vuelve a mirar en 60 s como mucho.
- `manage.py whatsapp_deliver`: la misma pasada, a mano (diagnóstico y rescate); ya no está programada. `pre` tiene
  su propio proceso desde aws#59 (servicio `saas-worker-pre` del cluster `erplora-pre`, leído el 2026-11-11).

## Tareas (ECS, `saas-cron`)

- `manage.py whatsapp_refresh_tokens`: cada día, renueva los permisos a 14 días de caducar (bajo un lock de nombre),
  marca «Hay que reconectar» y avisa al propietario. Sin ningún número que renovar sale bien y lo dice (`due=0`),
  aunque falte la app de Meta (no pide sus credenciales); con números que renovar sale con error sin la app de Meta
  (`whatsapp.token.not_configured`) o si un número revienta.
- `manage.py whatsapp_purge [--days N]`: cada día; N de 1 a 30.

Las programa el repo de infraestructura (`aws`, `stacks/prod/scheduler.tf`), que también da los secretos
(`WHATSAPP_APP_ID`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_CONFIG_ID`, `FERNET_KEY`,
`FERNET_KEY_PREVIOUS`; `secrets.tf` y `apps.tf`, y los de `pre`, propios, en `pre_data.tf`).

## Ajustes

`WHATSAPP_APP_ID`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_CONFIG_ID`, `WHATSAPP_GRAPH_VERSION`
(`v25.0`), `WHATSAPP_WEBHOOK_MAX_BYTES`, `WHATSAPP_MEDIA_BASE_URL` (el origen de erplora.com: el Hub solo acepta ese),
`WHATSAPP_REDIRECT_URI` (la página de vuelta de la ventana de Meta: por defecto `WHATSAPP_MEDIA_BASE_URL` +
`/whatsapp/return`; https fuera de `DEBUG`; tiene que estar entre las «Valid OAuth Redirect URIs» de la app de Meta),
`WHATSAPP_WEBHOOK_OVERRIDE_URL` (vacío en producción; en un entorno que comparte la app de Meta, como `pre`, su propio
`/webhooks/whatsapp/`: al conectar un número la suscripción la pasa a Meta con `WHATSAPP_VERIFY_TOKEN`, y los avisos de
esa cuenta llegan ahí salvo los de plantillas y de la cuenta, que Meta manda siempre a la dirección de la app; el
valor de `pre` está en `deploy/app-env.json`),
`FERNET_KEY` (en desarrollo, una fija; en producción nace vacía y el check la exige) y `FERNET_KEY_PREVIOUS`.

## Tests

`TEST_DB_NAME=test_saas_next_<tema> uv run pytest -q whatsapp`. Meta se sustituye solo en la frontera HTTP (`respx`,
con cuerpos de su documentación y de los tests viejos); el Hub, con su doble HTTP real de `hubs.tests.hub_double`, que
comprueba la firma. Cada test cita su clave del registro en el docstring del fichero: `WHATSAPP-Gnn` los de antes de
`promote` y `WHATSAPP-Fnn` los posteriores, con el mismo número.

`tests/test_channel_contract.py` valida la clave `whatsapp` de la foto contra una copia campo a campo de
`ChannelSyncIn` del Hub: un bloque que no la pase hace que el Hub rechace la foto entera (422), y el empuje lo deja
en el log como `ERROR hubs.sync.refused … call=state`. Si cambia el esquema del Hub, cambia esa copia.

e2e: `tests/e2e/panel/whatsapp.spec.ts` (el webhook de Meta en el Django real del panel, el Hub con su doble) y
`tests/e2e/panel/whatsapp-hub.spec.ts`, la cruzada contra un Hub de verdad (Meta → erplora.com → la bandeja del Hub):
necesita la pila del Hub y un SaaS de este checkout al lado (receta en su cabecera, con `WHATSAPP_MEDIA_BASE_URL` en el
puerto de ese SaaS: el Hub solo acepta adjuntos de su `SAAS_URL`); sin `E2E_CROSS_HUB_PORT` se salta. Su siembra,
`tests/e2e/panel/whatsapp_hub_seed.py` (la misma que usan los e2e de `whatsapp_inbox` del Hub), deja a `a` su número,
las plantillas que erplora.com guarda tras leer la lista de Meta (aprobadas, en revisión, rechazada con su motivo y una
con foto en la cabecera hecha en WhatsApp Manager, todas `e2e_…`) y el consumo del mes (`--used N`, 0 por defecto),
sin llamar a Meta; su test es `tests/test_whatsapp_hub_seed.py`.
El alta del número, también contra un Hub de verdad: `tests/e2e/panel/fix-saas-whatsapp-embedded-signup-return.spec.ts`
(la página de vuelta y las puertas 10–12) y, del lado del Hub, `tests/e2e/whatsapp-inbox-connect-return.spec.ts` de
su repo (WHATSAPP-F01 y WHATSAPP-F11 de punta a punta: «Conectar WhatsApp», la ventana, la vuelta y la puerta 11 hasta
«Conectado»), con este SaaS al lado y solo Meta simulada: su ventana, y su Graph, al que este SaaS llega con
`HTTPS_PROXY` y en el que confía con `SSL_CERT_FILE` (receta en la cabecera de la spec).
No hay `UI-REQUESTS.md`: la app no tiene pantallas en el panel ni pide nada a `@erplora/ui`.
