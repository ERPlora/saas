# Workbook — Chat de soporte (support)
Prefijo: SUPPORT
Alcance MVP: fase 1 (hablar con una persona de ERPlora desde el panel, desde el hub o por correo, en una sola conversación por cuenta)
Estado de la app: en construcción (2026-12-02)

> Manual de uso y especificación de la app `support` del SaaS (erplora.com): la conversación de cada cuenta con el
> equipo de ERPlora. La persona la ve como un chat y el equipo contesta desde su programa de correo. Cada flujo dice
> en su «Estado» si ya se puede usar.

## Para qué sirve y para quién

El chat de soporte es la forma de hablar con una persona de ERPlora sin salir de donde se trabaja. Se escribe como en
cualquier chat, con imágenes, vídeos y otros archivos, y la respuesta aparece en la misma conversación.

- Cada cuenta tiene **una sola conversación**, la misma en erplora.com y en todos sus negocios.
- Cada mensaje es también un correo: al equipo le llega a su buzón y contesta con «Responder»; a la persona le llega
  copia de cada respuesta y puede contestar desde su correo.
- La conversación se borra con la cuenta.

Quién la usa:

- Cualquier **persona con cuenta** en erplora.com, en el panel y en los negocios en los que entra con esa cuenta.
- El **equipo de ERPlora**, desde su buzón de soporte; en el admin puede releer una conversación.

## Referencia adoptada

- **Help Scout, Crisp y Freshdesk**: un chat para el cliente que funciona encima del correo; el equipo contesta por
  correo y la respuesta vuelve al chat.
- **Crisp e Intercom**: una conversación continua por persona, no un asunto nuevo cada vez.

## Antes de empezar

- Hace falta una cuenta de erplora.com. Quien entra en un negocio con un PIN no tiene cuenta con la que escribir.
- En un mensaje caben hasta 10.000 caracteres y 5 archivos de cualquier tipo, con 20 MB como mucho entre todos. Un
  mensaje lleva texto, archivos o las dos cosas.
- Cada cuenta puede enviar hasta 30 mensajes por hora, contando juntos los de erplora.com y los de sus negocios.

## Pantallas

### Correo de una respuesta
El que recibe la persona con cada respuesta del equipo. Al contestarlo, lo que escribe entra en la conversación.

### Admin: Conversaciones de soporte
Admin de erplora.com, solo para el equipo de ERPlora y solo para leer. Lista con la cuenta, el último negocio desde el
que escribió, el último mensaje y cuándo empezó; se busca por correo, nombre o negocio. Al abrir una se ven todos sus
mensajes, del más antiguo al más nuevo, con el nombre y el tamaño de sus archivos.

### Admin: Mensajes de soporte
Los mensajes de todas las cuentas, del más nuevo al más antiguo, con el estado de su correo («En espera», «Enviado» o
«No enviado») y el del aviso al Hub. Filtrando por «No enviado» se ve lo que no salió y por qué.

## Estados de cada pantalla

| Estado | Qué ve la persona |
|---|---|
| Cargando | En el admin, la carga normal de una lista. |
| Vacío | En el admin, «0 conversaciones de soporte» y la lista vacía. |
| Error | Un mensaje que no se puede guardar dice por qué y no se guarda a medias: ni el texto sin sus archivos ni los archivos sin su mensaje. |
| Sin permiso | El admin no se abre sin el papel; ni un superusuario añade, cambia o borra nada. |

## Flujos

| ID | Flujo | Estado |
|---|---|---|
| SUPPORT-F01 | Escribir a soporte desde erplora.com | no hecho |
| SUPPORT-F02 | Escribir a soporte desde un negocio | no hecho |
| SUPPORT-F03 | Seguir la conversación desde el correo | no hecho |
| SUPPORT-F04 | Contestar a un cliente desde el buzón de soporte | no hecho |
| SUPPORT-F05 | Borrar la conversación con la cuenta | hecho |
| SUPPORT-F06 | Releer una conversación en el admin | hecho |

