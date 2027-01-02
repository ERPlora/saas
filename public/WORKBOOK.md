# Workbook — Web pública (public)
Prefijo: PUBLIC
Alcance MVP: fase 1 (la web pública de erplora.com: lo que lee quien todavía no tiene cuenta y la puerta hacia el alta)
Estado de la app: completa (2026-11-01)

> Manual de uso y especificación de la app `public` del SaaS (erplora.com). Cuenta lo que ve una persona que llega a
> erplora.com sin cuenta: qué es ERPlora, cuánto cuesta, para qué negocios sirve, cómo protege los datos, en qué
> países cumple con la facturación, cómo se empieza y cómo se prueba una demo sin cuenta. Esta parte del manual no se
> publica en la tienda: es la referencia del equipo y de la QA.

## Para qué sirve y para quién

La web pública es el escaparate de ERPlora y la puerta del alta. Explica el producto con datos vivos (los planes y
sus precios salen de los mismos planes que se cobran; las apps, del catálogo publicado) y lleva a la
pantalla de crear la cuenta.

- Todo lo que promete lo hace hoy el producto: si algo no existe, la web no lo nombra.
- El precio que enseña es el que se cobra, sin IVA, con la nota de impuestos al lado.
- Se lee en inglés o en español; el idioma se elige solo (navegador) o desde el pie de cualquier página.

Quién la usa:

- **Cualquier visitante**, sin cuenta: lee, compara, cambia de idioma y empieza gratis.
- **Buscadores y asistentes**: leen el mapa del sitio, las reglas de rastreo, el resumen para asistentes y los datos
  estructurados de cada página.
- El **personal de ERPlora** mantiene los planes (y con ellos los precios de la web) desde el admin.

## Referencia adoptada

