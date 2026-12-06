# Workbook — Asistente de IA (assistant)
Prefijo: ASSISTANT
Alcance MVP: fase 1 (la pasarela de IA de erplora.com: los proveedores que paga ERPlora, sus claves del entorno, sus modelos y qué modelo contesta; el turno del asistente de cada negocio con sus herramientas y sus adjuntos, el cupo de mensajes de su plan, las huellas de su índice, el dictado y la lectura en voz alta, las denuncias de una respuesta y lo que gasta cada negocio; el asistente del panel de erplora.com para cada cuenta, con las herramientas del panel, su dictado y su propio cupo)
Estado de la app: completa (2026-11-05)

> Manual de uso y especificación de la app `assistant` del SaaS (erplora.com). Cuenta lo que hace el personal de
> ERPlora para que el asistente de IA conteste (dar de alta un proveedor de modelos y su clave, elegir sus modelos,
> decidir qué modelo contesta y probarlo antes, ver lo que gasta cada negocio) y lo que hace erplora.com cada vez que
> el asistente de un negocio le pide algo: contestar un turno, leer sus adjuntos, contar sus mensajes, buscar en la
> documentación de ERPlora o transcribir un dictado. También contesta al asistente del
> propio panel de erplora.com, el de cada cuenta: sus negocios, lo que paga a ERPlora y su cuenta. No se publica en la
> tienda: es la referencia del equipo y de la QA. Ningún cliente ve las pantallas del admin; la cuenta ve el chat del
> panel (ASSISTANT-F25), y el asistente que usa el negocio vive en el Hub.

## Para qué sirve y para quién

El Hub nunca habla con el proveedor de un modelo de IA: habla con erplora.com, que tiene la clave del proveedor,
decide qué modelo contesta y lo llama. Así la clave no sale nunca de erplora.com y el gasto de IA se controla en un
solo sitio.

- La clave de cada proveedor vive solo en el secreto del entorno de erplora.com, nunca en la base de datos ni en el
  admin: un proveedor con su clave contesta, uno sin ella no, y el admin dice cuál la tiene sin enseñar nada de ella.
- Hay un modelo que contesta y, si falla su proveedor, uno de reserva.
- Antes de poner un modelo a contestar se puede probar desde el admin, con lo que tarda, lo que consume y lo que
  cuesta.
- Cada mensaje que una persona escribe al asistente gasta uno del cupo mensual del plan de su negocio (una demo tiene
  10 en toda su vida); el resto (las herramientas, los adjuntos, las huellas, la voz) no gasta mensajes, pero se mide.
- erplora.com usa la conversación para llamar al modelo y la olvida: no la guarda en ningún sitio.

Quién la usa:

- El **personal de ERPlora**, en el admin de erplora.com, con los permisos de la pasarela de IA. El grupo de
  soporte no los tiene: las claves son gasto de ERPlora.
- El **asistente del Hub** de cada negocio (y el de cada demo): manda a erplora.com cada turno, sus adjuntos, las
  preguntas de cómo se hace algo en ERPlora (ASSISTANT-F28) y los dictados, y enseña
  a la persona lo que le queda del cupo.
- El **personal de ERPlora**, en «Registros de uso del asistente», ve lo que gasta cada negocio con cada modelo y lo que
  cuesta.
- La **persona con cuenta** en erplora.com, en el panel: abre el asistente con el botón «Asistente» de la barra y le
  pregunta o le dicta (ASSISTANT-F21) sobre sus negocios, lo que paga y su cuenta (ASSISTANT-F25), con 30 mensajes al
  mes (ASSISTANT-F26).

## Referencia adoptada

- **Pasarelas de IA** (OpenRouter, Portkey, Cloudflare AI Gateway, Vercel AI Gateway, el router de LiteLLM): un
  modelo principal y otro de reserva si el proveedor falla; las claves de los proveedores en la pasarela, nunca en
  el cliente.
- **Las claves en el entorno** (la configuración de Twelve-Factor, https://12factor.net/config; el proxy de LiteLLM,
  https://docs.litellm.ai/docs/proxy/configs; los SDK de OpenAI, Anthropic y DashScope de Alibaba, que leen
  `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` y `DASHSCOPE_API_KEY`): la clave está en el gestor de secretos y la aplicación
  la lee del entorno al arrancar; no se copia a la base de datos ni se teclea en un panel.