### SUPPORT-F01 Escribir a soporte desde erplora.com
Estado: no hecho — erplora.com ya guarda los mensajes y sus archivos y los enseña a su cuenta, en vivo; falta la pantalla «Soporte» del panel
Actor: cualquier persona con cuenta
Pantalla: Soporte (en el panel)
Pasos:
1. Abre «Soporte»: ve los últimos mensajes de su conversación, también lo que escribió desde un negocio o desde su correo, y puede pedir los anteriores. Con eso queda leída.
2. Escribe, adjunta archivos si quiere y envía. El mensaje aparece en la conversación al momento.
3. La respuesta del equipo aparece en la misma conversación, sin recargar, y le llega copia a su correo.
4. Las fotos y los vídeos se ven en la conversación; cualquier otro archivo se descarga con su nombre.
Entra: el texto, los archivos o las dos cosas.
Sale: el mensaje en la conversación de la cuenta, con la pantalla y el navegador desde los que se escribió, y pendiente de salir por correo al equipo. Evento `support.message.added`.
Si falla: sin texto ni archivos, «Escribe un mensaje o adjunta un archivo.»; por encima de los límites, dice cuál se pasa; si un archivo llega roto, «Un archivo no ha llegado entero. Vuelve a adjuntarlo.»; si los archivos no se pueden guardar, «No se han podido enviar tus archivos. Vuelve a intentarlo dentro de un momento.»; pasados los mensajes de una hora, «Demasiados intentos. Vuelve a intentarlo en unos minutos.». En todos los casos no se guarda nada del mensaje. Un archivo que no se puede abrir dice «No se ha podido abrir el archivo. Vuelve a intentarlo dentro de un momento.» o «Ese archivo ya no está en la conversación.». De un correo muy largo, la conversación enseña el principio; entero está en el correo.
Implicados: SUPPORT-F04 (el equipo lo recibe), accounts (ACCOUNTS-F26, la conversación va en la copia de sus datos)

### SUPPORT-F02 Escribir a soporte desde un negocio
Estado: no hecho — erplora.com ya atiende al hub: guarda lo que se escribe en él, le da la conversación y sus archivos y la marca como leída; faltan la pantalla «Soporte» del hub y el aviso de una respuesta
Actor: cualquier persona que entra en el negocio con su cuenta de erplora.com
Pantalla: Soporte (en el hub)
Pasos:
1. Abre «Soporte» en el hub: ve la misma conversación que en erplora.com.
2. Escribe, envía y abre los archivos como en SUPPORT-F01. Con el mensaje va el negocio.
3. Cuando el equipo contesta, el negocio desde el que escribió por última vez se lo avisa.
Entra: lo mismo que en SUPPORT-F01, más el negocio.
Sale: el mensaje en la conversación de la cuenta, con su negocio, que queda como el último desde el que escribió.
Si falla: lo mismo que en SUPPORT-F01. Quien ya no es del negocio no escribe ni lee desde él. Si el negocio se elimina, la conversación sigue, sin él.
Implicados: SUPPORT-F04 (el equipo lo recibe)
Pendiente de enlazar: hub — el chat de soporte del hub y su aviso de una respuesta

### SUPPORT-F03 Seguir la conversación desde el correo
Estado: no hecho — erplora.com ya guarda una sola vez un correo leído dos veces; faltan el correo a la persona y la lectura del buzón del chat
Actor: cualquier persona con cuenta
Pantalla: Correo de una respuesta
Pasos:
1. Recibe en su correo la respuesta del equipo.
2. La contesta desde su programa de correo, con archivos si quiere.
3. Lo que escribió entra en la conversación y le llega al equipo, como lo escrito en el chat.
Entra: el correo con el que contesta.
Sale: el mensaje en la conversación, escrito desde el correo.
Si falla: un correo vacío no entra. Los límites del chat no cuentan aquí: el tope es el del propio correo.
Implicados: SUPPORT-F04 (el equipo lo recibe)