- **Loyverse, Lightspeed, PHP Point of Sale, Shopify y Square**: una página propia de hardware que nombra los
  modelos concretos, separa las impresoras que funcionan de las que dependen de cada caso y deja claro que el cajón
  va al puerto de la impresora; Loyverse avisa además de que el cajón y la impresora tienen que trabajar al mismo
  voltaje, y Lightspeed pone la impresora de red con la tableta (https://help.loyverse.com/help/supported-printers,
  https://help.loyverse.com/help/supported-cash-drawers, https://help.loyverse.com/help/connect-cash-drawer,
  https://help.loyverse.com/help/how-ethernet-printer,
  https://www.lightspeedhq.com/pos/restaurant/hardware/, https://www.lightspeedhq.com/pos/retail/hardware/,
  https://phppointofsale.com/hardware.php, https://www.shopify.com/pos/hardware,
  https://squareup.com/us/en/hardware).
- **Odoo y Microsoft Dynamics 365 Commerce**: nombran a Epson como la marca preferida de impresoras y dicen
  cuáles funcionan por red sin nada más y cuáles necesitan otro aparato o un ordenador
  (https://www.odoo.com/documentation/19.0/applications/sales/point_of_sale/hardware_network/receipt_printers.html,
  https://learn.microsoft.com/en-us/dynamics365/commerce/retail-peripherals-overview).
- **Odoo, Lightspeed y Qamarero**: cuentan como una ventaja, al principio, que el TPV se abre en cualquier móvil,
  tableta u ordenador desde el navegador, y el hardware se conecta en un solo punto del negocio que comparten los
  demás dispositivos (la caja IoT de Odoo) (https://www.odoo.com/app/point-of-sale-hardware,
  https://www.odoo.com/documentation/master/applications/sales/point_of_sale/hardware_network.html,
  https://www.lightspeedhq.com/pos/, https://qamarero.com/comandero-digital/).
- **Shopify, Square y Lightspeed**: una portada con una sola llamada principal («Empieza gratis») que lleva al alta,
  planes con el precio mensual y el ahorro anual calculado, y la nota de impuestos junto al precio
  (https://www.shopify.com/pricing, https://squareup.com/us/en/pricing).
- **Stripe, Shopify y Square**: el selector de idioma en el pie de todas las páginas, con cada idioma escrito en su
  propia lengua (https://stripe.com, https://www.shopify.com).
- **Odoo y Microsoft Dynamics 365 Business Central**: la lista de países con lo que el producto cumple en cada uno,
  publicada con el producto y no editada a mano
  (https://www.odoo.com/documentation/19.0/applications/finance/fiscal_localizations.html,
  https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/compliance/apptest-countries-and-translations).
- **Lightspeed, Holded, fiskaly y Mollie**: la página de cumplimiento dice el sistema fiscal concreto de cada país y
  lo que queda fuera (VeriFactu frente a TicketBAI en España)
  (https://k-series-support.lightspeedhq.com/hc/en-us/articles/53394509875099-Understanding-Spanish-fiscal-compliance,
  https://www.holded.com/es/programa-contabilidad/cumplimiento-fiscal,
  https://www.fiskaly.com/fiscalisation,
  https://help.mollie.com/hc/en-us/articles/26810769614226-How-do-fiscalisation-regulations-work-with-Mollie-Point-of-Sale).
- **llmstxt.org y schema.org**: el resumen para asistentes y los datos estructurados de organización, aplicación y
  preguntas frecuentes (https://llmstxt.org, https://schema.org/SoftwareApplication).

- **AEPD, ICO y CNIL; GitHub**: las cookies técnicas no piden consentimiento, así que el aviso solo aparece cuando
  la web mide visitas o hace publicidad (https://www.aepd.es/guias/guia-cookies.pdf,
  https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guide-to-pecr/cookies-and-similar-technologies/,
  https://www.cnil.fr/fr/cookies-et-autres-traceurs/regles/cookies-solutions-pour-les-outils-de-mesure-daudience,
  https://github.blog/news-insights/company-news/no-cookie-for-you/).
- **Intercom, HubSpot y Zendesk**: el mensaje del formulario de contacto se responde a quien lo escribió, llega con
  el tema de la página de la que viene y lo escrito no se pierde si algo falla
  (https://www.hubspot.com/products/marketing/forms, https://www.zendesk.com/service/messaging/).
- **Shopify POS, Square POS; Safari View Controller y Custom Tabs**: dentro de una app, un texto legal se abre en un
  visor con solo el texto y una forma de volver, sin el resto de la web
  (https://developer.apple.com/documentation/safariservices/sfsafariviewcontroller,
  https://developer.chrome.com/docs/android/custom-tabs).
- **Shopify App Store y Odoo Apps**: la tienda por secciones con búsqueda, y la ficha de cada app con lo que
  necesita y su documentación (https://apps.shopify.com, https://apps.odoo.com).
- **Google Play y Shopify App Store**: la ficha de una app empieza por su vídeo, que se reproduce al pulsarlo
  (https://support.google.com/googleplay/android-developer/answer/9866151, https://apps.shopify.com).
- **Odoo y Dolibarr**: una demo de verdad, sin cuenta ni tarjeta, que se abre en el navegador, dura un tiempo
  limitado y se borra con todo lo que tenga dentro; quien quiere conservar su trabajo crea su propia cuenta
  (https://demo.odoo.com, https://www.dolibarr.org/onlinedemo).
- **Fresha, SumUp, Clover y Business Central**: ni la portada ni la página de precios nombran otros productos ni dan
  sus precios; Square, Toast, Lightspeed, Shopify y Holded lo hacen, como mucho, en páginas de comparación aparte,
  con fecha y fuente, que aun así caducan (https://www.fresha.com/es/pricing, https://www.sumup.com/es-es/precios/,
  https://www.clover.com/pricing, https://squareup.com/gb/en/compare/square-vs-toast, https://www.shopify.com/compare).

## Antes de empezar

- La web se sirve desde erplora.com; en desarrollo, desde el puerto 8001 del SaaS.
- Los sectores salen de la taxonomía que se siembra en cada despliegue; sin ella, la lista de sectores dice que
  todavía se están configurando.
- La demo la crea el hub: sin el hub en marcha, la pantalla de la demo dice que no está disponible.

## Pantallas

### Portada
El titular «ERP y TPV», con «con VeriFactu.» y «Tuyo.» debajo, y «Empieza gratis», «Prueba la demo» y «Descargas»; debajo,
la franja «Para negocios de cualquier tamaño», la plataforma, las apps, la app del mostrador, el ecosistema, los
planes, la llamada final, el contacto y las guías.

### Planes y precios
«Precios del TPV y ERP.», con «Empieza gratis y crece cuando lo necesites.» debajo, con una tarjeta por plan a la venta, la frase de que VeriFactu va
incluido en todos los planes, la tabla de lo incluido en cada plan y las preguntas frecuentes.

### Detalle de un plan
El nombre, la descripción, el precio mensual por hub con la nota de IVA, «Qué incluye», el botón para empezar y
«Otros planes».

### Sectores
«ERPlora para tu negocio.» con los tipos de negocio por sector y, al abrir uno, su página: la pregunta que
escribiría en un buscador, las apps pensadas para ese negocio, las preguntas frecuentes y los enlaces a precios, apps,
producto y cumplimiento.

### Características, Seguridad y Actualizaciones
Tres páginas de producto: qué hace la plataforma, cómo protege los datos (con «Contactar con el Equipo de
Seguridad») y la política de actualizaciones (con «Leer la cláusula 7»).

### Cumplimiento
«Cumplimiento en la UE.»: tres cifras, los países «Listo para operar de verdad.» con su sistema fiscal y la
cuadrícula «Otros países de la UE.» con «Todavía sin conexión».

### Sobre nosotros, Colabora y las páginas «Muy pronto»
La misión de ERPlora, el programa de colaboradores con el año gratis valorado al precio de un año del plan, y
Blog, Empleos y Prensa, que solo anuncian lo que viene.

### Pie de página
Los iconos de las redes (Facebook, X, LinkedIn, TikTok y YouTube), que abren cada perfil en otra pestaña, las columnas
Producto, Empresa, «Tipos de negocio» y Soporte, «Hecho en Madrid.» en la línea del copyright, los enlaces legales y el selector de idioma
«English · Español».

### Guías
«Guías para elegir tu TPV y tu ERP.» con una tarjeta por guía y su resumen; cada guía en su página, con la fecha de su
última actualización, sus apartados en forma de pregunta, sus fuentes cuando las cita, sus preguntas frecuentes y la
llamada final para empezar gratis.

### Centro de ayuda y Soporte
«Centro de ayuda.» con una guía plegada por tema y su buscador; Soporte, con los tres caminos para pedir ayuda y qué
contar en el mensaje.

### Contacto
«Contáctanos» con el formulario, «Información de Contacto» (el correo de soporte y el número de WhatsApp) y «Tiempo de
respuesta»; el mismo formulario cierra la portada.

### Aviso de cookies y Preferencias de cookies
El aviso, solo cuando la web mide visitas, y «Preferencias de cookies» con una categoría por bloque y su interruptor.

### Textos legales y Declaración responsable
Aviso legal, Privacidad, Términos y la política de cookies, cada uno en su página; la declaración responsable en
vigor con su copia firmada y el archivo de versiones.

### Tienda de apps y Ficha de una app
Las apps por sección con la búsqueda y los filtros; la ficha con «Resumen», su vídeo si lo tiene, «Apps necesarias»
y, si la tiene, «Documentación», con el vídeo de cada tarea que lo tenga debajo de su título.

### Descargas y La app de ERPlora
«Dos formas gratuitas de probar ERPlora.» con el hub en la nube y la app del mostrador por plataforma, y la página de
la app instalada.

### Demo
«Prueba ERPlora sin registrarte.» con una tarjeta que cambia según el momento: lo que trae la demo y «Prueba la
demo»; la demo en marcha, cuánto le queda y «Volver a mi demo»; o el motivo por el que ahora no se puede (apagada,
llena, demasiadas desde la conexión, no disponible, terminada) con lo que se puede hacer. Siempre hay un camino a
«Empieza gratis».

## Estados de cada pantalla

| Estado | Qué ve la persona |
|---|---|
| Cargando | Las páginas llegan completas del servidor: no hay esqueleto ni espera. |
| Vacío | Sin planes a la venta, Planes y precios dice que no hay planes y no pinta tablas, y la portada omite el bloque de planes; sin apps publicadas, la portada omite la rejilla de apps; sin sectores, «Todavía no hay tipos de negocio». |
| Error | Una dirección que no existe enseña «Página no encontrada» con el menú de la web; un fallo del servidor, «Algo ha fallado por nuestra parte», sin depender de la base de datos. La demo dice en su propia pantalla por qué no se puede dar ahora y qué hacer (PUBLIC-F29 a PUBLIC-F33). |
| Sin permiso | No aplica: todo es público. Las páginas privadas no aparecen en el mapa del sitio ni se dejan rastrear. |

## Flujos

| ID | Flujo | Estado |
|---|---|---|
| PUBLIC-F01 | Ver la portada | hecho |
| PUBLIC-F02 | Ver los planes y los precios | hecho |
| PUBLIC-F03 | Ver el detalle de un plan | hecho |
| PUBLIC-F04 | Que el precio pintado sea el que se cobra | hecho |
| PUBLIC-F05 | Ver los sectores y la página de un tipo de negocio | hecho |
| PUBLIC-F06 | Leer Características, Seguridad y Actualizaciones | hecho |
| PUBLIC-F07 | Leer solo lo que el producto hace | hecho |
| PUBLIC-F08 | Leer lo que la web dice de seguridad, datos y disponibilidad | hecho |
| PUBLIC-F09 | Ver el cumplimiento por país | hecho |
| PUBLIC-F10 | Conocer la empresa: Sobre nosotros y Colabora | hecho |
| PUBLIC-F11 | Empezar gratis desde cualquier página | hecho |
| PUBLIC-F12 | Llegar a una página «Muy pronto» o a una dirección retirada | hecho |
| PUBLIC-F13 | Cambiar de idioma | hecho |
| PUBLIC-F14 | Que buscadores y asistentes lean la web | hecho |
| PUBLIC-F15 | Leer la ayuda y el soporte | hecho |
| PUBLIC-F16 | Escribir al equipo desde el formulario de contacto | hecho |
| PUBLIC-F17 | Llegar al formulario desde otras páginas | hecho |
| PUBLIC-F18 | Ver los canales y el plazo de respuesta | hecho |
| PUBLIC-F19 | Decidir sobre las cookies | hecho |
| PUBLIC-F20 | Leer los textos legales | hecho |
| PUBLIC-F21 | Consultar la declaración responsable del sistema de facturación | hecho |
| PUBLIC-F22 | Recorrer la tienda de apps | hecho |
| PUBLIC-F23 | Ver la ficha de una app | hecho |
| PUBLIC-F24 | Conseguir la aplicación instalada | hecho |
| PUBLIC-F25 | Saber qué versión de la aplicación está publicada | hecho |
| PUBLIC-F26 | Abrir una página pública desde la aplicación instalada | hecho |
| PUBLIC-F27 | Llegar a la demo | hecho |
| PUBLIC-F28 | Crear la demo y entrar en ella | hecho |
| PUBLIC-F29 | Una demo que no se ha podido abrir | hecho |
| PUBLIC-F30 | La demo está apagada | hecho |
| PUBLIC-F31 | Todas las demos están ocupadas | hecho |
| PUBLIC-F32 | Límite de demos por conexión | hecho |
| PUBLIC-F33 | La demo terminó | hecho |
| PUBLIC-F34 | Retirar las demos que vencen | hecho |
| PUBLIC-F35 | De la demo a una cuenta de verdad | hecho |
| PUBLIC-F37 | La demo no cuenta como un negocio | hecho |
| PUBLIC-F38 | Ver el vídeo de una app en su ficha | hecho |
| PUBLIC-F39 | Saber qué tableta, teléfono u ordenador, impresora y cajón comprar | hecho |
| PUBLIC-F40 | Leer las guías para elegir un TPV o un ERP | hecho |

### PUBLIC-F01 Ver la portada
Estado: hecho
Actor: visitante
Pantalla: Portada
Pasos:
1. La persona abre erplora.com y ve el titular «ERP y TPV», con «con VeriFactu.» y «Tuyo.» debajo, y tres botones: «Empieza gratis», «Prueba la demo» y «Descargas»; debajo, la franja «Para negocios de cualquier tamaño» lleva a «TPV para bares», «TPV para restaurantes», «Programa para peluquerías» y «Todos los sectores» (PUBLIC-F05). En español, el título de la página, su descripción en el buscador y el párrafo de arriba usan las palabras con las que busca un negocio en España: TPV, facturación VeriFactu, ERP para pymes y autónomos, y bares, restaurantes y peluquerías de Madrid y de toda España; no son una traducción literal del inglés.
2. Al bajar encuentra la plataforma, las apps, la app del mostrador, el ecosistema (todas las apps en todos los planes y, con su propia frase, la misma de Precios: «VeriFactu incluido en todos los planes, también en el gratuito, sin coste aparte.» con «Lee nuestra declaración responsable»), los planes (todos incluyen todas las apps y cada tarjeta da su precio por hub), la llamada final y el formulario de contacto, junto a «ERPlora es una empresa de Madrid que vende en toda España.»; cierran la página las guías, una tarjeta por guía con su pregunta, menos las de alternativas, que nombran otros productos, y «Todas las guías», que lleva a todas (PUBLIC-F40). Cada sección empieza con su etiqueta, su título y su entradilla centrados.
3. Las apps son una sola rejilla de doce, las primeras del catálogo publicado por sección y nombre, cada una una vez; las tarjetas de plan son los planes a la venta, el gratuito primero, todas de la misma altura y con el botón abajo.
Entra: el catálogo de apps publicado y los planes a la venta.
Sale: nada guardado; los datos estructurados de la organización y de la aplicación (PUBLIC-F14).
Si falla: sin apps publicadas se omite la rejilla de apps; sin planes a la venta, el bloque de planes. Las tarjetas dicen el precio sin IVA con su nota, nunca un total con IVA. Las cifras de la portada no se escriben a mano: el número de apps y los precios salen de los datos. La portada habla solo de ERPlora: no nombra otros productos ni da sus precios.
Implicados: hubs (los planes), apps (el catálogo), accounts (la entrada)

### PUBLIC-F02 Ver los planes y los precios
Estado: hecho
Actor: visitante
Pantalla: Planes y precios
Pasos:
1. La persona abre «Precios» (en el buscador, «Precios del TPV y ERP con VeriFactu») y ve «Precios del TPV y ERP.», con «Empieza gratis y crece cuando lo necesites.» debajo, que todos los planes incluyen todas las apps, y una tarjeta por plan con el que se puede empezar (Gratis, Starter y Standard), con el precio mensual por hub, sus características, cuántas apps se pueden tener activadas a la vez («Hasta 20 apps activadas a la vez»; sin tope, o con un tope al que no llega el catálogo, «Todas las apps activadas a la vez», y en la tabla, «Ilimitadas»), los mensajes al mes del asistente, las respuestas al mes del agente en los planes de pago («Agente de IA: 1.000 respuestas al mes») y, en los planes que lo incluyen, «Dominio propio para tu web (www.tunegocio.com)». Debajo de las tarjetas, una sola vez en la página y no en cada tarjeta, «VeriFactu incluido en todos los planes, también en el gratuito, sin coste aparte.» con «Lee nuestra declaración responsable», que abre la declaración responsable; después, la nota del IVA.
2. Si el plan tiene precio anual, la tarjeta dice el precio del año y los meses que ahorra («≈ 299,90 €/año · 2 meses gratis»), calculados de los dos precios; si todos los planes de pago ahorran lo mismo, la cabecera lo dice una vez («Paga el año y llévate 2 meses gratis.»).
3. Más abajo, «Más capacidad»: los planes de mejora (hoy Pro, Enterprise y Max), cada uno con su precio mensual y anual, su descripción y sus características, y «Disponible al pasar a Starter» en lugar del botón de alta; un solo botón, «Empieza gratis y mejora cuando quieras», lleva al alta (PUBLIC-F11).
4. Después, la tabla de lo incluido en cada plan (también los de mejora), con las apps activadas a la vez de cada uno, el mismo tope que aplica el Hub («Ilimitadas» sin tope), los mensajes del «Asistente de IA» y las respuestas del «Agente de IA» («No incluido» en el gratuito), y su «Dominio propio» («Para tu web» o «No incluido»), con la frase de que cada plan se cobra por hub y un hub cubre todos los dispositivos y usuarios (en el teléfono, cada plan es una tarjeta y el nombre de cada fila se lee entero, en dos líneas si no cabe en una); y las preguntas frecuentes, donde la de cambiar de plan explica que bajar no apaga ninguna app: con más apps activadas que el tope nuevo, se quedan activadas y no se pueden activar más hasta estar por debajo, y la del IVA («¿Estos precios llevan el IVA incluido?») dice que los precios son sin IVA y que, por ahora, solo se vende a quien se factura en España: el IVA sale de la dirección de facturación; península y Baleares suman el 21 %; Canarias, Ceuta y Melilla van sin IVA y solo a empresas y profesionales, que dan su NIF y declaran ellas el IGIC o el IPSI; y la de VeriFactu («¿VeriFactu se paga aparte?») responde que no: viene con todos los planes, también con el gratuito, y, una vez configurado, cada factura y cada tique se registra, lleva su código QR y se envía a la AEAT, salvo en el País Vasco y Navarra, que tienen sus propios sistemas. Nada se ofrece por contacto.
5. Debajo de la tabla, «El asistente te ayuda a trabajar. El agente trabaja para ti cuando no hay nadie delante.», con «Qué hace cada uno», que lleva a esa parte de «Características» (PUBLIC-F06). Cuatro preguntas frecuentes hablan de los dos: «¿Qué diferencia hay entre el asistente y el agente?», «¿Qué no hace nunca el agente por su cuenta?», «¿Qué pasa si se acaban las respuestas del agente?» (no se cobra nada de más: el cliente recibe una disculpa breve y la conversación queda marcada para el equipo) y «¿Cómo consigo más respuestas del agente?» (con un plan mayor y, mientras haya niveles de más capacidad a la venta, con uno de ellos, cada uno con sus respuestas y su precio).
Entra: los planes a la venta, también los de mejora (activos y no internos), en el orden que les da el personal.
Sale: nada guardado; los datos estructurados de las preguntas frecuentes, salidos de la misma lista que el desplegable.
Si falla: sin planes a la venta, la página lo dice, ofrece «Contáctanos» y no pinta tablas ni «Más capacidad»; sin planes de mejora, no hay «Más capacidad». Si el precio anual no ahorra ningún mes entero, la tarjeta dice solo el precio del año, sin «meses gratis». Un plan sin mensajes de asistente no los nombra; uno sin respuestas del agente tampoco nombra al agente en su tarjeta, y sin niveles de más capacidad a la venta la respuesta solo habla de subir de plan; uno sin dominio propio tampoco lo nombra, y si ningún plan a la venta lo incluye, la tabla no tiene esa columna. Ni la pregunta del IVA ni la nota de debajo de los precios dicen que se vende a un país al que el pago no vende (VIES, inversión del sujeto pasivo, Reino Unido). Ni la frase de VeriFactu ni su pregunta dicen que el programa esté homologado, certificado o aprobado por la AEAT: la Agencia Tributaria no homologa programas, y lo que hay es la declaración responsable del fabricante. La página no se compara con otros productos: no los nombra ni da sus precios.
Implicados: hubs (los planes), billing (el cobro, PUBLIC-F04; a quién se vende, BILLING-F02)

### PUBLIC-F03 Ver el detalle de un plan
Estado: hecho
Actor: visitante
Pantalla: Detalle de un plan
Pasos:
1. La persona llega a la página de un plan (por su dirección o desde «Otros planes» de otro plan).
2. Ve el nombre, la descripción, el precio mensual por hub con la nota de IVA y «Qué incluye», con las apps que se pueden tener activadas a la vez y, si el plan lo incluye, el dominio propio para su web.
3. Pulsa «Comenzar» y llega al alta (PUBLIC-F11); «Otros planes» lleva a los demás planes a la venta.
Entra: el plan por su identificador.
Sale: nada guardado.
Si falla: un plan interno, retirado, de mejora o que no existe da «Página no encontrada». «Qué incluye» es la lista del plan sin las filas que solo son una línea separadora.
Implicados: hubs (los planes), accounts (la entrada)

### PUBLIC-F04 Que el precio pintado sea el que se cobra
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. El precio de un plan (mensual y anual) vive en un solo sitio, sin IVA; la portada, Planes y precios, el detalle de un plan y Colabora lo leen de ahí.
2. El cobro de un plan usa ese mismo importe y el precio de Stripe pegado en el plan; el personal no puede guardar un precio de Stripe que cobre otra cantidad, en otra moneda o con el IVA incluido.
3. El IVA se calcula en el pago, a partir de la dirección de facturación del comprador, y la web lo dice junto a cada precio.
Entra: el precio mensual y el anual de cada plan y sus precios de Stripe.
Sale: nada guardado.
Si falla: un precio de Stripe que no casa con el del plan se rechaza al guardarlo en el admin, con el motivo; si Stripe no contesta, no se da por bueno. Así la web no puede enseñar un precio y el pago cobrar otro.
Implicados: hubs (los planes), billing (el cobro y la comprobación de precios)

### PUBLIC-F05 Ver los sectores y la página de un tipo de negocio
Estado: hecho
Actor: visitante
Pantalla: Sectores
Pasos:
1. Desde la franja de la portada o la columna «Tipos de negocio» del pie, la persona abre «TPV para bares», «TPV para restaurantes» o «Programa para peluquerías», o «Todos los sectores», donde ve «ERPlora para tu negocio.» con los tipos de negocio, que puede filtrar por sector.
2. Abre uno y ve el titular con la pregunta que escribiría en un buscador («Programa de citas y TPV para tu peluquería» en un tipo cuya plantilla trae la agenda de citas; «Software TPV y ERP para tu restaurante» en uno con TPV; en un tipo cuya plantilla no trae el TPV, como una asesoría, «Software de gestión para tu asesoría fiscal y contable»), un arranque cuya primera frase dice qué es ERPlora para ese negocio (la agenda de citas con las reservas online, el cobro y la facturación; el TPV con las mesas, las comandas a cocina y las reservas; o el TPV con el catálogo, los clientes y la facturación) y es la descripción que enseña el buscador, seguida del precio de entrada y de cuántas apps hay; debajo, en letra pequeña, la descripción propia de ese tipo de negocio, cuando la tiene (la del bar habla de bebidas, tapas, cócteles y gestión de mesas) y escrita en frases completas, que es lo que distingue la página de un bar de la de un pub o una pizzería; las apps pensadas para ese tipo de negocio, con cómo se activan (la plantilla que propone el Inicio del negocio, o una a una), y sus preguntas frecuentes, entre ellas la misma de Precios, «¿VeriFactu se paga aparte?», con la misma respuesta. Las frases nombran el tipo de negocio como se dice detrás de «tu» («Apps pensadas para tu despacho de abogados», «Arranca tu empresa de servicios informáticos con ERPlora»), nunca con su nombre de la lista. Nunca dice que el negocio las trae de serie: todo negocio nace con todas las apps apagadas.
3. Abajo tiene, en hostelería, las guías para elegir un TPV y del TPV gratis para un bar, y en peluquería y estética, la de elegir un programa para una peluquería (PUBLIC-F40); la comida rápida tiene delante la suya, la del programa de un local de comida rápida, y la barbería la de la cita online en una barbería. Después, los enlaces a precios, a la tienda de apps, al producto y al cumplimiento, con la misma frase de Precios debajo, «VeriFactu incluido en todos los planes, también en el gratuito, sin coste aparte.» con «Lee nuestra declaración responsable», y «Empieza gratis» y «Explorar apps».
Entra: los sectores y tipos de negocio activos, con su descripción, y las apps publicadas de su sector.
Sale: nada guardado; los datos estructurados de la aplicación y de las preguntas frecuentes, con la de VeriFactu.
Si falla: un tipo de negocio que no existe o está inactivo da «Página no encontrada»; un código retirado lleva para siempre al vigente. Sin apps para ese tipo de negocio no se pinta el bloque de apps. Un tipo de negocio sin su nombre para frase se nombra «tu negocio», y uno sin descripción no pinta la letra pequeña: no la tiene el tipo para el que ninguna app hace nada propio (un alquiler vacacional, un almacén), porque la descripción solo nombra lo que las apps hacen (PUBLIC-F07). La página no nombra otras leyes que VeriFactu, y lo hace con la frase y la pregunta de Precios, no con un texto propio: el cumplimiento tiene su propia página (PUBLIC-F09).
Implicados: hubs (la taxonomía y los planes), apps (el catálogo)

### PUBLIC-F06 Leer Características, Seguridad y Actualizaciones
Estado: hecho
Actor: visitante
Pantalla: Características, Seguridad y Actualizaciones
Pasos:
1. En «Características» lee qué hace la plataforma: el punto de venta, el catálogo, el asistente y la app del mostrador. Debajo, «Uno te ayuda a trabajar. El otro trabaja para ti.» explica con ejemplos la diferencia entre «El asistente» (lo abre la persona, hace solo lo que ella puede hacer y pide confirmar; en todos los planes) y «El agente» (trabaja cuando no hay nadie: contesta por WhatsApp y hace el paso «Pedírselo al agente» de las automatizaciones; solo en los planes de pago, con «Respuestas de cada plan», que lleva a la tabla de PUBLIC-F02), y «Lo que el agente nunca hace solo».
2. En «Seguridad» lee cuatro bloques (acceso, datos, infraestructura y cumplimiento) y «Contactar con el Equipo de Seguridad» lo lleva al formulario de contacto.
3. En «Actualizaciones» lee por qué ERPlora actualiza sin preguntar, qué se compromete a cambio, cuándo avisa y cómo salir; «Leer la cláusula 7» abre los términos.
Entra: nada; el texto de las páginas.
Sale: nada guardado.
Si falla: las tres páginas dicen lo que la plataforma da, nunca con qué tecnología está hecha. Lo que prometen de seguridad lo vigila PUBLIC-F08. El agente contesta por WhatsApp: ninguna página dice que conteste el chat de una web ni el correo.
Implicados: ninguno

### PUBLIC-F07 Leer solo lo que el producto hace
Estado: hecho
Actor: visitante
Pantalla: Portada, Planes y precios, Características, Colabora, la página de un tipo de negocio
Pasos:
1. La persona lee la portada, Planes y precios, las páginas de producto, la de su tipo de negocio y Colabora para hacerse una idea de qué hace ERPlora.
2. Todo lo que se nombra existe hoy en las apps: punto de venta, facturación con VeriFactu, inventario, clientes, citas y reservas, personal y control horario, cocina y mesas. Vale igual para la descripción de cada tipo de negocio (PUBLIC-F05): no promete odontograma, consentimientos, gestión de habitaciones, listas de materiales ni nada que ninguna app haga.
3. Ninguna página nombra un producto de la competencia ni da su precio: la web habla solo de ERPlora. La única excepción son las guías de alternativas (PUBLIC-F40), que lo nombran sin dar su precio.
4. El número de apps es el mismo en todas las páginas, en `llms.txt` y en los datos estructurados: el de las apps que lista el catálogo, leído de él y nunca escrito a mano en un texto; ninguna página dice más apps de las que lista.
Entra: nada; el texto de las páginas, contrastado con las apps del producto.
Sale: nada guardado.
Si falla: no se anuncia tienda online, contabilidad, nóminas, tickets de soporte, TicketBAI, los modelos 303, 390 y 347, almacenes con lotes y caducidades ni conciliación bancaria, porque ninguna app los hace; el dominio propio se anuncia solo en los planes que lo incluyen y solo para la web pública del negocio, nunca para la aplicación, que sigue en su dirección de erplora.com (HUBS-F17): lo dicen la tarjeta de cada uno de esos planes, su columna en la tabla de Planes y precios y los términos de uso, que nombran esos planes; sin ningún plan a la venta que lo incluya, no lo nombra ninguna de esas páginas; la franja de la portada enlaza negocios que se sirven hoy (bares, restaurantes y peluquerías) y el resto de los sectores.
Implicados: hubs (los textos de cada plan y si incluye dominio propio; HUBS-F17)

### PUBLIC-F08 Leer lo que la web dice de seguridad, datos y disponibilidad
Estado: hecho
Actor: visitante
Pantalla: Seguridad, Planes y precios, Portada, Sobre nosotros
Pasos:
1. La persona lee qué dicen Seguridad, las preguntas frecuentes de precios, la portada y Sobre nosotros sobre el acceso, los datos y la disponibilidad.
2. Lee lo que funciona hoy: sesiones de servidor en cookies seguras, código de un solo uso para entrar en el negocio, entrar con Google, contraseñas con hash y sal, cifrado en tránsito y en reposo, solo HTTPS con TLS 1.2 o 1.3, cifrado poscuántico en la conexión con los navegadores que lo admiten, AWS en Irlanda con su cortafuegos web, copias continuas de las que se recuperan los datos de cualquier momento de los últimos 14 días, conservando lo ya enviado a Hacienda, y alta disponibilidad.
3. A «¿Dónde se almacenan mis datos?» la respuesta es la Unión Europea, en Amazon Web Services, en su región de Irlanda; de la IA dice solo «La IA no tiene acceso directo a la base de datos.», sin nombrar qué IA es, quién la sirve ni dónde; lo que recibe lo dice la política de privacidad; y el enlace «Lee la política de privacidad». La portada dice lo mismo de la IA, en su celda «Asistente de IA», y nada más.
Entra: nada; el texto de las páginas, contrastado con la infraestructura y la política de privacidad.
Sale: nada guardado.
Si falla: no se promete un acuerdo de disponibilidad con porcentaje, soporte 24/7, auditorías periódicas, informes de pruebas de intrusión, cifrado de extremo a extremo ni entrar con GitHub, y nunca «tus datos nunca salen de la UE» ni «datos solo en la UE», que contradirían la política de privacidad. Ninguna página comercial nombra el modelo de IA, su proveedor ni dónde se sirve. Ninguna página ni plan promete volver a un momento de los últimos 14 días sin decir que lo ya enviado a Hacienda se conserva: a un negocio que factura con VeriFactu no se le devuelve entero, se le recupera lo que perdió desde una copia de ese momento.
Implicados: hubs (la línea de la base de datos de las fichas de los planes, con la misma promesa)

### PUBLIC-F09 Ver el cumplimiento por país
Estado: hecho
Actor: visitante
Pantalla: Cumplimiento
Pasos:
1. La persona abre «Cumplimiento» desde el pie de cualquier página (o desde la página de un tipo de negocio) y ve «Cumplimiento en la UE.» con tres cifras: los países de la UE donde puede vender, los conectados a su sistema fiscal y los que todavía no.
2. En «Listo para operar de verdad.» ve España, «Conectado», con VeriFactu: cada factura y cada tique se registra en una cadena inalterable, lleva su código QR y se envía a la AEAT; «VeriFactu incluido en todos los planes, también en el gratuito, sin coste aparte.»; y lo que queda fuera: el País Vasco (TicketBAI) y Navarra tienen sus propios sistemas, a los que ERPlora todavía no se conecta. «Lee nuestra declaración responsable» abre la declaración.
3. En «Otros países de la UE.» ve el resto, cada uno con «Todavía sin conexión»: puede crear su negocio y vender, y debe consultar con su asesor qué exige su país antes de usar allí el TPV.
Entra: los países donde se puede crear un negocio y los sistemas fiscales a los que se conectan las apps.
Sale: nada guardado.
Si falla: un país solo sale como conectado cuando una app se conecta de verdad a su sistema; no se nombran normativas de otros países que nadie ha comprobado. España va primero y el resto por orden alfabético en el idioma de lectura.
Implicados: hubs (los países del alta), verifactu del negocio (la conexión con la AEAT)

### PUBLIC-F10 Conocer la empresa: Sobre nosotros y Colabora
Estado: hecho
Actor: visitante
Pantalla: Sobre nosotros, Colabora
Pasos:
1. «Sobre Nosotros» dice que ERPlora es una empresa de Madrid y cuenta la misión, cómo se guardan los datos de cada negocio y que todas las apps son de ERPlora. Fuera de los textos legales, la web dice de dónde es la empresa con una sola palabra, Madrid: en «Sobre Nosotros», en el contacto de la portada, en el pie de cada página («Hecho en Madrid»), en el resumen para asistentes y en los datos estructurados de la organización (la Comunidad de Madrid y España, sin localidad ni calle); el domicilio social sale solo en el aviso legal, la declaración responsable y los datos de facturación (PUBLIC-F20).
2. «Colabora» explica el programa en tres pasos y ofrece un negocio completo gratis durante un año, valorado en lo que cuesta un año del plan de pago más barato (su precio anual), con los sectores y tipos de negocio que hay hoy; «Solicitar Ahora» lleva al contacto con el asunto del programa.
3. La dirección antigua de la empresa lleva para siempre a «Sobre Nosotros»; Blog, Empleos y Prensa son páginas «Muy pronto» (PUBLIC-F12).
Entra: los planes a la venta y la taxonomía (sectores y tipos de negocio activos).
Sale: nada guardado; la solicitud llega como mensaje del formulario de contacto.
Si falla: sin plan de pago a la venta, Colabora no inventa un valor; sin taxonomía, no dice cifras. No hay página de desarrolladores: no hay apps de terceros.
Implicados: hubs (los planes y la taxonomía)

### PUBLIC-F11 Empezar gratis desde cualquier página
Estado: hecho
Actor: visitante
Pantalla: Portada, Planes y precios, Detalle de un plan, Sectores, Características, Cumplimiento
Pasos:
1. La persona pulsa «Empieza gratis» (cabecera, portada, sectores, características), «Empezar» (tarjetas de plan de pago) o «Comenzar» (detalle de un plan) en cualquier página. El botón responde desde el primer momento, aunque la página no haya terminado de cargar, y se puede abrir en otra pestaña: es un enlace, como todos los botones de la web pública que llevan a otra página.
2. Llega a la entrada de erplora.com, abierta ya en la pestaña de crear la cuenta (ACCOUNTS-F01).
3. Crea la cuenta y su negocio, que nace en el plan Gratis; el plan de pago se elige después, desde el panel.
Entra: nada: el botón solo dice que se abra la pestaña de crear la cuenta.
Sale: nada en la web; la cuenta y el negocio los crea el alta.
Si falla: la tarjeta del plan gratuito y su fila en la tabla de planes dicen «Empieza gratis» y las de un plan de pago «Empezar», porque todo negocio empieza en Gratis. Elegir un plan o un sector en la web no lo preselecciona en el alta. En el móvil, los enlaces de la cabecera están en el menú de las tres rayas, que se abre desde el primer momento, aunque la página no haya terminado de cargar o su script no llegue nunca. Con el menú abierto, el tabulador da la vuelta dentro de él y la página de detrás no se alcanza hasta cerrarlo, con la cruz, el fondo o Esc.
Implicados: accounts (la entrada y el alta), hubs (el negocio en Gratis)

### PUBLIC-F12 Llegar a una página «Muy pronto» o a una dirección retirada
Estado: hecho
Actor: visitante
Pantalla: Muy pronto
Pasos:
1. Blog, Empleos y Prensa enseñan su titular y lo que vendrá; no se indexan y ningún menú las enlaza.
2. Una dirección antigua de la tienda (el marketplace, las soluciones o los módulos) lleva para siempre a la tienda de apps; la de la empresa, a «Sobre Nosotros».
3. La página de desarrolladores y la del puente local ya no existen: dan «Página no encontrada».
Entra: nada.
Sale: nada guardado.
Si falla: una dirección retirada nunca enseña la aplicación del panel en su lugar: o lleva a su sucesora o da «Página no encontrada».
Implicados: apps (la tienda)

### PUBLIC-F13 Cambiar de idioma
Estado: hecho
Actor: visitante
Pantalla: Pie de página
Pasos:
1. Cada página tiene una dirección por idioma, con el idioma delante: la española, con sus palabras en español y sin tildes (`/es/precios/`, `/es/caracteristicas/`, `/es/sectores/`, `/es/legal/privacidad/`), y la inglesa (`/en/pricing/`); los identificadores no se traducen (`/es/apps/sale/`, `/es/sectores/hair_salon/`) y la declaración responsable se llama igual en los dos idiomas. Cada dirección se lee siempre en su idioma, digan lo que digan el navegador o la elección guardada, y nunca lleva a otra.
2. Quien entra en una dirección sin idioma delante (`/`, `/pricing/`, un enlace viejo o el de un buscador) va a la misma página en su idioma, con lo que llevara la dirección detrás del `?`: el que eligió antes; si no eligió, el primero de su navegador que hable la web; y si no pide ninguno, como un buscador, el español.
3. En el pie de cualquier página pulsa «Español» (o «English»); la misma página vuelve en la dirección de ese idioma, con el idioma activo marcado, y los enlaces de la página llevan a páginas en ese idioma.
4. La elección dura un año: quien eligió el inglés va a la dirección inglesa desde una dirección sin idioma aunque su navegador esté en español.
Entra: el idioma elegido y la página de vuelta.
Sale: la elección del idioma en el navegador; la preferencia de una cuenta no se toca (es del panel). El panel, el alta, la entrada y la API no cambian de dirección y siguen hablando el idioma elegido o, si no hay elección, el del navegador, y la API sin idioma contesta en inglés.
Si falla: un idioma que no está en la lista no cambia nada; una página de vuelta que no es de erplora.com se ignora y se vuelve a la página de la que se venía; si tampoco se sabe cuál es, a la portada. Una dirección de un idioma con las palabras del otro (`/es/pricing/`, `/en/precios/`), una que no existe o una sin idioma delante que no es una página de la web da «Página no encontrada» de la web, nunca la aplicación del panel. Las direcciones viejas que ya solo llevan a otra página (`/company/`, `/marketplace/`, `/documentation/`…) tienen una sola dirección, sin idioma delante, y llevan a la página en el idioma del visitante. Un formulario enviado a una dirección sin idioma delante da «Página no encontrada»: nunca se redirige, porque perdería lo enviado.
Implicados: ninguno

### PUBLIC-F14 Que buscadores y asistentes lean la web
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Las reglas de rastreo dan a cada buscador y asistente conocido su grupo, que deja fuera las partes privadas y deja entrar en la web pública; fuera de producción, no se deja rastrear nada. Ninguna parte privada vive bajo `/es/` ni bajo `/en/`.
2. Cada página dice cuál es su dirección (canónica) y cuál es su pareja en el otro idioma: `hreflang` `en` y `es`, y `x-default`, la dirección sin idioma delante, que lleva a cada visitante a su idioma; las tres en las dos versiones. Cada página del mapa del sitio lleva un título y una descripción propios, que no repite ninguna otra, y los mismos u otros propios al compartir su enlace, con el idioma de la página; el título de la portada, los precios, las características, la seguridad, las actualizaciones, «Sobre Nosotros» y la tienda de apps dice que es un TPV y ERP.
3. El mapa del sitio lista las páginas públicas (también Cumplimiento, Colabora y las guías, cada guía con el día de su última actualización), cada tipo de negocio activo y la ficha de cada app publicada, cada una en sus dos direcciones con el idioma delante (ninguna sin él) y con sus parejas; el resumen para asistentes cuenta qué es ERPlora (una empresa de Madrid que vende en toda España; también que VeriFactu va incluido en todos los planes, también en el gratuito, sin coste aparte), dice en qué se diferencian el asistente y el agente, enlaza las páginas que contestan lo que pregunta un comprador, lista las apps del catálogo vivo, los tipos de negocio activos y las guías, y enlaza también la dirección española de las páginas para empezar, de cada guía y de cada tipo de negocio; cada enlace lleva el idioma delante, el inglés en la parte inglesa y el español en la española.
4. La portada, los precios, los sectores, cada app y cada guía llevan sus datos estructurados, en el idioma de la página y con sus direcciones, con el precio del plan de entrada y los sistemas en los que funciona: web, Windows, Linux y Android; la descripción de ERPlora de la portada dice que VeriFactu va incluido en todos los planes, también en el gratuito, y la organización da como dirección solo la Comunidad de Madrid y España, sin calle ni localidad, y España como zona a la que da servicio, con la razón social y el CIF del aviso legal y los perfiles oficiales que enlaza el pie (Facebook, X, LinkedIn, TikTok y YouTube), sin fecha de fundación. Cada guía lleva su artículo, con sus fechas, y sus preguntas frecuentes, las mismas que se leen en la página.
5. Cada día, en producción, se avisa a los buscadores que aceptan avisos (Bing, en el que se apoya la búsqueda de ChatGPT) de las páginas del mapa del sitio, en sus dos direcciones, para que las lean ese mismo día; fuera de producción no se avisa a ninguno.
6. Del aviso diario solo forma parte lo que ha cambiado desde el último aviso que el buscador aceptó: las páginas nuevas, las que dicen algo distinto y las que han salido del mapa del sitio. Lo que dice una página es lo que lee de ella un buscador: el título, la descripción, si se deja indexar, sus direcciones (la propia y la del otro idioma), sus datos estructurados, el texto, adónde llevan sus enlaces y lo que muestran sus imágenes. Un cambio de diseño o de compilación (colores, estilos, hojas de estilo y scripts) no cuenta, ni lo que cambia en cada visita sin que la página diga nada nuevo, como los códigos de seguridad. Un día sin cambios no se avisa a nadie. La primera vez, o si se pierde lo que se recuerda de cada página, se avisa de todas una vez; si cambia la forma de leer las páginas, lo que se recuerda de cada una se pone al día ese día sin avisar de ninguna.
Entra: el catálogo publicado, los planes a la venta, la taxonomía y la dirección de la petición; para el aviso diario, la dirección pública de la web.
Sale: de cada página avisada, lo que decía cuando el buscador aceptó el aviso; el aviso diario a los buscadores.
Si falla: las páginas privadas nunca aparecen en el mapa ni en el resumen ni en el aviso, y llevan la marca de no indexar; las páginas «Muy pronto», la ayuda y el soporte tampoco se indexan. Ninguna página ni fichero para máquinas nombra el domicilio social, salvo el aviso legal y la declaración responsable (PUBLIC-F20). Si el buscador rechaza el aviso del día o no contesta, el envío acaba en error y salta la alarma del equipo de ERPlora, y no se da nada por avisado: al día siguiente se avisa otra vez de lo mismo. Una página que no se puede leer no se avisa ni se da por desaparecida: queda en el registro con su error y se vuelve a leer al día siguiente. Sin la clave de aviso configurada (lo normal en desarrollo) no se avisa a nadie y no es un error. Los textos de la web se traducen con los catálogos de idioma (inglés como fuente y su español).
Implicados: apps (el catálogo), hubs (los planes y la taxonomía)

### PUBLIC-F15 Leer la ayuda y el soporte
Estado: hecho
Actor: visitante
Pantalla: Centro de ayuda y Soporte
Pasos:
1. Desde el pie, «Centro de ayuda» abre «Centro de ayuda.» con una guía por tema (empezar, instalar, usuarios y permisos, ajustes y preguntas frecuentes), cada una plegada; al abrir una se lee entera.
2. El buscador de la página deja solo las guías que contienen lo escrito; si ninguna lo contiene, dice «No hemos encontrado ninguna guía».
3. «Soporte» ofrece tres caminos: «Buscar en el Centro de ayuda», «Contactar con soporte» (el formulario) y «Escribir al equipo» (el correo de soporte), y explica qué contar para que el equipo reproduzca el problema y qué no enviar nunca (contraseñas, PIN, códigos de recuperación).
4. La antigua página de documentación lleva para siempre al centro de ayuda; la documentación de cada app está en su ficha de la tienda.
Entra: las guías que se publican con la web, en inglés y en español.
Sale: nada guardado.
Si falla: una guía todavía sin traducir se lee en inglés, y un idioma sin guías también; nunca se enseña un documento que no sea una guía. La ayuda y el soporte no se indexan.
Implicados: ASSISTANT-F27

### PUBLIC-F16 Escribir al equipo desde el formulario de contacto
Estado: hecho
Actor: visitante
Pantalla: Contacto
Pasos:
1. En «Contáctanos» (o al final de la portada) la persona escribe nombre, apellidos, correo, el teléfono si quiere y lo que necesita, y pulsa «Ponte en contacto».
2. Antes de enviar, la página marca los campos obligatorios vacíos y un correo mal escrito, y se coloca en el primero.
3. Al enviarlo vuelve a la misma página con «¡Gracias! Recibimos tu mensaje y responderemos en un plazo de 4 horas laborables.»; el equipo lo recibe en el buzón de soporte y, al responderlo, la respuesta va a la persona.
Entra: lo escrito en el formulario.
Sale: un correo al buzón de soporte que se responde a la persona; la web no guarda el mensaje.
Si falla: un campo obligatorio vacío, un correo que no es válido, demasiados mensajes seguidos desde la misma red o un fallo al enviar el correo vuelven al formulario con su motivo («Introduce una dirección de correo electrónico válida.», «Demasiados mensajes desde tu red. Vuelve a intentarlo dentro de un rato.», «Lo sentimos, algo salió mal al enviar tu mensaje. Inténtalo de nuevo.») y con lo escrito en su sitio, una sola vez; no se envía nada.
Implicados: ninguno

### PUBLIC-F17 Llegar al formulario desde otras páginas
Estado: hecho
Actor: visitante
Pantalla: Contacto
Pasos:
1. «Contacto» del menú y del pie, «Contactar con soporte» de Soporte y «Contáctanos» de Sectores abren el formulario; Planes y precios solo lo ofrece cuando no hay ningún plan a la venta (PUBLIC-F02).
2. Desde Colabora, «Únete al Programa» y «Solicitar Ahora» lo abren con el tema del programa de colaboradores; desde Seguridad, «Contactar con el Equipo de Seguridad» lo abre con el tema de seguridad.
3. El tema viaja con el mensaje: el equipo lo lee en el asunto del correo.
Entra: la página de la que se llega.
Sale: el tema en el asunto del correo al equipo.
Si falla: un tema que la web no conoce se ignora y el mensaje sale sin tema.
Implicados: ninguno

### PUBLIC-F18 Ver los canales y el plazo de respuesta
Estado: hecho
Actor: visitante
Pantalla: Contacto
Pasos:
1. En «Contáctanos», «Información de Contacto» enseña el correo de soporte y el número de WhatsApp de la empresa, escrito para leerlo (+34 643 75 90 40) con el icono de WhatsApp; el número abre el chat en WhatsApp. Se presenta como número de WhatsApp, nunca como teléfono ni como enlace para llamar. «Tiempo de respuesta» dice «En un plazo de 4 horas laborables».
2. El pie, Soporte, el bloque de contacto de la portada, los términos de uso, las páginas de error y la pantalla de error de la entrada dan el mismo correo de soporte; la columna de Soporte del pie y el bloque de contacto de la portada dan también el mismo número de WhatsApp, con su icono, que abre el chat, y el formulario, el aviso de enviado y la portada («4 h») dan el mismo plazo.
Entra: nada.
Sale: nada guardado.
Si falla: ninguna página promete atención a todas horas ni otro plazo; el correo de soporte, el número de WhatsApp (del que sale el enlace al chat) y el plazo se escriben en un solo sitio, así que no pueden contradecirse.
Implicados: PUBLIC-F39 (la página de dispositivos enlaza al WhatsApp de soporte)

### PUBLIC-F19 Decidir sobre las cookies
Estado: hecho
Actor: visitante
Pantalla: Aviso de cookies y Preferencias de cookies
Pasos:
1. Mientras la web no mida visitas, solo pone las cookies técnicas (la sesión, la protección de los formularios, el idioma, el tema y la elección de cookies) y no enseña ningún aviso: no hay nada que consentir. La política de cookies lo dice así: sin cookies analíticas y sin aviso. El vídeo de una app tampoco lo pide: no carga nada de YouTube hasta que alguien lo reproduce (PUBLIC-F38), y la política dice qué guarda entonces su reproductor.
2. Si se activa la medición de visitas, cada página enseña el aviso hasta que la persona elige «Aceptar todas», «Rechazar» o «Personalizar», y la política de cookies dice que el aviso sale hasta elegir y nombra las cookies de esa medición. El menú del móvil, al abrirlo, queda por encima del aviso, y sus botones se ven y se pueden pulsar; al cerrarlo, el aviso sigue ahí.
3. «Cookies» del pie abre «Preferencias de cookies»: las «Cookies esenciales», «Siempre activas», y cada categoría opcional («Cookies analíticas», «Cookies de marketing») con sus cookies y su interruptor; la elección dura un año.
4. Sin aceptar las analíticas no se carga ninguna medición, y en las pantallas de contraseñas y códigos no se carga nunca.
5. Aceptarlas deja también que erplora.com guarde en la cookie `signup_origin`, de 30 días, de dónde llegó la persona por primera vez, para guardarlo con su cuenta si la crea (ACCOUNTS-F52); la política de cookies la nombra entre las analíticas.
Entra: la elección de la persona.
Sale: la elección, guardada en el navegador; las cookies de una categoría rechazada se borran.
Si falla: las cookies esenciales nunca se borran (cerrarían la sesión); si la memoria rápida del servidor no contesta, la página sale igual y la limpieza se hace en la siguiente; la política de cookies nunca promete un aviso que la web no enseña.
Implicados: accounts (las pantallas de entrada, ACCOUNTS-F52)

### PUBLIC-F20 Leer los textos legales
Estado: hecho
Actor: visitante
Pantalla: Textos legales
Pasos:
1. En el pie, «Aviso legal», «Privacidad» y «Términos» abren cada texto en su página; la política de cookies se abre desde la privacidad. El aviso legal da la razón social, el CIF, el domicilio social completo y los datos de la inscripción en el Registro Mercantil de Madrid (hoja, inscripción y EUID); el domicilio completo figura también en la declaración responsable, escrito igual; la privacidad y los términos nombran a ERPLORA CLOUD S.L. con su CIF y remiten al aviso legal con «Su domicilio social figura en el», y la privacidad sitúa al responsable en «Madrid, España.».
2. La privacidad nombra a quién se confían los datos: Amazon Web Services en la región de Irlanda para el alojamiento, OVH para el correo (el envío del correo del servicio y los buzones de erplora.com), y, como lista abierta, porque se eligen y se cambian según las pruebas, los proveedores de los modelos de lenguaje del asistente y del agente, entre ellos Alibaba, desde sus servidores de Fráncfort, cuando se usan modelos como Qwen, DeepSeek o GLM; los demás pueden tratar los datos fuera del Espacio Económico Europeo con las cláusulas contractuales tipo de sus acuerdos de tratamiento de datos y no entrenan con ellos; la lista vigente se pide al correo de privacidad. Dice también qué reciben los modelos (lo que forma parte de cada conversación, por una pasarela propia, sin acceso a la base de datos) y que el agente manda los mensajes que los clientes escriben por WhatsApp, y los datos para contestarlos, por cuenta del negocio, que puede apagarlo cuando quiera. Aparte de esos encargados, nombra a Brave Search, en Estados Unidos, que recibe las consultas de la búsqueda en la web del asistente y las conserva hasta 90 días: su acuerdo de tratamiento de datos las deja fuera y las cláusulas contractuales tipo no las cubren. Nombra también a Google, que sirve desde YouTube los vídeos que explican las apps, en su ficha y en la ayuda del hub, y recibe la dirección IP y los datos del navegador de quien reproduce uno, nunca antes. Dice también qué se guarda de una conversación con soporte y hasta cuándo: los mensajes, los archivos y desde dónde se escribió, hasta que se elimina la cuenta (SUPPORT-F05).
3. Los términos dan los números que el producto cumple: los días del paquete de salida, los días que espera un negocio suspendido antes de borrarse, los días tras los que se borran la base de datos y los ficheros de un negocio eliminado, salvo sus ventas, facturas y demás documentos fiscales, que se guardan los 6 años que exige la ley en un archivo que nadie puede modificar ni borrar (BASE-F109 del Hub), y la prueba de los planes a la venta (ninguna si ninguno la tiene); y nombran los planes a la venta que incluyen dominio propio para la web pública del negocio (ninguno si ninguno lo incluye), con la aplicación y la entrada al negocio en erplora.com. Su apartado 3.1 dice dónde vende ERPlora sus planes de pago, lo mismo que hace el pago: por ahora, solo a clientes con la dirección de facturación en España; en la península y en Baleares, con el IVA español; en Canarias, Ceuta y Melilla, solo a empresas y profesionales, con su NIF y sin IVA español (el cliente declara el IGIC o el IPSI); el plan gratuito no cambia. Su uso aceptable prohíbe guardar, redistribuir o entrenar con los resultados de la web que trae el asistente, como piden los términos de su proveedor.
Entra: los planes a la venta (los términos).
Sale: nada guardado.
Si falla: ningún texto nombra un proveedor que ya no se usa ni otro alojamiento, ni promete que una consulta a la web no lleve nunca un dato personal (es una regla que se da al modelo, no una garantía), ni un consentimiento o un interruptor del asistente que el hub no tiene (el asistente se usa cuando alguien le escribe: en el hub, con los mensajes que dé el plan; en el panel de erplora.com, con los de la cuenta), y ningún enlace entre textos lleva a una página que no existe. Los términos no venden a un país al que el pago no vende ni callan uno al que vende: volver a vender fuera de España cambia el apartado 3.1 y la versión de los términos.
Implicados: hubs (los planes), billing (a quién se vende, BILLING-F02), ASSISTANT-F14, SUPPORT-F05

### PUBLIC-F21 Consultar la declaración responsable del sistema de facturación
Estado: hecho
Actor: visitante
Pantalla: Declaración responsable
Pasos:
1. «Declaración responsable» del pie (y la cláusula de actualizaciones de los términos) abre la versión en vigor, con su versión, su modalidad y si está firmada.
2. Si está firmada, ofrece abrir la copia firmada y descargarla, y explica que la firma solo se comprueba descargándola y abriéndola con un validador.
3. Abajo, el archivo de todas las versiones: la vigente marcada en vigor y las anteriores sustituidas; cada una se abre en su propia dirección.
Entra: las versiones de la declaración que se publican con la web.
Sale: nada guardado.
Si falla: una versión que no existe, o la copia de una versión todavía sin firmar, da «Página no encontrada»: nunca un archivo roto.
Implicados: PUBLIC-F40 (la guía de VeriFactu enlaza la declaración)

### PUBLIC-F22 Recorrer la tienda de apps
Estado: hecho
Actor: visitante
Pantalla: Tienda de apps
Pasos:
1. «Apps» del menú abre la tienda: las apps publicadas agrupadas por sección (ventas, catálogo, personas, restaurante, organización), cada una con su icono, su resumen y «Incluida en todos los planes».
2. «Buscar apps» busca en el nombre y el resumen; los filtros de sección (con cuántas apps tiene cada una) se combinan con la búsqueda.
3. Las direcciones antiguas del marketplace, de las soluciones y de los módulos llevan para siempre a la tienda.
Entra: el catálogo publicado.
Sale: nada guardado.
Si falla: sin apps publicadas dice «Todavía no hay apps publicadas.» y no se indexa; si nada coincide, «Ninguna app coincide con tu búsqueda.», con la forma de quitar los filtros. Ninguna app tiene precio propio: todos los planes incluyen todas las apps.
Implicados: apps (el catálogo)

### PUBLIC-F23 Ver la ficha de una app
Estado: hecho
Actor: visitante
Pantalla: Ficha de una app
Pasos:
1. Al pulsar una app se abre su ficha en «Resumen», con su vídeo si lo tiene (PUBLIC-F38), su descripción y, si necesita otras, «Apps necesarias», cada una enlazada a su ficha y con su acceso. En el buscador, la ficha y su documentación empiezan por el resumen de la app y acaban con una frase distinta: qué es ERPlora, o que es una guía paso a paso.
2. Si la app tiene documentación, la pestaña «Documentación» la enseña con sus diagramas; si solo existe en español, lo avisa con «Esta documentación solo está disponible en español.». No publica la nota interna sobre de qué producto se tomó la referencia (PUBLIC-F07).
3. Cada tarea de la documentación que tiene vídeos cortos los enseña debajo de su título, uno tras otro: los mismos que la ayuda de la app enseña junto a esa tarea dentro del negocio, en el idioma de la página o, si no los hay, en español, con el mismo reproductor que el vídeo de la ficha (PUBLIC-F38): no se pide nada a YouTube hasta pulsar uno.
4. «Empieza gratis» lleva al alta (PUBLIC-F11); quien ya tiene cuenta va a su panel.
Entra: la app del catálogo, su documentación y los vídeos de sus tareas.
Sale: nada guardado.
Si falla: una app que no existe o no está publicada da «Página no encontrada»; una app sin documentación no tiene esa pestaña; una tarea sin vídeo se queda con su texto, sin hueco; sin conexión o sin reproductor, cada vídeo se comporta como el de la ficha (PUBLIC-F38).
Implicados: apps (el catálogo), accounts (la entrada)

### PUBLIC-F24 Conseguir la aplicación instalada
Estado: hecho
Actor: visitante
Pantalla: Descargas y La app de ERPlora
Pasos:
1. «Descargas» del pie abre «Dos formas gratuitas de probar ERPlora.»: «Crea tu hub gratis en la nube», con los dispositivos y usuarios del plan Gratis, o «Instala la app de ERPlora» en el dispositivo del mostrador.
2. Cada botón de plataforma lleva a su tienda cuando su ficha está publicada (Microsoft Store, Google Play) y, si no, al último instalador (Windows y Linux); Android solo se instala desde Google Play. La tarjeta de Android dice la versión mínima de Android que declara la app publicada, hoy Android 7, la misma que la página de dispositivos (PUBLIC-F39).
3. La página de la app cuenta lo que hace en el mostrador y que primero hace falta un hub: «Antes que la app necesitas un hub.».
4. Justo debajo de la cabecera, la página de la app cuenta como una ventaja, en un solo bloque, que casi ningún dispositivo necesita instalar nada: «Una sola instalación para todo el negocio.». Primero la ventaja: la app va en la caja que está junto a las impresoras, y el resto del equipo abre ERPlora en el móvil o la tableta que ya tiene y lo deja en la pantalla de inicio, sin nada que descargar y siempre al día. Después, quién usa qué: cualquier móvil, tableta u ordenador (Android, iPhone, iPad, Mac o PC) entra por el navegador y, en un móvil o una tableta, se deja en la pantalla de inicio, donde se abre como una app; la app, instalada una vez en la caja, imprime para todo el negocio, porque lo que imprimen los demás dispositivos sale por ella mientras está abierta; y quien la prefiera en más dispositivos la instala en cualquiera con Windows, Linux o Android y funciona igual. El bloque no empieza por lo que el navegador no puede hacer ni usa palabras que lo presenten como una limitación del producto, y el resto de la página no lo repite: la tarjeta de descarga de Android ofrece la app para una tableta o un móvil junto a las impresoras. La página de Android, mientras Google Play no tiene la ficha, dice que el hub se instala desde el menú de Chrome y que lo que se imprime sale por el dispositivo que tiene la app.
Entra: el plan Gratis a la venta y las fichas de las tiendas.
Sale: nada guardado.
Si falla: sin plan Gratis a la venta, la tarjeta no da ningún límite; una plataforma sin versión publicada (macOS) no se ofrece, y la dirección del puente local da «Página no encontrada».
Implicados: hubs (el plan Gratis), PUBLIC-F39 (los dispositivos recomendados, a los que enlaza el bloque de hardware compatible), el Hub (PRINTING-F18 y PRINTING-F22, lo que imprimen los demás dispositivos sale por el que tiene la app; BASE-F132, dejar el hub en la pantalla de inicio)

### PUBLIC-F25 Saber qué versión de la aplicación está publicada
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Cada aplicación instalada pregunta a erplora.com qué versión está publicada.
2. La respuesta es la versión que dejó la última publicación junto a los instaladores.
Entra: la nota de versión que escribe cada publicación.
Sale: nada guardado.
Si falla: si esa nota no se puede leer o no trae una versión, la respuesta es que no se sabe, nunca un número inventado, y la aplicación lo trata como que no se pudo comprobar.
Implicados: ninguno

### PUBLIC-F26 Abrir una página pública desde la aplicación instalada
Estado: hecho
Actor: visitante
Pantalla: Textos legales
Pasos:
1. En la aplicación instalada (y en la cuenta que la aplicación abre en el navegador), la pantalla de entrada y la de comprobar el correo enlazan los términos y la privacidad.
2. Al pulsar uno, el texto se abre como en el visor de una aplicación: solo el texto y la flecha «Volver», sin el menú, el pie ni los botones de alta de la web.
3. Los textos que ese texto enlaza se abren igual mientras dure la sesión de la aplicación; «Volver» lleva a la pantalla de la aplicación que lo abrió, o a su inicio si el texto se abrió suelto. «Volver» responde desde el primer momento: pulsado antes de que la página termine de cargar, lleva al inicio de la aplicación.
Entra: desde qué parte de la aplicación se abre.
Sale: la marca de aplicación en la sesión de esa ventana.
Si falla: dentro de la aplicación no sale el aviso de cookies ni se carga ninguna medición, aunque se aceptaran en la web; una marca que la web no conoce se trata como la web.
Implicados: hubs (la entrada de la aplicación), accounts (comprobar el correo)

### PUBLIC-F27 Llegar a la demo
Estado: hecho
Actor: visitante
Pantalla: Demo
Pasos:
1. La persona pulsa «Prueba la demo» en la portada (arriba o en la llamada final) o en el menú de quien no ha entrado, o abre el enlace de la demo que le han pasado: la dirección de siempre y la corta abren la misma pantalla.
2. Ve «Prueba ERPlora sin registrarte.» y la tarjeta «Tu propio hub de demostración», con «Sin cuenta y sin tarjeta», «Un hub real en tu navegador, sin instalar nada» y «Termina solo a los 60 minutos».
3. Debajo están el botón «Prueba la demo» y «¿Quieres conservar lo que hagas? Empieza gratis: se tarda lo mismo.».
Entra: nada.
Sale: nada guardado: abrir la pantalla no crea ninguna demo, la abra una persona, un buscador o una recarga.
Si falla: si ese navegador ya tiene una demo en marcha, la pantalla no ofrece otra: dice «Tu demo está en marcha», cuánto le queda y «Volver a mi demo» (PUBLIC-F28).
Implicados: ninguno

### PUBLIC-F28 Crear la demo y entrar en ella
Estado: hecho
Actor: visitante, sistema
Pantalla: Demo
Pasos:
1. La persona pulsa «Prueba la demo».
2. Se crea un hub vacío para ese navegador, con una dirección propia al azar que empieza por «demo-», y dura 60 minutos desde ese momento. Tarda unos segundos en estar listo: la pantalla de la demo dice «Preparando tu demo…» y «Tarda unos segundos y se abre sola cuando está lista.», y mira cada segundo si ya lo está. Mientras el personal tiene la plataforma congelada para una subida de la base, cambia a «Alta en pausa por mantenimiento» y explica que seguirá comprobándolo sola; no lo confunde con un fallo ni con el límite de 30 segundos, y al descongelar vuelve a «Preparando tu demo…» o entra si ya está lista.
3. Lista la demo, la pantalla dice «Abriendo tu demo…» y el navegador entra solo en ella, como el usuario «Demo», sin cuenta, contraseña ni PIN; sin JavaScript, el botón «Continuar» hace lo mismo.
4. Si vuelve a la pantalla de la demo mientras dura, ve «Tu demo está en marcha», «Termina en 12 minutos.» (lo que le quede) y «Volver a mi demo», que la devuelve a la misma demo.
5. Pulsar otra vez, recargar o abrir otra pestaña del mismo navegador devuelve la misma demo, y entrar después en su cuenta de erplora.com no la pierde.
Entra: el idioma del visitante, en el que se abre la demo.
Sale: un hub de demostración vacío con su usuario «Demo», y en ese navegador cuál es su demo y cuándo termina.
Si falla: solo entra el navegador que la pidió: el enlace de una demo abierto en otro navegador vuelve a la pantalla de la demo, que le ofrece una suya. Si la demo no se puede crear o abrir: PUBLIC-F29, PUBLIC-F31 y PUBLIC-F32.
Implicados: el Hub (su registro de hubs crea la demo y le abre la sesión)

### PUBLIC-F29 Una demo que no se ha podido abrir
Estado: hecho
Actor: visitante
Pantalla: Demo
Pasos:
1. Si el hub no contesta o rechaza la petición, la persona vuelve a la pantalla de la demo y ve «La demo no está disponible ahora mismo.» con «Volver a intentarlo».
2. Si la demo se creó pero la entrada no funcionó, ve «No hemos podido abrir tu demo. Vuelve a intentarlo.» y «Volver a mi demo», que la lleva a la misma demo mientras dure.
3. Si la demo no está lista en 30 segundos (o no se ha podido preparar), ve «Tu demo aún no está lista. Vuelve a intentarlo en un momento.» y «Volver a intentarlo», que vuelve a esperar a la misma demo.
4. En todos los casos tiene también «Empieza gratis».
Entra: nada.
Sale: nada: un intento fallido no se queda como la demo de ese navegador, así que «Volver a intentarlo» la pide otra vez.
Si falla: el fallo queda en el registro del servicio; la persona solo ve el mensaje, nunca un error técnico.
Implicados: el Hub (su registro de hubs)

### PUBLIC-F30 La demo está apagada
Estado: hecho
Actor: visitante, sistema
Pantalla: Demo
Pasos:
1. Con la demo apagada, quien abre la pantalla de la demo ve «La demo está cerrada por ahora. Puedes empezar gratis: se tarda un minuto.».
2. Solo hay un botón, «Empieza gratis».
3. Apagarla cierra todas las puertas a la vez: pulsar el botón de una pantalla abierta antes o volver a entrar en una demo no crea ni abre nada y lleva a esta pantalla.
Entra: el interruptor de la demo, que el equipo pone en el despliegue.
Sale: nada.
Si falla: apagarla no desmonta nada: quien ya está dentro de su demo sigue hasta que termina.
Implicados: ninguno

### PUBLIC-F31 Todas las demos están ocupadas
Estado: hecho
Actor: visitante
Pantalla: Demo
Pasos:
1. Cuando ya hay en marcha tantas demos como admite la plataforma, la persona ve «La demo está llena ahora mismo. Vuelve a intentarlo en unos minutos.».
2. Tiene «Volver a intentarlo» y «¿Quieres conservar lo que hagas? Empieza gratis: se tarda lo mismo.».
Entra: cuántas demos hay en marcha.
Sale: nada: el intento no gasta ningún hueco.
Si falla: los huecos se liberan a medida que las demos terminan (PUBLIC-F34).
Implicados: el Hub (su registro de hubs cuenta las demos en marcha)

### PUBLIC-F32 Límite de demos por conexión
Estado: hecho
Actor: visitante, sistema
Pantalla: Demo
Pasos:
1. Cada demo nueva que se pide desde una misma conexión cuenta: como mucho 3 por hora, muy por debajo del total de la plataforma, para que nadie pueda dejar la demo llena para los demás.
2. Quien ya tiene una demo en marcha no gasta nada: pulsar otra vez, recargar u otra pestaña le devuelven la suya.
3. Pasado el límite, la persona ve «Demasiadas demos desde tu red. Vuelve a intentarlo dentro de un rato.» y solo «Empieza gratis», sin botón para reintentar.
Entra: la conexión desde la que se pide.
Sale: la cuenta de demos de esa conexión durante la hora.
Si falla: las demos que ya empezó siguen siendo suyas hasta que terminan.
Implicados: ninguno

### PUBLIC-F33 La demo terminó
Estado: hecho
Actor: visitante
Pantalla: Demo
Pasos:
1. Quien vuelve a la pantalla de la demo cuando la suya ya terminó ve una vez «Esta demo ha terminado. Empieza otra.».
2. Quien entra en la dirección de una demo terminada ve «La demo ha terminado» con «Crear otra demo», que le trae a esta misma pantalla. Si la de ese navegador es otra y sigue en marcha, la pantalla se la ofrece: «Tu demo está en marcha» y «Volver a mi demo» (PUBLIC-F28).
3. La pantalla no arranca sola: «Empezar otra demo» pide una nueva (con la demo apagada no crea nada, PUBLIC-F30), y «Empieza gratis» lleva al alta.
Entra: cuándo termina la demo de ese navegador y, si llega de la dirección de una terminada, lo que dice el Hub de la suya.
Sale: el navegador olvida su demo terminada: la siguiente visita ve la pantalla normal.
Si falla: una demo puede terminar antes de su hora (el equipo la retira); «Volver a mi demo» lo descubre y trae aquí. Si el Hub no contesta, el navegador conserva su demo.
Implicados: el Hub (la página de la demo terminada)

### PUBLIC-F34 Retirar las demos que vencen
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. En cuanto pasa su hora, la dirección de la demo contesta «La demo ha terminado», aunque nadie la haya retirado todavía.
2. Cada minuto, el hub retira las demos vencidas: borra los datos de cada una (cada demo tiene su propia base de datos, que se borra entera sin tocar la de ningún otro negocio), los ficheros que se subieron dentro de ella (por ejemplo, fotos) sin tocar los de ningún otro negocio, sus códigos de entrada, su usuario «Demo» y su acceso, y la marca como retirada; un fallo en una no detiene a las demás.
3. Una demo que aún se estaba preparando cuando terminó se retira igual, sin acabar de prepararla.
4. Pasados unos días, la dirección retirada deja de existir del todo.
Entra: las demos cuya hora ha pasado.
Sale: la demo retirada, sin sus datos ni sus ficheros, sin usuario ni forma de entrar.
Si falla: si retirar una falla, también si el almacén no borra sus ficheros, no se da por retirada y se reintenta más tarde, cada vez con más espera; mientras, su dirección ya dice que ha terminado.
Implicados: el Hub (su registro de hubs y su proceso de fondo)

### PUBLIC-F35 De la demo a una cuenta de verdad
Estado: hecho
Actor: visitante
Pantalla: Demo
Pasos:
1. En cualquier estado de la pantalla de la demo la persona tiene «Empieza gratis».
2. Llega a la misma entrada de erplora.com que el resto de botones «Empieza gratis» (PUBLIC-F11), donde se crea la cuenta y su negocio como cualquiera.
Entra: nada.
Sale: nada de la demo pasa a la cuenta: el negocio nace vacío, como avisa la pantalla: «El hub de demostración es tuyo durante 60 minutos; sin cuenta ni tarjeta. Todo lo que escribas desaparece cuando termina.».
Si falla: su demo sigue en marcha hasta que termina, aunque ya tenga cuenta.
Implicados: accounts (la entrada), hubs (el alta del negocio)

### PUBLIC-F37 La demo no cuenta como un negocio
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Una demo no es un negocio de nadie: erplora.com no guarda ninguna, así que no aparece en la lista de negocios, ni en los planes, el cobro, las facturas o el uso.
2. Su principio de dirección, «demo-», está reservado: ningún cliente puede llamar así a su negocio, y un nombre como «Demo Bar» propone «demobar».
3. Una demo nunca se conecta a Hacienda de verdad.
Entra: nada.
Sale: nada.
Si falla: elegir a mano una dirección que empieza por «demo-» se rechaza con «Esta dirección está reservada. Elige otra.».
Implicados: hubs (la dirección del negocio), el Hub (VERIFACTU, la demo siempre a pruebas)

### PUBLIC-F38 Ver el vídeo de una app en su ficha
Estado: hecho
Actor: visitante
Pantalla: Ficha de una app
Pasos:
1. «Resumen» empieza por el vídeo de la app, si lo tiene: una carátula con «Cómo funciona» y su nombre, el botón de reproducir y, debajo, «El vídeo se carga desde YouTube al pulsar.». Es el mismo vídeo y el mismo reproductor que enseña la ayuda de esa app dentro del negocio.
2. Hasta que la persona lo pulsa, la página no pide nada a YouTube ni a Google.
3. Al pulsarlo se reproduce en la propia página, con los subtítulos en el idioma de la página y la pantalla completa; el logotipo y el título del reproductor abren YouTube en otra pestaña.
Entra: el vídeo que la app tiene en el idioma de la página o, si no lo tiene, el que tiene en español.
Sale: nada guardado en erplora.com; el reproductor de YouTube guarda sus ajustes en el navegador de la persona, solo si lo pulsa.
Si falla: una app sin vídeo empieza por su descripción, sin un hueco; sin conexión, la carátula dice «Sin conexión: el vídeo no está disponible»; si el reproductor no llega a cargar, queda un enlace con el nombre del vídeo que lo abre en YouTube en otra pestaña.
Implicados: apps (el vídeo de cada app en el catálogo, APPS-F01), el Hub (BASE-F115, la ayuda que enseña el mismo vídeo)

### PUBLIC-F39 Saber qué tableta, teléfono u ordenador, impresora y cajón comprar
Estado: hecho
Actor: visitante
Pantalla: Dispositivos
Pasos:
1. La entrada Dispositivos del menú, entre Apps y Precios, y la de la columna Producto del pie abren una página que nombra los dispositivos con los que ERPlora funciona tal como salen de la tienda. El bloque de hardware compatible de la página de la app (PUBLIC-F24) enlaza a ella.
2. Arriba, junto al título, la foto del kit (paso 3). Debajo, siete bloques: tabletas, el dock de ERPlora, teléfono, ordenador, impresoras de tiques, cajón portamonedas y soporte a distancia. Un dispositivo solo aparece cuando se ha comprobado que sirve sin nada más; mientras no, no se nombra. Nosotros no vendemos tabletas, impresoras ni cajones: la página los nombra y enlaza las tiendas.
3. La foto del kit es el TPV tal como lo usamos: una tableta de 14 pulgadas sobre el dock de ERPlora, una impresora de tiques iggual y un cajón iggual, sobre fondo transparente. En pantalla ancha va al lado del título y en el móvil, debajo; su texto alternativo la describe en el idioma de la página, y se ve igual de bien con el tema claro y con el oscuro.
4. Tabletas: sirve cualquiera con Android 7 o superior y Google Play, el mismo mínimo que la app de Google Play (paso 6), y la frase bajo el título dice que no hay una lista cerrada de compatibles. Debajo, un solo grupo, «Recomendadas: las que usamos nosotros», con los modelos con los que trabajamos, cada uno con su tamaño de pantalla y «8 GB de RAM o más»: la TECLAST T70 (14 pulgadas) y la Lenovo Idea Tab Plus (12,1 pulgadas).
5. El dock de ERPlora: el soporte de la foto, diseñado y fabricado por nosotros para ERPlora, que no vende nadie más. Una tarjeta con su nombre, la etiqueta «Disponible pronto», sus imágenes y su precio, 45 € + IVA; como todos los precios de la web, es sin IVA, y debajo va la misma nota del IVA que acompaña a los precios de los planes. Las imágenes son dos, sobre fondo transparente y enteras: el dock de tres cuartos, grande, y a su lado, más pequeña, la base por debajo con sus imanes. Mientras no hay fotos del dock impreso son dibujos de su modelo 3D, en el negro mate de la impresión y con los imanes niquelados en su sitio, y su texto alternativo, en el idioma de la página, lo dice («Render del dock de ERPlora con sus imanes»); la página no lo dice con ningún otro texto. Se ven igual de bien con el tema claro y con el oscuro. Mientras no está a la venta no lleva botón de compra ni enlaces a tiendas.
6. Teléfono: sirve cualquiera con un navegador actualizado, Android o iPhone, sin modelos ni enlaces de compra. La frase bajo el título dice que los camareros y el resto del equipo usan su propio teléfono, que ERPlora funciona entero en el móvil y que se recomienda añadirlo a la pantalla de inicio desde el navegador. Dos tarjetas lo explican con sus pasos numerados, cada uno con su icono y los nombres de las opciones tal como los escriben la ayuda oficial de Google Chrome y la de Apple: «En Android (Chrome)»: abre tu hub en Chrome (en el menú lateral del hub, «Ábrelo en el móvil» enseña el código para escanearlo, BASE-F132); toca «Más» (⋮), a la derecha de la barra de direcciones; toca «Instalar y crear acceso directo»; toca «Instalar». «En iPhone (Safari)»: abre tu hub en Safari (el mismo código); toca el botón «Menú de página» (⋯) y después «Compartir» (con las pestañas abajo o arriba, el botón Compartir); toca «Añadir a pantalla de inicio»; activa «Abrir como app web»; toca «Añadir». Las dos acaban con lo que queda: ERPlora en la pantalla de inicio, que se abre a pantalla completa, como una app. Un paso que tiene captura del teléfono la enseña debajo de su texto; sin captura, el paso es su icono y su texto, sin hueco. Una tercera tarjeta, «La app de ERPlora», es para el dispositivo que imprime: pide Android 7 o superior y Google Play, el mínimo que declara la app, y dice que un segundo dispositivo sin impresora propia no necesita la app, porque sus tiques se imprimen en la impresora del dispositivo que tiene la app abierta. Enlaza a la descarga de Android de la página de la app (PUBLIC-F24), que lleva a la app en Google Play; el botón dice «Consíguela en Google Play» cuando la ficha está publicada y «Muy pronto en Google Play» mientras no, igual que en la página de la app. No promete imprimir desde el iPhone, que no tiene app.
7. Ordenador: sirve cualquiera con Windows 10 o superior, sin modelos ni enlaces de compra. Su tarjeta enlaza a la descarga de Windows de la página de la app (PUBLIC-F24), que lleva a la app en Microsoft Store; el botón dice «Consíguela en Microsoft Store» solo cuando la ficha de la tienda está publicada, igual que en la página de la app.
8. Impresoras de tiques, en dos grupos, en este orden, y todas se venden en Amazon.es. En recomendadas, «se enchufan y funcionan», están las de cable que, según el manual de su fabricante, salen de la caja tomando la dirección del router solas y hablan ESC/POS por red: Epson TM-T20IV Ethernet, Epson TM-m30III y Citizen CT-E351 Ethernet. No las hemos probado, y la frase del grupo lo dice («según el fabricante») y cuenta su límite: si el router le cambia la dirección a una, la app no la vuelve a encontrar sola (solo sigue por su MAC a las iggual), así que hay que volver a buscarla en la app o reservarle la dirección en el router. En compatibles, «la app de ERPlora las configura», están las iggual, probadas por nosotros: las de cable (TP8002, TP7001 con RJ45 y TP9000), que la app deja listas desde su botón de configurar la impresora de red, y la TP EASY 80 WiFi, para donde no llega un cable, a la que la app le da la WiFi del negocio desde la tableta; la frase del grupo dice que no hace falta ordenador. Ninguna impresora con WiFi se enchufa y funciona, porque todas necesitan un paso para recibir la clave. Quedan fuera la Epson TM-m50II, que la búsqueda de Amazon.es no devuelve; la Epson TM-T88VII, hasta probarla, porque imprime 512 puntos de ancho y la app dibuja el tique de 80 mm a 576; y la Epson TM-m30III WiFi, hasta que se pruebe en una impresora que la app le da la WiFi.
9. Junto a las impresoras, una frase general: sirve cualquier impresora de 80 mm con ESC/POS por red (puerto 9100) que tome la dirección sola del router, y se recomienda con cable. No se listan las que piden un ordenador para configurarse ni las que no hablan ESC/POS.
10. Cajón portamonedas: la frase del bloque explica qué mirar al elegirlo: el cajón no tiene corriente propia y lo abre la impresora por el cable RJ11 o RJ12; en un cajón de otra marca, su voltaje de apertura (12 V o 24 V) tiene que coincidir con el del puerto de cajón de la impresora, y las impresoras de la página dan 24 V. Un cajón entra solo cuando se ha confirmado que encaja con una impresora de la lista, por conector y por voltaje. En compatibles según el fabricante está la gama iggual IRON, en una sola tarjeta con los enlaces de compra de la gama (paso 11), no a la web de iggual, que no vende al público: la frase de su grupo dice que funcionan tanto con puertos de cajón de 12 V como de 24 V y con todas las impresoras iggual de la página, como confirma iggual por escrito (su solenoide aguanta 12 V y 24 V).
11. Cada tableta, cada impresora y la gama de cajones lleva enlaces de compra a la búsqueda de la tienda con su nombre exacto, nunca a la ficha de un producto: Amazon.es en todas, y PcComponentes y AliExpress solo en las que devuelven. Hoy PcComponentes devuelve la Lenovo Idea Tab Plus, las impresoras y los cajones iggual IRON, y AliExpress, la Lenovo Idea Tab Plus, la iggual TP8002 y la iggual TP9000; ninguna de las dos devuelve la TECLAST T70. Si una tienda no la devuelve buscando su nombre, se busca por su marca y la referencia del fabricante: la iggual TP EASY 80 WiFi, que Amazon.es solo devuelve así, se busca como `iggual IGG319321`. Antes de publicar una tableta, una impresora o un cajón, una persona abre en su navegador cada búsqueda y comprueba que la devuelve a la venta, porque Amazon no deja comprobarlo de forma automática. Son enlaces sin afiliación y se abren en otra pestaña. Si la búsqueda de una tienda no devuelve el modelo, ese enlace no se pone.
12. Soporte a distancia: en la tableta, una videollamada de WhatsApp en la que se comparte la pantalla, con el enlace al WhatsApp de soporte de la web; en un ordenador con Windows, Asistencia rápida de Microsoft y Escritorio remoto de Chrome, con sus enlaces oficiales. Compartir la pantalla se promete solo cuando se ha comprobado en una tableta con Android; si no se puede, la página dice que el equipo guía a la persona por WhatsApp.
Entra: nada; la página no lee datos.
Sale: nada guardado en erplora.com; los enlaces llevan a la tienda o a la herramienta de soporte.
Si falla: nada de qué fallar en erplora.com; si la foto no carga, queda su texto alternativo. Una tienda que cambia el nombre de un modelo hace que su búsqueda no lo encuentre, y entonces ese enlace se corrige o se quita.
Implicados: PUBLIC-F24 (la página de la app enlaza aquí, y los bloques de teléfono y de ordenador enlazan a sus descargas de Android y de Windows), PUBLIC-F18 (el WhatsApp de soporte), el Hub (PRINTING-F25, la app deja lista la impresora de red sin ordenador; PRINTING-F22 y PRINTING-F18, un dispositivo sin impresora de tiques propia imprime por la del negocio, que saca el dispositivo con la app abierta; BASE-F132, dejar el hub en la pantalla de inicio del móvil)

### PUBLIC-F40 Leer las guías para elegir un TPV o un ERP
Estado: hecho
Actor: visitante
Pantalla: Guías
Pasos:
1. Desde la portada (PUBLIC-F01) o la columna Empresa del pie, «Guías» abre «Guías para elegir tu TPV y tu ERP.» con una tarjeta por guía: su título, que es la pregunta que se haría un comprador, y su resumen. Hoy son quince: qué es VeriFactu y qué tiene que hacer un bar, un restaurante o una peluquería; cómo elegir un TPV para un bar o un restaurante; cómo elegir un programa para una peluquería; qué es un ERP modular y cuándo le conviene a una pyme o a un autónomo; qué hace un asistente de IA dentro de un ERP; cómo comparar TPV para hostelería; si hay un TPV gratis para un bar que cumpla con VeriFactu; qué alternativas hay a Revo y Ágora para un bar o un restaurante; qué alternativas hay a Booksy y Fresha para una peluquería; qué alternativa hay a Holded cuando hace falta un TPV; qué programa necesita un local de comida rápida o de comida para llevar; si una app puede hacer de caja registradora en un bar; si un restaurante necesita un ERP o le basta con un TPV; cómo dar cita online en una barbería y cobrar en el mismo programa; y cómo llevar el control horario en un bar o un restaurante.
2. Al tocar una tarjeta se abre la guía: el título y el resumen arriba, la fecha de su última actualización y que la escribe el equipo que desarrolla ERPlora, sus apartados con la pregunta como título, un apartado final con lo que hace ERPlora y sus preguntas frecuentes; al pie, «Todas las guías» vuelve al índice y la llamada final lleva a empezar gratis.
3. De ERPlora, una guía solo cuenta lo que el producto hace hoy y no escribe ninguna cifra de apps, ni los dispositivos, los usuarios o el precio de un plan: enlaza la página de precios. De la normativa, solo lo que dicen la Agencia Tributaria o el BOE, enlazados en sus fuentes; la de VeriFactu da el plazo que la Agencia Tributaria publica hoy. La guía del TPV gratis para un bar dice qué no sirve para un mostrador (la aplicación gratuita de la Agencia Tributaria no emite tiques), qué se paga igual aunque el programa sea gratis y qué pedir a cualquier programa, sin nombrar productos de otros. La comparativa no nombra ni puntúa productos de otros: da los criterios, lo que hay que preguntar a cada proveedor y las respuestas de ERPlora con la fecha en que se comprobaron, y dice que la escribe quien hace ERPlora. Una guía de alternativas sí nombra los otros productos: dice cuándo le conviene más cada uno a quien lee, enlaza su página oficial de precios y lo que publica su fabricante sobre VeriFactu, y no copia ningún precio ni comisión. Las cinco que responden a una búsqueda concreta (la comida rápida, la caja registradora, el ERP para restaurante, la cita online en una barbería y el control horario) llevan las palabras de esa búsqueda en su dirección en español, su título y su primer párrafo; enlazan la ficha de cada app que nombran, la página de su tipo de negocio y las guías vecinas, y cada una de sus fuentes dice el día en que se leyó. La del control horario cita el artículo 34 del Estatuto de los Trabajadores y el Real Decreto-ley que añadió el registro de jornada.
4. Cada guía tiene su dirección en inglés y en español, con las palabras de cada idioma, y se lee entera en el idioma de su dirección.
Entra: las guías que se publican con la web, en inglés y en español.
Sale: nada guardado.
Si falla: una dirección de guía que no existe enseña «Página no encontrada» de la web pública, nunca el panel. Las guías sí se indexan (PUBLIC-F14), a diferencia de la ayuda.
Implicados: PUBLIC-F14 (mapa del sitio, resumen para asistentes y datos estructurados), PUBLIC-F21 (la guía de VeriFactu enlaza la declaración responsable), PUBLIC-F02 (las guías enlazan los planes y precios), PUBLIC-F39 (las guías de TPV enlazan los dispositivos)

## Para quien lo mantiene

- Rutas y vistas: `public/urls.py` (`PUBLIC_PREFIXES`) y un módulo por área: `landing.py` (F01, F07, F11),
  `pricing.py` (F02–F04), `industries.py` (F05), `product.py` (F06, F08), `compliance.py` (F09), `company.py` (F10),
  `store.py` (redirecciones de F12), `language.py` (F13), `seo.py`, `sitemaps.py` y `structured_data.py` (F14),
  `internal_links.py` (las guías que enlazan la portada y cada tipo de negocio),
  `devices.py` (F39: la lista de dispositivos, que se publica con el producto, sus enlaces de compra y el precio del dock;
  la foto del kit, en `public/static/public/img/devices/`), `guides.py` (F40: el registro de guías con su ruta en cada
  idioma y sus fechas; el texto, un markdown por guía e idioma en `docs/<idioma>/guides/<id>.md`, con el `# Título`, el
  resumen debajo y, tras `<!-- faq -->`, cada pregunta como `### Pregunta`: de esas mismas líneas salen las preguntas de
  la página y el bloque `FAQPage`; lo vigila `public/tests/test_guides.py`).
  Plantillas en `public/templates/public/`, catálogo en `public/locale/es/`.
- Importes (F01, F02, F05, F10): todos con `|euros` (`templatetags/money.py`, sobre `base.money.format_euros`), que
  escribe «€29.99» o «29,99 €» según el idioma y quita los céntimos de un importe entero; ninguna plantilla ni
  traducción lleva el «€» puesto a mano (`tests/test_guardrails_amounts.py`).
- Demo (F27–F37): `demo.py`
  sirve `/demo/` (y la misma vista en `/try/`, canónica `/demo/`; GET, nunca crea), `/demo/start/` (POST con CSRF,
  `DEMO_SPAWN_RATELIMIT` por dirección solo si el navegador no tiene demo viva) y `/demo/enter/` (el salto con el
  `state` del Hub y `accounts/hub_login_form.html`). El SaaS no guarda filas de demo: solo `session["demo"]` y el token
  `session["demo_owner"]`, cuyo sha256 identifica al navegador ante el Hub (`hubs.hub_client.create_demo`,
  `create_demo_code`). `DEMO_ENABLED` lo miran las tres vistas. Lo demás es del Hub (`base/`): el registro
  `base.Hub` con `is_demo`, `POST /internal/demos` con `MAX_CONCURRENT_DEMOS` (503 `base.demo_full`), el 410 de una
  demo vencida con su enlace a `/demo/?state=expired`, `reap_demos` en el worker cada `REAPER_INTERVAL_SECONDS` y
  `purge_demo_data`, que borra la BD propia de la demo (`<control>_demo_<hex>`, `DROP DATABASE … WITH (FORCE)`, solo
  esa); una demo sin `db_name` no tiene BD propia que borrar. Tras la BD, `purge_demo_data` borra el prefijo `hub-<hex>/` de esa
  demo en el almacén y ningún otro (`base.files.delete_hub_files`); si el almacén falla, la demo sigue
  `dropping` con el error en su fila y se reintenta. El prefijo `demo-` lo reserva
  `live.slugs` (`validate_hub_slug(allow_demo=…)`) y `hubs.queries.addresses.base_slug` lo normaliza (F37).
- Por flujo, F15–F26: `help.py` y `resources.py` (F15; `/documentation/` es un 301 a `/help/`), `landing.py`
  (F16–F18: `contact_submit` con `reply_to`, el borrador `CONTACT_DRAFT_KEY` en la sesión y los temas
  `CONTACT_TOPICS`), `context_processors.py` (F18: `SUPPORT_EMAIL` y `SUPPORT_WHATSAPP_URL` de settings, y
  `SUPPORT_REPLY_HOURS`), `partials/cookie_banner.html`, `partials/analytics.html`, `cookies.py` e
  `init_cookie_groups` (F19), `legal.py` (F20), `declaracion.py` (F21), `store.py` (F22, F23, F38), `appdist.py` y
  `downloads.py` (F24, F25; la versión es `public.app.release`, que lee `downloads/app/latest/latest.json` del
  bucket que escribe la publicación de ERPlora/app). Los límites del plan Gratis de `/download/` son
  `pricing.free_plan` con el parcial `pricing/_plan_limits.html`, el mismo de la tabla de precios.
- El vídeo de la ficha (F38): `store.store_detail` lo pinta con `components/youtube_video.html`, un enlace a YouTube que
  `frontend/app-videos.ts` sustituye por el `YouTubeEmbed` de `@erplora/ui`, el mismo componente de la ayuda del Hub, en
  un trozo aparte (`frontend/youtube-video.ts`, con Vue) que solo se descarga en una ficha con vídeo. La política de
  seguridad admite el marco de `youtube-nocookie.com` solo en esa respuesta (`live.csp.with_frames` sobre
  `public_policy()`). Lo guardan `public/tests/test_store_video.py`, `frontend/app-videos.test.ts` y
  `tests/e2e/store-video.spec.ts`; lo que dicen la privacidad y las cookies, `public/tests/test_legal_videos.py`.
- Los vídeos de cada tarea de la documentación (F23, paso 3): `apps.app.doc` da, con el HTML, el ancla del título de
  cada tarea con vídeos (`FlowVideosOut`), y el filtro `task_videos` de `templatetags/prose.py` pinta debajo de ese
  título el mismo `components/youtube_video.html`; la respuesta admite el marco de YouTube solo si hay alguno. Lo
  guardan `public/tests/test_store_docs_videos.py`, `public/tests/test_prose.py` y `tests/e2e/store-video.spec.ts`.
- Modo aplicación (F26): la entrada de la SPA (`hubs/frontend/pages/LaunchPage.vue`, `VerifyEmailPage.vue`) enlaza
  los textos con `accounts/frontend/legal.ts` (`?surface=<superficie>` fuera de la web); `context_processors.app_surface`
  lo guarda en la sesión (`public.surface`; `?surface=web` lo quita) y `public_base.html` pinta `partials/app_bar.html`
  en lugar del menú, sin pie, aviso ni analítica. Su «Volver» es una flecha sola, con su nombre y su título
  (`public/tests/test_templates_buttons.py` vigila que ninguna plantilla ponga texto junto a una flecha atrás o una ✕),
  y es un `<a>` de verdad a `/shell/?surface=<superficie>`, con el aspecto del `ion-button` claro al que sustituye
  (`components/app-bar.css`): un `ion-button` no es un enlace hasta que `frontend/public.ts` lo define, y pulsado antes,
  en un dispositivo lento, no hace nada. Cuando el script ya corrió, `setupAppBack` vuelve por el historial a la pantalla
  que abrió el texto. El e2e lo prueba también con los scripts de la página retenidos (`public-web-2.spec.ts`, PUBLIC-F26
  «on a slow device»).
- Botones que llevan a otra página (F11, y todas las páginas públicas): un `<a class="ep-button …">` de verdad, con el
  aspecto del `ion-button` iOS. Solo lo escribe `public/components/button.html`; cada página lo pide en una línea con
  `{% button %}` (`public/templatetags/buttons.py`, con `href`, `label`, `fill`, `size`, `color`, `block` e iconos
  `start_icon` / `end_icon`; `scripts/gen-public-icons.mjs` hornea esos iconos), y los parciales `_cta_actions.html`
  siguen siendo donde se componen. El aspecto es `components/button.css`. Un `ion-button` no es un enlace hasta que
  `frontend/public.ts` lo define, y pulsado antes no hace nada. Siguen siendo `ion-button` los que no
  navegan: envíos de formulario, Aceptar y Rechazar cookies, idioma del pie y «Probar la demo» de la puerta. Lo guardan
  el barrido de `public/tests/test_templates_buttons.py` y los dos e2e de `public-web-buttons.spec.ts` (PUBLIC-F11): pulsar con los
  scripts retenidos y la paridad de estilos calculados frente a un `ion-button` real, en reposo y bajo el puntero.
- Correo de soporte (F18): `SUPPORT_EMAIL` es la única fuente; las páginas de error lo leen con `{% support_email %}`
  (`public/templatetags/support.py`: la 500 se pinta sin contexto) y la SPA con el bloque JSON `support-email` de
  `base/spa.py` (`accounts/frontend/support.ts`).
- Menú del móvil (F11): lo abre y lo cierra el script en línea de `partials/navbar.html`, con el nonce de la respuesta y
  justo después de `</nav>`, no `frontend/public.ts`: ese módulo llega tarde, y en una conexión lenta el toque se
  perdería y, si no llegara, el menú no se abriría nunca. Las tres rayas, la cruz, el fondo, Esc, un enlace y ensanchar la
  ventana hasta la barra de escritorio siguen siendo el contrato, con `aria-expanded` y el foco. Vitest ejecuta el propio
  script de la plantilla (`frontend/public.navbar.test.ts`) y los e2e de `public-web-menu.spec.ts` (PUBLIC-F11) pulsan con los scripts
  retenidos y con ellos ya cargados: un segundo enganche en el módulo cerraría lo que abre el botón. Con el panel abierto,
  el tabulador da la vuelta dentro de él y lo demás de la página queda `inert` hasta cerrarlo: también la marca y
  las tres rayas, que el panel y el fondo tapan, y lo que llegue con el panel ya abierto en una conexión lenta. Vitest lo
  cubre en la CI, que no corre los e2e, y PUBLIC-F11 lo recorre en el navegador, en esos mismos dos estados.
  Las tres rayas y la cruz llevan su nombre también como título, como todo lo que es solo un icono (los enlaces a las redes
  del pie): lo vigila en todas las plantillas `frontend/action-button-labels.test.ts`, que mira también el panel.
- Precios (F02–F04): los planes se leen con `hubs.plan.list`; el ahorro anual es `annual_months_free` (12 menos los
  meses que paga el precio anual, redondeado hacia abajo) y la cabecera usa `common_months_free`. El cobro es
  `billing.services.stripe_sales.plan_sale` y la comprobación de los precios de Stripe al guardar un plan, `plan_price_problems`
  (BILLING-F28). Por encima de Standard la página solo pinta los planes `upgrade_only` (`upgrade_cards`: tarjetas en
  «Más capacidad» y filas de la tabla, sin botón de alta ni página de detalle). Las superficies de las secciones alternan según lo que se
  pinta (`section_surfaces`). Ni la tabla ni las fichas de Gratis, Starter y Standard dicen que el plan incluya los
  locales (`hubs/0021`): la multitienda va desde Pro y se cobra por ubicación. Tampoco venden niveles de
  apps: todos los planes incluyen todas las apps (la palabra de la web es «apps»), la `0021` cambia «All free apps» y
  «free and premium» de Gratis y Starter por «All apps included» y la tabla no tiene fila «Apps included»: `included_level` queda dormido (modelo, Tienda y checkout) para cuando haya un módulo
  `premium`. Bajar de plan no borra ni apaga nada, y lo que excede el plan nuevo (apps activadas, usuarios, archivos) se
  conserva sin poder añadir más (respuesta «switch» del FAQ).
  El resto de la web pública tampoco vende niveles de apps: la cabecera de planes y el ecosistema de la portada, `llms.txt`, las
  descargas, la tienda (sin insignia «Premium» ni filtro de acceso: `?premium=` se ignora y toda app se ofrece a 0 en
  su JSON-LD), los sectores, «Sobre nosotros» y la cláusula 1 de las condiciones dicen que todos los planes incluyen
  todas las apps. La web no lee la marca `premium` (reservada, sin uso hoy).
- El asistente y el agente (F02, F06): `agent_copy.py` escribe la línea de respuestas de cada plan
  (`Plan.agent_replies_per_month`), las cuatro preguntas y lo que el agente no hace nunca, que Características pinta con las
  mismas palabras. Los niveles de más capacidad son `agent_levels` de `hubs.plan.list`, solo los que están a la venta
  (`apps.Module`, «activo» en el admin). Tests: `public/tests/test_agent_copy.py` y
  `tests/e2e/public-assistant-agent.spec.ts`.
- Promesas (F07, F08): las listas de frases
  prohibidas están en `public/tests/test_product.py` (`UNSHIPPED_CLAIMS`, `UNVERIFIED_SECURITY_CLAIMS` y
  `APP_TIER_CLAIMS`, los niveles de apps). `public/tests/test_site_consistency.py` lee todas las páginas ya pintadas, en
  los dos idiomas: un solo correo de soporte, el plan gratuito por su nombre en el idioma de la página, ninguna librería,
  ninguna promesa de que los datos no salen de la UE y ninguna marca de la competencia, salvo en las guías de
  alternativas y en la tarjeta que las enlaza (`public/tests/alternatives.py`). El
  balanceador acepta TLS 1.2 y 1.3 (`ssl_policy` de ERPlora/aws).
- Textos legales (F20, F08): la privacidad nombra a cada encargado que recibe datos y qué recibe, salvo a los proveedores
  de modelos de lenguaje, que van como categoría porque el personal los cambia en el admin. El asistente solo
  recibe texto: no tiene dictado ni lectura en voz alta propios (para hablar, el micrófono del teclado del
  dispositivo), así que §5 no nombra a ningún encargado de audio (`test_legal_privacy.py` prohíbe «Azure» y
  «Microsoft Ireland Operations»). El índice del Hub ya no se calcula con huellas: nada de eso sale del Hub, así que la
  privacidad no nombra a ese proveedor (`test_legal_privacy_assistant.py`). Un servicio que reciba datos nuevos es
  nombrar a su encargado en §5, con lo que recibe y dónde, en la misma entrega. Cambiarlo es cambiar en la misma entrega §5 y §6 de la privacidad, la respuesta «storage» de `/pricing/` y la
  celda del asistente de la portada (`test_legal_privacy_assistant.py`, `test_product.py` y
  `test_landing_data_residency.py`, en `en` y `es`).
  La búsqueda en la web (`assistant/server_tools.py`, ASSISTANT-F14) va a Brave Search: destinatario aparte en §5 y
  fuera de las cláusulas de §6, porque su DPA deja fuera las consultas. Otro proveedor es otro destinatario:
  `test_legal_privacy_assistant.py` cae si `ASSISTANT_SEARCH_URL` deja de ser de Brave. Sus términos, §4(c), piden atar por escrito a cada
  usuario a lo que dice su §3(b): es la línea de «Uso aceptable» de los términos (§8).
- Cumplimiento (F09): `hubs.countries.COUNTRY_NAMES` tiene que casar con `hubs.schemas.common.COUNTRIES` (lo exige un
  test); `FISCAL_SYSTEMS` dice qué sistema fiscal conecta cada país, hoy solo VeriFactu en España. Un país nuevo
  conectado se añade ahí con su app, en la misma entrega.
- Idioma (F13): el pie lleva un formulario por idioma que envía a `/set-language/`; Ionic mueve `aria-current` a la
  sombra del botón, así que el estilo del idioma activo va por `data-current`.
- Pruebas: cada test cita su flujo en el nombre o en el docstring, y cada e2e en su título. Los e2e son
  `tests/e2e/public-web.spec.ts` (F01–F14; capturas `APP-PUBLIC-1-<clave>-<ancho>.png` en `tests/e2e/.artifacts/`),
  con los botones y el menú del móvil de F11 en `public-web-buttons.spec.ts` y `public-web-menu.spec.ts`,
  `tests/e2e/public-web-2.spec.ts` (F15–F28; capturas `APP-PUBLIC-2-<clave>-<ancho>.png`; el servidor público del e2e
  escribe los correos en `.artifacts/public/mail*/`, nunca por SMTP) y `tests/e2e/public-demo.spec.ts` (la demo;
  capturas `APP-PUBLIC-3-<clave>-<ancho>.png`), con `demo-door.spec.ts`. El recorrido entero de la demo contra un Hub de verdad
  es `tests/e2e/demo.spec.ts` del Hub, con este SaaS como su SaaS (README de `tests/e2e/` del Hub, «La demo»).

## Lo que NO hace, a propósito

- No sirve ninguna página en una dirección sin idioma delante: `/pricing/` solo lleva a `/es/precios/` o a
  `/en/pricing/` (PUBLIC-F13), y una dirección con idioma delante no lleva nunca a la del otro idioma.
- No lleva el plan ni el sector elegidos al alta: todo negocio nace en Gratis y el plan se cambia después.
- No tiene página de desarrolladores, marketplace de terceros ni puente local: todas las apps son de ERPlora.
- No cobra ni vende nada en la web pública: el pago está en el panel.
- No vende hardware ni cobra por recomendarlo: los enlaces de compra de la página de dispositivos llevan a la
  búsqueda de una tienda, sin afiliación.
- No vende nada por encima de Standard: los planes de mejora se enseñan, pero se contratan desde la Tienda de un
  negocio que ya paga (el alta los rechaza), y no hay infraestructura dedicada ni planes por contacto.
- No nombra normativas fiscales de países a cuyo sistema no se conecta.
- No pide consentimiento de cookies mientras no mide visitas: las cookies técnicas no lo necesitan.
- No tiene una página de documentación aparte: la documentación es el centro de ayuda y la pestaña de cada app.
- No guarda los mensajes del formulario de contacto: los envía al buzón de soporte.
- La demo no arranca sola al abrir su pantalla: hay que pulsar «Prueba la demo», para que un buscador, una recarga o
  una vista previa del navegador no gasten huecos.
- No pasa nada de la demo a la cuenta que se crea después: el negocio nace vacío.
- No hay forma de pedir una demo sin su pantalla.
