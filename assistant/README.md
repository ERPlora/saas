# assistant — la pasarela de IA de erplora.com

App de plataforma del SaaS (`LiveAppConfig`, `kind = "platform"`), en la raíz junto a `base/`. Manual de uso y
flujos: [`WORKBOOK.md`](WORKBOOK.md) (y [`WORKBOOK.en.md`](WORKBOOK.en.md), la traducción de su parte de usuario con
su hash en la cabecera, el esquema de `translate_workbooks` del Hub). Portada en dos partes: la 1 (MIGRATION-TASK
APP-ASSISTANT-1) con los proveedores, sus claves del entorno, los modelos, qué modelo contesta, la prueba de un modelo
y la auditoría; la 2 (APP-ASSISTANT-2) con las puertas del Hub (`/internal/assistant/*`): el turno, sus herramientas y sus adjuntos, el cupo por plan y el uso, la búsqueda en la
documentación y las denuncias. El contrato de esas puertas, en «Para quien lo mantiene» del WORKBOOK. Desde la ronda
2026-10-30e (PLAN-SAAS §23, plan `knowledge/raw/plans/2026-10-30-asistente-saas.md`) la pasarela contesta también, en
proceso, al asistente del propio panel (`base/assistant.py`, `POST /api/assistant/turn`), con un cupo por cuenta y
su propia documentación para buscar (`assistant.docs.search`, la búsqueda de texto completo de Postgres, ASSISTANT-F27), la misma que el Hub
busca por `/internal/assistant/docs/search` (ASSISTANT-F28). El chat del panel
(ASSISTANT-F25) viene del «Asistente Cloud» del panel viejo: preguntarle (SAAS_DASHBOARD-F220) y confirmar o cancelar
la acción que propone (SAAS_DASHBOARD-F221, hoy la tarjeta «¿Ejecutar esta acción?»). Lo decidió Ioan el 30/10/2026
(PLAN-SAAS §23): el mismo asistente que el del Hub, con las herramientas propias de erplora.com, porque el Sidekick de
Shopify, el Square Assistant, el asistente de Stripe y el Copilot de GitHub contestan en el panel de la cuenta. La
búsqueda en la documentación viene de `search_cloud_docs`, una de las herramientas de aquel asistente
(SAAS_DASHBOARD-F220), cuyo índice vivía en memoria y se rehacía en cada arranque; aquí es una herramienta del panel
con su índice en la BD (plan `knowledge/raw/plans/2026-10-30-asistente-saas.md` §5, PLAN-SAAS §23), porque el Sidekick de
Shopify, el Square Assistant y el asistente de Stripe contestan el «cómo se hace» con su propia ayuda y la citan.

Completa desde el 2026-11-03. Lo que queda fuera, con su issue: `WORKBOOK.md`, «Lo que queda fuera».

## Anatomía