### SUPPORT-F04 Contestar a un cliente desde el buzón de soporte
Estado: no hecho — erplora.com ya guarda las respuestas del equipo; faltan el correo al equipo y la lectura del buzón del chat
Actor: equipo de ERPlora
Pantalla: el programa de correo del equipo
Pasos:
1. Cada mensaje de un cliente llega al buzón de soporte, con un hilo por conversación.
2. Contesta con «Responder», con archivos si hace falta.
3. La respuesta entra en la conversación con el nombre de quien contesta.
Entra: el correo con el que contesta.
Sale: la respuesta en la conversación, pendiente de salir en copia al correo del cliente y, si escribió desde un negocio, de avisarse allí. Evento `support.message.added`.
Si falla: el mismo correo leído dos veces entra una sola vez; uno vacío no entra.
Implicados: SUPPORT-F01, SUPPORT-F02 y SUPPORT-F03 (la persona la ve)

### SUPPORT-F05 Borrar la conversación con la cuenta
Estado: hecho
Actor: sistema
Pantalla: Cuenta › Perfil
Pasos:
1. Una cuenta se elimina: la elimina su dueño (ACCOUNTS-F27) o erplora.com por llevar años sin usarse.
2. Con ella se van su conversación, los mensajes de los dos lados y todos sus archivos.
Entra: la cuenta que se elimina.
Sale: ni conversación, ni mensajes, ni archivos de esa cuenta en erplora.com; los de las demás, intactos.
Si falla: si la cuenta al final no se elimina, la conversación y los archivos siguen. Si el almacén de archivos no contesta, la cuenta se elimina igual y el fallo queda en el registro con la carpeta que hay que borrar.
Implicados: accounts (ACCOUNTS-F27, eliminar la cuenta)

### SUPPORT-F06 Releer una conversación en el admin
Estado: hecho
Actor: equipo de ERPlora
Pantalla: Admin: Conversaciones de soporte, Admin: Mensajes de soporte
Pasos:
1. Entra en el admin de erplora.com y abre «Conversaciones de soporte».
2. Busca la cuenta por su correo, su nombre o su negocio y abre su conversación.
3. Lee los mensajes de los dos lados, con el nombre y el tamaño de sus archivos, desde dónde se escribió cada uno y si su correo salió.
4. En «Mensajes de soporte», filtra por «No enviado» para ver lo que no salió y el motivo.
Entra: la cuenta del equipo con su papel (superusuario o grupo de soporte).
Sale: nada: solo se lee.
Si falla: sin el papel, el admin no se abre; nadie añade, cambia ni borra un mensaje.
Implicados: ninguno

## Para quien lo mantiene

- **Datos** (`models.py`): `Conversation` (una por cuenta; `last_hub`, el último negocio desde el que se escribió),
  `Message` y `Attachment`. Un mensaje del cliente o del agente es la misma fila con otro `author`. Las claves son
  UUIDv7, así que el orden por `id` es el de escritura.
- **Guardar un mensaje** (`services/messages.py`): `add_customer_message(user, text=, files=, origin=, hub=, page=,
  browser=, received_id=)` y `add_agent_message(conversation, author_name=, text=, files=, received_id=)`. `files` es
  una lista de `attachments.IncomingFile(name, content_type, data)`. Las dos devuelven el `Message` y sirven dentro o
  fuera de una operación: por dentro corren `support.message.add`, que solo la plataforma puede llamar, en el canal de
  la cuenta. Así el evento `support.message.added` despierta las pantallas de esa cuenta, venga de donde venga.
- **Rechazos**: 422 `support.empty_message`, `support.text_too_long`, `support.too_many_files` y
  `support.files_too_large`; 503 `support.files_not_kept`. Los tres límites solo cuentan en lo escrito en el panel o en
  el hub (`origin` `panel` o `hub`).