- **Las consolas de los proveedores** (OpenAI, Anthropic, Google AI Studio, DeepSeek): la clave se crea y se rota en
  la consola del proveedor; la lista de modelos sale de la API del propio proveedor
  (https://platform.openai.com/docs/models, https://docs.anthropic.com/en/docs/about-claude/models).
- **Asistentes con cupo** (ChatGPT, Claude, Gemini, Copilot de Microsoft 365, Shopify Magic): un número de mensajes
  por periodo según el plan, que vuelve al empezar el siguiente; al agotarse se avisa y se propone subir de plan; un
  mensaje que falla antes de contestar no se cobra. Las herramientas que no son del negocio las ejecuta el servidor,
  nunca el dispositivo; la voz es dictado a texto y lectura en voz alta del mismo
  proveedor (https://platform.openai.com/docs/guides/speech-to-text, https://platform.openai.com/docs/guides/text-to-speech).
- **Avisos de cupo por correo** (ASSISTANT-F29): un correo al acercarse al límite y otro al llegar, también en los productos
  que ya lo enseñan en pantalla. GitHub, al 90 % y al 100 % de lo incluido en el plan
  (https://docs.github.com/en/billing/concepts/budgets-and-alerts); HubSpot, al 75 % y al 100 % de su límite mensual
  de IA (https://knowledge.hubspot.com/records/understand-communication-analysis-limit-notifications); Tern, al 75, 90
  y 100 % de su cupo de IA por persona (https://help.tern.travel/en/articles/15303956-ai-usage-limits); Eraser
  (https://docs.eraser.io/docs/usage-based-pricing) y Outfunnel
  (https://support.outfunnel.com/en/articles/3245437-what-happens-if-i-exceed-my-monthly-active-contacts-plan-limit),
  al 80 % y al 100 %; Vercel, «Usage increased» y «Usage limit reached» (https://vercel.com/docs/notifications); Userflow,
  al 90 % y al parar por el límite (https://help.userflow.com/docs/managing-the-ai-assistant-usage-notifications). La
  excepción es Odoo, con una sola alerta de umbral y destinatarios configurables
  (https://www.odoo.com/documentation/master/applications/essentials/in_app_purchase.html). Apagarlos: el mercado está
  partido (GitHub y Vercel lo dejan; en Userflow no hay nada que configurar); aquí no se apagan por simples, son dos
  correos al mes como mucho.
- **Cambiar de plan, en su pantalla y no en el chat** (ASSISTANT-F25): los asistentes de los productos de gestión
  trabajan con los datos del negocio y ninguno cuenta entre lo que hace cambiar la suscripción. Square AI no toca la
  cuenta (https://squareup.com/help/gb/en/article/8516-use-ask-ai-to-get-insights-about-your-business); Shopify Sidekick
  (https://help.shopify.com/en/manual/shopify-admin/productivity-tools/sidekick), Toast IQ
  (https://support.toasttab.com/en/article/Toast-IQ-Overview) y Lightspeed AI
  (https://www.lightspeedhq.com/news/lightspeed-ai-expands-from-insights-to-action-with-new-agentic-capabilities-for-retail/)
  piden aprobar cada cambio, y el plan no sale en sus manuales. El plan se cambia en su pantalla, que enseña antes lo
  que se cobra: Shopify (https://help.shopify.com/en/manual/your-account/manage-orgs-and-stores/manage-pricing-plan/change-plan),
  Microsoft 365 (https://learn.microsoft.com/microsoft-365/commerce/subscriptions/upgrade-to-different-plan), QuickBooks
  (https://quickbooks.intuit.com/learn-support/en-us/help-articles/downgrade-your-quickbooks-online-plan/00/290898) y
  WooCommerce Subscriptions (https://woocommerce.com/document/subscriptions/switching-guide/).

## Antes de empezar

- La clave de cada proveedor va en el secreto de erplora.com, en su variable: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`,
  `GEMINI_API_KEY`, `DEEPSEEK_API_KEY` o, la de Alibaba (Qwen), `DASHSCOPE_API_KEY`. Vale al desplegar.
- Cada proveedor necesita su clave en el entorno para que sus modelos contesten o se puedan probar. Sin ninguna, el
  asistente no contesta y erplora.com funciona igual.
- Los precios por millón de palabras-unidad (tokens) de cada modelo los escribe el personal: las API de los
  proveedores no los dan. Sin precio, la prueba dice el consumo y un coste de cero.
- Las huellas del índice y el dictado los hace el proveedor de servicios (OpenAI): tiene que estar dado de alta,
  activado y con su clave.
- La lectura en voz alta es la del dispositivo: erplora.com no tiene voz propia ni proveedor de voz que dar de alta
  (ASSISTANT-F22), y el Hub y el panel leen sin pedirle nada.
- El cupo de mensajes de cada plan («Mensajes del asistente de IA al mes») se escribe en el admin de «Planes».

## Pantallas

### Admin: Proveedores de IA
Lista de los proveedores con su API, si está activado, su «Variable de la clave» y su «Clave»: «En el entorno» o «Sin
clave», nunca nada de la clave. Arriba, si el proveedor de servicios no se puede usar, un aviso dice qué le falta y dónde
se pone (ASSISTANT-F02). La ficha de cada proveedor tiene, en «Conexión», su dirección, la «Variable de la
clave» (una de las cinco del entorno) y si la tiene; ningún campo deja escribir una clave. Debajo, sus modelos, con
su precio de entrada y de salida, su contexto y si están disponibles. Arriba, «Elegir modelos del proveedor».

### Admin: Elegir modelos del proveedor
La lista de modelos de conversación que da la API del proveedor, con una casilla «Se queda» (marcada en los que ya
tiene), su nombre y su contexto, y los botones «Guardar la elección» y «Volver al proveedor».

### Admin: Modelos de IA
Todos los modelos de todos los proveedores, con su precio, su contexto y si están disponibles, para corregirlos. La
ficha de cada uno tiene, además del «Precio de entrada» y el «Precio de salida», el «Precio de lectura de la caché» y el
«Precio de escritura en la caché» del proveedor (vacíos: el de entrada).

### Admin: Modelo que contesta
Una sola página (su lista la abre): «Modelo que contesta» y «Modelo de reserva», cada uno con los modelos que pueden
contestar (disponibles y de un proveedor activado), quién hizo el último cambio y «Guardar». Quien solo puede mirar la
ve sin poder cambiarla. Arriba, «Probar un modelo» (solo para quien puede cambiarla).

### Admin: Probar un modelo
«Modelo» (los que pueden contestar), «Mensaje», «Herramientas» (opcional, una lista como la del ejemplo) y «Enviar». Debajo,
«Respuesta»: el modelo que contesta, el texto según llega, las herramientas que pide y una tabla con «Tokens de
entrada», «Tokens de salida», «Tiempo» y «Coste» (en dólares).

### Admin: Registros de uso del asistente
Una fila por negocio, mes y modelo (una demo, una por modelo en toda su vida; una cuenta, una por mes y modelo con el
asistente del panel) con «Negocio, demo o cuenta» (de una cuenta, su correo), «Mes», «Modelo» (el nombre que le da su
proveedor; «Sin registrar» en las filas de antes de que se guardara), «Mensajes», «Coste (USD)», «Tokens de entrada»,
«Tokens leídos de la caché», «Tokens escritos en la caché», «Tokens de salida», «Tokens de huellas», «Dictados» y
«Caracteres leídos en voz alta». Arriba, el buscador (por nombre
o dirección del negocio, por la dirección de la demo, por el correo de la cuenta o por el modelo) y los meses; a la
derecha, el filtro «Por tipo» («Negocios», «Demos» o «Cuentas»), el del mes y el del modelo. Cada fila se abre para
verla entera, sin poder cambiarla.

### Panel: Asistente
En todas las pantallas del panel de erplora.com con la sesión abierta, al final de la barra de arriba, el botón
«Asistente» (las chispas), marcado mientras el panel está abierto. El panel se abre a la derecha: desde 768 px de ancho
se acopla junto a la pantalla, que se estrecha y sigue funcionando; en el móvil la cubre sobre un velo. Arriba,
«Asistente», «Nueva conversación» (cuando ya hay una) y ×
(«Cerrar»); en medio, la conversación: sin ella, «Pregúntame
por tus negocios, tus facturas o tu cuenta.» y tres atajos («¿Qué negocios tengo?», «¿Cuánto pago al mes?» y «¿Cómo
creo un negocio?»); con ella, las burbujas de la persona y las respuestas, con «Ir a …» para las pantallas del panel
que nombran, lo hecho bajo cada cambio («Hecho: …», «No se hizo, cancelado: …»), el altavoz «Leer en voz alta» (con la voz
del propio dispositivo) y «Denunciar un problema». Abajo, el aviso de cuántos mensajes quedan (desde el 80 % del mes), el clip de
adjuntar, el micrófono «Dictar por voz» («Detener la grabación» mientras graba; gira mientras transcribe) y la caja
«Escribe un mensaje…» con «Enviar» («Parar» mientras contesta). Un cambio que pide el modelo abre
encima la tarjeta «¿Ejecutar esta acción?» con «Cancelar» y «Ejecutar»; crear, borrar o cambiar la dirección de un
negocio, ofrecerlo a otro o cancelar su plan piden además escribir «CONFIRMAR».

## Estados de cada pantalla

| Estado | Qué ve la persona |
|---|---|
| Cargando | La carga normal de una página del admin; al probar un modelo, «Enviando…» y el botón «Enviar» apagado hasta que acaba («Hecho.»). En el asistente del panel, la burbuja de «El asistente está escribiendo» hasta la primera palabra y «Parar» en lugar de «Enviar». |
| Vacío | «0 proveedores de IA» y la lista vacía; en «Registros de uso del asistente», «0 registros de uso del asistente» hasta el primer mensaje de un negocio; un proveedor sin clave dice «Sin clave»; sin modelos que puedan contestar, «Todavía no puede contestar ningún modelo: añade un proveedor con su clave y elige sus modelos.» En el asistente del panel, «Pregúntame por tus negocios, tus facturas o tu cuenta.» con sus tres atajos. |
| Error | En «Proveedores de IA», si el proveedor de servicios no se puede usar, arriba «La búsqueda en la documentación y el dictado no funcionan: …» con lo que le falta y dónde se pone. En «Elegir modelos del proveedor», el motivo en rojo: «Este proveedor no tiene clave en el entorno: rellena la variable que dice su ficha.», «El proveedor no ha dado sus modelos: …» o «El proveedor no tiene modelos de conversación en su lista.»; en las fichas, el error en rojo junto al campo: «Usa una dirección https: la clave del proveedor viaja a ella.» o, sin «Variable de la clave», «Este campo es obligatorio.»; al probar un modelo, en rojo: «El modelo no ha contestado: …», «Demasiadas pruebas en un minuto: espera un momento y vuelve a intentarlo.» o «No se ha podido enviar la prueba: revisa la conexión y vuelve a intentarlo.». En el asistente del panel, bajo la pregunta: «El asistente no está disponible ahora mismo. Vuelve a intentarlo en unos minutos.» con «Reintentar»; con el mes gastado, «Has usado todos los mensajes del asistente de este mes (30 de 30). Se renuevan el 1 de …» y «Cada negocio tiene su propio asistente, con sus propios mensajes: abre el negocio para seguir preguntando allí.», sin «Mejorar plan»; sin conexión, en el pie, «Sin conexión: puedes escribir y enviar cuando vuelva.»; bajo la caja, lo que impide un dictado: «El acceso al micrófono está denegado. Permítelo en tu navegador para dictar.», «No se ha oído nada. Inténtalo de nuevo más cerca del micrófono.», «La grabación es demasiado larga: dicta un mensaje más corto.» o «No se ha podido transcribir el audio. Inténtalo de nuevo.» |
| Sin permiso | Sin los permisos de la pasarela, el admin contesta que no tiene permiso; quien solo puede mirar ve las fichas, con su variable y si tienen clave, sin poder cambiarlas. «Registros de uso del asistente» no se pueden cambiar ni borrar, ni siquiera un superusuario. Sin sesión, el panel lleva a entrar y no hay botón «Asistente»; una sesión que termina a media conversación dice «Tu sesión ha terminado. Vuelve a entrar para seguir hablando.» con «Volver a entrar». |

## Flujos

| ID | Flujo | Estado |
|---|---|---|
| ASSISTANT-F01 | Dar de alta un proveedor de IA | hecho |
| ASSISTANT-F02 | Ver si un proveedor tiene su clave sin que se vea | hecho |
| ASSISTANT-F03 | Hablar con cada proveedor en su propia API | hecho |
| ASSISTANT-F04 | Elegir los modelos de un proveedor | hecho |
| ASSISTANT-F05 | Elegir qué modelo contesta | hecho |
| ASSISTANT-F06 | Elegir proveedor y modelo de cada turno | hecho |
| ASSISTANT-F07 | Probar un modelo antes de ponerlo a contestar | hecho |
| ASSISTANT-F08 | Ver quién cambió la configuración de la IA | hecho |
| ASSISTANT-F09 | Dar su clave a un proveedor desde el entorno | hecho |
| ASSISTANT-F10 | Cambiar la clave de cifrado sin perder ninguna credencial | hecho |
| ASSISTANT-F11 | Reconocer quién llama y de qué negocio es | hecho |
| ASSISTANT-F12 | Contestar un turno del asistente en directo | hecho |
| ASSISTANT-F13 | Contestar el mismo turno de una vez | hecho |
| ASSISTANT-F14 | Usar las herramientas de erplora.com y las del negocio | hecho |
| ASSISTANT-F15 | Rechazar un turno con su motivo | hecho |
| ASSISTANT-F16 | Frenar a un negocio que pide demasiado | hecho |
| ASSISTANT-F17 | No guardar la conversación | hecho |
| ASSISTANT-F18 | Contar los mensajes del plan de cada negocio | hecho |
| ASSISTANT-F19 | Leer los adjuntos de una pregunta | hecho |
| ASSISTANT-F20 | Calcular la huella de unos textos para el índice del negocio | hecho |
| ASSISTANT-F21 | Transcribir un dictado de voz | hecho |
| ASSISTANT-F22 | Leer una respuesta en voz alta | hecho |
| ASSISTANT-F23 | Recibir la denuncia de una respuesta del asistente | hecho |
| ASSISTANT-F24 | Ver lo que ha gastado un negocio del asistente | hecho |
| ASSISTANT-F25 | Contestar al asistente del panel de una cuenta | hecho |
| ASSISTANT-F26 | Contar los mensajes de una cuenta con el asistente del panel | hecho |
| ASSISTANT-F27 | Buscar en la documentación desde el panel | hecho |
| ASSISTANT-F28 | Buscar en la documentación desde el Hub | hecho |
| ASSISTANT-F29 | Avisar por correo a una cuenta de que se le acaban los mensajes del asistente del panel | hecho |

### ASSISTANT-F01 Dar de alta un proveedor de IA
Estado: hecho
Actor: personal de ERPlora
Pantalla: Admin: Proveedores de IA
Pasos:
1. En «Proveedores de IA», pulsa «Añadir proveedor de IA».
2. Escribe su nombre y un identificador corto (por ejemplo «openai»), elige la API que habla (OpenAI, Anthropic, Google Gemini o DeepSeek; un proveedor compatible con la de OpenAI es «OpenAI» con su dirección) y, si no es la del propio proveedor, su dirección.
3. Elige la «Variable de la clave», la del entorno de la que lee su clave: la de su API (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` o `DEEPSEEK_API_KEY`) o, para Qwen de Alibaba, `DASHSCOPE_API_KEY`. Cada proveedor de la API de OpenAI lee la suya.
4. Lo deja activado o apagado y guarda.
Entra: nombre, identificador, API, dirección, variable de la clave, activado, notas.
Sale: el proveedor en la lista, con su clave si su variable la tiene (ASSISTANT-F09), listo para sus modelos.
Si falla: una dirección que no es https se rechaza con «Usa una dirección https: la clave del proveedor viaja a ella.» (solo se admite sin https una dirección de la propia máquina); sin variable de la clave, «Este campo es obligatorio.»; un identificador repetido se rechaza; sin permiso, el admin no deja entrar.
Implicados: ninguno

### ASSISTANT-F02 Ver si un proveedor tiene su clave sin que se vea
Estado: hecho
Actor: personal de ERPlora
Pantalla: Admin: Proveedores de IA
Pasos:
1. En «Proveedores de IA», la columna «Clave» de cada proveedor dice «En el entorno» si su variable tiene una clave, o «Sin clave».
2. En la ficha del proveedor, «Conexión» dice lo mismo junto a su «Variable de la clave».
3. Para darle una clave, cambiarla o quitarla no se toca el admin: se hace en el secreto del entorno (ASSISTANT-F09).
4. Si el proveedor de servicios (el de identificador «openai», que calcula las huellas de la búsqueda en la documentación y transcribe el dictado) no se puede usar, la lista avisa arriba «La búsqueda en la documentación y el dictado no funcionan: …» con lo que le falta y dónde se pone: que no existe (se añade con la API de OpenAI y `OPENAI_API_KEY` como variable de la clave), que habla otra API (se elige «OpenAI»), que está apagado (se activa en su ficha) o que su variable no tiene clave (se pone la clave de OpenAI en esa variable, en el secreto de erplora.com, y se despliega). Con el proveedor listo, no avisa de nada.
Entra: el proveedor y su variable de la clave.
Sale: si el proveedor tiene clave, y si el proveedor de servicios se puede usar. Ni la lista, ni la ficha, ni los avisos, ni el registro llevan nunca la clave ni una parte de ella.
Si falla: un proveedor sin clave sale como «Sin clave» y sus modelos no contestan ni se pueden probar (ASSISTANT-F06); quien solo puede mirar ve lo mismo sin poder cambiar la ficha; sin permiso, el admin no deja entrar.
Implicados: ASSISTANT-F01, ASSISTANT-F09

### ASSISTANT-F03 Hablar con cada proveedor en su propia API
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Cuando hay que llamar a un modelo (un turno del asistente, una prueba del admin o la lista de modelos de un proveedor), erplora.com prepara la llamada en la forma que pide la API del proveedor: OpenAI (y los compatibles con ella), Anthropic, Google Gemini o DeepSeek, con la clave del proveedor y su dirección.
2. Manda la conversación con sus instrucciones, sus imágenes, las herramientas que se ofrecen (una sola por respuesta) y el máximo de salida, y recibe la respuesta en directo, trozo a trozo. A Anthropic le pide que guarde en su caché lo que manda, en el orden en que lo lee: las herramientas, las instrucciones y la conversación hasta su último mensaje. La siguiente llamada de la misma petición empieza igual y Anthropic lee de su caché ese principio en vez de procesarlo otra vez; si solo cambian las instrucciones, sigue leyendo las herramientas. OpenAI, Gemini y DeepSeek guardan solos lo que se repite al principio.
3. Traduce lo que contesta cada proveedor a lo mismo para todos: el texto según llega, cada herramienta que el modelo pide con sus datos completos, el consumo de entrada (toda, y de ella lo que la caché del proveedor leyó y escribió, si lo dice) y de salida y cómo terminó (normal, porque pidió una herramienta, por largo o por el filtro de contenido).
4. Para la lista de modelos, pide al proveedor sus modelos de conversación, página a página, y deja fuera los que no conversan (voz, imágenes, huellas de texto).
Entra: la API, la dirección y la clave del proveedor (la de su variable del entorno); el modelo, la conversación, las instrucciones y las herramientas.
Sale: el texto, las herramientas pedidas, el consumo y el final del turno, iguales sea cual sea el proveedor; o la lista de modelos de conversación.
Si falla: si el proveedor rechaza la clave o la petición, el turno termina con su motivo y se marca como un fallo que no se arregla repitiendo; si no contesta, tarda demasiado, va saturado o limita el ritmo, termina con un fallo que otro intento puede arreglar (para pasar al modelo de reserva); el motivo nunca lleva la clave. Si erplora.com no puede cargar sus certificados de confianza (`SSL_CERT_FILE` nombra un fichero que no está o que no tiene ninguno), la llamada no llega a salir: termina con un fallo que no se arregla repitiendo, y su motivo y el registro del servidor nombran la variable y el fichero. Un proveedor sin clave o con una API desconocida no se llama.
Implicados: ASSISTANT-F04, ASSISTANT-F06, ASSISTANT-F07

### ASSISTANT-F04 Elegir los modelos de un proveedor
Estado: hecho
Actor: personal de ERPlora
Pantalla: Admin: Proveedores de IA, Admin: Elegir modelos del proveedor, Admin: Modelos de IA
Pasos:
1. En la ficha del proveedor, pulsa «Elegir modelos del proveedor»: erplora.com pregunta a la API del proveedor, con su clave, qué modelos de conversación tiene.
2. Marca los que se quedan (ya salen marcados los que tiene) y pulsa «Guardar la elección».
3. Vuelve a la ficha con el resumen, por ejemplo «Local: 1 nuevos, 0 se quedan, 1 quitados, 0 en uso por el modelo que contesta.»: los marcados quedan disponibles y los no marcados se quitan, salvo los que usa el modelo que contesta, que se quedan.
4. En la ficha o en «Modelos de IA», escribe el precio de entrada y de salida de cada modelo (dólares por millón de tokens), corrige su nombre o su contexto, desmarca «Herramienta obligada» si el modelo no admite que se le obligue a llamar a una herramienta (uno que razona por defecto, como Qwen 3.7 Plus), o lo apaga.
Entra: el proveedor con su clave en el entorno; la elección de modelos; los precios.
Sale: los modelos del proveedor, exactamente los elegidos más los que están en uso (`assistant.model.selected`, con cuántos se crearon, se quedaron, se quitaron y se protegieron).
Si falla: sin su clave en el entorno, «Este proveedor no tiene clave en el entorno: rellena la variable que dice su ficha.» y no se pregunta nada al proveedor; si el proveedor rechaza la clave o no contesta, «El proveedor no ha dado sus modelos:» con su motivo; si no tiene modelos de conversación, «El proveedor no tiene modelos de conversación en su lista.»; sin permiso para ver proveedores y para añadir y quitar modelos, el admin no deja entrar; un modelo en uso por el modelo que contesta no se puede borrar.
Implicados: ASSISTANT-F03, ASSISTANT-F05

### ASSISTANT-F05 Elegir qué modelo contesta
Estado: hecho
Actor: personal de ERPlora
Pantalla: Admin: Modelo que contesta
Pasos:
1. Abre «Modelo que contesta» (desde la portada del asistente o su lista, que lleva directamente a la página).
2. Elige el «Modelo que contesta» y, si quiere, un «Modelo de reserva» distinto, entre los modelos disponibles de los proveedores activados.
3. Pulsa «Guardar»: «Se ha guardado el modelo que contesta.»; el turno siguiente del asistente ya usa esta elección y queda quién la cambió.
Entra: el modelo que contesta y el de reserva.
Sale: la elección de toda la plataforma (`assistant.policy.updated`, con los dos modelos).
Si falla: un modelo apagado, de un proveedor apagado o que ya no existe se rechaza con «Este modelo no puede contestar: está apagado, su proveedor está apagado o no existe.»; la reserva igual al primero, con «El modelo de reserva tiene que ser otro modelo.»; una reserva sin modelo que contesta, con «Elige el modelo que contesta antes que su reserva.»; si el modelo elegido se apaga después, la página avisa «El modelo que contesta está apagado o lo está su proveedor: elige otro.»; quien solo puede mirar no ve «Guardar» y, si lo intenta, no se guarda; sin permiso, el admin no deja entrar. Nadie añade ni borra esta elección, y un modelo en uso no se puede borrar.
Implicados: ASSISTANT-F04, ASSISTANT-F06

### ASSISTANT-F06 Elegir proveedor y modelo de cada turno
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Cada turno del asistente lee de nuevo qué modelo contesta y cuál es su reserva, con la clave de cada proveedor que hay en el entorno; así, otra elección vale ya en el turno siguiente, sin reiniciar nada, y una clave cambiada en el entorno, en cuanto se despliega.
2. Se salta el modelo apagado, el de un proveedor apagado y el de un proveedor sin clave en el entorno; en un turno que obliga a una herramienta, también el que no llama a herramientas o no admite la obligada. El turno empieza por el primero que queda y dice qué modelo contesta.
3. Si su proveedor falla antes de contestar nada (caído, saturado, limitando el ritmo o rechazando la clave), el turno pasa al modelo de reserva y avisa del cambio con su motivo; si ya había empezado a contestar, el turno termina con el fallo, porque la persona ya ha visto el principio de la respuesta.
4. Al probar un modelo desde el admin, el turno va solo a ese modelo, sin reserva.
Entra: el modelo que contesta y su reserva (o el modelo que se prueba) y las claves de sus proveedores.
Sale: el modelo que contesta el turno y, si su proveedor falla antes de contestar, el aviso del paso al modelo de reserva.
Si falla: sin modelo que contesta, «Todavía no contesta ningún modelo: elige uno en la página “Modelo que contesta”.»; si ninguno de los elegidos se puede usar (sus proveedores no tienen clave en el entorno), «Ningún modelo puede contestar: los proveedores de los modelos elegidos no tienen ninguna clave activa.»; un modelo que se prueba apagado, o de un proveedor apagado, «Este modelo está apagado o lo está su proveedor: enciéndelos para usarlo.»; si fallan todos, el turno termina con el motivo del último; el personal solo prueba un modelo con permiso para cambiar el modelo que contesta.
Implicados: ASSISTANT-F03, ASSISTANT-F05, ASSISTANT-F07

### ASSISTANT-F07 Probar un modelo antes de ponerlo a contestar
Estado: hecho
Actor: personal de ERPlora
Pantalla: Admin: Probar un modelo
Pasos:
1. En «Modelo que contesta», pulsa «Probar un modelo».
2. Elige el «Modelo», escribe el «Mensaje» y, si quiere ver cómo pide herramientas, escribe en «Herramientas» una lista de herramientas con su nombre, como en el ejemplo.
3. Pulsa «Enviar»: sale «Enviando…», el modelo que contesta y su respuesta según llega, con las herramientas que pide.
4. Al acabar, «Hecho.» y la tabla con «Tokens de entrada» (toda la entrada, también la que la caché del proveedor leyó o escribió), «Tokens de salida», «Tiempo» y «Coste» (con los precios del modelo, también los de la caché).
Entra: el modelo, el mensaje y las herramientas.
Sale: la respuesta del modelo con su consumo, su tiempo y su coste; la prueba queda en el registro de auditoría con quién la hizo, cuánto medía el mensaje y cuántas herramientas llevaba, nunca el mensaje (`assistant.model.tried`). No toca ningún negocio, cupo ni conversación.
Si falla: sin modelo de la lista, «Elige de la lista el modelo que quieres probar.»; sin mensaje, «Escribe el mensaje que quieres enviar.»; unas herramientas mal escritas, «Las herramientas no están bien escritas: escribe una lista de herramientas como la del ejemplo, cada una con su nombre.»; un modelo apagado o de un proveedor apagado, «Este modelo está apagado o lo está su proveedor: enciéndelos para usarlo.»; un proveedor sin clave en el entorno, «Ningún modelo puede contestar: los proveedores de los modelos elegidos no tienen ninguna clave activa.»; si el proveedor falla, «El modelo no ha contestado: …» con su motivo, nunca la clave; más de 10 pruebas en un minuto, «Demasiadas pruebas en un minuto: espera un momento y vuelve a intentarlo.»; sin red, «No se ha podido enviar la prueba: revisa la conexión y vuelve a intentarlo.». Solo prueba quien puede cambiar el modelo que contesta (cada prueba gasta la clave de ERPlora); sin ese permiso, el admin no deja entrar.
Implicados: ASSISTANT-F05, ASSISTANT-F06

### ASSISTANT-F08 Ver quién cambió la configuración de la IA
Estado: hecho
Actor: superusuario de ERPlora (o alguien del equipo con permiso para ver el registro)
Pantalla: el admin de erplora.com › «Registro de auditoría»
Pasos:
1. Cada alta, cambio o baja de un proveedor de IA (también la variable de la que lee su clave), de un modelo (sus precios, si está disponible) y del modelo que contesta queda anotado: qué cambió, de qué valor a cuál, cuándo, quién lo hizo y desde qué dirección.
2. Cada prueba de un modelo queda anotada como una consulta de ese modelo, con quién la hizo, cuánto medía el mensaje y cuántas herramientas llevaba.
3. Abre «Registro de auditoría» en el admin, filtra por tipo de recurso o busca, y abre una entrada para ver sus cambios.
Entra: los cambios de la configuración de la IA, hechos desde el admin o por los comandos de erplora.com.
Sale: una entrada por cambio en el mismo registro de auditoría que las cuentas, los cobros y la documentación fiscal.
Si falla: nunca se anota una clave de proveedor, que no está en ninguna fila; tampoco el mensaje de una prueba. Nadie puede crear, cambiar ni borrar una entrada a mano, y alguien del equipo sin el permiso no puede abrir el registro.
Implicados: ACCOUNTS-F36, ASSISTANT-F01, ASSISTANT-F07

### ASSISTANT-F09 Dar su clave a un proveedor desde el entorno
Estado: hecho
Actor: personal de ERPlora que despliega erplora.com
Pantalla: ninguna (el secreto del entorno de erplora.com)
Pasos:
1. Pone la clave del proveedor, creada en su consola, en el secreto de erplora.com, en la variable que dice la ficha del proveedor: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY` o `DASHSCOPE_API_KEY` (Qwen de Alibaba).
2. Despliega erplora.com: el proveedor sale con «En el entorno» y sus modelos contestan desde el turno siguiente.
3. Para cambiarla, pone la nueva en la misma variable y despliega; para quitarla, la deja vacía y despliega: el proveedor sale «Sin clave» y deja de contestar.
Entra: la clave en su variable del entorno.
Sale: el proveedor con su clave; ningún otro sitio la guarda, ni la base de datos ni el admin.
Si falla: una variable vacía deja al proveedor sin clave y el turno pasa a la reserva (ASSISTANT-F06); sin ninguna clave, el asistente no contesta y erplora.com arranca igual; una clave que el proveedor rechaza sale como su motivo al probar el modelo o elegir sus modelos, nunca la clave.
Implicados: ASSISTANT-F01, ASSISTANT-F02, ASSISTANT-F06

### ASSISTANT-F10 Cambiar la clave de cifrado sin perder ninguna credencial
Estado: hecho
Actor: personal de ERPlora, en la línea de órdenes de erplora.com
Pantalla: ninguna
Pasos:
1. Pone la clave de cifrado nueva como la actual y deja la anterior como la previa (que solo lee), y despliega erplora.com.
2. Ensaya el cambio: dice cuántos valores se volverían a cifrar en cada sitio, sin escribir nada.
3. Ejecuta el cambio: cada valor guardado con la clave de las credenciales (los tokens y PIN de WhatsApp; las claves de los proveedores de IA no están en la base de datos) se vuelve a cifrar con la clave nueva; los que ya lo están se dejan como están.
4. Si acaba sin errores, quita la clave previa: todas las credenciales se siguen leyendo.
Entra: la clave nueva y la anterior.
Sale: todas las credenciales cifradas con la clave nueva (`assistant.encryption.rotated`, con cuántas se cambiaron, cuántas ya estaban y cuántas no se pudieron leer).
Si falla: un valor que no abre ninguna de las dos claves no se escribe nunca: se nombra su fila y el cambio termina con error, para que no se quite la clave previa mientras algo la necesite (se recupera la clave que lo cifró o se vuelve a escribir el valor, y se repite). Sin la clave de cifrado no cambia nada. Nunca enseña un valor ni su cifrado, y ninguna fecha de las filas se mueve.
Implicados: ninguno

### ASSISTANT-F11 Reconocer quién llama y de qué negocio es
Estado: hecho
Actor: el asistente del Hub de un negocio (o de una demo)
Pantalla: ninguna
Pasos:
1. Cada vez que el asistente de un negocio pide algo a erplora.com (un turno, el cupo que le queda, unas huellas, un dictado, una lectura en voz alta o una denuncia), la petición va firmada con el secreto que comparten el Hub y erplora.com, con su hora, y dice de qué negocio es: su dirección, su identificador o, si es una demo, la dirección de la demo.
2. erplora.com comprueba la firma y que no tiene más de cinco minutos antes de leer nada más.
3. Busca el negocio: tiene que existir y estar funcionando (activo, o con un pago pendiente en sus días de gracia); una demo se reconoce por su dirección, y el negocio propio de ERPlora (HUBS-F39), aunque no tenga plan, como cualquier otro.
4. Con el negocio reconocido, la petición sigue: el freno de tasa, el cupo y lo que haya pedido se aplican a ese negocio y a ningún otro.
Entra: la firma y su hora, el negocio (o la demo) y lo que pide.
Sale: el negocio o la demo para el que se contesta; ningún negocio ve ni gasta el cupo de otro.
Si falla: sin firma, con una firma mala, caducada o de otro secreto, se rechaza como no autorizada; un negocio que no existe o ya se borró, como desconocido; uno que se está preparando, suspendido o borrándose, como inactivo; una petición que no es la que espera cada puerta se rechaza diciendo qué campos fallan; otra cosa que no sea un envío se rechaza; un cuerpo que pasa del tamaño de su puerta se rechaza sin guardarlo. Nada de eso gasta mensajes ni freno.
Implicados: ASSISTANT-F16, ASSISTANT-F18

### ASSISTANT-F12 Contestar un turno del asistente en directo
Estado: hecho
Actor: el asistente del Hub de un negocio
Pantalla: ninguna
Pasos:
1. La persona escribe al asistente del Hub; el Hub manda a erplora.com la conversación entera (es suya: vive en el navegador de la persona), sus instrucciones y las herramientas que ofrece el negocio.
2. erplora.com prepara la conversación: sus instrucciones son las únicas del sistema; la petición en curso y la anterior (cada mensaje de la persona con lo que lo contestó) van enteras; de las más antiguas, lo que devolvieron sus herramientas va como una nota corta, que el modelo sabe que puede volver a pedir, y solo van las más recientes que caben en unos 16.000 tokens; se quita la respuesta de una herramienta que nadie pidió y los adjuntos se convierten en lo que el modelo puede leer.
3. Toma un mensaje del cupo del negocio y manda el turno al modelo que contesta (o a su reserva, si su proveedor falla antes de contestar nada).
4. Devuelve la respuesta en directo, trozo a trozo, y cada herramienta del negocio que el modelo pide; al final, la respuesta entera con su consumo, lo que le queda al negocio del cupo y el cierre.
5. Si el modelo pidió herramientas del negocio, el turno acaba ahí con un pase de continuación: el Hub las ejecuta y vuelve a mandar la conversación con sus resultados y ese pase, y esa vuelta no gasta otro mensaje.
6. Si el Hub necesita la respuesta con forma fija (los datos que lee de una factura o de un tique), nombra una de sus herramientas como la que el modelo tiene que llamar: erplora.com se la pasa al proveedor como obligada y en ese turno no ofrece sus propias herramientas ni le habla de ellas. Un modelo que no llama a herramientas o que no admite la obligada no contesta ese turno: lo contesta su reserva si la admite, y si no queda ninguno que la admita y el que contesta falla de forma pasajera, el aviso de fallo dice que vale la pena repetir. Sin herramienta obligada, el turno es el de siempre, también con su reserva.
Entra: el negocio, la conversación, las instrucciones, las herramientas del negocio, la que el modelo tiene que llamar si el Hub la nombra y, si contesta a unas herramientas, su pase de continuación.
Sale: el texto según llega, las herramientas que el negocio tiene que ejecutar, el consumo del turno y el cupo que queda (`assistant.message.claimed`; lo gastado, `assistant.usage.recorded`). En el registro de erplora.com queda una línea por cada llamada al modelo (`assistant.turn.model_call`) con quién la pidió, el proveedor y el modelo que contestó, cuántas herramientas llevaba, los caracteres de sus especificaciones, de las instrucciones, de la conversación y de los resultados de las herramientas, y los tokens de entrada (toda la entrada), los leídos y escritos en la caché del proveedor y los de salida; sirve para medir lo que ahorra cada cambio en lo que se le manda al modelo.
Si falla: lo que se sabe antes de llamar al modelo es un rechazo y no gasta ningún mensaje (ver ASSISTANT-F15); si el proveedor falla después de empezar, el turno acaba con un aviso de fallo que dice si vale la pena repetir; si el turno no llegó a contestar nada, su mensaje se devuelve al cupo, también si el Hub corta la conexión a medias. Un pase de continuación usado, caducado (15 minutos), de otro negocio o de otras herramientas no vale: esa vuelta gasta un mensaje.
Implicados: ASSISTANT-F06, ASSISTANT-F13, ASSISTANT-F14, ASSISTANT-F15, ASSISTANT-F17, ASSISTANT-F18, ASSISTANT-F19

### ASSISTANT-F13 Contestar el mismo turno de una vez
Estado: hecho
Actor: el asistente del Hub de un negocio
Pantalla: ninguna
Pasos:
1. Cuando el Hub no necesita ver la respuesta según llega (una tarea del propio Hub, un mensaje que no se pinta), manda el mismo turno que en ASSISTANT-F12 a la puerta que contesta de una vez. Así llega el paso «Pedírselo al asistente» de una automatización del negocio, sin nadie delante: es un turno más, y solo se distingue del chat en que no busca en la web, porque esta respuesta se guarda (paso 2).
2. erplora.com hace lo mismo que en directo: prepara la conversación, toma el mensaje del cupo, llama al modelo (o a su reserva) y ejecuta sus propias herramientas, menos la búsqueda en la web: el Hub guarda esta respuesta (en la ejecución y en el registro de su paso) y los términos de Brave no dejan guardar sus resultados, ni en parte. Aquí no se ofrece y al modelo no se le habla de ella.
3. Devuelve de una vez la respuesta entera, las herramientas que el negocio tiene que ejecutar con su pase de continuación, el consumo y el cupo que queda.
4. Cuando una herramienta que el chat pidió necesita al modelo para hacer su trabajo en el Hub (el cálculo de un bloque de Informes, REPORTS-F02), el Hub abre para ella un turno propio, por cualquiera de las dos puertas, con la marca de esa herramienta: el pase de continuación que le dio el turno del chat y la llamada para la que trabaja. Ese turno es la misma petición de la persona: no gasta mensaje, aunque el del chat fuera el último del mes. Corregir lo que escribió, contestando a sus herramientas con su pase, tampoco.
Entra: lo mismo que el turno en directo y, si hace el trabajo de una herramienta del chat, su marca.
Sale: la respuesta entera con su consumo, su pase de continuación y el cupo que queda (`assistant.message.claimed`; lo gastado, `assistant.usage.recorded`).
Si falla: los rechazos antes del modelo, iguales que en directo; si el proveedor falla, un error de pasarela con su motivo, si vale la pena repetir y el cupo que queda, y el mensaje vuelve al cupo si no se contestó nada. El paso de una automatización gasta lo mismo que el chat: su primer turno, un mensaje; los turnos que contestan a todas sus herramientas (también a las que no se hicieron) con su pase de continuación, ninguno; si contestan pasados los 15 minutos del pase (un cambio que esperó el sí de una persona), uno. Si el modelo pide buscar en la web aunque no se le ofrezca, no se busca: recibe el motivo para decirlo, sin que el Hub vea nada ni se gaste nada de lo que cada negocio tiene para buscar. La marca de una herramienta vale una sola vez por herramienta: una ya usada, caducada (los 15 minutos del pase), de otro negocio o de una herramienta que el chat no pidió no vale, y ese turno gasta un mensaje; usarla no gasta el pase, que sigue valiendo para la vuelta del chat. Una marca a la que le falta el pase o la llamada se rechaza diciendo qué falta.
Implicados: ASSISTANT-F12, ASSISTANT-F14, ASSISTANT-F15, ASSISTANT-F18 y, en el Hub, FLOW-F39 y REPORTS-F02

### ASSISTANT-F14 Usar las herramientas de erplora.com y las del negocio
Estado: hecho
Actor: el asistente del Hub de un negocio
Pantalla: ninguna
Pasos:
1. En cada turno, el modelo puede usar las herramientas del negocio (las que manda el Hub: buscar un cliente, crear una cita…) y las de erplora.com: la fecha, la hora y el día de la semana de hoy; a cómo está una moneda frente a otra, con el tipo de referencia del Banco Central Europeo y su fecha; y, si erplora.com tiene la clave del buscador, buscar en la web en el idioma de la persona (en español, en España). Buscar en la web es solo del chat, del Hub y del panel: una automatización no busca (ver ASSISTANT-F13).
2. Si el modelo pide una herramienta de erplora.com, erplora.com la ejecuta y le devuelve el resultado sin que el Hub vea nada.
3. Si pide una del negocio, el turno se la pasa al Hub para que la ejecute (ver ASSISTANT-F12); si pide varias en la misma respuesta (contar los productos y los clientes), se las pasa todas a la vez. Si en la misma respuesta mezcla herramientas de erplora.com con las del negocio, erplora.com ejecuta las suyas y le dice al modelo que las del negocio no se hicieron, para que las vuelva a pedir solas: ninguna se pierde.
4. El modelo se vuelve a llamar como mucho cinco veces en un turno; en la última ya no se le ofrecen las herramientas de erplora.com y tiene que contestar.
5. Una respuesta con lo que dieron el tipo de cambio o la búsqueda dice de dónde sale: si el modelo no nombra la fuente, erplora.com escribe su dirección debajo de la respuesta. El modelo solo da las direcciones web que una herramienta devolvió en el turno, y erplora.com le dice al Hub y a su panel cuáles consultaron sus herramientas, para que el chat avise de una dirección que no salga de ahí.
Entra: las herramientas del negocio y las preguntas del modelo.
Sale: el resultado de cada herramienta de erplora.com para el modelo; su consumo se suma al del turno y no gasta otro mensaje.
Si falla: una herramienta de erplora.com que falla da al modelo el motivo para que conteste con él, nunca un turno fallido; un servicio caído, que tarda demasiado o que responde algo inservible, una moneda sin tipo publicado, una búsqueda sin resultados o demasiadas consultas de un negocio: el modelo recibe el motivo y ninguna cifra, para decirlo sin inventarla; una herramienta del negocio con el nombre de una de erplora.com la ejecuta erplora.com; sin la clave del buscador, la búsqueda no se ofrece y lo demás funciona igual; en una automatización tampoco, y si el modelo la pide no se hace. El tipo de cambio es una referencia para informar: no cambia el importe de ningún cobro ni factura.
Implicados: ASSISTANT-F12, ASSISTANT-F13, ASSISTANT-F17, ASSISTANT-F23, ASSISTANT-F25, PUBLIC-F20

### ASSISTANT-F15 Rechazar un turno con su motivo
Estado: hecho
Actor: el asistente del Hub de un negocio
Pantalla: ninguna
Pasos:
1. Antes de llamar al modelo, erplora.com comprueba el turno: su forma, su tamaño, que haya un modelo que pueda contestar y que al negocio le quede cupo.
2. Si algo no cuadra, rechaza el turno sin llamar al modelo y sin gastar ningún mensaje, con un código que el Hub traduce a su texto y si vale la pena repetir.
3. Si el cupo está agotado, el rechazo dice cuántos mensajes se han usado de cuántos, cuándo vuelven y que hay que subir de plan para tener más; en el negocio propio de ERPlora, que no tiene plan al que subir, no lo propone.
Entra: el turno.
Sale: un rechazo con su código: cupo agotado, sin modelo que conteste, proveedor sin configurar, ningún modelo que admita la herramienta obligada (`assistant.tool_choice_unsupported`), conversación o adjunto demasiado grandes, o forma que no es la esperada.
Si falla: un fallo que no se esperaba se devuelve como un error interno que vale la pena repetir, sin detalles; nunca sale la clave del proveedor ni sus palabras.
Implicados: ASSISTANT-F12, ASSISTANT-F13, ASSISTANT-F18, ASSISTANT-F19

### ASSISTANT-F16 Frenar a un negocio que pide demasiado
Estado: hecho
Actor: el asistente del Hub de un negocio
Pantalla: ninguna
Pasos:
1. Cada puerta del asistente tiene un máximo de peticiones por hora para cada negocio (y para cada demo): 600 turnos y consultas de cupo, 600 lotes de huellas, 120 dictados, 120 lecturas en voz alta y 60 denuncias.
2. Solo cuenta una petición con la firma buena y de un negocio que funciona: una petición falsa no gasta el freno de nadie.
3. Pasado el máximo, se rechaza la petición y se dice cuántos segundos faltan para poder volver a pedir.
Entra: las peticiones de cada negocio.
Sale: la petición atendida o frenada; el freno de un negocio no frena a otro.
Si falla: un negocio frenado espera lo que se le dice y vuelve a intentarlo; los máximos se cambian en el entorno de erplora.com sin tocar el código.
Implicados: ASSISTANT-F11

### ASSISTANT-F17 No guardar la conversación
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. La conversación de cada turno llega con la petición, se usa para llamar al modelo y se olvida al terminar.
2. erplora.com solo apunta lo que se gastó: los mensajes, los tokens y el coste del negocio en el mes y, en su registro, las cifras de cada llamada al modelo (cuántas herramientas, cuántos caracteres de cada parte y cuántos tokens), sin una palabra de lo que se le mandó.
3. Si el proveedor falla, el registro de erplora.com solo apunta el estado de la respuesta del proveedor, nunca sus palabras (pueden citar la conversación).
Entra: la conversación del turno.
Sale: la respuesta para el Hub y lo gastado; ni la base de datos, ni los registros, ni el registro de auditoría guardan una palabra de la conversación, de sus adjuntos, de sus dictados, de lo leído en voz alta ni de lo buscado en la web; lo que devuelve una búsqueda solo llega al modelo, en ese turno, y no se guarda ni su título ni su dirección.
Si falla: si algo de la conversación llegara a un registro, un test lo detecta antes de salir.
Implicados: ASSISTANT-F12, ASSISTANT-F14, ASSISTANT-F19, ASSISTANT-F21, ASSISTANT-F22, ASSISTANT-F23

### ASSISTANT-F18 Contar los mensajes del plan de cada negocio
Estado: hecho
Actor: el asistente del Hub de un negocio
Pantalla: ninguna
Pasos:
1. El cupo de un negocio es el del plan que tiene ahora («Mensajes del asistente de IA al mes»); 0 es ninguno, nunca ilimitado. Una demo tiene 10 mensajes en toda su vida. El negocio propio de ERPlora (HUBS-F39), que no tiene plan ni cobro, tiene 5.000 al mes, fijos.
2. Cada mensaje que la persona escribe gasta uno al empezar el turno, antes de llamar al modelo; si dos turnos llegan a la vez con un solo mensaje libre, solo pasa uno.
3. Si el turno no llega a contestar nada (el proveedor falla, el Hub corta), el mensaje se devuelve al mes en que se tomó.
4. Cada turno suma sus tokens y su coste al mes del negocio; las herramientas, las huellas, los dictados y la voz se miden pero no gastan mensajes.
5. El Hub pregunta cuánto le queda (cuántos se han usado, de cuántos y cuándo vuelven) y lo enseña; el cierre de cada turno trae las mismas cifras. El cupo vuelve el día 1 de cada mes a las 00:00 UTC; el de una demo no vuelve.
Entra: el negocio (o la demo) y su plan.
Sale: el mensaje tomado o devuelto y lo gastado en el mes (`assistant.message.claimed`, `assistant.message.released`, `assistant.usage.recorded`).
Si falla: sin mensajes libres, el turno se rechaza con el cupo agotado y la propuesta de subir de plan, salvo en el negocio propio de ERPlora (ver ASSISTANT-F15); no hay paquetes de mensajes sueltos: más mensajes es subir de plan.
Implicados: ASSISTANT-F12, ASSISTANT-F15, ASSISTANT-F24, HUBS-F05

### ASSISTANT-F19 Leer los adjuntos de una pregunta
Estado: hecho
Actor: el asistente del Hub de un negocio; la persona con cuenta en erplora.com, en el asistente del panel
Pantalla: ninguna
Pasos:
1. La persona adjunta a su pregunta imágenes o documentos; el Hub, o el panel de erplora.com, los manda dentro del turno.
2. Una imagen (PNG, JPEG, WebP o GIF) va tal cual al modelo si ve imágenes; si no las ve, el modelo recibe una nota en su lugar.
3. Un PDF va tal cual al modelo si ve imágenes, y el proveedor lo lee entero: su texto y lo que se ve en cada página, también un albarán o una factura escaneados que no traen texto. Si el modelo no ve imágenes, recibe el texto del PDF o, si es un escaneado sin texto, una nota de que no lo ha podido leer.
4. Los demás documentos (Word, Excel, texto, CSV, Markdown o un fichero .json) se convierten en su texto (una hoja de cálculo, hoja por hoja) y el modelo lo lee con su nombre.
5. Todo se hace en memoria: no se descarga nada de ninguna dirección ni se escribe nada en disco.
Entra: las imágenes y los documentos de la pregunta.
Sale: lo que el modelo puede leer de cada adjunto, o una nota si no se puede leer.
Si falla: un adjunto de más de unos 9 MB o más de 20 adjuntos en una conversación rechazan el turno como demasiado grande, sin cortar nada y sin gastar mensaje; un documento roto, protegido, de un tipo que no se lee o que al abrirse crecería demasiado es una nota para el modelo, nunca un turno fallido; un PDF que el proveedor no acepta (por ejemplo, con más páginas de las que lee de una vez) termina el turno con el aviso de que el proveedor ha rechazado la petición, sin gastar mensaje; una imagen o un documento dados por una dirección no se descargan; el nombre del fichero no llega a ningún registro.
Implicados: ASSISTANT-F12, ASSISTANT-F15, ASSISTANT-F17, ASSISTANT-F25

### ASSISTANT-F20 Calcular la huella de unos textos para el índice del negocio
Estado: hecho
Actor: el asistente del Hub de un negocio
Pantalla: ninguna
Pasos:
1. Un Hub que guarde un índice propio con la huella de cada texto manda a erplora.com los textos de los que necesita la huella, de 1 a 256 a la vez. El Hub de hoy no guarda ninguno: busca en la documentación de ERPlora a través de erplora.com (ver ASSISTANT-F28).
2. erplora.com pide las huellas al proveedor de servicios, siempre con el mismo modelo de huellas, y las devuelve en el orden de los textos.
3. Los tokens y su coste se suman al mes del negocio.
Entra: el negocio y los textos.
Sale: una huella por texto, en su orden, con el nombre del modelo que las calculó (`assistant.usage.recorded`).
Si falla: sin proveedor de servicios configurado (o sin su clave), se rechaza diciendo que el proveedor no está configurado; si el proveedor rechaza la petición o no contesta, un error de pasarela que dice si vale la pena repetir; un texto vacío o más de 256 se rechazan; no gasta mensajes del cupo.
Implicados: ASSISTANT-F11, ASSISTANT-F16, ASSISTANT-F24

### ASSISTANT-F21 Transcribir un dictado de voz
Estado: hecho
Actor: el asistente del Hub de un negocio; la persona con cuenta en erplora.com, en el asistente del panel
Pantalla: Panel: Asistente
Pasos:
1. La persona dicta su pregunta en el Hub o en el asistente del panel de erplora.com: pulsa «Dictar por voz», el navegador le pide el micrófono si aún no lo tiene, habla y pulsa «Detener la grabación». El Hub manda a erplora.com el audio, su tipo (WebM, Ogg, WAV, MP4, MP3 o FLAC) y, si lo sabe, el idioma; el panel manda lo mismo con la sesión de la cuenta, sin firma.
2. erplora.com lo pasa al proveedor de servicios desde la memoria, sin escribirlo en disco, y devuelve el texto y el idioma. El texto cae en la caja, detrás de lo que hubiera escrito, para que la persona lo lea y lo envíe: un dictado nunca se envía solo.
3. El dictado se cuenta en el mes del negocio o, en el panel, en el de la cuenta; no gasta mensajes (el mensaje lo gasta el turno que se envía con ese texto).
Entra: el negocio o, en el panel, la cuenta de la sesión; el audio, su tipo y su idioma.
Sale: el texto dictado y su idioma (`assistant.usage.recorded`).
Si falla: un audio de más de 2 MB se rechaza como demasiado grande; vacío, mal codificado o de otro tipo, se rechaza diciendo qué falla; sin proveedor de servicios configurado, que no está configurado; si el proveedor falla, un error de pasarela que dice si vale la pena repetir. Ni el audio ni el texto quedan guardados ni en un registro. En el panel, sin sesión no hay botón y la petición se rechaza; cada cuenta tiene el mismo máximo de 120 dictados por hora que un negocio; y lo que impide un dictado se dice bajo la caja, que se queda como estaba: un micrófono denegado, dónde permitirlo, sin grabar nada; una grabación en la que no se oye nada, que se intente más cerca; demasiado larga, que se dicte algo más corto; y cualquier rechazo del servidor (el máximo por hora y el proveedor incluidos), que no se ha podido transcribir y se intente de nuevo.
Implicados: ASSISTANT-F11, ASSISTANT-F16, ASSISTANT-F17, ASSISTANT-F24, ASSISTANT-F25, ASSISTANT-F26

### ASSISTANT-F22 Leer una respuesta en voz alta
Estado: hecho
Actor: el asistente del Hub de un negocio, o el del panel de erplora.com
Pantalla: ninguna
Pasos:
1. La persona pulsa el altavoz «Leer en voz alta» en una respuesta: el Hub y el panel de erplora.com la leen con la voz del propio dispositivo, sin pedir nada a erplora.com, que no tiene voz propia.
2. Si aun así se le pide a erplora.com que lea una respuesta (el texto, su idioma, español o inglés, y si se quiere una voz), contesta que la lectura en voz alta no está disponible, y quien la pidió la lee con la voz del dispositivo. No se cuenta nada ni se gasta ningún mensaje.
Entra: el negocio, el texto, el idioma y la voz.
Sale: la respuesta de que no está disponible; el texto no queda guardado ni en un registro.
Si falla: un texto vacío o un idioma que no es español ni inglés se rechazan.
Implicados: ASSISTANT-F11, ASSISTANT-F16, ASSISTANT-F17, ASSISTANT-F24

### ASSISTANT-F23 Recibir la denuncia de una respuesta del asistente
Estado: hecho
Actor: el asistente del Hub de un negocio
Pantalla: ninguna
Pasos:
1. La persona marca una respuesta del asistente como incorrecta, dañina, que no hace lo que se pidió u otra cosa, y añade, si quiere, un comentario.
2. El Hub —o el panel de erplora.com, con su propio asistente (ASSISTANT-F25)— manda a erplora.com la denuncia con la pregunta, la respuesta y si su turno trajo páginas de la web. erplora.com lo avisa al cerrar cada ronda del turno, y el chat lo guarda con la respuesta en la pestaña, también tras recargarla: basta con que una ronda trajera páginas, aunque la continuación tras las herramientas no trajera ninguna. Si el chat no lo sabe (una conversación de antes de la marca, o una ronda que escribía cuando se paró), no lo dice.
3. erplora.com la manda por correo al buzón de soporte de ERPlora con el negocio, el motivo, el comentario, la pregunta y la respuesta (cada texto, como mucho 4.000 caracteres), y no guarda nada.
4. Si el turno trajo páginas de la web, o el Hub no dice de dónde vino la respuesta mientras la búsqueda está encendida, el correo lleva todo menos la respuesta: en su lugar dice que se ha dejado fuera porque puede citar la web, y que se repita la pregunta para verla. Los términos de Brave no dejan guardar sus resultados, ni en parte, y un buzón guarda; su dirección y su título también son parte, así que tampoco van las fuentes.
5. Si la misma respuesta del mismo negocio se denuncia otra vez en 24 horas (un doble toque, un reintento), no se manda otro correo.
Entra: el negocio, la respuesta denunciada, si su turno trajo páginas de la web, el motivo, el comentario y la pregunta.
Sale: el correo en el buzón de soporte, o el aviso de que ya se había mandado (`assistant.report.sent`).
Si falla: si el correo no puede salir, se dice que no se ha podido enviar y que se vuelva a intentar en un momento, y se puede volver a enviar; un motivo que no es uno de los cuatro se rechaza; un negocio que deja de trabajar (eliminado o suspendido) mientras llega su denuncia no manda nada y recibe la misma respuesta que en cualquier otra llamada (ASSISTANT-F11).
Implicados: ASSISTANT-F11, ASSISTANT-F14, ASSISTANT-F16, ASSISTANT-F17

### ASSISTANT-F24 Ver lo que ha gastado un negocio del asistente
Estado: hecho
Actor: personal de ERPlora
Pantalla: Admin: Registros de uso del asistente
Pasos:
1. En el admin de erplora.com, abre «Registros de uso del asistente».
2. Busca el negocio por su nombre o su dirección (la demo por su dirección, la cuenta por su correo), o filtra «Por tipo» («Negocios», «Demos» o «Cuentas»), por mes y por modelo.
3. Lee sus filas del mes, una por modelo: «Modelo», los «Mensajes» del cupo que se le pidieron, «Coste (USD)» (con los precios de ese modelo: lo leído de la caché del proveedor y lo escrito en ella, a los suyos, y lo demás de la entrada, al de entrada), «Tokens de entrada» (toda la entrada), «Tokens leídos de la caché» y «Tokens escritos en la caché» (de la entrada, lo que el proveedor leyó de su caché y lo que escribió en ella), «Tokens de salida», «Tokens de huellas», «Dictados» y «Caracteres leídos en voz alta». El cupo del mes cuenta los mensajes de todos sus modelos; si contestó el modelo de reserva, el mensaje sigue en la fila del modelo al que se le pidió y los tokens y el coste van a la de la reserva.
4. Abre la fila para verla entera, con cuándo se creó y cuándo se cambió.
Entra: el negocio, la demo o la cuenta y el mes.
Sale: lo gastado por el negocio (o la cuenta) en el mes con cada modelo, sin poder cambiarlo.
Si falla: nadie puede añadir, cambiar ni borrar una fila, ni siquiera un superusuario (borrar la del mes devolvía al negocio todo su cupo); alguien del equipo sin el permiso para verlo no entra.
Implicados: ASSISTANT-F18, ASSISTANT-F20, ASSISTANT-F21, ASSISTANT-F22, ASSISTANT-F26

### ASSISTANT-F25 Contestar al asistente del panel de una cuenta
Estado: hecho
Actor: la persona con cuenta en erplora.com
Pantalla: Panel: Asistente
Pasos:
1. La persona, con su sesión abierta en el panel de erplora.com, pulsa «Asistente» al final de la barra y se abre el panel del asistente: junto a la pantalla desde 768 px, encima en el móvil. Sin conversación, ve «Pregúntame por tus negocios, tus facturas o tu cuenta.» con tres atajos.
2. Escribe al asistente, le dicta (ver ASSISTANT-F21) o pulsa un atajo («¿Qué negocios tengo?», «¿Cuánto pago al mes?», «¿Cómo creo un negocio?»); hasta la primera palabra de la respuesta ve la burbuja de «El asistente está escribiendo».
3. erplora.com le ofrece al modelo las herramientas del panel que esa cuenta puede usar (sus negocios y su gente, los planes, sus facturas y suscripciones, su cuenta, el catálogo de apps), primero las de lo que ha preguntado, y siempre la lista de sus negocios; al final, la búsqueda de las demás, la misma del asistente del Hub. Si ninguna de las que se le ofrecen hace lo que se ha pedido («todo brilla muchísimo por la noche, ¿me oscureces la pantalla?» no nombra el tema), el modelo busca la tarea entre todas las de la cuenta y en la vuelta siguiente se le ofrece lo que encontró; las instrucciones le piden no contestar que algo no se puede hacer, que no hay, que no lo sabe o que no es cosa suya sin haberlo buscado, y no sacar lo que tiene la cuenta de la lista de negocios ni de la documentación; nunca encuentra una que la cuenta no puede usar ni, donde no se vende, las de la Tienda: allí, si lo buscado es de la Tienda (el catálogo de apps, cancelar un plan o deshacer la cancelación), la búsqueda le da al modelo la frase de erplora.com con la que contestar.
4. Una consulta que el modelo pide se ejecuta sola, como la propia persona: nunca ve un negocio que no es suyo. El modelo sabe además cómo se llaman los negocios de la cuenta, nunca los de otra, porque un nombre como «Base Camp» no dice que sea un negocio: «QA Base ahora lo voy a llevar en inglés» o «switch Base Camp to Spanish» enseñan la tarjeta del idioma de ese negocio (HUBS-F15), y «cámbiame a inglés», la del idioma de la cuenta (ACCOUNTS-F22).
5. Un cambio que el modelo pide se para en la tarjeta «¿Ejecutar esta acción?», que dice qué va a hacer, dónde (la pantalla del panel: «Negocios», «Facturación», «Cuenta» o «Tienda») y con qué datos, nombrando el negocio por su nombre y el país por el suyo en su idioma («País: España»), y lo demás que el modelo eligió de una lista como lo dijo esa lista, nunca por su identificador: una persona del negocio o su invitación por su nombre o, si no tiene, por su correo («Cancelar invitación en Negocios: marina@correo.com»; al ofrecer un negocio, «Ofrecido a: Tom Ruiz»), una clave de API por su nombre, una invitación a la cuenta o un negocio que le ofrecen por ese negocio y el traspaso que ofreció la cuenta por el correo de quien lo recibe; lo que ninguna lista le dijo no sale; un valor de una lista cerrada (el idioma, el tema, el país) lleva delante el nombre de su dato también cuando va primero, porque suelto no dice qué cambia: «Cambiar las preferencias en Cuenta: Idioma: English», nunca «English» suelto; lo mismo el nombre o los apellidos de la cuenta (ACCOUNTS-F21), que se pueden cambiar por separado: «Cambiar el perfil en Cuenta: Apellidos: García»; solo se hace si la persona pulsa «Ejecutar», y «Cancelar» no cambia nada. Crear, borrar o cambiar la dirección de un negocio, ofrecerlo a otro o cancelar su plan piden además escribir «CONFIRMAR». Al cancelar el plan, la tarjeta enseña antes lo que dice el diálogo «Cancelar el plan» de Facturación (BILLING-F13): el plan en que sigue y hasta qué día está pagado (el día del negocio), que después pasa a Gratis, qué módulos se desactivan ese día, cuántas personas y dispositivos caben en Gratis frente a las personas que tiene ahora y, si la hay, la factura sin pagar, que sigue pendiente. Cambiar de plan no se hace desde el chat, sino en la Tienda (BILLING-F11), que enseña antes lo que se cobra: el asistente dice que se hace allí y la enlaza.
6. Con lo que han devuelto las herramientas, el modelo contesta en directo, trozo a trozo, en el idioma de la persona, también lo que escribe antes o entre sus consultas, y nombra cada cosa como la enseña la pantalla: un negocio o una persona por su nombre y un dato por lo que significa, nunca por su identificador ni por el nombre interno que le da la herramienta. La respuesta que queda es su último mensaje, el que ya no pide herramientas, y las instrucciones le piden que la escriba entera ahí: lo que escribe junto a una consulta o a un cambio que pide es su nota de trabajo, que se ve mientras la escribe y sale de la burbuja al pedir la herramienta, aunque la haya escrito en inglés (la conversación que lee el modelo la conserva). La tarjeta es la única pregunta de un cambio: el modelo no pregunta en su texto si lo hace ni escribe un resumen para que se apruebe, y solo pide un dato que el cambio necesita, que ninguna herramienta da y que la persona no ha dicho. Enlaza la pantalla del panel donde se hace lo que no puede hacer él, después de buscarlo («Ir a Negocios»…); para los datos de dentro de un negocio (ventas, productos, la caja) y para cambiarlos dice que se abra el negocio y se pregunte a su asistente, pero cómo se hace algo, también dentro de un negocio, lo contesta con la documentación (ver ASSISTANT-F27); las invitaciones que ha recibido la cuenta y el traspaso de un negocio, el que ofreció o el que le ofrecen, los consulta antes de decir que no hay; las personas con acceso a un negocio y sus invitaciones son del panel (HUBS-F29). Bajo la respuesta queda lo que se hizo de cada cambio («Hecho: Crear negocio en Negocios», «No se hizo, cancelado: …»). Si la respuesta da por hecho un cambio que no se hizo (tras «Cancelar», «Creado Café Triana» o «Ya debería verse más oscura»), debajo sale además «El asistente ha dicho que hizo un cambio, pero no se ejecutó ninguna acción. No se ha modificado nada.»; decir que no se hizo, cuándo se creó algo o cómo encontró lo que solo ha consultado («QA Base ya está creado y funcionando», tras leer los negocios) no lo saca, ni contar cómo está algo en una respuesta que dice que no ha cambiado nada cuando no se intentó ningún cambio; lo que dice que hizo él («He creado…») lo saca igual. En la cuenta que se abre desde la app, donde no se vende ni se cobra, a lo que pregunte de planes (contratarlos, cambiarlos, cancelarlos o deshacer la cancelación), precios, el catálogo de apps o una de sus apps, módulos o extras de un negocio, códigos promocionales, pagos o la tarjeta contesta, sin enlace ni mandar a otra pantalla del panel, «Para cambiar de plan o añadir módulos, entra en erplora.com desde el navegador.» (con una factura sin pagar, «Para pagarla, entra en erplora.com desde el navegador.»), aunque la documentación lo explique; consultar facturas y suscripciones y editar los datos fiscales sí se hace ahí.
7. Desde el 80 % de los mensajes del mes, el pie del panel dice cuántos quedan y cuándo vuelven (ver ASSISTANT-F26). Con teclado y ratón se abre con el cursor en la caja de escribir (en una pantalla táctil no, para que el teclado no tape la pantalla). El panel se cierra con ×, Escape, el velo o el mismo botón, y si el foco estaba dentro vuelve al botón; el dispositivo recuerda si se dejó abierto, y la conversación se olvida al cerrar la sesión.
Entra: la conversación (vive en el navegador de la persona), las herramientas que el modelo pidió y la respuesta de la persona a su tarjeta.
Sale: lo que se ha hecho y su resultado, la tarjeta del cambio que espera, el texto según llega, el cupo que queda y el cierre; lo que hace cada herramienta deja su propio rastro (`hubs.business.created`…), nunca la conversación.
Si falla: sin sesión, el panel lleva a entrar y no hay botón «Asistente», y una sesión que termina a media conversación pide volver a entrar; con el cupo del mes gastado, el primer aviso es el cupo agotado, con cuántos se han usado y cuándo vuelven, y que cada negocio tiene su propio asistente, sin «Mejorar plan» (ver ASSISTANT-F26); con demasiados turnos seguidos, avisa de que hay que esperar un momento; sin un modelo que conteste, de que el asistente no puede contestar ahora, con «Reintentar»; sin conexión, el pie lo dice. Una herramienta que la cuenta no tiene, o que no es del chat (descargar un fichero, crear una clave de API, abrir el pago, entrar en un negocio), no se ejecuta nunca. Sin la palabra escrita o con un «no», el cambio no se hace y el modelo lo dice, sin mandar a confirmar una tarjeta que ya se cerró; ese «no» vale hasta que la persona vuelva a escribir: si el modelo pide otra vez el mismo cambio, no sale otra tarjeta ni otro «No se hizo». Unos datos que el cambio no acepta (un país que no es de los que sirve ERPlora, un valor fuera de su lista) o un cambio que no se puede hacer (cancelar el plan de un negocio en Gratis, o el de uno que paga otra cuenta) no llegan a la tarjeta: vuelven al modelo, que los corrige en la misma pregunta, y la persona confirma una sola vez. Un negocio nuevo que no se puede crear (la cuenta ya tiene su negocio gratuito, es del personal de ERPlora o no hay plan Gratis) tampoco llega a la tarjeta: el modelo dice por qué y, si es el negocio gratuito, que se cambie el plan del que ya tiene (HUBS-F01). Donde no se vende (la cuenta abierta desde la aplicación instalada), no se ofrecen la Tienda ni sus cambios de plan. Pasadas veinte rondas de herramientas en una misma pregunta, las mismas que admite el asistente del Hub, se para: es un freno contra los bucles, no un cupo.
Implicados: ASSISTANT-F12, ASSISTANT-F14, ASSISTANT-F15, ASSISTANT-F16, ASSISTANT-F17, ASSISTANT-F19, ASSISTANT-F21, ASSISTANT-F23, ASSISTANT-F26, ASSISTANT-F29, ACCOUNTS-F21, HUBS-F01, HUBS-F09, BILLING-F01, BILLING-F11, BILLING-F13

### ASSISTANT-F26 Contar los mensajes de una cuenta con el asistente del panel
Estado: hecho
Actor: la persona con cuenta en erplora.com
Pantalla: ninguna
Pasos:
1. Cada cuenta tiene 30 mensajes al mes con el asistente del panel, tenga los negocios que tenga y en el plan que estén; el cupo de cada negocio es aparte, el de su plan en su Hub (ver ASSISTANT-F18).
2. Cada mensaje que la persona escribe gasta uno al empezar el turno, antes de llamar al modelo; la vuelta con los resultados de las herramientas que el modelo pidió no gasta otro, ni un dictado, que solo se mide (ver ASSISTANT-F21).
3. Si el turno no llega a contestar nada (el proveedor falla, la persona corta), el mensaje se devuelve al mes en que se tomó.
4. El panel pregunta cuánto le queda (cuántos se han usado, de cuántos y cuándo vuelven); el cierre de cada turno trae las mismas cifras. El cupo vuelve el día 1 de cada mes a las 00:00 UTC.
Entra: la cuenta de la sesión.
Sale: el mensaje tomado o devuelto y lo gastado en el mes de la cuenta (`assistant.message.claimed`, `assistant.message.released`, `assistant.usage.recorded`, con la cuenta).
Si falla: sin mensajes libres, el turno se rechaza con el cupo agotado y la fecha en que vuelven; no hay plan que subir ni paquetes sueltos. Una cuenta nunca gasta los mensajes de sus negocios, ni un negocio los de su cuenta; al borrar la cuenta se borran sus filas.
Implicados: ASSISTANT-F18, ASSISTANT-F21, ASSISTANT-F24, ASSISTANT-F25, ASSISTANT-F29

### ASSISTANT-F27 Buscar en la documentación desde el panel
Estado: hecho
Actor: la persona con cuenta en erplora.com
Pantalla: ninguna
Pasos:
1. La persona pregunta al asistente del panel cómo se hace algo en ERPlora o qué incluye un plan («¿Cómo invito a alguien a mi negocio?», «¿Qué incluye el plan Starter?»).
2. El asistente tiene siempre a mano la búsqueda en la documentación, junto a la lista de negocios de la cuenta, y la usa para las preguntas de cómo se hace algo, también dentro de un negocio («¿cómo doy de alta un producto?»), antes de mandar al asistente del negocio. En la cuenta que se abre desde la app no la usa para lo de la Tienda (ver ASSISTANT-F25).
3. erplora.com busca en la ayuda pública de erplora.com, en la documentación de cada app del Hub que está en la tienda, en la parte de usuario de los manuales del panel (la cuenta, los negocios, la facturación, la tienda y la web) y en los planes en venta con sus precios y lo que incluye cada uno. En la cuenta que se abre desde la app no busca en los planes ni en los manuales de la facturación, la tienda y la web.
4. Devuelve hasta 8 fragmentos (12 como mucho, aunque el modelo pida más), los más cercanos a la pregunta, en el idioma de la persona; si en su idioma hay menos de tres que de verdad respondan, se suman los de inglés. Cada fragmento dice de dónde sale y bajo qué títulos.
5. El modelo contesta con lo que dicen esos fragmentos y cita de dónde salen; un precio o lo que incluye un plan sale siempre de los planes en venta, nunca de memoria.
6. La documentación se pone al día sola cada día a las 06:50 UTC: un cambio en la ayuda, en un manual, en la documentación de una app o en un plan llega al asistente con la siguiente pasada, y el equipo de ERPlora puede lanzarla a mano si quiere adelantarla.
Entra: la pregunta (hasta 500 caracteres) y cuántos fragmentos quiere el modelo.
Sale: los fragmentos con su fuente, de dónde salen, sus títulos, su texto, su idioma y lo cerca que están de la pregunta; de la pregunta solo queda su huella en la caché durante un día (la misma pregunta otra vez no se calcula de nuevo).
Si falla: sin el proveedor de las huellas configurado, o si falla, la búsqueda contesta que ahora no se puede buscar en la documentación y el modelo se lo dice a la persona; una cuenta sin permiso para preguntar al asistente no busca; mientras la documentación no se ha indexado, no encuentra nada y el modelo dice que no lo sabe en lugar de inventarlo.
Implicados: ASSISTANT-F20, ASSISTANT-F25, APPS-F02, HUBS-F05, PUBLIC-F15

### ASSISTANT-F28 Buscar en la documentación desde el Hub
Estado: hecho
Actor: el asistente del Hub de un negocio
Pantalla: ninguna
Pasos:
1. Una persona del negocio pregunta al asistente del Hub cómo se hace algo en ERPlora, qué significa una opción o qué incluye un plan («¿Cómo abro la caja?», «¿Qué incluye el plan Starter?»).
2. El Hub no guarda la documentación: manda a erplora.com la pregunta, el negocio (o la demo) y el idioma de la persona.
3. erplora.com calcula la huella de la pregunta y busca en la misma documentación que el asistente del panel (ver ASSISTANT-F27): la ayuda pública de erplora.com, la documentación de cada app del Hub, la parte de usuario de los manuales del panel y los planes en venta con sus precios.
4. Devuelve hasta 8 fragmentos (12 como mucho, aunque se pidan más), los más cercanos a la pregunta, en el idioma de la persona; si en su idioma hay menos de tres que de verdad respondan, se suman los de inglés. Cada fragmento dice de dónde sale y bajo qué títulos.
5. El asistente del Hub contesta solo con lo que dicen esos fragmentos y cita de dónde salen; si no hay ninguno, dice que la documentación no lo cubre en lugar de inventarlo.
Entra: el negocio o la demo, la pregunta (hasta 500 caracteres), el idioma (inglés o español) y cuántos fragmentos quiere.
Sale: los fragmentos con su fuente, de dónde salen, sus títulos, su texto, su idioma y lo cerca que están de la pregunta; de la pregunta solo queda su huella en la caché durante un día (la misma pregunta otra vez no se calcula de nuevo). No gasta mensajes del cupo.
Si falla: sin el proveedor de las huellas configurado, contesta que ahora no se puede buscar en la documentación porque el proveedor no está configurado; si el proveedor falla, que se vuelva a intentar en un momento; con demasiadas búsquedas seguidas del mismo negocio, que espere un momento; una llamada sin firmar, de un negocio que erplora.com no conoce o de uno que no está activo se rechaza como en cualquier puerta del Hub; mientras la documentación no se ha indexado, no encuentra nada y el asistente dice que la documentación no lo cubre.
Implicados: ASSISTANT-F11, ASSISTANT-F16, ASSISTANT-F27

### ASSISTANT-F29 Avisar por correo a una cuenta de que se le acaban los mensajes del asistente del panel
Estado: hecho
Actor: la persona con cuenta en erplora.com
Pantalla: ninguna
Pasos:
1. Al gastar el mensaje que la deja en el 80 % del mes, el 24 de 30, el mismo punto desde el que lo dice el pie del panel (ASSISTANT-F25), erplora.com le manda un correo a la dirección de su cuenta y en su idioma: «Te quedan 6 de 30 mensajes con el asistente este mes.», cuándo vuelven («Se renuevan el 1 de diciembre.») y un enlace al panel.
2. Al gastar el último, el 30 de 30, le manda otro: «Has usado los 30 mensajes con el asistente de este mes.», cuándo vuelven, «Cada negocio tiene su propio asistente, con sus propios mensajes: abre el negocio para seguir preguntando allí.» y el enlace al panel. Ninguno ofrece subir de plan ni comprar mensajes, porque no existen (ASSISTANT-F26).
3. Cada correo sale una sola vez por cuenta y mes, aunque dos turnos a la vez lleguen al mismo punto. Un mensaje devuelto (ASSISTANT-F26, paso 3) no anula el aviso ya mandado ni hace que se repita al volver a llegar. Con el cupo del mes siguiente pueden volver a salir.
Entra: el mensaje tomado de la cuenta (ASSISTANT-F26), y el correo y el idioma de la persona.
Sale: el correo, y la marca de que ya salió en el mes de la cuenta (`assistant.usage.warned`, con la cuenta y las cifras).
Si falla: un correo que no sale no frena el turno: queda en el registro y se vuelve a intentar con el siguiente mensaje que la persona escriba ese mes, con las cifras de ese momento, también si ya no le queda ninguno; con el cupo gastado solo sale el de «Has usado», nunca el de «Te quedan». El cupo de un negocio (ASSISTANT-F18) y el de una demo no mandan este correo. No se puede apagar en Preferencias: son dos correos al mes como mucho y sin publicidad (ver ACCOUNTS-F23).
Implicados: ASSISTANT-F25, ASSISTANT-F26, ACCOUNTS-F23

## Para quien lo mantiene

- Anatomía, datos y operaciones: `assistant/README.md`.
- La clave de un proveedor solo está en el entorno (`config/settings/assistant.py`): `AIProvider.key_variable` nombra
  una de `models.KEY_VARIABLES` (las cinco de las claves de IA; el admin solo ofrece esas y `AIProvider.api_key` no
  lee ninguna otra variable aunque una fila la nombre) y `AIProvider.api_key` la lee en cada llamada. Ninguna tabla
  guarda una clave (`test_models.py`), y la suite corre sin ninguna clave del entorno (`config/settings_pytest.py`).
- «Elegir modelos del proveedor» es una vista asíncrona del admin (`AIProviderAdmin.models_view`): la llamada al
  proveedor no ocupa el hilo que usan las demás peticiones; lee la conexión con `assistant.provider.connection`
  (`view_aiprovider`) y guarda con `assistant.model.select` (`add_aimodel` y `delete_aimodel`).
- La política es una sola fila (`AIRoutingPolicy.solo`), leída con `assistant.policy.show` (`view_airoutingpolicy`)
  y cambiada con `assistant.policy.update` (`change_airoutingpolicy`): un modelo y su reserva, como las pasarelas
  del mercado.
- El turno: `assistant.route.resolve` (`queries/routing_policy.py`; la plataforma con `platform_context`, el
  personal con `change_airoutingpolicy` y un modelo) da los modelos en orden con su clave, leídos en cada turno (sin caché ni
  señales que la limpien); `assistant.routing.stream` los prueba
  en orden y solo pasa a la reserva si el fallo llega antes del primer texto o herramienta (eventos `model` y
  `fallback`).
- Auditoría: `assistant/auditlog.py` registra proveedores (con su `key_variable`), modelos y política con
  `accounts.auditlog.audit` (sin `updated_at`), el mismo registro que el resto de erplora.com. La prueba de un modelo es una entrada `ACCESS` del modelo, escrita por
  `assistant.model.try`.
- `rotate_encryption_keys [--dry-run]` corre `assistant.encryption.rotate` (solo la plataforma) sobre toda columna de
  `ROTATED_FIELD_CLASSES` (`services.encryption.encrypted_columns`, derivada de los modelos: hoy el token y el PIN de
  WhatsApp): rota cada token tal cual (`crypto.rotate`, por `UPDATE` sin pasar por `save`) y nunca
  escribe uno ilegible. Un test falla si aparece un campo cifrado que la rotación no conoce. Los documentos fiscales usan su propia clave (`FISCAL_DOCUMENTS_KEY`) y no entran aquí.
- Clientes (`assistant/providers/`): `httpx` contra cada API (sin SDK ni LiteLLM), un cliente HTTP por llamada; el de
  Anthropic marca la caché del proveedor con `cache_control` tras la última herramienta, en las instrucciones (un bloque
  de `system`) y en la petición entera (la caché automática, que avanza hasta el último mensaje), y su uso suma a
  `input_tokens` lo que la caché leyó (`cache_read_input_tokens`) y escribió (`cache_creation_input_tokens`), que da
  aparte (`test_prompt_cache.py`: la segunda llamada de una petición empieza byte a byte como la primera);
  todos terminan con un solo `finish` y un fallo es un `error` con `retriable`, nunca una excepción. Se prueban contra
  `assistant/tests/fake_provider.py` (servidor HTTP en `127.0.0.1` que habla el formato de cada proveedor).
- Trampas cubiertas por tests: una clave guardada en una tabla (`test_models.py`), una clave de verdad del entorno de
  quien corre la suite (`config/tests/test_settings.py`) y el nombre de la app sin traducir en el admin (`test_apps.py`).

- El turno pide su ruta con `assistant.route.resolve` como la plataforma (`services.platform_actor.platform_context()`)
  y la recorre con `assistant.routing.stream`; el coste sale de `usage_cost.cost` con los precios del modelo que
  contestó (los de su caché, si los tiene; si no, el de entrada). La migración `0012_prompt_cache` puso a Claude Haiku 5.5
  de Anthropic los precios de su caché (leer 0,01 y escribir 0,125 USD por millón). No hay siembra de proveedores: los da el admin. La migración `0010_haiku_answers` puso, donde ya contestaba un
  modelo, Claude Haiku 5.5 a contestar con Qwen 3.7 Plus de reserva; en una base de datos nueva no crea nada. La migración
  `0013_tool_choice` marcó qué modelos admiten una herramienta obligada (`AIModel.supports_tool_choice`): los que llaman
  a herramientas, menos Qwen 3.7 Plus, que razona por defecto y entonces su API la rechaza.

### Las puertas del Hub (`assistant/internal.py`, ASSISTANT-F11…F23, F28)

Todas `POST`, firmadas como todo `/internal` (`accounts.signing`: v1 sobre el cuerpo o v2 sobre método, ruta y
cuerpo; ±`INTERNAL_SIGNATURE_MAX_AGE_SECONDS`; el secreto actual o el previo), sin CSRF, asíncronas (un turno que
espera a su modelo no ocupa un hilo). Cada cuerpo nombra el negocio en `hub`: su `slug`, su id (la grafía del UUID) o
la dirección `demo-…` de una demo (`assistant.caller.resolve`). Antes de su respuesta, cada puerta contesta, por
orden: 405 `method_not_allowed`, 413 `payload_too_large` (por `Content-Length` antes de leer, o por lo leído), 401
`unauthorized`, 422 `invalid_payload` (con `fields`), 404 `hub_unknown`, 403 `hub_inactive` (solo `ACTIVE` y
`PAST_DUE` pasan) y 429 `rate_limited` (con `Retry-After`; el freno se gasta solo tras la firma y el negocio). Un rechazo es `{"error": {"code", "message", …}}`; el `message` es inglés y orientativo: el Hub enseña su
propio texto por `code`.

| Puerta | Cuerpo | Respuesta | Freno (ajuste) |
|---|---|---|---|
| `/internal/assistant/chat/stream` | `hub`, `messages` (1–1000), `instructions`, `tools` (≤256, formato de OpenAI), `continuation` | `text/event-stream` (abajo) | `ASSISTANT_TURN_RATELIMIT` 600/h |
| `/internal/assistant/chat` | igual | `{output, usage, continuation, quota}`; fallo del proveedor: 502 con `code`, `retriable` y `quota` | el mismo |
| `/internal/assistant/usage` | `hub` | `{used, limit, resets_at, demo}` (`resets_at` UTC; `null` en una demo) | el mismo |
| `/internal/assistant/embeddings` | `hub`, `texts` (1–256, ninguno vacío) | `{embeddings, model}` en el orden de `texts`; ningún Hub la llama hoy (no guarda índice) | `ASSISTANT_EMBED_RATELIMIT` 600/h |
| `/internal/assistant/docs/search` | `hub`, `query` (1–500, no en blanco), `language` (`en` \| `es`), `limit` (≥1, recortado a 12; 8 por defecto) | `{results: [{source, path, heading, text, score, lang}]}` (vacío con el índice vacío); 409 `assistant.provider_not_configured`, 503 `assistant.provider_unavailable` | `ASSISTANT_DOCS_RATELIMIT` 600/h |
| `/internal/speech/transcribe` | `hub`, `audio` (base64, ≤2 MB), `mime_type`, `language` | `{text, language}` | `ASSISTANT_TRANSCRIBE_RATELIMIT` 120/h |
| `/internal/speech/synthesize` | `hub`, `text`, `language` (`es` \| `en`), `voice` (opcional) | 503 `assistant.speech_unavailable`, sin motor que lea (`media.SPEECH_ENGINE`); con motor, `audio/mpeg` (≤4096 caracteres leídos) y 502 si falla; 422 con un idioma fuera de `es`/`en` o un texto vacío | `ASSISTANT_SYNTHESIZE_RATELIMIT` 120/h |
| `/internal/assistant/report` | `hub`, `message_id`, `reason` (`incorrect`, `harmful`, `instructions`, `other`), `comment`, `question`, `answer`, `web` (opcional: `true`, `false` o sin él; con `true`, o sin él y la búsqueda encendida, el correo no lleva la respuesta) | 202 `{sent, duplicate}`; 503 `assistant.report_not_sent` | `ASSISTANT_REPORT_RATELIMIT` 60/h |

- **Frames del turno en directo** (`data: <json>`): `text_delta {text}`, `function_call {name, call_id, arguments}`
  (una herramienta del Hub), `web` (una vez, en cuanto una búsqueda trae páginas, aunque el turno falle después: el
  llamante lo guarda con la respuesta y lo devuelve en su denuncia; el panel lo cierra en `done.web`), `sources {sources}` (las direcciones web que consultó una herramienta de
  erplora.com, en cuanto responde; una que falla no lo manda; el Hub y el panel las juntan en `done.sources`, contra
  las que el chat comprueba las direcciones de la respuesta), `response
  {output, usage, continuation}` (si no falló), `error {code, message, retriable}` (fallo del proveedor tras
  empezar), `usage {used, limit, resets_at, demo}` y `[DONE]`. Lo que se
  decide antes del modelo es un estado HTTP sin stream: 413/422, 503 `assistant.no_model` o
  `assistant.provider_not_configured` y 429 `assistant.quota_exceeded` (`upgrade_required`, `used`, `limit`,
  `resets_at`, `demo`).
- **Continuación**: con herramientas del Hub, el turno acaba con `continuation` (firmado con `CONTINUATION_SALT`,
  15 min, un solo uso por la caché, atado al negocio y a los `call_id`). El Hub vuelve a mandar la conversación con
  los resultados y ese token: no toma mensaje. Sin token (o caducado, usado, de otro negocio o de otras llamadas),
  la vuelta cuenta, así que el último mensaje del mes no deja seguir gratis.
- **El cupo lo cuenta erplora.com** (`assistant.message.claim`: bloquea las filas del mes de todos los modelos y hace
  un `UPDATE … WHERE messages < limit - los mensajes de los otros modelos` en la fila del modelo al que se pregunta,
  sin crearla si el mensaje no cabe; `assistant.message.release` si el turno no contestó nada, al mes y al modelo en
  que se tomó; `assistant.usage.record` para tokens, huellas, dictados, caracteres y coste, en la fila del modelo que
  los gastó: el que contestó cada vuelta del turno, `text-embedding-3-small` las huellas y `whisper-1` los dictados),
  en `AssistantUsage` (una fila por negocio, mes y modelo; una demo, una por modelo en su vida, y las de más de un día
  se olvidan al nacer otra). La migración `0011_usage_per_model` deja las filas de antes con el modelo vacío y, al
  volver atrás, junta las de cada mes en una sumando sus cifras. El límite es `Plan.assistant_messages_per_month` del
  plan efectivo (`hubs.queries.plan_catalog.effective_plan`); una demo, `ASSISTANT_DEMO_MESSAGES` (10); el negocio
  propio de ERPlora, que no tiene plan, `ASSISTANT_PLATFORM_MESSAGES` (5000): `assistant.caller.resolve` lo marca con
  `Caller.is_platform`, y su 429 `assistant.quota_exceeded` lleva `upgrade_required: false`. El Hub no cuenta: enseña
  lo que dicen `usage` y el frame `usage` (aviso al 80 % y bloqueo al 100 % con esas cifras).
- **Herramientas de erplora.com** (`assistant/server_tools.py`): `current_datetime`, `currency_rate` y `web_search`;
  como mucho `MAX_ROUNDS` (5) llamadas al modelo por turno. Ganan a una herramienta del Hub con el mismo nombre.
  `currency_rate` llama a Frankfurter (`ASSISTANT_RATES_URL`; gratis, sin clave, tipos de referencia del BCE: solo salen
  los códigos). `web_search` llama a Brave Search (`GET` a `ASSISTANT_SEARCH_URL`, con `BRAVE_SEARCH_API_KEY` en
  `X-Subscription-Token`): español en España (`search_lang=es`,
  `country=ES`) y lo demás en inglés en todo el mundo (`en`, `ALL`), con el idioma que dice el modelo, porque ninguna puerta
  del turno lo trae. Brave contesta 422 a una clave que no conoce, así que su 422 es un ERROR en el registro; por eso la
  consulta no pasa de sus 75 palabras. Sin clave no se ofrece y el servidor arranca igual. Producción y `pre` la leen del
  secreto de su tarea `saas`. Una consulta sale tal como la
  escribe el modelo, con la regla de llevar solo lo que se busca: el aviso de privacidad de Brave deja las consultas fuera
  de su DPA, y una regla al modelo no es una garantía; por eso la política de privacidad lo nombra como destinatario
  aparte, fuera de los encargados del art. 28 (§5) y de las cláusulas contractuales tipo (§6), `public/tests/test_legal_privacy_assistant.py`. No se guarda ni se registra. Sus términos no dejan guardar sus
  resultados, ni en parte, más allá de lo transitorio (§3(b)(i)): el resultado vive en la memoria del turno, solo lo ve el
  modelo, y por eso no hay caché. Tope por llamante en la caché: `ASSISTANT_WEB_SEARCH_RATELIMIT` (20/d) y
  `ASSISTANT_CURRENCY_RATE_RATELIMIT` (60/h), con un solo presupuesto para todas las demos (`continuation.tool_budget`); cinco
  resultados de hasta 1.000 caracteres. La puerta que contesta de una vez dice `answer_kept=True` (`turn.start`, donde
  cada puerta tiene que decirlo): el Hub guarda esa respuesta (FLOW-F39) y una herramienta con `may_be_kept=False`, hoy
  `web_search`, ni se ofrece, ni sale en las reglas, ni corre si el modelo la pide (`web_search.not_here`). El corte es por
  puerta, no por un campo que mande el llamante, y el Hub solo llama a esa puerta desde `apps/flow/gateway.py`.
  `turn.prepare` añade `server_tools.rules()` a las instrucciones del llamante, que
  rechazan lo que no sea su tema: solo la pasarela sabe qué se ofrece, y así ni el Hub ni el panel cambian. `turn.run`
  escribe la fuente con `source_line` si el modelo no la nombró, en texto: el Markdown del chat quita la dirección de un
  enlace a otro sitio, y es a propósito. Los avisos de la burbuja no ven estos resultados, solo las direcciones que consultaron (`sources`); las reglas
  piden además no escribir una dirección web que ninguna herramienta haya devuelto en el turno.
- **Adjuntos** (`assistant/attachments.py`): `image_url` con `data:` de imagen, `input_file` con `filename`,
  `mime_type` y `data`; `MAX_ATTACHMENT_BYTES` (12 MB de base64) por adjunto, `MAX_ATTACHMENTS` (20) por
  conversación, `MAX_EXTRACTED_CHARS` por documento, zip comprobado antes de abrirlo; nada a disco (un test lo vigila
  con un audit hook de Python, `test_attachments.py`). Tampoco el cuerpo de la petición: Django lo pasaría a un
  temporal en disco por encima de `FILE_UPLOAD_MAX_MEMORY_SIZE` (2,5 MB) antes de la vista; `config/asgi.py`
  (`BodiesInMemory`) guarda en memoria el de `/internal/assistant/*` y `/internal/speech/*` hasta `TURN_BODY_BYTES` y
  descarta lo que pase (la puerta contesta 413), `test_body_in_memory.py`.
- **La documentación** (`docs_search`, ASSISTANT-F28): calcula la huella de la pregunta con
  `queries.docs.prepare_questions` (fuera de toda transacción, en la caché un día) y corre la misma operación que el
  panel, `assistant.docs.search`, como la plataforma (`platform_context()`) en el `language` del cuerpo: una sola búsqueda
  para los dos asistentes y un solo índice (`DocChunk`). No toma mensaje ni apunta tokens (una pregunta son unas
  decenas). En el Hub es la herramienta `base__docs__search` (`base.docs.search`, ERPlora/hub).
- **Huellas y voz** (`assistant/media.py`): el proveedor de servicios es el `AIProvider` de slug
  `ASSISTANT_SERVICE_PROVIDER` («openai»), de API OpenAI, activado y con clave (`assistant.service.connection`);
  `queries.provider_keys.services_provider_state` dice por qué no se puede usar, y la lista de proveedores del admin lo
  avisa (`admin/providers.py`, `test_admin_services_provider.py`); modelos fijos `text-embedding-3-small` y `whisper-1`. La lectura en voz alta no tiene motor: `media.SPEECH_ENGINE` es `None`.
  Un motor que entre ocupa ese sitio:
  `(texto, idioma, voz)` a un mp3, con la voz vacía para la suya del idioma, y `MediaFailed` si falla.
- **Privacidad**: ni la conversación, ni los adjuntos, ni el audio, ni el texto leído van a la BD, a un log o al
  auditlog; del fallo de un proveedor el log solo lleva el estado (`test_privacy.py`). La línea de cada llamada al modelo
  (`assistant/call_log.py`) solo lleva cifras y nombra el modelo por su id de erplora.com, porque el formateador del log
  tapa un nombre largo con fecha como si fuera una credencial (`test_call_log.py`). Ninguna variable `key`,
  `token` ni `api_key` en una llamada al logger (`test_guardrails.py`).
- **Ajustes nuevos** (`config/settings/assistant.py`, con valor seguro por defecto): `ASSISTANT_*_RATELIMIT`,
  `ASSISTANT_DEMO_MESSAGES`, `ASSISTANT_PLATFORM_MESSAGES` y `ASSISTANT_SERVICE_PROVIDER`.
- **Tests** (todos contra `assistant/tests/fake_provider.py`, nunca un proveedor real): `test_internal_caller.py`
  (F11), `test_turn.py` (F12, F13, F15), `test_automation_step.py` (F13: el paso de una automatización, que no busca en la web), `test_server_tools.py` (F14), `test_ratelimit.py` (F16),
  `test_privacy.py` (F17), `test_quota.py` y `test_platform_business.py` (F18), `test_attachments.py` (F19), `test_embeddings.py` (F20),
  `test_speech.py` (F21, F22), `test_report.py` (F23), `test_admin_usage.py` (F24) y `test_internal_docs.py` (F28); `assistant/tests/doors.py`
  firma como el Hub, lee los frames y cuelga a medias (`hang_up`). e2e de las puertas y del admin:
  `tests/e2e/panel/assistant-gateway.spec.ts`. El dictado del panel: `base/tests/test_assistant_transcribe.py` y
  `tests/e2e/panel/assistant-dictation.spec.ts` (`-denied`: el micrófono que el navegador deniega).
- Trampas cubiertas por tests: el freno no se gasta antes de comprobar la firma (`test_internal_caller.py`,
  `test_speech.py`), el nombre del fichero no llega al log (`test_attachments.py`) y la demo tiene tope (`test_quota.py`).

### El asistente del panel (`base/assistant.py`, ASSISTANT-F25, F26)

- **Rutas** (`base/api.py`, con sesión; las mismas que el Hub): `POST /api/assistant/turn` (`base.assistant.turn`,
  `text/event-stream`; cuerpo hasta `TURN_BODY_BYTES` con `base/request_body.py` y en memoria por
  `config.asgi.IN_MEMORY_PATHS`), `GET /api/assistant/usage` (`base.assistant.usage`) y `POST /api/assistant/report`
  (`base.assistant.report`: el freno `ASSISTANT_REPORT_RATELIMIT` de la puerta `report` del Hub, por cuenta, 429
  `rate_limited` sin correo; 503 `base.assistant_report_not_sent`) y `POST /api/assistant/transcribe`
  (`base.assistant.transcribe`; cuerpo hasta `TRANSCRIBE_BODY_BYTES`, también en memoria) y `POST /api/assistant/speak`
  (`base.assistant.speak`, `audio/mpeg`). Permiso `assistant.ask` del rol `account` en las cinco (sin él, 403).
- **Herramientas**: toda operación del SaaS declara `ai=` (`live.E017`): `AI(description=…, risk=…)` o `INTERNAL` con
  su motivo en un comentario. `catalog(ctx)` = las `AI` que la cuenta puede usar, en todas las apps (son de
  plataforma); en la superficie de la cuenta (`base.surface`) sin las de la pantalla Tienda (`navigation.WEB_ONLY`).
  `relevant` con `ALWAYS = ("hubs.business.list", "assistant.docs.search")` y las palabras de las pantallas del menú, en
  `PLACES` (19) puestos y con la búsqueda `base.assistant.find_tools` la última (`live.assistant.offered`, la del Hub): lo
  que el modelo buscó desde el penúltimo mensaje de la persona va justo detrás de `ALWAYS`; la búsqueda no es una
  herramienta del catálogo (`is_tool`) y la ejecuta el turno como una más. La tarjeta
  (`PanelWords`) nombra el negocio por `hubs.business.list` de la cuenta y la pantalla del panel; sus datos salen por
  `AssistantFieldOut` con todas las marcas de `live.assistant.field` (`titled`, `signed`, `named`, `choice`,
  `money`), así que una lista que el servidor dijo elemento a elemento llega con `named` y la tarjeta de `@erplora/ui`
  dice sus elementos (hoy ninguna escritura del panel manda una lista; guarda: `TestTheCardOfAList`), y un valor de una
  lista cerrada llega con `choice` y la tarjeta lo dice con el nombre de su dato, también el primero (guardas:
  `base/tests/test_assistant_card_choices.py` y `tests/e2e/panel/assistant-card-choice.spec.ts`). `billing.plan.change`
  es `INTERNAL` a propósito: cobra en el acto, así que se hace en la Tienda (BILLING-F11), cuyo diálogo pide
  al servidor el `proration_date` reciente y enseña antes lo que se cobra. El modelo dice en qué pantalla se hace y la
  enlaza (`instructions`); guarda: `test_the_account_gets_the_saas_tools_and_none_of_what_is_internal`.
- **La pasarela en proceso**: `turn_frames` → `assistant.turn.spend` (cubo `turn` por `user:<id>`) → `turn.start`
  (cupo) → `turn.frames` → `settle`; un `turn.Refused` es el primer marco `error` (`assistant.quota_exceeded` con
  `used/limit/resets_at/demo`, `assistant.rate_limited` + `retry_after`, `assistant.too_large`,
  `assistant.unavailable`), como `_refusal` del Hub. Las puertas del Hub (`internal.py`) usan las mismas piezas.
- **El dictado** (F21): la operación (`database=False`) es la puerta: sesión, permiso, cubo `transcribe` por `user:<id>`
  (`ASSISTANT_TRANSCRIBE_RATELIMIT`, 429 `rate_limited`) e idioma (el pedido o el de la cuenta). La ruta espera después
  al proveedor, sin transacción abierta, con `assistant.internal.dictation`, la misma pieza que la puerta `transcribe`
  del Hub, y lo anota en la fila del mes de la cuenta (`transcriptions`), sin tocar sus mensajes. `dictation_refusal` da
  los códigos de la operación del Hub: 413 `base.assistant_audio_too_long`, 422, 503
  `assistant.provider_not_configured` y 503 `base.assistant_transcribe_failed`, que no nombra al proveedor.
- **La lectura en voz alta** (F22): como el dictado, la operación (`database=False`) es la puerta: sesión, permiso, cubo
  `synthesize` por `user:<id>` (`ASSISTANT_SYNTHESIZE_RATELIMIT`, 429 `rate_limited`) e idioma (el pedido o el de la
  cuenta; inglés si el suyo no tiene voces); el texto y el idioma los valida `assistant.schemas.SpeechIn` antes
  de gastar el cubo. La ruta espera después al motor con `assistant.internal.speech`, la misma pieza que la puerta
  `synthesize` del Hub, y anota los caracteres en la fila del mes de la cuenta (`speech_characters`). `speech_refusal`
  da 503 `assistant.speech_unavailable` sin motor y 503 `base.assistant_speech_failed`, que no nombra al
  proveedor. El frontend del panel la pide con `speak` de `assistant/frontend/options.ts` (`fetchFile` del SDK con
  POST, sesión y CSRF: el mp3 o el `ApiError` del sobre, y entonces lee el dispositivo); la CSP del panel deja
  reproducir su `blob:` (`media-src`). Ese `speak` solo se le da al chat (`panelAssistant`) cuando `spa-config`
  trae `assistantSpeech: true` (`base/spa.py`: `media.SPEECH_ENGINE` no es `None`); sin él, como está hoy, `@erplora/ui` no
  pinta la elección de voz y lee con el dispositivo sin pedir la ruta. Los ids de voz no están en `@erplora/ui`: un
  anfitrión con voces se las da con `AssistantConfig.voices`, y sin ellas `speak` se pide con la voz vacía. e2e:
  `tests/e2e/panel/assistant-voice.spec.ts` (sin voz: sin elección ni petición; con la marca encendida en el borde del
  navegador: la petición, su 503 y la lectura del dispositivo).
- **Cupo por cuenta**: `Caller(user_id=…)`, una fila `AssistantUsage(user, month, model)` (check «negocio, demo o
  cuenta», única por cuenta, mes y modelo; migración `0003_account_usage`, que al volver atrás borra las filas de cuentas),
  `ASSISTANT_ACCOUNT_MESSAGES` (30).
- **El aviso por correo de los mensajes** (ASSISTANT-F29): `assistant/emails.py` (`send_messages_near` y
  `send_messages_spent`, con `branded_message`; un correo que no sale se registra como `assistant.mail.not_sent` y
  devuelve `False`, nunca lanza). Las marcas son dos columnas nulas de las filas de la cuenta, `near_warned_at` y
  `spent_warned_at` (migración `0006_account_quota_mails`, que al volver atrás solo las quita); la de cualquiera de sus
  filas del mes vale para todos sus modelos. `message_claim`, solo con `data.caller.user_id` y también cuando `claimed`
  es falso (para que el reintento alcance al último), llama a `_warn_the_account`: `_warning_due` da `spent` con el
  cupo gastado y `near` desde `NEAR_FROM` (4/5, el `NOTE_FROM` de `usageNote` de `@erplora/ui`), y si ninguna fila del
  mes tiene la marca la pone en la del modelo (las filas siguen bloqueadas por la reserva: dos turnos a la vez, uno la
  coge), escribe `assistant.usage.warned` en la misma transacción y manda el correo con
  `transaction.on_commit(partial(_mail_the_warning, …), robust=True)`, que suelta su propia marca si no sale. El e2e
  fija `ASSISTANT_ACCOUNT_MESSAGES=2`: ahí solo sale el del 100 %, a la carpeta de correos del e2e, y
  `assistant-panel.spec.ts` comprueba que sale una sola vez y en el idioma de la cuenta.
- **El chat** (`assistant/frontend/`): el del Hub, de `@erplora/ui/components` (`AssistantPanel`, `AssistantButton`,
  `AssistantEmpty`), configurado en `options.ts` (`SAAS_ASSISTANT`: turno en `/api/assistant/turn`, sin `?surface=`,
  que el servidor lee de la sesión; cupo, denuncia y dictado por `base.assistant.usage|report|transcribe`; `canUse` =
  `assistant.ask`; nadie sube de plan). `frontend/main.ts` lo monta con `chrome: { topbar: AssistantTopbar, background:
  AssistantBackground }`, bajo demanda, y lo olvida al cerrar sesión. Sus palabras van en el catálogo de la entrada
  (`saas.assistant.*` de `frontend/locale`, porque `assistant` es el espacio del chat compartido): el verbo de cada
  escritura `AI` (`card.operations`, una por escritura: `base/tests/test_assistant_panel_words.py`), el de cada acción
  (`card.actions`), las cuatro pantallas, el vacío y sus atajos; la frase bajo el cupo agotado, donde nadie sube de
  plan, es `spentNoteKey: 'saas.assistant.errors.quotaSpentAccount'` de `SAAS_ASSISTANT` (opción del paquete),
  y las palabras del chat (`assistant.*`) van tal cual.
- **Tests**: `base/tests/test_assistant_turn.py`, `base/tests/test_api_assistant.py`,
  `assistant/tests/test_account_quota.py`, `test_emails.py` (ASSISTANT-F29, también por la ruta del panel y con dos
  turnos a la vez), `test_admin_usage.py` (la cuenta en el admin) y `test_privacy.py` (la ruta
  del panel no guarda la conversación); Vitest de `assistant/frontend/` y `frontend/main.assistant.test.ts`; e2e
  `tests/e2e/panel/assistant-panel.spec.ts` (proveedor `tests/e2e/assistant-provider.ts`, siembra
  `assistant_seed.py panel`, `ASSISTANT_ACCOUNT_MESSAGES=2` en `panel/project.ts`).
- **QA**: capa 1, `base/tests/test_assistant_asks.py` (cada frase de `asks` llega a su herramienta, sin modelo ni red);
  capa 2, con el modelo de verdad (`QA_REAL_PROVIDER=1`) y frases que no están en `asks`:
  `tests/e2e/panel/assistant-probes.spec.ts` (sondas en `tests/e2e/qa/probes/`) y la batería
  `tests/e2e/panel/assistant-battery.spec.ts`. Receta en `tests/e2e/README.md`, «Sondas del asistente (capa 2)»; el
  catálogo que leen sale de `manage.py export_assistant_catalog`.

### La documentación del asistente del panel (`assistant/knowledge.py`, ASSISTANT-F27)

- **Índice**: `assistant.DocChunk` en la BD de control (`id` UUIDv7, `source` `help` | `app_doc` | `workbook` |
  `plans`, `path`, `lang`, `heading`, `text`, `content_hash` único, `embedding` `vector(1536)`, `indexed_at`), con
  búsqueda exacta, sin índice aproximado: un `HnswIndex` filtra el idioma después de sus 40 filas más cercanas y pierde
  fragmentos, también con todas las filas vivas (`TestTheIndexLosesNothing`). Unos 3000 fragmentos se leen en 5 ms. La extensión `vector` (pgvector) no es de confianza en
  Aurora (solo `rds_superuser`): la crea antes, como usuario maestro, el arranque de plataforma del Hub
  (`bootstrap_databases`) en `saas` y `pre_saas`; la migración `0004_doc_chunks`
  (`CREATE EXTENSION IF NOT EXISTS vector`) la encuentra antes de mirar permisos, así que solo la crea en local y en
  CI (imagen `pgvector/pgvector`, `.github/workflows/test.yml`); al volver atrás borra la tabla y su índice y deja la
  extensión (en Aurora es del usuario maestro: `saas_migrator` no podría borrarla). `django.contrib.postgres` instalado por el índice.
- **Fragmentos** (`knowledge.chunk_markdown`): corte por `##` y `###` (las preguntas de la FAQ son `###`), títulos
  en ruta («Preguntas frecuentes > Acceso > ¿Por qué…?»), ventana de 220 palabras con solape de 50, comentarios HTML
  fuera; la huella se calcula sobre títulos + texto, hasta 6000 caracteres. `content_hash` = sha256 de fuente, ruta,
  idioma, títulos y texto (`models.content_hash`): el mismo texto en otro sitio es otro fragmento.
- **Fuentes** (`knowledge.SOURCES`): `docs/<lang>/help/*.md`; `apps.doc.list` (el markdown de cada app que la tienda
  lista, por idioma; lo escribe el Hub con cada versión); la parte de usuario de `accounts|hubs|billing|apps|public`
  `/WORKBOOK.md` (hasta «## Para quien lo mantiene»; sin ese título falla, `WorkbookWithoutCut`) y `WORKBOOK.en.md`;
  y `plans`, un documento por idioma desde `hubs.plan.list` (precio al mes y al año sin IVA, personas, dispositivos,
  apps a la vez, mensajes del asistente y de WhatsApp, si es solo de mejora y lo que incluye).
- **`index_docs [--full] [--dry-run]`**: por fuente, `assistant.docs.list` (los hashes que ya tiene), embebe solo los
  nuevos (`--full`: todos) en lotes de 64 con `media.embed` y el proveedor de servicios
  (`ASSISTANT_SERVICE_PROVIDER`), y escribe cada lote con `assistant.docs.index` (una transacción por lote; el último
  lleva `keep`, lo que la fuente guarda, y borra lo demás: una pasada que falla a medias deja un documento cambiado
  con sus fragmentos viejos, buscable). Lote a lote porque escribir una fuente de una vez llegó a
  688 MB en local con las 26 apps del Hub (saas-cron tiene 512 MB); así, 266 MB. Una línea por fuente en el log y en
  pantalla: `assistant.index_docs source=… chunks=… embedded=… deleted=… tokens=… cost_usd=…`; sin fila de
  `AssistantUsage` (gasto de la plataforma). Sin proveedor sale con código 2 sin escribir nada; si el proveedor falla
  sale con error, lo ya escrito se queda y no se borra nada (la siguiente pasada hace el resto). Advisory lock
  `hashtext('erplora.saas.index_docs')` (`hubs.services.exclusive_runs.run_exclusively`). Evento `assistant.docs.indexed` por lote.
  Medido en local (2026-10-31): 68 fragmentos de ayuda, 2162 de las apps del Hub, 685 de los WORKBOOK y 14 de planes;
  un indexado completo ≈ 680 000 tokens ≈ 0,014 $; una pasada sin cambios, 0 llamadas.
- **Programación**: `index-docs-daily` de `platform_schedule_specs` en ERPlora/aws, diario a las 06:50 UTC en
  `saas-cron`. Para adelantarla, se lanza a mano como tarea suelta de `saas-cron` (`saas/README.md`, «Operación»).
- **Donde no se vende** (`base.surface.sells_nothing`): `base.assistant.nothing_sold_here` abre
  las instrucciones del turno con la regla y las dos frases de las pantallas (en el catálogo de Django, y un test las
  compara con `hubs` y `billing` de `frontend/locale`); el catálogo no ofrece lo de la tienda, tampoco `hubs.plan.list`;
  y `assistant.docs.search` no lee `queries.SELLING_WORKBOOKS` ni los planes. La redacción la pone el modelo: se mide con
  las sondas `*-app-*` de `tests/e2e/qa/probes/` (capa 2). Va la primera y dice «tu respuesta entera es esta frase» porque
  medido con el modelo de verdad, detrás de las demás reglas o como consejo, a veces mandaba a Facturación.
- **`assistant.docs.search`** (`queries/docs.py`, `kind="query"`, `assistant.ask`, herramienta
  `assistant__docs__search`): nunca llama al proveedor. La huella de la pregunta la calcula antes
  `queries.docs.prepare_questions`, fuera de toda transacción (la ruta del turno, `base.assistant.prepare`, para cada búsqueda que pidió el modelo; una llamada para
  todas, tope de espera de 10 s, nunca falla), y la guarda en la caché de Django un día por el sha256 de la pregunta
  normalizada (espacios y mayúsculas fuera): ninguna conexión espera al proveedor dentro de una transacción. Sin la
  huella en la caché, 409 si no hay proveedor y 503 si no se pudo calcular. Orden por `CosineDistance` en el idioma de la persona (`es` para cualquier español, si no `en`); con menos
  de 3 a distancia < 0,55 se suman los de `en`; `limit` 8 por defecto, recortado a 12. En `base/assistant.py` está en `ALWAYS` (una
  pregunta de «cómo se hace» no comparte palabras con la herramienta y sin eso quedaría fuera de las 40) y su recibo no
  nombra una pantalla del panel sino la ayuda.
- **Tests**: `assistant/tests/test_knowledge.py`, `test_index_docs.py` (con la migración de ida y vuelta y sin índice
  aproximado) y `test_docs_search.py` (también por el turno del panel); `apps/tests/test_queries.py` (`apps.doc.list`).

## Lo que NO hace, a propósito

- No enseña nunca una clave guardada, ni a un superusuario: se vuelve a escribir.
- No tiene pantalla en el Hub: el chat de cada negocio es la app del Hub. En el panel de erplora.com su única pantalla
  es el chat de la cuenta (ASSISTANT-F25), el mismo componente que el del Hub.
- No guarda aparte una copia de la clave de cifrado: la guarda el
  gestor de secretos de la nube, con sus versiones y su plazo de recuperación, y una credencial perdida se vuelve a
  escribir.
- No guarda la conversación, ni un historial de chats: la conversación es del navegador de la persona, en el Hub o
  en el panel.
- No habla por WebSocket: el turno en directo va por HTTP (sin channels), y el de una vez, en una respuesta.
- No tiene «niveles» del asistente con su cupo, su precio y su modelo:
  el cupo es el del plan, que se edita en «Planes», y el modelo que contesta es uno para todos, con su reserva.
- No vende paquetes de mensajes sueltos: más mensajes es subir de plan.
- No usa dos modelos por turno (uno que razona y otro que ejecuta): uno contesta y el otro es su reserva.
- No cambia de plan desde el chat: cobra en el acto, y lo que se cobra se ve y se confirma en la Tienda (BILLING-F11);
  el asistente lo dice y enlaza la Tienda.
- No cobra ni factura en otra moneda: el tipo de cambio solo informa.
- Una automatización no busca en la web: lo que contesta se guarda y los términos de Brave no lo dejan (ASSISTANT-F13).