| Fichero | Qué hace |
|---|---|
| `apps.py` | `AssistantConfig`: `assistant.manage`, de la plataforma y del personal, y `assistant.ask`, de toda cuenta (el asistente del panel); registra la auditoría. |
| `frontend/` | El chat del panel (ASSISTANT-F25): el del Hub, de `@erplora/ui/components`, configurado en `options.ts` (`SAAS_ASSISTANT`, con su frase bajo el cupo agotado en `spentNoteKey`); `components/AssistantTopbar.vue` (el botón de la barra) y `components/AssistantBackground.vue` (el panel con su vacío y sus atajos), que `frontend/main.ts` monta como `chrome`. Sus palabras, en `saas.assistant.*` del catálogo de la entrada (`frontend/locale`). |
| `models.py` | `AIProvider` (una de las cuatro API, su dirección y la variable del entorno de la que lee su clave, `key_variable`, una de `KEY_VARIABLES`; `api_key` la lee en cada llamada), `AIModel` (precios, los de leer y escribir la caché del proveedor entre ellos, contexto, qué admite), `AIRoutingPolicy` (una fila: el modelo que contesta y su reserva), `AssistantUsage` (lo gastado por negocio, mes, modelo y modo del asistente del Hub, `server` o `browser`; una demo, una fila por modelo y modo en su vida; una cuenta, una por mes y modelo, con las marcas `near_warned_at` y `spent_warned_at` de sus correos de ASSISTANT-F29) y `DocChunk` (un fragmento de la documentación y las palabras por las que se busca, `search`, que escribe `docs.index` con el diccionario de su idioma y lee un índice GIN); `estimate_cost`, `content_hash`. |
| `crypto.py` | Fernet con `FERNET_KEY` (+ `FERNET_KEY_PREVIOUS` para leer en una rotación), el de la rotación de las credenciales de WhatsApp (`rotate_encryption_keys`). |
| `schemas.py` | Entradas y salidas; la clave viaja como `SecretStr`. |
| `queries/` | Lecturas (`@operation`, `kind="query"`), un módulo por entidad: `provider_keys` (la conexión de un proveedor, con su clave del entorno), `routing_policy` (la política y la ruta de un turno), `callers` (quién llama desde el Hub), `usage` (el cupo que queda), `docs` (la búsqueda en la documentación y lo que ya tiene el índice) y `gates` (`staff_with` y `platform_only`, quién puede leer). |
| `services/` | Escrituras (`@operation`, `kind="command"`), cada una con el permiso del modelo de Django que la respalda (o solo la plataforma), un módulo por entidad: `model_choice` (qué modelos se quedan, cuál contesta y la prueba desde el admin), `encryption` (`encrypted_columns` y la rotación), `turn_usage` (el cupo de mensajes y lo gastado), `answer_reports` (la denuncia de una respuesta), `documentation` (el índice de la documentación) y `platform_actor` (`platform_context`). |
| `routing.py` | El turno a través de su ruta: prueba los modelos en orden y pasa a la reserva si el proveedor falla antes de contestar. |
| `internal.py` | Las puertas del Hub, vistas asíncronas firmadas (`door`: método, tamaño, firma, contrato, quién llama y freno por negocio): el turno en directo y de una vez, el cupo, la búsqueda en la documentación y la denuncia. |
| `internal_browser.py` | La puerta del turno cuyas herramientas ejecuta el navegador de la persona (`/internal/assistant/browser/stream`, ASSISTANT-F30): el índice de operaciones delante de las instrucciones y el modo `browser`. |
| `internal_agent.py` | Las puertas del agente del Hub (`/internal/agent/turn` y `/internal/agent/usage`, ASSISTANT-F31 y F32), firmadas con el mismo `door`. |
| `agent_turn.py` | El turno del agente, de una vez: su política (`agent`), siempre razonando con el esfuerzo de su nivel, sus respuestas del mes y sus pases de continuación propios; con el asistente comparte solo lo que habla con los proveedores. |
| `usage_cost.py` | Lo gastado en una llamada: sus tokens (`Tokens`: toda la entrada y, de ella, lo que la caché leyó y escribió) y su coste con los precios del modelo (`cost`; sin precio de la caché, al de entrada). |
| `turn.py` | El turno: prepara la conversación, ofrece las herramientas, emite los frames y lo gastado (`Outcome`); y el turno tal como lo sirve una puerta, sea la del Hub o la del panel (`start`, `frames`/`stream`, `settle`, `spend`, `Refused`). |
| `history.py` | La conversación que lee el modelo (`window`): la petición en curso y la anterior enteras; de las más antiguas, lo que devolvieron sus herramientas como una nota corta (`CLEARED`) que dice que la llamada salió bien y que el modelo tuvo su resultado —un resultado con un `error` (rechazada, cancelada o fallida) se queda entero—, y solo las más recientes que caben en `BUDGET_TOKENS` (estimados a cuatro caracteres por token). Lo que cambia solo cambia cuando la persona escribe, así que la caché del proveedor sigue leyendo lo mismo dentro de una petición. |
| `continuation.py` | El token de continuación de un solo uso (`continuation_token`, `is_continuation`), la marca con la que un turno del Hub hace el trabajo de una de esas herramientas sin gastar mensaje (`for_call`, `is_for_call`; una vez por herramienta), lo que decide que un turno no gaste (`costs_no_message`) y cómo se nombra al llamante en sus presupuestos (`caller_key`, `tool_budget`). |
| `server_tools.py` | Las herramientas que ejecuta erplora.com: la fecha y la hora, el tipo de cambio (Frankfurter) y la búsqueda en la web (Brave Search, solo con `BRAVE_SEARCH_API_KEY` y solo en el chat, nunca en una automatización; encendida en producción desde el 2026-11-05, saas#277). |
| `attachments.py` | Los adjuntos: imágenes y PDF tal cual al modelo que ve; Word/Excel/texto, y el PDF para el que no ve, a texto en memoria, con topes y el zip comprobado. El cuerpo de las puertas lo guarda en memoria el servidor (`config/asgi.py`, `BodiesInMemory`), nunca en el temporal en disco de Django. |
| `knowledge.py` | La documentación del asistente del panel (ASSISTANT-F27): `chunk_markdown` (corte por `##`/`###`, ventana de 220 palabras con solape de 50) y sus cuatro fuentes (ayuda pública, documentación de las apps del Hub por `apps.doc.list`, parte de usuario de los WORKBOOK del panel y los planes en venta por `hubs.plan.list`); `en_header`, la primera línea de un `WORKBOOK.en.md` (los mismos bytes que `base.catalog` del Hub para los comentarios en línea propia fuera de un bloque de código), que `tests/test_knowledge.py` exige en todos los del repo; sin ORM. |
| `providers/` | Clientes `httpx` de OpenAI, Anthropic, Gemini y DeepSeek (`base.py`, `factory.py`): eventos normalizados, sin SDK; el de Anthropic pide a su caché lo que repite cada llamada de una petición (las herramientas, las instrucciones y la conversación) y su uso dice lo que la caché leyó y escribió; cada cliente toma el contexto TLS de `base.tls` (`trusted_context`): si el servidor no puede cargar sus certificados (`SSL_CERT_FILE`), el fallo es definitivo y nombra la variable y el fichero. |
| `auditlog.py` | Registro de auditoría (django-auditlog) de los proveedores, los modelos y la política, sin `updated_at`. |
| `events.py` | Nombres de los eventos del outbox (sin la clave ni lo que escribe una persona). |
| `emails.py` | Los correos de ASSISTANT-F29 a una cuenta, en su idioma y con la marca de ERPlora (`base.emails.branded_message`): `send_messages_near` (80 % del mes) y `send_messages_spent` (el último); uno que no sale se registra como `assistant.mail.not_sent` y devuelve `False`. |
| `admin/`, `templates/admin/assistant/` | Admin de Django, un módulo por página: `providers` (proveedores con sus modelos, la variable de su clave y si la tiene, sin enseñar nada de ella, y «Elegir modelos del proveedor», asíncrona), `routing_policy` («Modelo que contesta» y «Probar un modelo»), `model_tries` (la ejecución asíncrona en directo de una prueba), `usage` («Registros de uso del asistente», solo lectura) y `staff` (el miembro del personal que actúa, tal como lo ven las operaciones). |
| `agent_exam/` | El examen de modelos del agente (lo que contesta solo por WhatsApp): `exam.json` (las instrucciones, dos negocios de examen con sus operaciones y lo que devuelve cada una, y los casos de WhatsApp con su criterio de acierto escrito), `casebook` (los casos y la puntuación), `storefront` (el negocio y el servidor de sus tres herramientas, `describe`, `read` y `write`), `conversation` (las rondas de una respuesta y una pasada entera, `Session`), `reach` (los modelos candidatos y por dónde se llega a cada uno con el cliente de la pasarela) y `scorecard` (las tablas). |
| `management/commands/` | `rotate_encryption_keys`, `index_docs` y `agent_exam`. |

## Datos

| Dato | Dónde | Se borra |
|---|---|---|
| Proveedor: nombre, identificador, API, dirección, variable de su clave, activado, notas | BD `saas`, `assistant_aiprovider` | A mano en el admin (con sus modelos) |
| Clave de un proveedor | Solo el entorno de erplora.com (el secreto de su tarea), nunca la BD | Vaciando su variable y desplegando |
| Modelo de un proveedor: identificador, nombre, contexto, precios por millón de tokens (de entrada, de salida y de leer y escribir su caché), si está disponible | BD `saas`, `assistant_aimodel` | Al quitarlo de la elección del proveedor o a mano (nunca uno que use la política) |
| Qué modelo contesta y su reserva, quién lo cambió | BD `saas`, `assistant_airoutingpolicy` (una fila) | Nunca |
| Quién cambió cada cosa y cada prueba de un modelo (sin la clave ni el mensaje) | BD `saas`, `auditlog_logentry` | A los 90 días (`cleanup_old_logs`, ACCOUNTS-F37) |
| Lo gastado por un negocio en un mes con cada modelo y modo: mensajes del cupo, tokens del turno (toda la entrada y, de ella, los leídos y escritos en la caché del proveedor) y de las huellas y coste (USD) | BD `saas`, `assistant_assistantusage` (una fila por negocio, mes, modelo y modo) | Con el negocio (al purgarlo); nunca a mano |
| Lo gastado por una demo en toda su vida | BD `saas`, `assistant_assistantusage` (una fila por dirección `demo-…`, modelo y modo) | Al nacer otra demo, las de más de un día |
| Un token de continuación ya usado y una denuncia ya enviada (solo su clave) | Caché de Django | A los 15 minutos y a las 24 horas |
| Fragmentos de la documentación del panel: fuente, ruta, idioma, títulos, texto, hash y las palabras por las que se buscan | BD `saas`, `assistant_docchunk` | Al dejar de existir en su fuente (el siguiente `index_docs`) |

No se guarda ninguna conversación ni adjunto alguno: el turno pasa y se olvida (ASSISTANT-F17).

## Operaciones

| Operación | Permiso que comprueba | Evento |
|---|---|---|
| `assistant.provider.connection` | `view_aiprovider` | — |
| `assistant.policy.show` | `view_airoutingpolicy` | — |
| `assistant.route.resolve` | la plataforma; el personal, `change_airoutingpolicy` (un modelo) | — |
| `assistant.model.select` | `add_aimodel` y `delete_aimodel` | `assistant.model.selected` |
| `assistant.policy.update` | `change_airoutingpolicy` | `assistant.policy.updated` |
| `assistant.model.try` | `change_airoutingpolicy` | `assistant.model.tried` |
| `assistant.encryption.rotate` | solo la plataforma | `assistant.encryption.rotated` |
| `assistant.caller.resolve` | solo la plataforma | — |
| `assistant.usage.show` | la plataforma; el personal, `view_assistantusage` | — |
| `assistant.service.connection` | solo la plataforma | — |
| `assistant.message.claim` | solo la plataforma | `assistant.message.claimed`; el de una cuenta que llega al 80 % o al último del mes, `assistant.usage.warned` (una vez por aviso y mes, ASSISTANT-F29) |
| `assistant.message.release` | solo la plataforma | `assistant.message.released` |
| `assistant.usage.record` | solo la plataforma | `assistant.usage.recorded` |
| `assistant.agent_usage.show` | la plataforma; el personal, `view_assistantusage` | — |
| `assistant.agent_reply.claim` | solo la plataforma | `assistant.agent_reply.claimed` |
| `assistant.agent_reply.release` | solo la plataforma | `assistant.agent_reply.released` |
| `assistant.report.send` | solo la plataforma | `assistant.report.sent` |
| `assistant.docs.list` | solo la plataforma | — |
| `assistant.docs.index` | solo la plataforma | `assistant.docs.indexed` |
| `assistant.docs.search` | `assistant.ask` (toda cuenta) | — |

Todas llevan `ai=INTERNAL` (son la pasarela, no herramientas del asistente) salvo `assistant.docs.search`, que es
`AI(...)`: la herramienta `assistant__docs__search` del asistente del panel. La puerta
`/internal/assistant/docs/search` hace esa misma búsqueda como la plataforma, en el idioma que manda el Hub.

## Comandos y ajustes

- Las claves de los proveedores: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY` y
  `DASHSCOPE_API_KEY` (la de Alibaba Cloud Model Studio, Qwen), vacías por defecto, en `config/settings/assistant.py`.
  Es el único sitio de una clave: cada proveedor dice en el admin de cuál lee (`key_variable`; los de la API de OpenAI,
  cada uno la suya), un proveedor con su variable llena contesta y uno con ella vacía no. Sin ninguna, el asistente no
  contesta (409 `assistant.provider_not_configured`) y erplora.com arranca igual. Producción y `pre` las reciben del
  secreto del SaaS en las tareas `saas` y `saas-cron` (`ERPlora/aws`); una clave nueva vale al desplegar.
- La migración `0010_haiku_answers` dejó, donde ya contestaba un modelo, Claude Haiku 5.5 (`claude-haiku-5-5`, del
  proveedor de Anthropic) contestando y Qwen 3.7 Plus de reserva; lo que se elija después en el admin manda.
- `rotate_encryption_keys [--dry-run]`: vuelve a cifrar con `FERNET_KEY` toda columna de `ROTATED_FIELD_CLASSES` (hoy
  el token y el PIN de WhatsApp); termina con error si alguna no se abre.
- `index_docs [--dry-run]`: indexa la documentación del asistente del panel (ASSISTANT-F27); solo escribe lo que
  cambió y borra lo que ya no existe, sin llamar a ningún proveedor; una línea por fuente con lo escrito y lo borrado.
  Programado a diario a las 06:50 UTC en `saas-cron` (`index-docs-daily`, ERPlora/aws#28); a mano, como
  tarea suelta de `saas-cron` (`saas/README.md`, «Operación»).
- `agent_exam --out <carpeta> [--models …] [--levels off,on,high] [--cases …] [--concurrency 6] [--prices <fichero>]
  [--usd-per-eur …] [--resume <results.json>]`: el examen de modelos del agente. Cada caso de `agent_exam/exam.json` lo
  contesta cada modelo candidato a cada nivel de razonamiento que tiene (`high`, el esfuerzo alto de la API Responses,
  solo los de OpenAI), con el cliente de la pasarela de su API y las tres herramientas del agente contra un servidor de
  examen; cada respuesta se puntúa con el criterio escrito de su caso. Deja en la carpeta cada respuesta
  (`results.json`) y las tablas (`report.md`): aciertos, en total y por tipo de caso; tokens de entrada, de caché leída
  y escrita, de salida y de razonamiento; coste por respuesta con la caché del proveedor y con la caché fría, y
  latencia. Las claves, del entorno: `OPENAI_API_KEY` (los de OpenAI, directos) y `OPENROUTER_API_KEY` (los demás, por
  OpenRouter, que habla la API de Anthropic y la de Chat Completions); los precios, de la lista de OpenRouter, y el euro,
  del cambio del día del Banco Central Europeo. `--resume` toma una pasada anterior y solo vuelve a preguntar lo que su
  proveedor no contestó. Gasta dinero de los proveedores: se lanza a mano, nunca en la batería de tests.
- `ASSISTANT_TRY_RATELIMIT` (por defecto `10/m`): pruebas de un modelo por persona del personal.
- Freno por negocio de las puertas del Hub: `ASSISTANT_TURN_RATELIMIT` (`600/h`, turnos y cupo),
  `ASSISTANT_DOCS_RATELIMIT` (`600/h`, búsquedas en la documentación) y `ASSISTANT_REPORT_RATELIMIT` (`60/h`), con la
  caché de Django.
- `ASSISTANT_DEMO_MESSAGES` (`10`): los mensajes de una demo en toda su vida.
- `ASSISTANT_PLATFORM_MESSAGES` (`5000`): los mensajes al mes del negocio propio de ERPlora, que no tiene plan.
- `AGENT_PLATFORM_REPLIES` (`2000`): las respuestas al mes del agente del negocio propio de ERPlora, que no tiene plan;
  `AGENT_TURN_RATELIMIT` (`1200/h`): las llamadas a las puertas del agente por negocio.
- `ASSISTANT_ACCOUNT_MESSAGES` (`30`): los mensajes al mes de cada cuenta con el asistente del panel de erplora.com,
  fijos, aparte del cupo del plan de cada uno de sus negocios. El freno de turnos del panel es el mismo
  `ASSISTANT_TURN_RATELIMIT`, por cuenta.
- La búsqueda en la documentación no usa proveedor.
- Postgres con la extensión `vector` (pgvector, imagen `pgvector/pgvector` en local y CI) solo para crear una base
  nueva: las migraciones `assistant/0004_doc_chunks` y `0005_drop_doc_chunk_hnsw` la usan y la `0014_doc_chunk_text_search`
  quita la columna de huellas. En Aurora no es de confianza (solo `rds_superuser`): la crea antes el arranque de
  plataforma del Hub (`bootstrap_databases`, usuario maestro) en `saas` y `pre_saas`. Tras desplegar la `0014`, en
  `pre` (sin `saas-cron`) se lanza `index_docs` una vez como tarea suelta; no hace falta ninguna clave.
- `INTERNAL_SHARED_SECRET` (y `INTERNAL_SHARED_SECRET_PREVIOUS`): el secreto con que firma el Hub, el de todo
  `/internal`.
- `FERNET_KEY` (y `FERNET_KEY_PREVIOUS` durante una rotación), para quien despliega: la de las credenciales de
  WhatsApp; sin ella la rotación no corre (503 `assistant.encryption_not_configured`).

## Pruebas

`uv run pytest -q assistant` (BD de prueba propia: `TEST_DB_NAME=test_saas_next_<tema>`). Ningún test llama a un
proveedor de verdad: los clientes hablan con `assistant/tests/fake_provider.py`, un servidor HTTP en `127.0.0.1`.
El e2e del admin, `tests/e2e/panel/assistant-admin.spec.ts` (datos de `tests/e2e/panel/assistant_seed.py`), arranca
ese mismo servidor en el puerto `E2E_SAAS_PORT + 7` (`aiProviderPort` de `tests/e2e/stack.ts`; el `+ 8` es el doble de reCAPTCHA) (`uv run python -m assistant.tests.fake_provider --port …`). El e2e
de las puertas del Hub y de «Registros de uso del asistente», `tests/e2e/panel/assistant-gateway.spec.ts`, llama firmado como el
Hub contra el mismo servidor falso. El del chat del panel, `tests/e2e/panel/assistant-panel.spec.ts`.

La QA del asistente del panel: en cada PR, `base/tests/test_assistant_asks.py`, sin modelo ni red; con el modelo de
verdad, por pantalla en `pre`, como la usa un cliente (`tests/e2e/README.md`, «El asistente con el modelo de verdad»).