- **Leer y escribir en el chat** (`queries/conversations.py`, `services/conversation.py`), siempre lo de la cuenta que
  llama y con el permiso `support.chat`, que tiene toda cuenta. Ninguna es herramienta del asistente ni se abre con una
  clave de API:
  - `support.message.list` (viva, con `support.message.added`), `GET /api/support/messages?before=<id>`:
    `{messages, has_more}`, del más antiguo al más nuevo. Son 50, o menos si los textos son largos: la página nunca pasa
    de lo que `/api/live` puede contestar. De un texto de más de 20.000 caracteres, que solo puede ser un correo, va el
    principio.
  - `support.message.send`, `POST /api/support/messages/send` `{text, attachments: [{name, content_type, data}], page}`,
    con los archivos en base64 → el mensaje guardado. El cuerpo, hasta `attachments.MAX_BODY_BYTES` y siempre en memoria
    (`config.asgi.IN_MEMORY_PATHS`); más, 413 `payload_too_large`.
  - `support.message.read`, `POST /api/support/messages/read`: apunta `customer_read_at`.
  - `support.attachment.get`, `GET /api/support/attachments/<id>`: el archivo.
  - `support.message.export`, sin ruta: todos los mensajes enteros, para «Descargar mis datos» (`accounts.data.export`).
- **Las puertas del Hub** (`internal.py`, sobre `base/signed_door.py`): `POST /internal/support/messages/send`,
  `…/messages/list`, `…/messages/read` y `/internal/support/attachments/get`, firmadas, con la cuenta de la sesión del
  Hub (`account`) y el negocio (`hub`). Corren las mismas operaciones en nombre de esa cuenta: 404
  `accounts.unknown_account`, 403 `accounts.not_a_member` si no entra en ese negocio.
- **Límite**: `SUPPORT_REPORT_RATELIMIT` (30 por hora y cuenta), común al panel, al Hub y a «Reportar un problema»; 429
  `accounts.too_many_attempts`. Se cuenta antes de guardar nada.
- **Identificadores de correo**: `mail_id` es el `Message-ID` con el que sale nuestro correo (al equipo si el mensaje
  es del cliente, al cliente si es del agente) y lleva 122 bits al azar; `received_id`, el del correo por el que
  entró. Los dos se guardan con sus `<` y `>`, como los escriben `In-Reply-To` y `References`. Un `received_id` que ya
  está devuelve su mensaje sin crear nada.
- **Cola**: un mensaje nace con `mail_state` `pending`; una respuesta del agente, además, con `hub_state` `pending` si
  la conversación tiene `last_hub`. Tras el COMMIT sale un `NOTIFY support_queue` (`messages.QUEUE_CHANNEL`). Lo que
  espera tiene su índice parcial por `mail_due_at` y por `hub_due_at`.
- **Archivos** (`storage.py`, `services/stored_files.py`): `STORAGES["support_files"]`, el bucket privado del SaaS
  (`AWS_STORAGE_BUCKET_NAME`) o, sin él, la carpeta `media/`. Cada uno está en
  `support/<id de la cuenta en hex>/<uuid>`, sin su nombre. Suben antes de abrir la transacción del mensaje y se quitan
  si el mensaje no llega a escribirse. El `content_type` guardado es el que dijo el remitente.
- **Servir un archivo** (`files.py`, `services.stored_files.read`): desde nuestro propio origen, sin guardarse en ningún
  sitio y con `nosniff`. Solo se abren en la página las fotos (PNG, JPEG, WebP y GIF) y los vídeos (MP4, WebM y
  QuickTime); lo demás se descarga como `application/octet-stream`. Responde a `Range` con un tramo: sin eso, Safari no
  reproduce un vídeo. 404 `support.file_missing` y 503 `support.file_not_read`; un archivo que su mensaje nombra y el
  almacén no tiene deja una línea ERROR `support.file_lost key=…`.
- **Borrado** (SUPPORT-F05): `post_delete` de `Conversation` borra tras el COMMIT la carpeta entera de la cuenta, la
  borre quien la borre. Un almacén que no contesta deja una línea ERROR `support.files_not_deleted folder=…`. El bucket
  tiene versiones: la copia de un archivo borrado caduca por la regla de ciclo de vida del repo de infraestructura.
- El asistente del panel no lee este manual mientras `support` no esté en `assistant.knowledge.WORKBOOK_APPS`.

## Lo que NO hace, a propósito

- No es una bandeja para el equipo: se contesta desde el correo, y el admin solo se lee.
- No abre incidencias ni reparte conversaciones entre agentes.
- No da direcciones públicas de los archivos: el almacén es privado.
- No sirve para que un negocio hable con sus propios clientes.
