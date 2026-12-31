# Workbook — Negocios (hubs)
Prefijo: HUBS
Alcance MVP: fase 1 (los negocios de cada cuenta de erplora.com: crearlos, esperar a que estén listos, verlos en la lista y entrar en ellos)
Estado de la app: completa (2026-11-01)

> Manual de uso y especificación de la app `hubs` del SaaS (erplora.com). Cuenta cómo se crea un negocio, qué
> pasa mientras se prepara, cómo se ve la lista de negocios y cómo se entra en cada uno desde el navegador o desde
> la aplicación instalada, y cómo se cambian sus ajustes y su dirección web, cómo se elimina y se recupera, qué
> pasa con uno suspendido por impago y qué hace el personal de ERPlora con él, y quién trabaja en cada negocio:
> cómo se invita a una persona, cómo acepta, cómo se le cambia el rol o se la quita y cómo se traspasa la propiedad,
> qué recibe cada negocio de erplora.com (su plan, sus topes, sus aplicaciones de pago y sus personas) y cómo mantiene
> el personal los sectores y tipos de negocio del alta. Esta parte del manual no se publica en la tienda: es la
> referencia del equipo y de la QA.

## Para qué sirve y para quién

Un negocio es el sitio donde se trabaja: su caja, su agenda y sus datos, con su propia dirección web
(`<nombre>.erplora.com`). Una cuenta de erplora.com crea sus negocios, los ve en una lista y entra en ellos sin
volver a escribir la contraseña. Todo negocio nace en el plan Gratis, sin tarjeta; el plan se cambia después.

- Cada cuenta tiene un negocio gratuito; para crear otro, el primero pasa antes a un plan de pago.
- Un negocio recién creado tarda unos segundos en estar listo: mientras tanto se ve «Preparando» y, si la persona
  lo acaba de crear, entra sola en cuanto está listo.
- La aplicación instalada (Windows y Android) empieza en la misma pantalla de entrada que erplora.com y, al abrir
  un negocio, se queda unida a él para usar la impresora, el cajón y el resto del hardware.

Quién la usa:

- **Cualquier persona con cuenta** crea su negocio y entra en los negocios de los que es miembro.
- **El propietario** ve la lista de sus negocios, cambia su dirección web, lo elimina, recupera uno eliminado y
  cambia su plan; con los **administradores**, cambia su nombre, su idioma y su zona horaria.
- El **propietario** y los **administradores** invitan a las personas del negocio, les cambian el rol y las quitan;
  solo el propietario da el rol de administrador y traspasa la propiedad. Un **encargado**, un **empleado** o la
  **gestoría** solo abren el negocio; la gestoría es la asesoría que lleva las cuentas, solo lee y no ocupa plaza del
  plan.
- El **personal de ERPlora** mantiene los planes, los sectores y los tipos de negocio desde el admin y, desde ahí,
  vuelve a mandar a un negocio lo que no recibió y consulta quién tiene acceso a cada negocio.
- El **sistema** manda a cada negocio, tras cada cambio y cada noche, su plan con sus topes, sus aplicaciones de pago,
  sus personas y su estado; el negocio trabaja con esa copia y no pregunta a erplora.com en cada venta.

## Referencia adoptada

- **Shopify y Square**: crear la tienda pide solo el nombre y el país, con la dirección propuesta mientras se
  escribe; la tienda nace en un plan de prueba o gratuito y el plan se elige después
  (https://help.shopify.com/en/manual/intro-to-shopify/initial-setup/sign-up).
- **Vercel y Netlify**: una lista de proyectos con su estado («Building», «Ready», «Error») que cambia sola, y la
  pantalla de espera que entra sola en cuanto está listo (https://vercel.com/docs/deployments).
- **Odoo y Toast**: un solo inicio de sesión para varios negocios, con el último usado arriba y la elección de
  dónde trabajar (https://www.odoo.com/documentation/18.0/applications/general/users.html).
- **Stripe**: los planes y sus precios los mantiene el personal en un panel propio, con el nombre y la descripción
  en cada idioma de venta (https://docs.stripe.com/products-prices/manage-prices).
- **Slack, Squarespace y Odoo**: el dueño cambia la dirección propia del espacio en sus ajustes; la antigua deja de
  servir (https://slack.com/help/articles/201719807).
- **Shopify, Square Online, Toast, Lightspeed, Odoo, Fresha y Vagaro**: el dominio propio se conecta a la web
  pública de la tienda, no al punto de venta, en planes de pago y con el certificado puesto solo
  (https://squareup.com/help/article/6916, https://support.toasttab.com/en/article/Toast-Online-Ordering-Pro-Domains,
  https://www.fresha.com/help-center/knowledge-base/online-presence/109902-manage-your-domains).
- **Shopify y Stripe**: los derechos de una tienda viajan en un aviso tras cada cambio y la aplicación guarda su copia
  local; no pregunta en cada uso (https://shopify.dev/docs/apps/build/webhooks, https://docs.stripe.com/billing/entitlements).
- **Shopify, Square y Toast**: el propietario da acceso a su personal con un rol, y cada rol trae sus permisos; el
  acceso se cambia y se quita desde el mismo sitio, y quien trabaja solo con un PIN en la caja se gestiona dentro
  del punto de venta (https://help.shopify.com/en/manual/your-account/staff-accounts).

## Antes de empezar

- Se entra en erplora.com. En desarrollo, el panel está en el puerto 8001 y cada correo queda en la carpeta de
  correo local en vez de enviarse.
- Para que un negocio pase de «Preparando» a «Activo», el servicio de los negocios tiene que estar en marcha: es
  quien avisa de que está listo.

## Pantallas

### Entrada (erplora.com y la aplicación instalada)
La tarjeta centrada de erplora.com, la misma que abre la aplicación instalada al arrancar. Sin sesión, el
formulario de entrar o crear la cuenta. Con sesión y sin negocios, «Crea tu negocio» con el formulario del alta;
con un negocio, «Hola, …» con el icono «Abrir …» e «Ir al panel»; con varios, «¿Dónde trabajas hoy?» con el último abierto
arriba. Una invitación pendiente sale encima; con varias, un solo aviso dice cuántas son («Tienes 2 invitaciones») y
nombra todos los negocios, y «Ver las invitaciones» lleva a «Te han invitado».

### Crear negocio
El formulario del alta: «Nombre del negocio», «País» (sugerido por el idioma del navegador), «Tipo de negocio
(opcional)», en el que se escribe para buscar («Escribe para buscar»), con «Todavía no lo sé» el primero de su lista y
los tipos por orden alfabético del idioma de la persona, y «Te propondremos una plantilla en el Inicio de tu negocio; el tipo nos ayuda a elegirla. Puedes dejarlo en blanco.» y, debajo del nombre, «Tu dirección será …». En la Entrada va en la tarjeta «Crea tu
negocio»; en **Negocios**, en el diálogo «Crear negocio», bajo «¿Cómo se llama tu negocio?».

### Preparando
La barra en marcha y tres pasos: «Negocio creado», «Preparando tu negocio» (o «Preparando tu negocio: …», con el tipo elegido) y
«Se abre solo al terminar» en la Entrada o «Listo para abrir» en el diálogo. Mientras el personal tiene la plataforma
congelada para una subida de la base, el aviso «Alta en pausa por mantenimiento: tu negocio estará listo en unos
minutos.» explica la espera, con el icono «Comprobar ahora», y no se lee «Suele tardar unos segundos.»; el aviso desaparece solo al
descongelar (y la frase vuelve) o cuando el negocio queda listo.
Si la comprobación no puede hacerse, otro aviso lo dice y deja reintentar.

### Negocios
La portada del panel: la lista de los negocios de la cuenta con «Negocio», «Dirección web», «Estado», «Plan»,
«Rol» y «Último uso», el buscador, el icono «Descargar» (Excel, PDF o CSV), el «+» «Crear negocio» y, por fila, los iconos «Abrir», «Gestionar» y «Recuperar». En el móvil
es la misma tabla: cada fila conserva el nombre y sus iconos, y las columnas que no caben, la primera la dirección web
y la última el estado, se ven al abrir la fila con su flecha. Encima, las invitaciones y las ofertas de propiedad. Una factura sin pagar no sale en la lista: se
avisa en la campana de la barra superior (BILLING-F16).

### Resumen del negocio
La página de cada negocio abre en su Resumen: el plan (con «Mejorar plan» o «Cambiar plan»), el uso y la tarjeta
«En tus dispositivos» con la dirección web del negocio, «Copiar dirección» y las aplicaciones para Windows y
Android.

### Tu negocio se está preparando
La página que enseña la dirección de un negocio que aún se prepara: «Estamos preparando tu negocio» y «Tarda
unos segundos. Esta página se actualiza sola.».

### Ajustes del negocio
La pestaña «Ajustes» de cada negocio. «General»: «Nombre del negocio», «País» (solo texto una vez listo),
«Zona horaria», «Idioma del negocio» y «Dirección web» con su botón de copiar y, para el propietario, el icono «Cambiar
dirección»; «Guardar cambios» se activa al cambiar algo. Debajo, «Dominio propio»: con un plan que lo incluye, el
propietario escribe «Tu dominio» y pulsa «Conectar dominio»; con un dominio, su estado, por qué está parado, los dos
registros CNAME («1. Registro de validación» y «2. Registro que apunta a ERPlora», cada uno con «Copiar el nombre» y
«Copiar el valor»), la revisión de cada hora y el icono «Quitar dominio». Un plan que no lo incluye dice «El plan … no incluye
dominio propio» y «Lo incluye el plan …» con «Ver planes»; un administrador lo ve sin poder cambiarlo. Al final, la «Zona de peligro» con
el icono «Eliminar negocio».

### Cambiar la dirección web
El diálogo de «Cambiar dirección»: «Nueva dirección», debajo «Tu negocio se abrirá en:» con la dirección que dará
y lo que pasa después; «Cambiar dirección» se activa cuando es distinta de la actual.

### admin › Negocios › Planes
La ficha de cada plan para el personal, en su idioma: los textos en inglés y en español, el precio, qué incluye, sus
límites y sus precios de Stripe. Al guardar un cambio en lo que da el plan, el aviso «… negocios con este plan reciben
el cambio en los próximos 15 minutos.».

### admin › Negocios › Sectores y Tipos de negocio
Las dos listas de la taxonomía del alta para el personal, con buscador y filtros, y la ficha de cada una: el código,
el nombre y la descripción en inglés y en español, el icono, el color, el orden y si está activo; en un tipo de
negocio, además, su nombre en una frase en los dos idiomas, su sector y su plantilla («Vertical»).

### Miembros
La pestaña «Miembros» de cada negocio, para el propietario y los administradores: la tabla «Equipo» con «Nombre»
(la fila propia marcada «Tú»), «Correo», «Rol», «Estado» y «Último acceso», el propietario primero, con el icono
«Descargar» (Excel, PDF o CSV) en su barra; por fila, solo
lo que la persona puede hacer con ella: un miembro, «Cambiar rol» y «Quitar»; una invitación, «Reenviar» y
«Cancelar invitación»; y en el menú de la fila, lo demás («Transferir propiedad» y, en una invitación, «Cambiar
rol»). Debajo, las plazas del plan y «¿Qué puede hacer cada uno?»; encima, la
propiedad ofrecida que espera respuesta, con «Retirar la oferta». En el móvil es la misma tabla: cada fila conserva el
nombre y sus acciones, y las columnas que no caben, la primera el correo y la última el estado, se ven al abrir la fila
con su flecha.

### Invitar
El diálogo «Invitar a …»: «Correo», «Rol» y «Mensaje (opcional)», con «Enviamos un correo con el enlace. La
invitación dura 7 días.» y las plazas que quedan; «Enviar invitación» se activa con una dirección.

### Te han invitado
La tarjeta centrada de las invitaciones que esperan respuesta: «Alguien te ha dado acceso a su negocio. Acepta
para entrar.», una tarjeta por negocio con «Te invita … · …» y los iconos «Aceptar y entrar» (✓) y «Rechazar» (✕), y al pie «El
propietario o un administrador del negocio pueden quitarte este acceso.». En **Negocios** y en la Entrada salen las
mismas invitaciones encima de la lista.

### Transferir la propiedad
El diálogo «Transferir …»: a quién se ofrece, que tiene 7 días para aceptarla, que un plan de pago sigue hasta el
final del periodo ya pagado y después lo paga el nuevo propietario con su tarjeta, y el nombre del negocio escrito
para confirmar. Quien la recibe ve en **Negocios** «… te ofrece …»
con los iconos «Aceptar la propiedad» (✓) y «Rechazar» (✕).

### admin › Negocios › Miembros
La lista de accesos para el personal: negocio, persona, rol, cuándo se invitó, cuándo aceptó y su último acceso,
con buscador por negocio o por correo y filtro por rol; solo se consulta.

## Estados de cada pantalla

| Estado | Qué ve la persona |
|---|---|
| Cargando | La lista y la Entrada enseñan su esqueleto; «Crear mi negocio» se apaga mientras va la petición. |
| Vacío | Sin negocios, la lista y la Entrada son el formulario «Crea tu primer negocio» («Gratis y sin tarjeta: solo el nombre y el país.»). Una búsqueda sin resultados: «Nada coincide con la búsqueda» con «Mostrar todo». |
| Error | «No hemos podido cargar tus negocios» con «Reintentar»; un negocio que no se pudo preparar: «Sin preparar» y «No hemos podido prepararlo. Seguimos reintentándolo; si sigue fallando, avísanos.». |
| Preparando | La fila dice «Preparando» y «Listo en unos segundos»; «Abrir» espera hasta que el negocio está listo. |
| Sin conexión | «Reconectando… lo que ves puede tener unos segundos de retraso.» mientras vuelve la conexión en vivo. |
| Sin permiso | Un negocio de otra cuenta no existe para esa persona: no se lista ni se abre, y su dirección dice «No encontramos este negocio», sin «Reintentar». Un encargado, un empleado o la gestoría que llega a la página de su negocio ve «No tienes permiso para gestionar este negocio». |

## Flujos

| ID | Flujo | Estado |
|---|---|---|
| HUBS-F01 | Crear el negocio gratuito con una sola pregunta | hecho |
| HUBS-F02 | Crear el negocio gratuito desde la aplicación instalada | hecho |
| HUBS-F03 | Contratar un negocio de pago | hecho |
| HUBS-F04 | Esperar a que el negocio esté listo y entrar solo | hecho |
| HUBS-F05 | Mantener los planes en el admin | hecho |
| HUBS-F06 | Ver «tu negocio se está preparando» | hecho |
| HUBS-F07 | Dar el negocio por listo | hecho |
| HUBS-F08 | Reintentar lo que el negocio no recibió | hecho |
| HUBS-F09 | Ver la lista de negocios | hecho |
| HUBS-F10 | Ver la portada del panel | hecho |
| HUBS-F11 | Entrar en un negocio desde erplora.com | hecho |
| HUBS-F12 | Elegir el negocio en la aplicación instalada | hecho |
| HUBS-F13 | Abrir el negocio en otro dispositivo | hecho |
| HUBS-F14 | Ver los negocios por la API | hecho |
| HUBS-F15 | Cambiar el nombre, el idioma y la zona horaria del negocio | hecho |
| HUBS-F16 | Cambiar la dirección web del negocio | hecho |
| HUBS-F17 | Conectar un dominio propio a la web del negocio | hecho |
| HUBS-F18 | Eliminar un negocio | hecho |
| HUBS-F19 | Recuperar un negocio eliminado | hecho |
| HUBS-F20 | Avisar y dar de baja un negocio suspendido por impago | hecho |
| HUBS-F21 | Ver el estado y el uso de un negocio | hecho |
| HUBS-F22 | Recoger cada noche el uso de cada negocio | hecho |
| HUBS-F23 | Actuar el personal de ERPlora sobre un negocio desde el admin | hecho |
| HUBS-F24 | Invitar a una persona a un negocio | hecho |
| HUBS-F25 | Aceptar o rechazar una invitación a un negocio | hecho |
| HUBS-F26 | Cambiar el rol de una persona en un negocio | hecho |
| HUBS-F27 | Quitar a una persona de un negocio | hecho |
| HUBS-F28 | Traspasar la propiedad de un negocio | hecho |
| HUBS-F29 | Ver las personas de un negocio | hecho |
| HUBS-F30 | Consultar los accesos de las personas en el admin | hecho |
| HUBS-F31 | Mandar a cada negocio su plan, sus aplicaciones y sus personas | hecho |
| HUBS-F32 | Aplicar los topes de personas y de dispositivos del plan | hecho |
| HUBS-F33 | Dar al negocio los mensajes del asistente de su plan | hecho |
| HUBS-F34 | Decir al negocio qué aplicaciones de pago puede usar y por qué | hecho |
| HUBS-F35 | Reconocer al servicio de los negocios cuando llama a erplora.com | hecho |
| HUBS-F36 | Mantener los sectores y los tipos de negocio en el admin | hecho |
| HUBS-F37 | Leer los sectores y los tipos de negocio | hecho |
| HUBS-F38 | Entrar como soporte en la app de un negocio que lo permite | hecho |
| HUBS-F39 | Dar de alta el negocio propio de ERPlora y llevar a sus personas | hecho |
| HUBS-F40 | Descargar una lista del panel en Excel, PDF o CSV | hecho |
| HUBS-F41 | Dar al negocio las respuestas del agente de su plan | parcial |

### HUBS-F01 Crear el negocio gratuito con una sola pregunta
Estado: hecho
Actor: cualquier persona con cuenta
Pantalla: Entrada › Crear negocio
Pasos:
1. Tras crear la cuenta y entrar sin ningún negocio, la Entrada enseña «Crea tu negocio» («Gratis y sin tarjeta: solo el nombre y el país.»).
2. Escribe el «Nombre del negocio»; debajo aparece «Tu dirección será …» con la dirección que propone el nombre. El «País» viene sugerido por el idioma del navegador. En el «Tipo de negocio (opcional)» escribe parte del nombre («pelu») y la lista se queda con los tipos que lo contienen; sin escribir, la lista enseña «Todavía no lo sé» el primero y los tipos por orden alfabético de su idioma. Puede dejarlo vacío o elegir «Todavía no lo sé»; debajo avisa de que el Inicio del negocio le propondrá una plantilla y de que el tipo ayuda a elegirla.
3. Pulsa «Crear mi negocio»: sale «Negocio creado: …» y la tarjeta pasa a **Preparando** (HUBS-F04).
Entra: el nombre, el país (uno de los 27 de la Unión Europea en los que vende ERPlora) y, si la persona lo sabe, el tipo de negocio; la sesión de la cuenta.
Sale: el negocio en el plan Gratis (sin tarjeta y sin prueba), en el idioma de la cuenta (ACCOUNTS-F22), con la persona como propietaria, su dirección sacada del nombre (si está cogida se numera, `bar-manolo-2`; una palabra reservada se completa sola) y quién paga, con el país del negocio. El servicio de los negocios recibe el alta en cuanto se guarda y, con el tipo de negocio, su plantilla: «Restaurante» para restaurantes, bares y cafeterías; «Peluquería» para peluquerías y barberías; «Facturación» (Clientes, Impuestos y Facturación, sin el TPV) para las empresas de servicios: asesorías, consultorías, servicios informáticos, despachos de abogados, agencias de marketing, constructoras, servicios del hogar, instaladores, mantenimiento, limpieza, administración de fincas e inmobiliarias; «Distribución» (Pedidos de venta, Clientes, Tarifas, Inventario, Facturación e Impuestos, sin el TPV) para los distribuidores mayoristas. El negocio nace con todas las apps apagadas: su Inicio propone empezar con una plantilla, primero la de su tipo si la hay (BASE-F38), o encenderlas una a una. Anota `hubs.business.created`.
Si falla: sin nombre, «Escribe el nombre de tu negocio.» y no se manda nada; un país fuera de la lista, el error en el campo. Si la cuenta ya tiene su negocio gratuito, no crea otro: el diálogo dice «Ya tienes un negocio gratuito» y ofrece «Cambiar el plan de …»; pedido al asistente del panel, no enseña su tarjeta y dice que se cambie el plan del negocio que ya tiene (ASSISTANT-F25). Sin el plan Gratis disponible, «Ahora mismo no se pueden crear negocios. Inténtalo dentro de unos minutos.». Una cuenta del personal de ERPlora no crea negocios. Dos pulsaciones seguidas crean uno solo.
Implicados: accounts (la cuenta y la Entrada), el negocio (recibe su alta; BASE-F38: propone la plantilla en su Inicio), el asistente del panel (ASSISTANT-F25)

### HUBS-F02 Crear el negocio gratuito desde la aplicación instalada
Estado: hecho
Actor: cualquier persona con cuenta
Pantalla: Entrada (en la aplicación instalada) › Crear negocio
Pasos:
1. La aplicación recién instalada arranca en la Entrada de erplora.com; sin sesión, la persona entra o crea su cuenta ahí mismo.
2. Sin ningún negocio, la Entrada enseña «Crea tu negocio» con el mismo formulario de HUBS-F01 (nombre, país y tipo opcional, con la dirección propuesta mientras escribe).
3. Pulsa «Crear mi negocio»: la tarjeta pasa a **Preparando** y, cuando el negocio está listo, la aplicación entra sola en él y se queda unida a ese negocio (HUBS-F12).
Entra: lo mismo que HUBS-F01.
Sale: lo mismo que HUBS-F01, con el país y el tipo de negocio que la persona elige.
Si falla: los mismos avisos que HUBS-F01. Dentro de la aplicación no se vende nada: para cambiar de plan dice «Para cambiar de plan o añadir módulos, entra en erplora.com desde el navegador.».
Implicados: accounts (la Entrada), la aplicación instalada (arranca en la Entrada y se une al negocio)

### HUBS-F03 Contratar un negocio de pago
Estado: hecho
Actor: propietario, integración
Pantalla: Negocios › Crear negocio, Resumen del negocio, Tienda
Pasos:
1. En **Negocios**, el «+» «Crear negocio» abre el diálogo con el formulario de HUBS-F01; el negocio nace en Gratis.
2. En el Resumen del negocio, la tarjeta del plan ofrece «Mejorar plan», que abre la Tienda con ese negocio elegido.
3. Elige el plan y el periodo y paga con el pago seguro de Stripe (BILLING-F07 y BILLING-F08); el negocio sigue funcionando todo el tiempo y cambia de plan en cuanto Stripe lo confirma.
4. Una integración hace lo mismo con la sesión de la cuenta: crea el negocio y después empieza su pago.
Entra: lo mismo que HUBS-F01 y, para pagar, el plan, el periodo, los datos de facturación y la tarjeta.
Sale: el negocio creado como en HUBS-F01 y, al pagar, su suscripción de pago (`hubs.subscription.changed`), con el plan nuevo enviado al negocio.
Si falla: los mismos avisos que HUBS-F01 al crear y los de BILLING-F08 al pagar; si la persona cierra el pago, no se cobra nada y el negocio sigue en Gratis, funcionando. La segunda empresa de una cuenta se crea después de pasar la primera a un plan de pago.
Implicados: billing (el pago y el plan), el negocio (recibe su plan)

### HUBS-F04 Esperar a que el negocio esté listo y entrar solo
Estado: hecho
Actor: propietario
Pantalla: Preparando
Pasos:
1. Tras «Crear mi negocio», la Entrada enseña «Preparando …» («Suele tardar unos segundos.», salvo en una pausa por mantenimiento: ver «Si falla») con la barra y los tres pasos; en **Negocios**, el diálogo enseña lo mismo y la fila dice «Preparando».
2. La pantalla se actualiza sola: no hace falta recargar ni quedarse («Ir al panel mientras tanto»).
3. Cuando el negocio está listo, la Entrada lleva a la persona dentro del negocio sin volver a pedir la contraseña; el diálogo de **Negocios** dice «Tu negocio está listo» con «Ir a mis negocios» y el icono «Abrir negocio».
4. Al propietario le llega además el correo «… ya está listo» con el enlace para abrirlo y el de su página en el panel.
Entra: el aviso de que el negocio está listo (HUBS-F07).
Sale: la entrada en el negocio con un pase de un solo uso, que nunca viaja en la dirección; el correo «ya está listo», una sola vez.
Si falla: si el negocio no se pudo preparar, la pantalla dice «No se ha podido preparar» y «Hemos guardado …, pero no se ha podido preparar. Seguimos reintentándolo; si sigue fallando, avísanos.», y entra sola si el reintento (HUBS-F08) lo arregla. Mientras el personal tiene la plataforma congelada para una subida de la base, la tarjeta y la fila dicen «Alta en pausa por mantenimiento: tu negocio estará listo en unos minutos.», con el icono «Comprobar ahora», y ni la Entrada ni el diálogo de **Negocios** dicen «Suele tardar unos segundos.» hasta que se levanta; es una pausa, nunca un fallo de preparación, y desaparece sola al descongelar o cuando el negocio queda listo. Si la comprobación no puede hacerse, un aviso lo dice y deja reintentar. Con varios negocios no entra sola en ninguno: la persona elige.
Implicados: accounts (el salto al negocio), el negocio (avisa de que está listo)

### HUBS-F05 Mantener los planes en el admin
Estado: hecho
Actor: personal de ERPlora
Pantalla: admin › Negocios › Planes
Pasos:
1. El personal abre la lista de planes, busca por identificador o nombre y filtra por «activo», «solo como mejora» o «interno».
2. En la ficha de un plan escribe su nombre, su descripción, las líneas de su tarjeta y su distintivo en inglés y en español, su precio mensual y anual, qué incluye (nivel de módulos, soporte, dominio propio, negocios, dispositivos y personas), los límites de su base de datos, los mensajes del asistente al mes, las respuestas del agente al mes y sus precios de Stripe.
3. Guarda: el cliente ve los textos en su idioma (el inglés cuando falta el español) en la Tienda y en la web de precios.
Entra: lo que escribe el personal.
Sale: el plan, con cada texto en inglés y en español. Gratis se ofrece al darse de alta y sin prueba; Pro, Enterprise y Max solo como mejora; un plan interno solo se ofrece al negocio que el personal marca en el admin (HUBS-F23).
Si falla: un precio que Stripe rechaza no se guarda y el plan se queda como estaba; sin Stripe, se guarda y avisa de que no se ha comprobado. Una cuenta sin la marca de personal no entra en el admin.
Implicados: billing (los precios en Stripe, BILLING-F28), public (la web de precios)

### HUBS-F06 Ver «tu negocio se está preparando»
Estado: hecho
Actor: cualquiera
Pantalla: Tu negocio se está preparando
Pasos:
1. Quien abre la dirección de un negocio que aún se prepara ve «Estamos preparando tu negocio» y «Tarda unos segundos. Esta página se actualiza sola.».
2. La página vuelve a mirar cada pocos segundos y, en cuanto el negocio está listo, enseña el negocio (o su entrada, sin sesión).
Entra: la dirección del negocio.
Sale: nada; la página no cambia el negocio.
Si falla: una dirección que no es de ningún negocio dice que no existe; la de un negocio eliminado dice que ya no está, con el camino de vuelta a erplora.com.
Implicados: el negocio (sirve la página)

### HUBS-F07 Dar el negocio por listo
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Cuando el negocio termina de prepararse, avisa a erplora.com con una llamada firmada.
2. erplora.com lo pasa de «Preparando» a «Activo», apunta la hora y las pantallas de su propietario cambian solas.
3. Al propietario le llega el correo «… ya está listo», una sola vez.
Entra: el aviso firmado del negocio.
Sale: el negocio activo y la hora en que quedó listo; `hubs.business.ready`; el correo, tras guardar.
Si falla: un aviso sin firma válida, de otro negocio o de un negocio desconocido se rechaza y no cambia nada. Un negocio que se eliminó o se suspendió mientras tanto se queda como estaba y no se anuncia. Si el aviso no llega, la siguiente pasada de HUBS-F08 pregunta al negocio por un alta que lleva más de 2 minutos sin él.
Implicados: el negocio (manda el aviso)

### HUBS-F08 Reintentar lo que el negocio no recibió
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Cada 15 minutos, erplora.com busca lo que el servicio de los negocios aún no ha recibido: un alta, una baja, una recuperación o el estado más reciente de un negocio.
2. Se lo vuelve a mandar y, a un alta que lleva más de 2 minutos sin el aviso de «listo», le pregunta cómo va: si ya está listo, la da por lista; si el servicio no la conoce, la manda otra vez. Si la plataforma está congelada, guarda esa pausa real y la publica en la lista y en la ficha; al descongelar la borra, sin cambiar la versión de la foto del negocio.
3. Apunta en el registro cuánto entregó, cuánto quedó pendiente y cuánto rechazó el negocio. La acción «Comprobar ahora» de HUBS-F04 hace esta misma consulta y recuperación al momento.
Entra: los negocios con algo pendiente.
Sale: lo entregado, marcado como entregado; lo que falla queda pendiente para la siguiente pasada.
Si falla: un negocio que falla no para la pasada; la pasada termina con error si algo quedó pendiente, sin conexión o rechazado, y ese error salta como alarma. Dos pasadas a la vez no se pisan: la segunda sale sin hacer nada.
Implicados: el negocio (recibe lo pendiente)

### HUBS-F09 Ver la lista de negocios
Estado: hecho
Actor: propietario, administrador, encargado, empleado, gestoría
Pantalla: Negocios
Pasos:
1. En el menú, «Negocios» abre la lista de los negocios de la cuenta, el último abierto primero; las direcciones viejas del panel de negocios llevan aquí.
2. Cada fila enseña el negocio (enlace a su página), su dirección web, su «Estado» («Activo», «Preparando», «Pago pendiente», «Suspendido», «En eliminación»), con el porqué y la fecha cuando importa («Eliminado. Puedes recuperarlo hasta el …»; un negocio activo con un mantenimiento programado para su madrugada, «Mantenimiento programado: el negocio no estará disponible mientras dure, a partir del …», con el día y la hora en la zona horaria del negocio), su «Plan», el «Rol» de la persona y su «Último uso».
3. Busca por nombre o dirección web, ordena por «Negocio», «Estado» o «Último uso» pulsando su cabecera y abre la acción de la fila: «Abrir», «Gestionar» (propietario y administradores) o «Recuperar» (el propietario, un negocio eliminado dentro de sus 90 días). «Descargar» baja la lista tal como está buscada y ordenada en Excel, PDF o CSV (HUBS-F40).
4. La lista cambia sola cuando un negocio pasa a estar listo, cambia de plan o de personas, sin recargar. El aviso del mantenimiento programado llega como mucho un cuarto de hora después de que el equipo de ERPlora lo programe, y se va cuando empieza o cuando lo cancela.
Entra: los negocios de los que la persona es miembro con la invitación aceptada.
Sale: nada; la lista se mantiene al día sola.
Si falla: sin negocios, «Crea tu primer negocio» con el formulario del alta; una búsqueda sin resultados, «Nada coincide con la búsqueda» con «Mostrar todo»; sin conexión, el error con «Reintentar», nunca una lista vacía. Un negocio purgado ya no sale.
Implicados: billing (el plan de cada fila y si tiene el pago pendiente), HUBS-F40 (la descarga de la lista)

### HUBS-F10 Ver la portada del panel
Estado: hecho
Actor: propietario, administrador, encargado, empleado, gestoría
Pantalla: Negocios
Pasos:
1. Desde la Entrada, «Ir al panel» abre **Negocios**, la portada del panel, con el menú «Negocios», «Tienda», «Facturación» y «Cuenta».
2. Arriba ve lo que espera respuesta (invitaciones y ofertas de propiedad) y debajo todos sus negocios con su plan, su estado y su último uso (HUBS-F09). Una factura sin pagar se avisa en la campana de la barra superior, en todas las pantallas del panel (BILLING-F16).
3. Sin negocios, la portada es «Crea tu primer negocio»; la dirección vieja de la vista general lleva aquí.
Entra: los negocios de la cuenta.
Sale: nada.
Si falla: los estados de la lista de negocios (HUBS-F09).
Implicados: billing (Facturación), accounts (Cuenta)

### HUBS-F11 Entrar en un negocio desde erplora.com
Estado: hecho
Actor: propietario, administrador, encargado, empleado, gestoría
Pantalla: Entrada, Negocios
Pasos:
1. En la Entrada (con uno o varios negocios) o en **Negocios**, la persona pulsa el icono «Abrir» de su negocio («Abriendo …»).
2. El navegador va a la dirección del negocio, que pide a erplora.com el pase de entrada con la sesión ya abierta, sin volver a pedir la contraseña.
3. Entra en el negocio ya identificada; erplora.com recuerda ese negocio como el último abierto y la Entrada lo pone arriba la próxima vez.
4. Desde una invitación, el icono «Aceptar y entrar» acepta y entra igual.
Entra: la persona miembro del negocio y su sesión.
Sale: la entrada en el negocio con un pase de un solo uso que nunca viaja en la dirección; el negocio como último abierto (`hubs.business.opened`).
Si falla: un negocio que se prepara, suspendido o eliminado no se abre y la fila dice por qué; uno con un pago pendiente sigue abriendo. Un negocio de otra cuenta o una invitación sin aceptar no se abren. A una cuenta con el segundo paso de entrada, erplora.com se lo pide antes de dar el pase.
Implicados: accounts (el pase de entrada), el negocio (abre su sesión)

### HUBS-F12 Elegir el negocio en la aplicación instalada
Estado: hecho
Actor: propietario, administrador, encargado, empleado, gestoría
Pantalla: Entrada (en la aplicación instalada)
Pasos:
1. La aplicación sin negocio recordado (o tras «Cambiar de negocio») abre la Entrada: con un negocio, el icono «Abrir …»; con varios, «¿Dónde trabajas hoy?» con el último abierto arriba y el estado de cada uno.
2. La persona pulsa el icono «Abrir» del negocio en el que quiere trabajar.
3. La aplicación va al negocio, entra sin pedir otra vez la contraseña y se queda unida a él: desde ese momento la impresora, el cajón y el resto del hardware responden solo a ese negocio.
4. La próxima vez la aplicación arranca directamente en el negocio recordado.
Entra: los negocios de los que la persona es miembro.
Sale: lo mismo que HUBS-F11, y la aplicación unida a ese negocio; nunca a una dirección que no sea de un negocio de ERPlora.
Si falla: un negocio de otra cuenta no se encuentra; uno que no abre ahora (se prepara, suspendido, eliminado) vuelve a la Entrada, que dice por qué. Sin sesión, la Entrada pide entrar y vuelve después al negocio. La Entrada nunca entra sola en un negocio ya existente: siempre elige la persona.
Implicados: accounts (el pase de entrada), la aplicación instalada (se une al negocio), el negocio

### HUBS-F13 Abrir el negocio en otro dispositivo
Estado: hecho
Actor: propietario, administrador
Pantalla: Resumen del negocio › En tus dispositivos
Pasos:
1. En la página del negocio, el Resumen enseña la tarjeta «En tus dispositivos» («Entra desde cualquier sitio»).
2. La persona copia la «Dirección web del negocio» con «Copiar dirección» y la abre en el navegador de la caja, la tableta o el móvil, o descarga la «App para Windows» o la «App para Android».
3. En el otro dispositivo entra con su cuenta como siempre (HUBS-F11).
Entra: la dirección web del negocio.
Sale: nada; la tarjeta solo comparte la dirección.
Si falla: si el navegador no deja copiar, «No se ha podido copiar la dirección. Selecciónala y cópiala a mano.». Dentro de la aplicación no salen las descargas: la tarjeta habla de los otros dispositivos.
Implicados: public (las descargas de las aplicaciones)

### HUBS-F14 Ver los negocios por la API
Estado: hecho
Actor: propietario, integración
Pantalla: ninguna
Pasos:
1. Con la sesión de su cuenta, o con una clave de API de lectura de Negocios de esa cuenta, una integración pide la lista de los negocios, con el mismo orden, búsqueda y páginas que la pantalla.
2. Pide la ficha de uno de ellos, con su estado, su plan, sus personas y lo que puede hacer.
Entra: la sesión o la clave de API de la cuenta.
Sale: los mismos datos que enseña el panel; nada se guarda.
Si falla: sin sesión ni clave, la petición se rechaza; una clave sin permiso de lectura de Negocios también; un negocio de otra cuenta no se encuentra. Las claves solo leen: crear o cambiar un negocio pide la sesión.
Implicados: accounts (las claves de API)

### HUBS-F15 Cambiar el nombre, el idioma y la zona horaria del negocio
Estado: hecho
Actor: propietario, administrador
Pantalla: Ajustes del negocio
Pasos:
1. En la página del negocio abre «Ajustes»: «General» enseña el negocio tal como está.
2. Cambia el «Nombre del negocio», la «Zona horaria» o el «Idioma del negocio» (el «País» solo cambia mientras el negocio se prepara) y pulsa «Guardar cambios»: sale «Cambios guardados». Las zonas horarias se eligen por su ciudad, en el idioma de la cuenta y en orden alfabético («Canarias», «Lisboa», «Viena»).
3. El negocio recibe el nombre nuevo para su pantalla y sus tiques, sin que nadie haga nada más.
Entra: el nombre, el idioma y la zona horaria; la sesión de la cuenta.
Sale: el negocio con lo cambiado, solo lo que cambió, y el negocio avisado tras guardar. Anota `hubs.business.updated`.
Si falla: un nombre vacío no se guarda y se dice en el campo; un país distinto en un negocio ya listo, «El país no cambia una vez listo el negocio: sus facturas son de un país.». Un gerente o un empleado no lo cambian, y un negocio eliminado tampoco. Sin conexión con el negocio, el cambio queda guardado y se le vuelve a mandar (HUBS-F08). La dirección postal y los datos de los tiques se cambian dentro del negocio.
Implicados: el negocio (recibe el nombre, el idioma y la zona horaria)

### HUBS-F16 Cambiar la dirección web del negocio
Estado: hecho
Actor: propietario
Pantalla: Ajustes del negocio › Cambiar la dirección web
Pasos:
1. En «Ajustes», junto a la «Dirección web», el propietario pulsa el icono «Cambiar dirección».
2. Escribe la «Nueva dirección»; debajo, «Tu negocio se abrirá en:» con la dirección que dará, y el diálogo dice qué pasa: «Tus dispositivos y erplora.com te llevan a la nueva dirección.», «La dirección antigua deja de abrir el negocio: los enlaces y códigos QR con ella dejan de funcionar.» y «Nadie más puede quedarse con la dirección antigua mientras sea la última que tuviste.».
3. Pulsa «Cambiar dirección»: sale «El negocio se abre ahora en …» y la página enseña la nueva.
Entra: la nueva dirección; la sesión del propietario.
Sale: el negocio en su nueva dirección, que el negocio recibe en cuanto se guarda, y la entrada desde erplora.com y desde la aplicación instalada hacia ella; la antigua queda reservada para él. Anota `hubs.business.address_changed`.
Si falla: una dirección reservada, «Esta dirección está reservada. Elige otra.»; una que tiene otro negocio, «Esta dirección ya está ocupada. Elige otra.»; una con un guion al principio o al final, un espacio en medio, la ñ, tildes u otros signos, o con menos de tres caracteres, el error en el campo y «Revisa los datos marcados.» arriba, que se quita en cuanto la corriges y vuelve si el siguiente intento se rechaza. Las mayúsculas y los espacios al principio o al final no son un error: «Tu negocio se abrirá en:» ya enseña la dirección en minúsculas y sin esos espacios, y es la que se guarda. La misma dirección no cambia nada. Solo el propietario la cambia; un negocio eliminado no.
Implicados: el negocio (recibe su nueva dirección), accounts (la entrada a la nueva dirección)

### HUBS-F17 Conectar un dominio propio a la web del negocio
Estado: hecho
Actor: propietario
Pantalla: Ajustes del negocio › Dominio propio
Pasos:
1. El propietario de un negocio con un plan que incluye dominio propio escribe el suyo en «Tu dominio», por ejemplo www.minegocio.es, y pulsa «Conectar dominio»; erplora.com le da los dos registros CNAME que tiene que crear en su proveedor, cada uno con su nombre y su valor para copiar: «1. Registro de validación» y «2. Registro que apunta a ERPlora».
2. Primero crea el de validación, que se queda para siempre porque renueva el certificado. Cuando ACM lo ve, el certificado se emite y erplora.com lo pone en la entrada de ERPlora.
3. Con el certificado puesto crea el segundo, que apunta al nombre de ese negocio. Cuando la comprobación de cada hora lo ve, el negocio sirve su web por ese dominio y, si responde bien, el dominio queda activo.
4. Cada hora vuelve a mirarlo y la pantalla dice cuándo fue la última vez; si deja de apuntar bien o de servirse tres veces seguidas, avisa al propietario por correo y lo deja de servir. Mientras tanto la pantalla cuenta los fallos seguidos. Cuando el registro vuelve, el dominio vuelve solo.
5. Para quitarlo pulsa el icono «Quitar dominio» y lo confirma en «Quitar …»: deja de servirse, se borra su certificado y el nombre queda libre.
Entra: el dominio del propietario y los dos registros de su proveedor.
Sale: la web pública del negocio en su dominio, con su certificado.
Si falla: lo que erplora.com no acepta del nombre se dice en el propio campo («Ese dominio es de ERPlora. Escribe el tuyo.»). Un dominio que no apunta a ERPlora se queda sin activar y se dice qué registro falta. Un dominio raíz (minegocio.es) no se ofrece, porque ni admite CNAME ni la entrada tiene IP fija: se conecta www y el raíz se redirige en el proveedor. Mientras los dominios propios no estén disponibles, ningún plan los conecta: la tarjeta dice «Los dominios propios todavía no están disponibles.», sin formulario ni «Ver planes», y el asistente del panel contesta lo mismo, sin mandar a cambiar de plan. Un plan que no lo incluye no lo ofrece: dice «El plan … no incluye dominio propio» y «Lo incluye el plan …», el primero a la venta que lo incluye y que no es de mejora (si no se puede saber o no hay ninguno, «Cambia a un plan que lo incluya…»), con «Ver planes», sin formulario; y al bajar a uno así se deja de servir y vuelve al subir. Sin sitio para más certificados, el dominio espera y se reintenta cada hora, y lo ya activo no se entera. Un certificado rechazado o sin validar en 72 horas hay que volver a pedirlo: el dominio sin conectar vuelve al campo para pedirlo otra vez con «Conectar dominio». Si el DNS, AWS o el Hub no responden, no cuenta como fallo y se reintenta. La aplicación y la entrada al negocio siguen en su dirección de erplora.com.
Implicados: website (la web pública del negocio), el negocio (BASE-F110: sirve la web por su dominio), public (PUBLIC-F02, PUBLIC-F07: Planes y precios y los términos lo anuncian en los planes que lo incluyen), billing (la Tienda lo dice en esos planes)

### HUBS-F18 Eliminar un negocio
Estado: hecho
Actor: propietario, integración
Pantalla: Ajustes del negocio › Zona de peligro
Pasos:
1. En «Ajustes», en la «Zona de peligro», el propietario pulsa el icono «Eliminar negocio»; el diálogo «Eliminar …» dice «Deja de funcionar ahora mismo para todos. Puedes recuperarlo durante 90 días; después se borra para siempre, salvo sus documentos fiscales.», «Sus ventas, facturas y demás documentos fiscales se guardan 6 años, como exige la ley, en un archivo que nadie puede modificar ni borrar.» y «Su plan se cancela ahora: si lo recuperas, vuelve en Gratis.».
2. Escribe el nombre del negocio en «Nombre del negocio» y pulsa «Eliminar negocio»: sale «Negocio eliminado: …. Puedes recuperarlo hasta el ….».
3. La página dice «Se eliminará para siempre el …», que una vez borrado solo se guardan sus documentos fiscales, durante 6 años, y el icono «Recuperar negocio», la flecha atrás; debajo, «Descargar los datos»: cada copia completa de sus datos con su fecha, «Al eliminarlo» y su tamaño, y el icono «Descargar la copia del …». Al propietario le llega el correo con esa fecha, que dice lo mismo de sus documentos fiscales, y «Descarga una copia completa de sus datos: …», que lleva a esa página; cuando la copia está lista, otro correo: «La copia de los datos de … está lista».
4. Una integración con la sesión de la cuenta hace lo mismo, con el nombre escrito; una clave de API no elimina.
Entra: el nombre escrito otra vez; la sesión del propietario.
Sale: el negocio eliminado, que deja de abrirse al momento para todos y a los 90 días se borra para siempre, salvo sus documentos fiscales, que el negocio guarda 6 años en su archivo fiscal (BASE-F109); su plan vuelve a Gratis y lo que se cobraba en Stripe se cancela en la pasada siguiente, sin factura final; hasta entonces, Facturación › Suscripciones lo enseña «En eliminación», sin próxima factura (BILLING-F23); el negocio recibe la baja tras guardar. Anota `hubs.business.deleted`.
Si falla: un nombre que no coincide no elimina nada (da igual en mayúsculas o con espacios alrededor); eliminarlo dos veces, «Este negocio se ha eliminado.». Solo el propietario lo elimina y descarga sus datos. Sin copia todavía, «La copia todavía no está lista. Te avisaremos por correo cuando lo esté.»; un negocio que nunca tuvo base de datos propia, «Este negocio no tiene copia de datos.», sin aviso, y su correo de la baja no lleva a la copia; una copia que ya no se guarda, «Esta copia de los datos ya no se conserva.»; si ahora no se puede bajar, «La copia no se puede descargar ahora mismo. Vuelve a intentarlo en un momento.». Para dejar de pagar sin eliminarlo, se cancela el plan desde Facturación (BILLING-F13).
Implicados: billing (cancela lo que se cobraba; BILLING-F23 lo enseña en eliminación), el negocio (deja de abrirse, lo guarda 90 días y después lo borra, salvo sus documentos fiscales: BASE-F109)

### HUBS-F19 Recuperar un negocio eliminado
Estado: hecho
Actor: propietario
Pantalla: Negocios, Resumen del negocio
Pasos:
1. En **Negocios** (la fila dice hasta cuándo se puede recuperar) o en la página del negocio eliminado, el propietario pulsa el icono «Recuperar negocio» (en la fila, «Recuperar»).
2. Sale «Negocio recuperado: …» y el negocio vuelve a abrirse como estaba, en el plan Gratis; para volver a un plan de pago, se cambia en la Tienda (BILLING-F08).
Entra: el negocio eliminado hace menos de 90 días; la sesión del propietario.
Sale: el negocio activo otra vez (o preparándose, si nunca llegó a estar listo), en Gratis, y el negocio avisado tras guardar; Facturación › Suscripciones deja de enseñarlo, porque en Gratis no se le cobra nada (BILLING-F23). Anota `hubs.business.restored`.
Si falla: pasados los 90 días, «Este negocio se borró para siempre y no se puede recuperar.»; un negocio que no está eliminado, «Este negocio no está eliminado.». Si la cuenta ya tiene su negocio gratuito, no vuelve: primero el otro pasa a un plan de pago. Solo el propietario lo recupera.
Implicados: el negocio (lo vuelve a abrir)

### HUBS-F20 Avisar y dar de baja un negocio suspendido por impago
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Un negocio cuyo plan no se pudo cobrar se suspende pasados sus días de gracia, y quien paga recibe el correo de la suspensión (BILLING-F16): desde ese momento corre su cuenta atrás.
2. Cada hora, erplora.com mira los negocios suspendidos. A los 30 días, el propietario recibe «… sigue suspendido» con la fecha en que se eliminará si no se paga y el camino para pagarla; a los 150, «Último aviso: … se eliminará el …». Cada aviso sale una sola vez.
3. A los 180 días, ya avisado por última vez, el negocio se elimina como lo elimina su propietario (HUBS-F18): 90 días más para recuperarlo, en Gratis, y el correo de la baja, que dice por qué.
4. Si entre tanto se paga la factura, el negocio vuelve a funcionar al momento y la cuenta atrás se olvida con sus avisos.
Entra: los negocios suspendidos por impago y la fecha en que se suspendieron.
Sale: los dos avisos al propietario y, al final, el negocio eliminado. Anota `hubs.business.deleted`.
Si falla: un aviso que no pudo salir se vuelve a mandar en la pasada siguiente, y sin él no se elimina nada; un negocio que falla no para a los demás y la pasada termina con error; un negocio suspendido sin fecha no se elimina nunca y se apunta para que lo mire una persona.
Implicados: billing (suspende, avisa de la suspensión y hace la pasada), el negocio (deja de abrirse)

### HUBS-F21 Ver el estado y el uso de un negocio
Estado: hecho
Actor: propietario, administrador
Pantalla: Resumen del negocio
Pasos:
1. En la página del negocio, la cabecera dice su estado («Activo», «Preparando», «Pago pendiente», «Suspendido» o eliminado), con el aviso del mantenimiento programado para su madrugada mientras no ha empezado (HUBS-F09), y el Resumen, su plan con los dispositivos, las apps que puede tener activadas a la vez y las personas frente a las plazas. Es lo que cubre el plan que tiene el negocio, también un plan interno que no está a la venta, como «Prueba de pago (interno)» (BILLING-F27).
2. La tarjeta «Uso» («Cómo va tu negocio en ERPlora») enseña el «Almacenamiento» usado del espacio de su plan, con aviso al acercarse al tope, y las personas «Activos ayer» y de los «Últimos 30 días», con «Datos de ayer: se actualizan cada noche.».
3. Esta tarjeta no enseña las peticiones de cada día, el pico de conexiones ni las peticiones sin hueco: son para el equipo de ERPlora, en su admin (HUBS-F22), y para quien lleva el negocio, en Sistema · Recursos de su hub (BASE-F40).
4. La página del negocio y cada una de sus secciones tienen su propia dirección, que vuelve al recargar y se abre desde un enlace: «Copiar enlace», el icono del enlace en la barra de arriba, la copia y lo dice con «Enlace copiado».
Entra: el negocio y lo que midió la última noche.
Sale: nada se guarda; la página cambia sola cuando llega una noche nueva.
Si falla: un negocio sin plan dice «—» en los dispositivos y en las apps. Sin ninguna noche medida, «Sin datos todavía. Las cifras llegan cada noche, desde la primera tras crear el negocio.»; con datos de un día anterior a ayer, «Datos del …: se actualizan cada noche.». Un gerente o un empleado no ven la página del negocio, solo «Abrir». Si el aparato no deja copiar el enlace, «No se pudo copiar el enlace.».
Implicados: el negocio (BASE-F40: mide su uso y enseña esas cifras a quien lo lleva), billing (BILLING-F27: el plan interno que el personal deja comprar)

### HUBS-F22 Recoger cada noche el uso de cada negocio
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Cada noche, erplora.com pide al servicio de los negocios lo que midió de cada uno el día anterior: el espacio de sus ficheros, el de su base de datos, las personas que entraron ese día y en los últimos 30, sus peticiones de ese día, el pico de conexiones y las peticiones que se quedaron sin hueco.
2. Guarda un día por negocio; si vuelve a recoger un día ya guardado, sustituye las cifras solo si cambiaron, y avisa a la página de ese negocio.
3. Un día que se perdió se recoge después, pidiéndolo por su fecha.
4. El equipo de ERPlora ve cada día en su admin, en «Usos diarios»: además de lo anterior, «Peticiones», «Pico de conexiones» y «Peticiones sin hueco». En erplora.com son solo del admin: el panel del negocio no las enseña (HUBS-F21).
5. Al terminar, aunque el servicio no haya contestado, borra los días de más de 400 días (unos 13 meses), de todos los negocios: siguen los suficientes para comparar un día con el mismo del año anterior.
Entra: la medición de la noche, página a página.
Sale: el uso de cada negocio y día, durante 400 días. Anota `hubs.business.usage_collected` y, si borra días, `hubs.usage.pruned`.
Si falla: si el servicio no contesta o se niega, la pasada termina con error y avisa; una fila rota no para las demás; un negocio que erplora.com no vendió, o el propio de ERPlora (HUBS-F39), se apunta sin error y sin guardar su uso. Dos pasadas a la vez no se pisan. Una cifra que el servicio no midió, o que aún no manda, se guarda sin cifra y el admin dice «—», nunca un 0. Si no puede borrar los días viejos, lo recogido se queda y la pasada termina con error y avisa; los borra la noche siguiente.
Implicados: el negocio (BASE-F40: mide su uso y lo sirve)

### HUBS-F23 Actuar el personal de ERPlora sobre un negocio desde el admin
Estado: hecho
Actor: personal de ERPlora
Pantalla: admin › Negocios
Pasos:
1. El personal entra en el admin de erplora.com y busca el negocio por su dirección o su nombre; ve su ficha con sus miembros, su plan, quién paga, su uso y lo que el negocio aún no ha recibido.
2. Elige el negocio y una acción: «Enviar al Hub el estado más reciente», «Reintentar lo que el Hub tiene pendiente» o, en la ficha de los cierres de sesión, «Cerrar ya las sesiones en el Hub»; el admin dice cuántos quedaron al día y cuántos siguen pendientes. Un superusuario también puede «Dejar a su propietario comprar los planes internos» o «Dejar de venderle los planes internos» (BILLING-F27).
3. Cada acción queda en el historial de ese negocio: quién la hizo, cuándo y cuál.
Entra: la cuenta del personal con su segundo factor.
Sale: lo que la acción manda al negocio y la línea del historial.
Si falla: el admin no crea, no cambia ni borra negocios, miembros ni planes de pago: eso solo lo hacen sus propias pantallas, así nadie del personal se hace propietario de un negocio ni lo borra sin su baja. La marca de los planes internos no compra nada: el propietario, si quiere, lo compra él en la Tienda. El personal de soporte lo ve todo y no ejecuta acciones. Para los datos de dentro del negocio está el admin de los negocios (en el servicio de los negocios).
Implicados: el negocio (recibe lo que se le reenvía), accounts (la cuenta del personal)

### HUBS-F24 Invitar a una persona a un negocio
Estado: hecho
Actor: propietario, administrador, integración
Pantalla: Miembros › Invitar
Pasos:
1. En la pestaña «Miembros» del negocio, el «+» «Invitar» abre «Invitar a …» con «Correo», «Rol» (Empleado de entrada; solo los roles por debajo del propio: el propietario da también Administrador; Gestoría es para la asesoría que lleva las cuentas, que solo lee) y «Mensaje (opcional)»; debajo, cuántas plazas del plan quedan y, con Gestoría elegida, «La gestoría no ocupa plaza del plan.».
2. Pulsa «Enviar invitación»: sale «Invitación enviada a …» y la persona aparece en la lista como invitación pendiente, con «Reenviar» y «Cancelar invitación».
3. La persona recibe un correo con quién la invita, a qué negocio, con qué rol, hasta cuándo vale y el enlace para aceptarla; si aún no tiene cuenta, también cómo entrar (con Google o poniendo su contraseña).
4. «Reenviar» manda el correo otra vez y le da 7 días más; «Cancelar invitación» la retira y su enlace ya no deja entrar a nadie. Una integración hace lo mismo con la sesión de la cuenta.
Entra: el correo, el rol, el mensaje y el negocio; la sesión de quien invita.
Sale: la invitación, que vale 7 días y ocupa una plaza del plan (la de la gestoría, ninguna); la cuenta de esa dirección si no existía, sin contraseña. El negocio no recibe a la persona hasta que acepta. Anota `hubs.member.invited` (al reenviar, `hubs.member.invitation_resent`; al cancelar, `hubs.member.invitation_cancelled`).
Si falla: una dirección que no vale (demasiado larga, por ejemplo), el error en el campo y «Revisa los datos marcados.» arriba hasta que la corriges; alguien que ya está en el negocio, «… ya está en este negocio.»; con una invitación que aún vale, «… ya tiene una invitación pendiente. Reenvíala.» (una caducada se renueva al invitar otra vez). Un rol igual o superior al propio, «No puedes dar un rol igual o superior al tuyo.». Sin plazas, el diálogo dice «El plan no tiene plazas libres: cambia de plan o quita a alguien para invitar a más personas.» y no manda nada, salvo con Gestoría elegida, que sí se envía. Una dirección del equipo de ERPlora, «Esta dirección es del equipo de ERPlora y no puede unirse a un negocio.». Una cuenta que nunca confirmó esa dirección se libera antes de invitarla: pierde su contraseña, su segundo factor, su Google y sus sesiones, y solo entra quien abre ese buzón. Un encargado o un empleado no invita; un negocio eliminado no admite invitaciones; un negocio ajeno no existe para quien invita. Si el correo no sale, la invitación queda igual.
Implicados: accounts (la cuenta de la persona invitada y, si nunca confirmó su dirección, su liberación), el negocio (recibe a la persona cuando acepta)

### HUBS-F25 Aceptar o rechazar una invitación a un negocio
Estado: hecho
Actor: administrador, encargado, empleado, gestoría
Pantalla: Te han invitado, Negocios
Pasos:
1. La persona invitada entra en erplora.com con el correo de la invitación (o sigue su enlace): «Te han invitado» enseña una tarjeta por negocio con «Te invita … · …»; en **Negocios** y en la Entrada las mismas invitaciones salen encima de la lista (en la Entrada, varias caben en un aviso: «Tienes 2 invitaciones», con el nombre de cada negocio y «Ver las invitaciones»). A quien no tiene ningún negocio, la Entrada le enseña todas para contestarlas allí mismo.
2. Pulsa el icono «Aceptar y entrar» (✓): entra en el negocio sin volver a escribir la contraseña, con el rol que dice la invitación, y el negocio ya sale en su lista. Si el negocio se abre en su propia ventana (instalado como app web), al volver a la pestaña de erplora.com pone «Ya formas parte de …», con el icono «Abrir …» para entrar en él.
3. O pulsa el icono «Rechazar» (✕) y lo confirma en «Rechazar la invitación»: sale «Invitación rechazada» y quien la invitó tendría que invitarla otra vez.
Entra: las invitaciones de la cuenta que esperan respuesta y siguen dentro de sus 7 días.
Sale: al aceptar, la persona dentro del negocio y el negocio avisado con la lista de personas al día; al rechazar, la invitación borrada. Anota `hubs.invitation.accepted` o `hubs.invitation.declined`. El propietario y los administradores ven el cambio en «Miembros» al momento.
Si falla: una invitación caducada, «Esta invitación ha caducado. Pide a quien te invitó que te la vuelva a enviar.»; una ya respondida, retirada o ajena no se puede contestar («Esta invitación ya no vale»). Sin el correo confirmado, «Confirma tu correo electrónico antes de aceptar la invitación.». Una cuenta que pasó al equipo de ERPlora mientras la invitación esperaba no entra: «Esta dirección es del equipo de ERPlora y no puede unirse a un negocio.». Si el plan ya no tiene sitio, «Este negocio no tiene plazas libres en su plan. Pide a quien te invitó que libere una o que cambie de plan.»; a la gestoría no la frena, porque no ocupa plaza. Aceptar dos veces no da nada más, y nunca toca los otros negocios de la persona.
Implicados: accounts (la sesión y el salto al negocio), el negocio (recibe a la persona)

### HUBS-F26 Cambiar el rol de una persona en un negocio
Estado: hecho
Actor: propietario, administrador, integración
Pantalla: Miembros › Cambiar rol
Pasos:
1. En «Miembros», en la fila de la persona, «Cambiar rol» abre «Cambiar el rol de …» con los roles que se le pueden dar.
2. Elige el nuevo y pulsa «Cambiar rol»: sale «… ahora es …» y la fila enseña el rol nuevo.
3. El negocio recibe la lista de personas con el rol nuevo y, si esa persona lo tiene abierto, en ese momento ve y puede hacer lo que permite su rol nuevo, sin cerrar su sesión ni volver a entrar.
Entra: la persona y el rol nuevo; la sesión de quien lo cambia, que tiene que tener más rango que la persona y que el rol que da.
Sale: el rol nuevo y el aviso al negocio, con la sesión de esa persona allí abierta; el de una invitación sin responder cambia sin avisar al negocio. Anota `hubs.member.role_changed`.
Si falla: el propio rol, «No puedes cambiar tu propia pertenencia.»; alguien de igual o más rango, «No puedes gestionar a un miembro con un rol igual o superior al tuyo.»; un rol igual o superior al propio, «No puedes dar un rol igual o superior al tuyo.». Pasar a la gestoría a otro rol le da una plaza del plan: sin ninguna libre, «Este plan cubre … personas y ya están todas.» y el rol no cambia. La propiedad no se da desde aquí (HUBS-F28). Un encargado o un empleado no cambia roles; una persona de un negocio ajeno no existe para quien lo pide.
Implicados: el negocio (BASE-F13: recibe el rol nuevo y lo aplica sin cerrar la sesión)

### HUBS-F27 Quitar a una persona de un negocio
Estado: hecho
Actor: propietario, administrador, integración
Pantalla: Miembros › Quitar
Pasos:
1. En «Miembros», en la fila de la persona, «Quitar» abre «Quitar a …» («… deja de tener acceso a … al momento. Su cuenta y sus otros negocios se quedan.»).
2. Pulsa «Quitar del negocio»: sale «… ya no está en el negocio» y la fila desaparece.
3. El negocio recibe la lista de personas sin ella y cierra en ese momento sus sesiones en ese negocio, solo en ese: si vuelve, erplora.com le dice «No tienes acceso a este hub».
Entra: la persona; la sesión de quien la quita, que tiene que tener más rango que ella.
Sale: la persona fuera de ese negocio (su cuenta y sus otros negocios siguen), una oferta de propiedad que tuviera pendiente retirada, el aviso al negocio y el cierre de sus sesiones allí, que se reintenta si el negocio no contesta. Anota `hubs.member.removed`.
Si falla: a uno mismo, «No puedes cambiar tu propia pertenencia.»; a alguien de igual o más rango (el propietario nunca), «No puedes gestionar a un miembro con un rol igual o superior al tuyo.». Una invitación sin responder se cancela, no se quita: «Esta persona aún no ha respondido: cancela la invitación.». A quien aún paga el negocio (el propietario anterior tras un traspaso, mientras se le cobra un plan o un módulo de pago) no se le quita: «… sigue pagando este negocio. Antes di quién paga a partir de ahora: tus datos de facturación se piden al pagar aquí un plan o un módulo.» o, si el plan sigue en su tarjeta, «El plan de este negocio aún se paga con la tarjeta de …: antes mantenlo con la tuya en Facturación.». Un negocio en Gratis, sin nada de pago, no lo paga nadie: el propietario anterior se quita como cualquier otra persona.
Implicados: el negocio (BASE-F13: recibe la lista sin ella y cierra sus sesiones), billing (quién paga el negocio)

### HUBS-F28 Traspasar la propiedad de un negocio
Estado: hecho
Actor: propietario
Pantalla: Miembros › Transferir la propiedad, Negocios, Facturación › Suscripciones
Pasos:
1. El propietario, en «Miembros», abre el menú de la fila de una persona que ya está en el negocio y elige «Transferir propiedad».
2. En «Transferir …» lee que tiene 7 días para aceptarla y que «Un plan de pago sigue hasta el final del periodo ya pagado; después lo paga el nuevo propietario con su tarjeta y la actual no se vuelve a cobrar.», escribe el nombre del negocio y pulsa «Ofrecer la propiedad»: sale «Oferta enviada a …: tiene 7 días para aceptarla» y, encima de la lista, «Propiedad ofrecida a …» con «Retirar la oferta».
3. La persona recibe un correo con el enlace a **Negocios**, donde ve «… te ofrece …» con los iconos «Aceptar la propiedad» (✓) y «Rechazar» (✕). Si pulsa «Rechazar», lo confirma en «Rechazar la propiedad»: sale «Oferta rechazada» y el propietario tendría que ofrecérsela otra vez.
4. Al aceptar, sale «Ahora eres el propietario de …»: pasa a propietaria y el anterior queda como administrador; el anterior recibe un correo que le dice que su tarjeta ya no vuelve a pagar el plan.
5. Si el negocio tiene un plan de pago, el nuevo propietario lo ve en **Facturación › Suscripciones** con «Gratis desde el …» y «Se paga con la tarjeta de otra cuenta», y pulsa «Mantenerlo con mi tarjeta».
6. En «Mantén … con tu tarjeta» pone sus datos de facturación (los del anterior no son suyos), lee «Para … · hoy no se cobra nada: tu tarjeta lo paga desde el …» y añade su tarjeta en el pago seguro, en el idioma de su cuenta: sale «… mantiene …: tu tarjeta lo paga desde el …».
Entra: la persona elegida, que ya tiene que estar en el negocio; la sesión del propietario y, al responder, la de esa persona; para mantener el plan, los datos de facturación y la tarjeta del nuevo propietario.
Sale: la oferta, que vale 7 días; al aceptar, los dos roles cambiados a la vez (siempre un solo propietario), el negocio avisado y las sesiones de los dos cerradas allí. El plan de pago es del negocio y la tarjeta no: al aceptar deja de renovarse con la tarjeta del pagador anterior, que no se vuelve a cobrar, y el negocio lo conserva hasta el final del periodo ya pagado. Con «Mantenerlo con mi tarjeta», el plan y sus módulos pasan a la tarjeta del nuevo propietario desde ese día, sin cobrar nada hoy ni dos veces, y la suscripción anterior termina sin reembolso; si no lo hace, ese día el negocio vuelve a Gratis, como cualquier plan cancelado. Si el negocio vuelve a la cuenta cuya tarjeta paga el plan, vuelve con sus datos de pago, aunque la propietaria de en medio diera los suyos o dejara el pago a medias: su tarjeta sigue siendo la que lo paga y, para que se renueve, pulsa «Mantener el plan» en Facturación o en la Tienda (BILLING-F14). El pago seguro que el propietario anterior dejó abierto se cierra al aceptar (ya no se puede pagar); si aun así se completa, no se aplica: se cancela, se le devuelve entero (con su rectificativa) y le llega «Te hemos devuelto el pago de …» (BILLING-F09). Anota `hubs.ownership.requested` y, al responder, `hubs.ownership.accepted`, `hubs.ownership.declined` o `hubs.ownership.cancelled`; al abrir el pago, `billing.checkout.started`; al devolver un pago de quien ya no es propietario, `billing.checkout.refunded`.
Si falla: a quien aún no está en el negocio, «Invita antes a esta persona al negocio: solo se puede traspasar a alguien que ya esté en él.»; a uno mismo, «Ya eres el propietario de este negocio.»; con otra oferta esperando, «Ya hay un traspaso de este negocio esperando respuesta.». Al responder: «Este traspaso ya se respondió.», «Este traspaso ha caducado. Pide al propietario que lo vuelva a enviar.», «Ya no estás en este negocio.» o «Este negocio ya cambió de manos: pide a su propietario actual que lo traspase.»; si el servicio de pagos no responde al aceptar un negocio con un plan de pago, no cambia de manos: «El servicio de pagos no ha respondido. No se ha cobrado nada; inténtalo en un momento.». Si no responde al cerrar el pago que dejó abierto el anterior, el traspaso queda hecho igual y el equipo lo ve en el registro (`billing.checkout_not_expired`); un pago de ese intento que llegue después se devuelve. Un negocio gratuito no se acepta si la persona ya tiene el suyo: «Ya tienes un negocio gratuito. Cambia su plan para crear otro.». Al mantener el plan: sin sus datos, el diálogo los pide primero («Indica primero quién paga este negocio: sus datos de facturación son de otra cuenta.»); con una factura sin pagar, «Este negocio tiene una factura sin pagar: págala antes de comprar o cambiar nada.»; si ya se paga con su tarjeta o está en Gratis, «El plan de este negocio ya se paga con tu tarjeta, o está en Gratis: no hay nada que mantener.». Solo el propietario ofrece, y solo el propietario mantiene el plan con su tarjeta; solo la persona elegida acepta o rechaza, y solo el propietario retira la oferta.
Implicados: billing (quién paga el negocio: el plan deja de renovarse en la tarjeta anterior y pasa a la del nuevo propietario), el negocio (BASE-F13: recibe los roles nuevos y cierra las sesiones de los dos)

### HUBS-F29 Ver las personas de un negocio
Estado: hecho
Actor: propietario, administrador, integración
Pantalla: Miembros
Pasos:
1. En la página del negocio, la pestaña «Miembros» enseña la tabla «Equipo»: el propietario primero y cada persona con su correo, su rol, su estado (dentro, invitación pendiente o caducada) y su último acceso; la fila propia lleva «Tú». Pulsar la cabecera de una columna ordena por ella, en un sentido y en el otro.
2. Cada fila ofrece solo lo que la persona puede hacer con ella (HUBS-F24 a HUBS-F28); en el móvil es la misma tabla, con lo que no cabe al abrir la fila con su flecha, y, con muchas personas, las siguientes llegan al desplazarse hasta el final, en vez de páginas.
3. Debajo dice cuántas plazas del plan se usan (la gestoría no ocupa ninguna) y «¿Qué puede hacer cada uno?», con una línea por rol, también la gestoría; la lista cambia sola cuando alguien acepta, cambia de rol o sale.
4. «Descargar» baja la tabla «Equipo» en el orden que tenga, en Excel, PDF o CSV (HUBS-F40).
Entra: la sesión de la cuenta y el negocio.
Sale: nada guardado.
Si falla: «No hemos podido cargar los miembros» con «Reintentar». Un encargado, un empleado o la gestoría ve «No tienes permiso para gestionar este negocio»; un negocio ajeno no existe para quien lo pide. Una invitación sin responder no tiene fecha de alta.
Implicados: accounts (la sesión), billing (las plazas del plan), HUBS-F40 (la descarga de la lista)

### HUBS-F30 Consultar los accesos de las personas en el admin
Estado: hecho
Actor: personal de ERPlora
Pantalla: admin › Negocios › Miembros
Pasos:
1. El personal entra en el admin de erplora.com y abre la lista de miembros; busca por el negocio o por el correo de la persona y filtra por rol.
2. Ve, por acceso, el negocio, la persona, su rol, cuándo se la invitó, cuándo aceptó y su último acceso; la ficha de cada negocio enseña también sus miembros.
Entra: la cuenta del personal con su segundo factor.
Sale: nada guardado.
Si falla: el admin no invita, no cambia ni quita a nadie: eso solo lo hacen el propietario y los administradores en «Miembros», así nadie del personal se da acceso a un negocio. El personal de soporte también lo consulta.
Implicados: accounts (la cuenta del personal)

### HUBS-F31 Mandar a cada negocio su plan, sus aplicaciones y sus personas
Estado: hecho
Actor: sistema, personal de ERPlora
Pantalla: ninguna; para el personal, admin › Negocios › Planes
Pasos:
1. Cada vez que cambia algo que el negocio tiene que saber —su plan (al pagarlo, cambiarlo o terminarlo), una aplicación de pago comprada o cancelada, una persona que entra, cambia de rol o sale, su estado de cobro o su autorización de VeriFactu—, erplora.com lo guarda y, en cuanto queda guardado, manda al negocio su foto entera: el plan con sus topes (personas, dispositivos, los límites de su base de datos, los mensajes del asistente al mes y las respuestas del agente al mes), sus aplicaciones de pago, sus personas con su rol, su estado (con un pago pendiente, también el día y la hora en que se suspende si no se paga) y su bloque de VeriFactu.
2. El negocio se queda siempre con la foto más nueva: una que llega tarde y es más vieja que la que ya tiene no cambia nada. Con ella trabaja sin preguntar a erplora.com en cada venta, así que sigue vendiendo aunque erplora.com no responda.
3. Si el personal cambia en el admin lo que da un plan (sus topes, su nivel de aplicaciones, sus mensajes del asistente o sus respuestas del agente al mes), al guardar ve «… negocios con este plan reciben el cambio en los próximos 15 minutos.» y cada negocio con ese plan lo recibe en la siguiente pasada; cambiar solo sus textos, su orden o su precio no manda nada.
4. Lo que un negocio no recibió se le vuelve a mandar cada 15 minutos (HUBS-F08) y, cada noche, todos los negocios reciben su foto otra vez. Una actualización de erplora.com que cambia lo que guarda (por ejemplo, la cifra de un plan) también la manda a todos los negocios en la siguiente pasada, sin esperar a la noche.
Entra: el cambio guardado: el pago, las personas, la ficha del plan en el admin o la autorización de VeriFactu.
Sale: la foto del negocio, con un número de versión que solo crece. VeriFactu va en todos los planes, también en Gratis: con la autorización validada, el negocio presenta sus registros en el plan que tenga. Anota `hubs.subscription.changed` cuando cambian su plan o sus aplicaciones.
Si falla: si el negocio no responde o rechaza la foto, queda pendiente y se le reintenta (HUBS-F08); el rechazo se ve en su ficha del admin (HUBS-F23). Un negocio eliminado no recibe foto. Un cambio del admin que no llega en la pasada siguiente llega la noche siguiente.
Implicados: billing (el pago y el plan), fiscal (la autorización de VeriFactu), el negocio (guarda la foto y aplica su estado, sus personas, VeriFactu y WhatsApp; los topes y las aplicaciones, HUBS-F32 y HUBS-F34)

### HUBS-F32 Aplicar los topes de personas y de dispositivos del plan
Estado: hecho
Actor: sistema, propietario, administrador
Pantalla: Miembros › Invitar
Pasos:
1. Cada plan dice cuántas personas y cuántos dispositivos a la vez cubre en cada negocio: Gratis, 3 personas y 1 dispositivo; los planes de pago, sin tope.
2. Al invitar, erplora.com cuenta a las personas que ya están y las invitaciones que aún valen, menos la gestoría, que solo lee y no ocupa plaza (como el contable invitado en QuickBooks); sin plaza, el diálogo «Invitar a …» dice «El plan no tiene plazas libres: cambia de plan o quita a alguien para invitar a más personas.» y no manda nada (HUBS-F24), salvo a la gestoría. Cambiar el rol de quien ya está no gasta plaza, salvo pasar a la gestoría a otro rol (HUBS-F26).
3. El negocio recibe los dos topes en su foto (HUBS-F31) y aplica el de dispositivos: al entrar en uno más de los que cubre el plan, se cierra la sesión del que lleva más tiempo sin entrar (BASE-F57). Las personas, también las que entran con un PIN, son siempre las de «Miembros», así que el tope de personas lo aplica erplora.com al invitar; el negocio enseña en su personal cuántas plazas hay ocupadas, también sin la gestoría (BASE-F77).
Entra: el plan del negocio, sus personas y sus invitaciones.
Sale: el rechazo de la invitación o del cambio de rol que no cabe y los dos topes en la foto; nada más se guarda.
Si falla: aceptar una invitación cuando el plan ya no tiene sitio se frena al aceptar (HUBS-F25). Bajar de plan no saca a nadie ni cierra ninguna sesión: frena las invitaciones nuevas hasta que vuelva a haber sitio, y el tope de dispositivos se aplica en la siguiente entrada.
Implicados: billing (el plan), el negocio (cierra la sesión de los dispositivos que sobran y enseña las plazas ocupadas)

### HUBS-F33 Dar al negocio los mensajes del asistente de su plan
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Cada plan incluye un número de mensajes del asistente al mes (Gratis 30, Starter 500, Standard 1.000; desde Starter, cada plan dobla al anterior; 0 es sin asistente); el personal lo cambia en la ficha del plan (HUBS-F05).
2. erplora.com lo manda al negocio en su foto (HUBS-F31), y otra vez en cuanto cambian el plan o la cifra.
3. Cada mensaje cuenta para el mes del negocio: erplora.com lo cuenta en cada turno del asistente (ASSISTANT-F18) y le dice al negocio cuántos lleva, de cuántos y cuándo vuelven, para que avise al 80 %; al 100 % no deja preguntar más hasta el día 1 del mes siguiente (00:00 UTC); para tener más, se sube de plan.
Entra: el plan del negocio.
Sale: los mensajes al mes del plan, en la foto del negocio, y los gastados de cada mes (ASSISTANT-F18).
Si falla: un plan con 0 mensajes deja el asistente sin uso. No se venden paquetes de mensajes sueltos.
Implicados: assistant (el turno de cada mensaje y su cuenta, ASSISTANT-F18), el negocio (enseña lo que queda y avisa al 80 %)

### HUBS-F34 Decir al negocio qué aplicaciones de pago puede usar y por qué
Estado: hecho
Actor: sistema, propietario
Pantalla: ninguna; las de cada negocio se ven en Tienda › Módulos (BILLING-F31)
Pasos:
1. Un negocio tiene una aplicación de pago por su plan (el nivel del plan la incluye) o porque la compró para ese negocio; las gratuitas no hacen falta en la lista: siempre se pueden usar.
2. erplora.com manda al negocio, en su foto (HUBS-F31), cada aplicación de pago que tiene, de dónde le viene (el plan o una compra) y hasta cuándo, si se canceló.
3. El negocio enciende las que tiene y en su página de aplicaciones dice de dónde le viene cada una («Incluida en tu plan», «Contratada»); una de pago sin derecho no se enciende, no hace nada de lo que se le pida y lleva a erplora.com a subir de plan (BASE-F20, BASE-F27).
4. En **Tienda › Módulos**, con el negocio elegido, el propietario ve cada aplicación en ese negocio: «Incluido en tu plan» o «Ya lo tienes» (BILLING-F31).
Entra: el plan del negocio y sus compras.
Sale: las aplicaciones de pago del negocio en su foto; nada se guarda.
Si falla: una compra es de un solo negocio: nunca da la aplicación a otro, tampoco a otro de la misma cuenta. Una cancelada sigue hasta el final de lo pagado. Al bajar de plan, al final del periodo pagado, las que solo daba el plan anterior dejan de llegar en la foto y el negocio las bloquea: no se apagan ni se borran, guardan sus datos y vuelven tal cual al subir otra vez de plan; al subir, llegan las del nivel nuevo. Una aplicación de pago que el personal pone a la venta, o a la que cambia de nivel, llega a los negocios cuyo plan la incluye en la pasada siguiente (como mucho 15 minutos); el admin dice «… negocios cuyo plan lo incluye reciben el cambio en los próximos 15 minutos.».
Implicados: billing (las compras), apps (qué aplicación es de pago y su nivel), el negocio (enciende o frena cada aplicación)

### HUBS-F35 Reconocer al servicio de los negocios cuando llama a erplora.com
Estado: hecho
Actor: sistema
Pantalla: ninguna
Pasos:
1. Cuando el servicio de los negocios avisa o pide algo a erplora.com (que un negocio está listo, la entrada de una persona, la autorización de VeriFactu, una presentación a la Agencia Tributaria o un WhatsApp), firma la llamada con el secreto que comparten los dos y la hora.
2. erplora.com comprueba la firma y la hora (como mucho 5 minutos de diferencia) antes de leer nada; durante un cambio de secreto acepta también el anterior.
3. El negocio de la llamada es el que nombra su dirección, nunca una cabecera ni lo que diga el cuerpo; con la firma buena, contesta solo con lo de ese negocio.
Entra: la llamada firmada.
Sale: la respuesta de esa puerta; nada más.
Si falla: sin firma, con la firma de otro secreto o con una hora de hace más de 5 minutos, se rechaza sin hacer nada; la sesión de una persona, aunque sea del personal, no abre estas puertas. Un aviso que nombra a otro negocio que el de su dirección se rechaza. Estas puertas no se publican hacia internet.
Implicados: accounts (la firma y la entrada de cada persona), fiscal y fiscal_gateway (VeriFactu), whatsapp (los mensajes), el negocio (llama)

### HUBS-F36 Mantener los sectores y los tipos de negocio en el admin
Estado: hecho
Actor: personal de ERPlora, sistema
Pantalla: admin › Negocios › Sectores y Tipos de negocio
Pasos:
1. En cada despliegue, erplora.com crea los sectores y tipos de negocio que falten de su lista de partida (12 sectores y 70 tipos), sin tocar lo que el personal ya cambió.
2. El personal abre «Sectores» o «Tipos de negocio» en el admin, busca por código o nombre y filtra por «Activo» (los tipos, también por «Sector» y por «Vertical»); cambia si está activo desde la misma lista y, en un sector, también su orden.
3. En la ficha escribe el nombre y la descripción en inglés y en español, el icono, el color y si está activo; en un sector, además, su orden; en un tipo de negocio, su nombre en una frase en inglés y en español (como se dice detrás de «your» y de «tu»: «law firm», «despacho de abogados»; con él lo nombran las frases de su página de sector), su sector y su «Vertical», la plantilla con la que nace un negocio de ese tipo. Un tipo de negocio no tiene orden: sale por orden alfabético en cada idioma (HUBS-F37).
4. Guarda: el alta del negocio, las páginas de cada sector y quien los lea por la API los reciben en su idioma (HUBS-F37).
Entra: lo que escribe el personal.
Sale: el sector o el tipo de negocio, con cada texto en inglés y en español.
Si falla: un nombre, una descripción o un nombre en una frase en español sin sus tildes o copiados del inglés no se guardan y el campo dice cómo corregirlos; dos tipos de negocio con el mismo nombre en un idioma tampoco; una plantilla que ninguna aplicación construye no se acepta. Una cuenta sin la marca de personal no entra en el admin.
Implicados: public (las páginas de cada sector), apps (las plantillas que construye cada aplicación), accounts (el alta del negocio)

### HUBS-F37 Leer los sectores y los tipos de negocio
Estado: hecho
Actor: cualquiera, integración
Pantalla: ninguna; las usan Crear negocio y las páginas de cada sector
Pasos:
1. Cualquiera, sin entrar, pide la lista de sectores o la de tipos de negocio, todos o los de un sector.
2. erplora.com contesta con los activos: los sectores, en el orden que puso el personal; los tipos de negocio, por orden alfabético de su nombre en el idioma de quien pide, sin agrupar por sector; cada uno con su código, su nombre y su descripción en el idioma de quien pide (el inglés si falta el español), su icono y su color; cada tipo de negocio, con su sector, su plantilla y su nombre en una frase en el idioma de quien pide (vacío si el personal aún no lo ha escrito).
3. El formulario de Crear negocio llena con ella su «Tipo de negocio (opcional)» y la web pública, sus páginas de sectores.
Entra: el idioma de quien pide y, si quiere, un sector.
Sale: las dos listas; nada se guarda.
Si falla: un sector que no existe da una lista vacía; un sector o un tipo desactivado no sale en su lista. Una clave de API de la cuenta también las lee.
Implicados: public (las páginas de cada sector), accounts (el alta del negocio en la Entrada)

### HUBS-F38 Entrar como soporte en la app de un negocio que lo permite
Estado: hecho
Actor: personal de ERPlora
Pantalla: admin › Negocios (la ficha del negocio), admin › Negocios › Hubs, el negocio
Pasos:
1. Un negocio pide ayuda a soporte de ERPlora para configurarlo y, en su app, enciende el acceso de soporte (BASE-F126 del Hub).
2. La persona de soporte entra en el admin de erplora.com con su propia cuenta y pulsa «Entrar como soporte» en la ficha del negocio o en su fila de «Hubs».
3. El negocio la manda a erplora.com con la marca de ese navegador, como en cualquier entrada (ACCOUNTS-F28), y erplora.com, que comprueba que es del personal de ERPlora, la devuelve al negocio con un pase de un solo uso que dice que entra como soporte, con su nombre y su correo.
4. Con el acceso encendido, aparece dentro de la app del negocio como un administrador, sin salir en su equipo, y el negocio apunta la entrada (BASE-F126).
Entra: la cuenta del personal (un superusuario o una del grupo de soporte) y el negocio de la ficha.
Sale: un pase que vale un minuto, sirve una sola vez y solo para ese negocio, y una línea en el registro de erplora.com con la cuenta y el negocio. En erplora.com no se añade nadie al negocio ni se ocupa una plaza de su plan.
Si falla: en el negocio propio de ERPlora no entra soporte: ni su ficha ni su fila lo ofrecen y no recibe pase (HUBS-F39). Con el acceso apagado, el negocio no abre sesión y enseña «Este negocio no deja entrar a soporte» con «Volver a intentarlo». Una cuenta sin rol de plataforma (un cliente que no es miembro, el personal sin rol o una cuenta desactivada) no recibe pase: «No tienes acceso a este hub». Quien es miembro del negocio entra con su rol de miembro. Con la verificación en dos pasos encendida en la plataforma, antes pide el código de la app autenticadora. El pase de soporte no abre el admin del Hub, ni el del admin del Hub la app del negocio.
Implicados: accounts (el pase de la entrada, ACCOUNTS-F28), el negocio (BASE-F126 del Hub: el acceso de soporte y su página de rechazo), HUBS-F23

### HUBS-F39 Dar de alta el negocio propio de ERPlora y llevar a sus personas
Estado: hecho
Actor: personal de ERPlora, propietario, administrador
Pantalla: ninguna para darlo de alta; después, Negocios, Resumen y Miembros
Pasos:
1. El negocio con el que ERPlora factura ya existe en el servicio de los negocios, con la dirección reservada `erp`. El personal lo da de alta en erplora.com una sola vez, con el identificador que tiene allí y la cuenta que será su propietaria. erplora.com pregunta antes por ese identificador al servicio de los negocios y solo sigue si es el negocio propio de ERPlora, listo, con su dirección y sin ser una demo.
2. Nace activo, sin plan, sin suscripción y sin quien pague; su propietario ya está dentro. Aparece en **Negocios** como uno más y su página tiene solo «Resumen», sin plan ni uso, y «Miembros».
3. En «Miembros», el propietario y los administradores invitan, cambian el rol, quitan y traspasan como en cualquier negocio (HUBS-F24 a HUBS-F29), sin tope de plazas; lo que se explica ahí no habla de plan, de pagos ni de eliminarlo.
4. Cada cambio de sus personas aceptadas o de su número de WhatsApp le manda su foto, que aquí lleva solo a sus personas, su WhatsApp y un número de versión que solo crece; si no la recibe, se le reintenta (HUBS-F08), y cada noche la recibe otra vez.
5. Cada persona aceptada lo abre y entra en `erp.erplora.com` con su rol (HUBS-F11).
Entra: el identificador del negocio y el correo de una cuenta activa, con su dirección confirmada, que no sea del personal.
Sale: su fila en erplora.com, una sola. Al servicio de los negocios solo se le mandan sus personas y su WhatsApp; nunca se le registra, se le elimina ni se le recupera. Anota `hubs.business.created`.
Si falla: si el servicio de los negocios no contesta o dice otra cosa, no se guarda nada; darlo de alta otra vez no cambia nada, y con otro identificador se rechaza. Nadie más puede usar la dirección `erp`, y quien no es miembro aceptado no entra, tampoco el personal de ERPlora como soporte (HUBS-F38): «No tienes acceso a este hub». Cambiar su nombre, su dirección, su país, su idioma o su zona horaria, ponerle un dominio, decir quién lo paga, comprarle o cambiarle un plan o un módulo, eliminarlo o recuperarlo se rechaza con «El negocio propio de ERPlora no tiene plan ni pagos, y aquí no se puede cambiar, eliminar ni recuperar.», también desde el asistente del panel; el admin dice lo mismo en sus acciones de planes y de reloj de prueba. No sale en la Tienda ni en el filtro de Facturas, ningún repaso de cobros lo toca y su uso no se recoge (HUBS-F22). Conecta su número de WhatsApp como cualquier negocio (WHATSAPP-F11). El asistente también: tiene 5.000 mensajes al mes, fijos y sin cobro, y con el cupo agotado no se le propone subir de plan (ASSISTANT-F18). Sus registros fiscales siguen yendo con el sello de ERPlora. Su propietario no puede eliminar su cuenta hasta traspasarlo: **Cuenta › Perfil** solo le pide que lo transfiera y lo lleva a «Miembros» (ACCOUNTS-F27).
Implicados: accounts (el pase de entrada y la cuenta de su propietario), billing (rechaza los cobros), assistant, whatsapp (su número), fiscal (no lo conoce), el negocio (recibe a sus personas y su WhatsApp)

### HUBS-F40 Descargar una lista del panel en Excel, PDF o CSV
Estado: hecho
Actor: cualquier cuenta que puede ver esa lista
Pantalla: las listas del panel, en la barra de su tabla: Negocios, Miembros, Facturación › Facturas y Facturación › Suscripciones
Pasos:
1. En la lista, con la búsqueda, los filtros y el orden que quiera, pulsa **Descargar** (el icono de descarga; en el
   teléfono, dentro del menú «⋮» de la barra, «Acciones de la lista»).
2. Elige **Excel**, **PDF** o **CSV**. Mientras se prepara, el botón da vueltas y no se puede volver a pulsar.
3. Baja la lista entera tal como está buscada, filtrada y ordenada, de todas sus páginas y no solo la que se ve, con
   las columnas de la tabla y sus cabeceras en su idioma; un estado, un rol, un plan o un módulo sale con las palabras
   de la pantalla («Activo», «Administrador»), nunca con su código.
4. En el **Excel**, los importes son cifras con el formato del euro y las fechas y horas son fechas que la hoja enseña
   en su idioma; la primera fila, con las cabeceras, se queda fija.
5. El **PDF** lleva arriba el nombre de la lista, cuándo se descargó, los filtros puestos y la búsqueda; la cabecera de
   la tabla se repite en cada página y, con muchas columnas, la página va apaisada. Los importes y las fechas van como
   se escriben en su idioma.
6. El **CSV** es el mismo que el de las listas del Hub: lleva la marca para que Excel lea bien los acentos, las
   columnas separadas por «,» y los importes con punto decimal en cualquier idioma, y las fechas como
   `2026-12-08 10:30`. Para abrir la lista en una hoja de cálculo está el Excel. El CSV de Facturas es el de la gestoría
   (BILLING-F22).
7. El archivo se llama como la lista y el día («Negocios-2026-12-08.xlsx») y se guarda como cualquier descarga.
Entra: la lista con su búsqueda, sus filtros y su orden, y el formato elegido.
Sale: el archivo descargado. No cambia nada. Un texto que una hoja de cálculo ejecutaría como una fórmula («=…», «+…»)
sale como texto.
Si falla: una lista de más de 50.000 filas en Excel o CSV no baja: «Esta lista tiene más de 50.000 filas, el máximo de
una descarga: filtra más.»; en PDF, el tope es de 2.000: «Esta lista tiene más de 2.000 filas, el máximo de un PDF:
filtra más o descárgala en Excel.». Nunca baja a medias. Sin permiso para ver esa lista, lo dice como su pantalla. Si no
se puede preparar por otra razón, un aviso «No se pudo descargar la lista.» y el botón vuelve a estar listo. Sesiones y
Claves de API, en **Cuenta**, no se descargan: son ajustes de la cuenta, no listas.
Implicados: HUBS-F09, HUBS-F29, billing (BILLING-F22 y BILLING-F23)

### HUBS-F41 Dar al negocio las respuestas del agente de su plan
Estado: parcial — el cupo está en cada plan, llega al negocio en su foto y erplora.com lo cuenta y frena (ASSISTANT-F32); falta que el Hub llame a la puerta del agente
Actor: sistema
Pantalla: ninguna
Pasos:
1. Cada plan incluye un número de respuestas del agente al mes, aparte de los mensajes del asistente: Gratis, ninguna (no tiene agente); Starter y Pro, 1.000; Standard y Enterprise, 2.000; Max, 5.000. Una respuesta es contestar a un mensaje de un cliente o a un aviso del negocio. El personal lo cambia en la ficha del plan (HUBS-F05).
2. Si el negocio contrata un nivel de capacidad del agente (BILLING-F46), tiene las respuestas del nivel en lugar de las del plan cuando son más; no se suman. Cuenta mientras lo tiene: uno cancelado, hasta el final de lo pagado.
3. erplora.com manda esa cifra al negocio en su foto (HUBS-F31), y otra vez en cuanto cambian el plan, su cifra o el nivel; y frena con la misma cifra (ASSISTANT-F32).
Entra: el plan del negocio y el nivel que contrató.
Sale: las respuestas al mes del negocio (las del plan o las de su nivel), en su foto.
Si falla: sin respuestas en el plan ni nivel contratado, el negocio no tiene agente. No se venden respuestas sueltas: para tener más, se contrata un nivel (BILLING-F46) o un plan mayor.
Implicados: el negocio (recibe el cupo en su foto), ASSISTANT-F32, BILLING-F46

## Para quien lo mantiene

- Anatomía, operaciones y decisiones: `hubs/README.md` (negocios, salto al Hub, foto y registro empujados al Hub,
  `reconcile_hub_states`, miembros, uso y demo).
- HUBS-F08 (`reconcile_hub_states`) corre cada 15 minutos (:00, :15, :30, :45 UTC) dentro del proceso `saas-worker`
  (`manage.py run_worker`, `base/worker.py`); la pasada es
  `services.reconciliation.reconcile_exclusively`, la misma del comando, que queda para lanzarla a mano. Lo que deja pendiente, sin
  conexión o rechazado escribe la línea ERROR `saas.worker.pass_failed task=reconcile_hub_states left work owed: …`,
  que es lo que avisa la alarma. En el worker la pasada tiene 50 s y oye la
  parada entre dos negocios (`go_on`): lo que no entra queda pendiente para la pasada siguiente (`cut_short=1`).
- El mantenimiento programado (F09, F21) es el traslado del negocio a otro servidor que el personal de ERPlora pide
  en el admin del Hub para su madrugada. El Hub no avisa: en cada vuelta del `saas-worker` (cada 15 minutos, con su
  propio cerrojo y sus 50 s), `services.scheduled_moves.check_scheduled_moves_exclusively` pregunta por cada negocio
  activo, con el pago pendiente o suspendido (`GET /internal/hubs/{id}`, el mismo sondeo firmado del alta) y guarda
  `move_scheduled_for` en `Hub.move_scheduled_for` con `hubs.business.record_scheduled_move`, que emite
  `hubs.business.move_scheduled_changed` en el canal del propietario sin tocar `state_version`. Nunca se pregunta al
  Hub por la petición de una persona. La lista y la página solo lo dicen mientras ese instante está por llegar
  (`access_control.scheduled_move_of`); la frase sale de `reasonKey` (`hubs.reason.moveScheduled`), en la zona
  horaria del negocio. Un Hub que aún no manda el campo cuenta como sin mantenimiento; uno que no contesta deja lo
  guardado y la línea `saas.worker.pass_failed task=check_scheduled_moves`.
- Alta (F01–F03): `hubs.business.create` (una transacción: `BillingProfile`, `Hub`, `HubMember` propietario y
  `Subscription` Gratis) y el empuje tras el COMMIT (`services.hub_push.sync_hub`). El pago es de `billing`
  (`billing.checkout.start`). El país sugerido sale de `navigator.languages` (`regions.suggestedCountry`, con
  `Intl.Locale.maximize`): la primera región que ERPlora vende; si no, España.
- Negocio propio de ERPlora (F39): `manage.py create_platform_business <id> --owner <correo> [--execute]` (ensayo sin
  `--execute`) corre `hubs.platform_business.create` (`services/platform_business.py`), que comprueba el identificador con
  `GET /internal/hubs/{id}` antes de escribir. La fila lleva `Hub.is_platform`: la base admite una sola, siempre activa,
  sin llamada pendiente y sin pagador (`hubs_hub_one_platform`, `hubs_hub_platform_only_its_people`), y `Hub.save` deja el
  nombre reservado `settings.PLATFORM_HUB_SLUG` solo a ella. Las puertas la rechazan con
  `services.refusals.refuse_platform_business` o `refuse_to_change`, que rechaza también un negocio eliminado (409
  `hubs.platform_business`), `hub_sync.hub_snapshot` manda solo `members` y `whatsapp`, `plan_catalog.effective_plan` da `None` y
  `Plan.objects.offered_to`, ningún plan. El salto acepta el nombre (`hub_jump.is_hub_slug`) y quién entra lo
  decide `membership._who_enters`, que bajo ese nombre solo admite la fila `is_platform`. Soporte no recibe pase para él
  (`hub_jump.takes_support`, que leen también el botón de su ficha y el de «Hubs»). Las puertas que el Hub llama
  (`fiscal.representation.submit`, `fiscal_gateway.queries.hub_id_for`) la dejan fuera; `whatsapp.queries.known_hub` la
  conoce como a cualquier negocio, y la vuelta de la ventana de Meta acepta su nombre;
  `assistant.caller.resolve` la deja pasar con `Caller.is_platform` y su cupo fijo `ASSISTANT_PLATFORM_MESSAGES`.
  Tests: `hubs/tests/test_platform_business*.py`, `hubs/tests/test_create_platform_business.py`,
  `billing/tests/test_platform_business_pays_nothing.py`, `assistant/tests/test_platform_business.py` y
  `whatsapp/tests/test_platform_business.py`.
- Listo (F04, F07): `POST /internal/hubs/{id}/ready` (`hubs/internal.py`) → `hubs.business.mark_ready`; el correo
  `emails.send_ready` sale tras el COMMIT y solo cuando esa llamada pasa el negocio de `preparing` a `active`.
- F06 lo sirve el Hub (`base/middleware.py`, plantilla `base/hub_preparing.html`, 503 con `Retry-After`; tests
  en `base/tests/test_middleware.py` del Hub).
- Aplicación instalada (F02, F12): `ERPlora/app` arranca en `/shell/` y
  nunca lo cambia, y solo se une a un hub cuando una navegación con `?shell=1` sale de una página del SaaS
  (`hub_link.rs`). `/shell` es un alias del lanzador (`frontend/routes.ts`); «Abrir» dentro de la app
  (superficies `desktop` y `mobile`, no `account`) pide `hubs.business.open` con `shell: true`, y
  `/shell/open/<id>/` (`hubs/shell.py`) hace lo mismo para un enlace: 302 al inicio del salto del Hub con
  `&shell=1`; sin sesión, `/shell/?next=…`; un negocio ajeno, 404; uno que no abre, vuelta a `/shell/`.
- El panel vive bajo `/dashboard/`: Negocios
  en `/dashboard/businesses`, Tienda, Facturación, Cuenta, Soporte y «Reportar un problema» igual, nombrados una vez en
  `base/navigation.py` (`PANEL`, menú, correos, vuelta de Stripe) y `accounts/frontend/paths.ts` (páginas; guardarraíl
  `paths.test.ts`). La Entrada (`/launch`, `/shell`), las invitaciones y las páginas de la entrada se quedan en la raíz.
  `/dashboard` y `/dashboard/` → `/dashboard/businesses`.
- Direcciones anteriores (F03, F09, F10, F13): `hubs/redirects.py`, 301 directo (un salto) de `/dashboard/`,
  `/dashboard/hubs/`, `…/active/`, `…/inactive/`, `…/create/` (`/dashboard/businesses?create=1`) y `…/<id>/qr/` (el
  Resumen). El resto de esas direcciones bajo `/dashboard/` las redirige cada app. Las del panel en la raíz (`/businesses`,
  `/account`, `/billing`, `/store`, `/report-a-problem` y sus hijas, a las que enlaza el Hub) son 301 de
  `config/urls.py` (`MovedToPanel`) a la misma página bajo `/dashboard/`, con su consulta (`config/tests/test_panel_prefix.py`).
- Quitar a quien aún paga (HUBS-F27): `hubs.member.remove`
  no saca del negocio a quien aún lo paga (`queries.payers.still_pays`: es dueño de su pagador y Stripe cobra el negocio, un plan o un
  módulo de pago, o tras un traspaso el plan se sigue cobrando al cliente de Stripe de uno de sus pagadores). En Gratis
  no lo paga nadie: el pagador que nace con el negocio solo guarda los datos a los que se facturaría. 409 `hubs.member_pays` con qué hacer: que el
  propietario ponga sus datos de pago (se piden al pagar un plan o un módulo) o, si el plan sigue en la tarjeta
  anterior, que lo mantenga con la suya en Facturación (`billing.plan.take_over`, HUBS-F28; hasta entonces
  `billing.payer_required`). Así nadie paga un negocio que ya no ve, y
  `accounts` retiene la cuenta de quien paga (`accounts.pays_businesses`, ACCOUNTS-F27). Si el plan lo paga el
  propietario con su tarjeta lo dice una sola lectura, `queries.payers.pays_the_plan`, que usan Facturación, la Tienda, el
  asistente, `billing.plan.take_over` y el propio traspaso. Al aceptar, `billing_profiles.give_back_payer` devuelve al
  negocio el pagador cuya tarjeta se cobra, si es del nuevo propietario; la migración `0036` lo hizo con los que ya habían
  vuelto. El cliente de Stripe de un pagador solo se apunta cuando se crea para él, al abrir su pago
  (`stripe_customers.ensure_customer`): un aviso de Stripe sobre un plan no se lo da, porque tras un traspaso es la
  tarjeta del anterior; la migración `0037` lo quitó a los que ya lo tenían. Tests:
  `billing/tests/test_plan_take_over.py`, `hubs/tests/test_migrations_payers.py` y
  `hubs/tests/test_members.py::TestRemoveThePayer`.
- Planes (F05): `Plan` con columnas por idioma (`TranslatedFields`, `<campo>_en` y `<campo>_es`), sembrados por la
  migración `0013`; el admin (`hubs/admin.py`) es la única escritura. La lista pública es `hubs.plan.list`, que
  da también los niveles de capacidad del agente a la venta (`agent_levels`). La
  `0020` quita de las fichas de Pro, Enterprise y Max (descripción y características) lo que prometía
  infraestructura, sin tocar planes, precios ni límites. La `0021` quita de las características de
  Starter y Standard «todos sus locales» y «varios locales» (la multitienda va desde Pro y se cobra por ubicación)
  y de Gratis y Starter los niveles de apps («All free apps included», «free and premium» → «All apps
  included»: todos los planes incluyen todas las apps), con la misma guarda: solo si la columna sigue con el texto de
  la `0013`, y reverse simétrico. `included_level` se queda en el modelo, sin uso en la web pública.
- Dirección web (F16): `hubs.business.change_address` (solo el propietario; `can.change_address` en la página),
  validada como la valida el Hub (`live.slugs`, `_chosen_slug`); sube `registry_version` y `state_version`, debe
  `put` y empuja tras el COMMIT; el salto sigue al negocio porque lee a sus miembros. La antigua queda en
  `Hub.previous_slug` y `queries.addresses.slug_taken`/`free_slug` la cuentan como cogida para los demás (migración `0015`).
  El Hub acepta el cambio en su registro (`hub/base/tests/test_services_hub.py`,
  `test_registering_again_updates_it_without_another_ready`). Tests: `hubs/tests/test_change_address.py`,
  `hubs/frontend/components/AddressDialog.test.ts`.
- Suspendidos (F20): `Hub.suspended_at`, `suspension_warned_at` y `suspension_final_notice_at` (migración `0016`,
  que pone en marcha el reloj de los que ya estaban suspendidos el día del despliegue);
  `_apply_standing` fecha la suspensión y la olvida al pagar; `services.suspensions.age_suspended()` (lo llama
  `billing.services.unpaid_sweep.sweep_unpaid`, cada hora) corre por negocio `hubs.business.age_suspension` (solo el sistema):
  aviso a los 30 días, último a los 150 y baja a los 180 por `_delete_business`, el mismo camino que
  `hubs.business.delete`; un aviso solo se marca si su correo salió (`emails.send_suspension_notice`). Tests:
  `hubs/tests/test_suspended_lifecycle.py` y `hubs/tests/test_migrations_businesses.py`.
- Admin (F23): las acciones de plataforma llevan `@traced` (`hubs/admin.py`), que escribe en el historial del admin
  («Ejecutó «…»») cada fila sobre la que corrieron. Tests: `hubs/tests/test_admin.py::TestTheTrail`.
- Uso (F21, F22): el Hub sirve `GET /internal/usage` (contrato en `hubs/README.md`):
  `db_bytes` es el tamaño de la BD propia de cada negocio. `collect_hub_usage` lo recoge cada noche (`hub-usage-daily`);
  sin ninguna noche medida, la tarjeta dice «Sin datos todavía…». Esa pasada termina con `hubs.usage.prune`
  (`services.usage_collection.USAGE_RETENTION_DAYS`, 400 días; el motivo, junto a la constante), sin programación
  propia y sin que su fallo se coma la recogida (`services.usage_collection.prune_usage`). La copia de los datos de F18 y F20 la hace el Hub al
  recibir la baja, y el SaaS la enseña y la descarga con `GET /internal/hubs/{id}/dumps`.
- Dominio propio (F17): solo la web
  pública (`website`) y en planes con `includes_custom_domain`. El contrato con AWS está en el README de `aws` («Dominio
  propio de un negocio») y el del Hub, en BASE-F110. Aquí, `CustomDomain` (uno por negocio), las operaciones
  `hubs.custom_domain.{request,get,remove}` y el comando `check_custom_domains`, cada hora en `saas-cron`
  (`services.custom_domain_checks.check_custom_domains`). `hubs/domain_names.py` valida el nombre: el Hub rechaza la foto entera (422) por un
  dominio malo, así que nada de lo que él rechaza llega a una fila. `hubs/edge_client.py` son las llamadas a ACM, al ALB y
  a CloudWatch, y `hubs/domain_checks.py`, el DNS y la sonda. La pantalla es `CustomDomainCard` en Ajustes: la consulta
  viva `hubs.custom_domain.get` va en el primer flujo de la página, con el negocio, y solo el propietario ve el
  formulario y «Quitar dominio» (`role`; el servidor lo vuelve a comprobar). e2e `hubs-domain.spec.ts`: el Django del
  panel conecta dominios y manda AWS al puerto del doble del Hub, donde la spec juega ACM y los acuses del Hub.
  - **Estados**: `pending` → (certificado, en el listener, CNAME de este negocio, foto, sonda) → `active` → (tres fallos
    seguidos) → `lapsed` → (vuelve el CNAME) → `pending`; `removing`, cuando lo quita su dueño. La fila se borra la última,
    y eso libera el nombre. Una pasada que encuentra otro estado del que leyó no escribe nada: gana el dueño.
  - **Un nombre no es de nadie hasta que su CNAME lo prueba** (`proven_at`, único por `hostname` entre los probados): pedir
    un dominio ajeno no se lo quita a su dueño. El CNAME de validación no prueba nada porque ACM lo reutiliza para quien lo
    pida después desde esta cuenta; el segundo apunta a `hub-<id>`, de ese negocio y para siempre (un slug se puede volver
    a coger).
  - **La foto** lleva `custom_domain` desde que se prueba hasta que cae, y solo si el plan lo incluye. Sin dominio la
    clave no va, y eso al Hub le dice «ninguno».
  - **Qué es un fallo**: que el CNAME no llegue a este negocio, o que la sonda diga que la entrada no lo sirve (certificado
    que no valida, Hub que no lo conoce, otro negocio detrás). **Nunca** lo es una pregunta sin respuesta (DNS caído,
    sonda sin conexión, 5xx): tres horas de plataforma caída no pueden tirar todos los dominios. La comprobación no usa la
    portada: una web sin publicar da 404 con el dominio bien puesto.
  - **Orden al quitarlo o al caer**: foto sin la clave, y cuando el Hub la tiene, `RemoveListenerCertificates` y
    `DeleteCertificate` (`ResourceInUseException`: se reintenta en la siguiente pasada).
  - **Cupo**: `CUSTOM_DOMAINS_MAX_CERTIFICATES` se cuenta por las filas con `attached_at`, porque estos roles no pueden
    listar el listener; en el tope no se pide certificado, y `TooManyCertificates` da lo mismo. Un certificado que espera
    un CNAME 14 días (`CUSTOM_DOMAIN_PENDING_LIMIT`) devuelve su plaza. La pasada publica `ERPlora/CustomDomains
    CertificatesAttached`, que lee la alarma del 80 %.
  - **Un certificado rechazado no se vuelve a pedir solo** (`CustomDomain.RETURNS_BY_ITSELF`): cada hora, un solo CAA
    gastaría los certificados del año de ACM.
  - **Lo vende solo el plan que lo incluye**: las tarjetas de la Tienda y de «Planes y precios» y los términos
    pintan la línea desde `Plan.includes_custom_domain`, la misma marca que lee HUBS-F17. El guardia es
    `test_plan_catalogue.py::test_only_the_plans_that_include_a_custom_domain_sell_one`, con su control
    `test_a_plan_that_does_not_include_a_custom_domain_and_sells_one_is_caught` (y sus gemelos de `/pricing/` y de los
    términos en `public/tests`).
- e2e de F15–F23: `tests/e2e/panel/hubs-settings.spec.ts` (F17, en `hubs-domain.spec.ts`).
- Personas (F24–F30): `hubs.member.{list,invite,change_role,remove,resend,cancel}`,
  `hubs.invitation.{list_mine,accept,decline}` y `hubs.ownership.{transfer,accept,decline,cancel}` (`api.py`, bajo
  `/api/hubs/members`, `/api/hubs/invitations` y `/api/hubs/ownership`). Cada fila de `hubs.member.list` trae sus
  `actions`, calculadas con las mismas reglas que las escrituras (`queries.membership.member_actions`, `services.member_management._managed`).
  Quitar, cambiar el rol de alguien que ya respondió y aceptar un traspaso encolan `SessionRevocation`
  (`POST /internal/sessions/revoke`, `{user_id, hub_id}`), que el Hub sirve desde BASE-F13 (`base/internal.py`) y
  que se reintenta con espera creciente y en `reconcile_hub_states` si el negocio no contesta. Correos (`emails.py`,
  con la plantilla común `base.emails.branded_message`, texto y HTML en el idioma de quien recibe): `send_invitation`
  (enlaza a `/invitation` y, a una cuenta sin forma de entrar, a `/password/reset`), `send_ownership_offer` (enlaza a
  `/dashboard/businesses`, donde está la tarjeta de la oferta; el panel no tiene página `/ownership/<id>`; con un plan
  de pago dice hasta cuándo está pagado y enlaza a `/dashboard/billing/subscriptions`) y `send_ownership_accepted`
  (enlaza a `/dashboard/businesses/<id>` y, con un plan de pago, dice que la tarjeta del saliente ya no lo renueva). Tests:
  `hubs/tests/test_members.py`, `test_members_api.py`,
  `test_ownership.py`, `test_session_revocations.py`, `test_invite_unverified_account.py`, `test_emails.py`,
  `test_permission_matrix.py` y `test_admin.py`; e2e en `tests/e2e/panel/hubs-people.spec.ts` (F28, en `hubs-people-ownership.spec.ts`), con `members.spec.ts` e `invitation.spec.ts`.
- Pruebas: cada test cita su clave en el nombre o el docstring, y cada e2e la de su flujo en el título; los de F01–F14
  están en `tests/e2e/panel/hubs-flows.spec.ts`.
- La foto (F31): `queries.hub_sync.hub_snapshot` (`PUT /internal/hubs/{id}/state`), con `plan` = los campos de
  `queries.hub_sync.SNAPSHOT_PLAN_FIELDS`; sube `state_version` y se empuja tras el COMMIT (`services.hub_push.sync_hub`), la reintenta
  `reconcile_hub_states` y la repite `push_hub_snapshots` cada noche. Un cambio en el admin de uno de esos campos de un
  `Plan` (`PlanAdmin.save_model` → `services.subscription_sync.owe_plan_rights`) reescribe los módulos de su nivel (`sync_plan_modules`) y
  sube la versión de cada negocio vivo con ese plan o con su prueba; la entrega la siguiente pasada, así que el
  cambio del admin llega al Hub. VeriFactu va en todos los planes: el bloque `verifactu` de la foto lleva solo
  `representation`. Tests: `hubs/tests/test_hub_sync.py`, `test_plan_rights_reach_businesses.py`,
  `test_contract_hub.py`, `fiscal/tests/test_snapshot.py`; e2e `tests/e2e/panel/hubs-rights.spec.ts` («HUBS-F31»).
- Lo que el Hub aplica de la foto (F32 y F34): `plan.max_devices`
  al entrar (`_end_other_devices`, BASE-F57), las plazas de `plan.max_users` en su personal (BASE-F77; las personas del
  Hub son las `members` de la foto, así que el tope lo aplica el SaaS al invitar) y el derecho de cada módulo `premium`
  (`base/entitlement.py`: 402 `app_entitlement_blocked`, fuera del menú y del relevo; su página de apps dice `plan`,
  `purchase` o la app que la trae, BASE-F14, F20 y F27). Los mensajes del asistente (F33) no los cuenta el Hub: los cuenta y los
  frena en cada turno la pasarela de `assistant` (ASSISTANT-F18, `assistant.message.claim`), con el cupo del plan
  (`Plan.assistant_messages_per_month`), y el Hub enseña las cifras de su puerta `usage` y del frame `usage`. Las respuestas del agente (F41) son
  otro cupo, `Plan.agent_replies_per_month`, que viaja en `plan` de la foto y no suma al del asistente; el Hub aún no lo lee. El SaaS aplica `max_users` al invitar (`hubs/tests/test_seats.py`). Tests de F31–F37:
  `test_snapshot_rights.py` (una compra o el plan de otro negocio nunca llegan a este; bajar a Gratis no saca a nadie).
  Un `Module` nuevo, o con otro `tier`, en el admin de `apps` (`ModuleAdmin.save_model` → `services.subscription_sync.owe_module_rights`)
  reescribe los módulos del plan de cada negocio vivo cuyo plan (o prueba) alcanza el nivel nuevo o el anterior, y sube
  su versión si cambian; lo entrega `reconcile_hub_states`. Tests: `test_plan_rights_reach_businesses.py` (HUBS-F34).
- Admin de Planes (pantalla de F05, vista en F31): nombres traducibles en los campos de `Plan` (migración `0018`, solo
  de estado), su `__str__` en el idioma activo («Starter · 29,99 €/mes») y el nivel y el soporte elegidos por sus
  nombres traducidos (`PlanForm`, sin cambiar los valores guardados). Tests: `test_admin.py` («plan … speaks Spanish»).
- Quién llama (F35): `/internal/*` se firma con HMAC (`accounts/signing.py`: v1 + v2, dos secretos vivos, 5 minutos). El
  guardarraíl `hubs/tests/test_internal_doors.py` recorre el resolver de URLs: toda puerta `internal/…` contesta 401 (o
  405) sin firma, con otra firma, con una hora vieja o con la sesión del personal; una puerta nueva sin la comprobación
  lo hace fallar.
- Taxonomía (F36, F37): `Sector` y `BusinessType` (columnas por idioma, sin modeltranslation), `seed_taxonomy` (en
  `saas-migrate` de cada despliegue; crea lo que falta, `--update` lo reescribe) y su admin, con los nombres de sus campos
  traducidos (migración `0017`, solo de estado). Lectura pública: `hubs.sector.list` y `hubs.business_type.list`
  (`/api/catalog/sectors`, `/api/catalog/business-types`). Sin unidades funcionales, categorías ni subcategorías
  (la sección de una app la declara su `LiveAppConfig`). Tests: `test_api.py`,
  `test_seed_taxonomy.py`, `test_taxonomy_*.py` y `test_admin.py` («speak Spanish»); e2e `hubs-rights.spec.ts`
  («HUBS-F36»).

## Lo que NO hace, a propósito

- No tiene una «Vista general» con cifras ni actividad: la portada del panel es Negocios.
- No separa los negocios en pestañas de activos e inactivos ni filtra por estado o plan: una sola lista con
  buscador, y los eliminados en ella con «Recuperar» mientras se pueden recuperar.
- No cobra al crear: todo negocio nace en Gratis y el plan de pago se elige después en la Tienda.
- No enseña un código QR: la tarjeta «En tus dispositivos» comparte la dirección y las aplicaciones.
- No tiene una API para escribir planes: el personal los mantiene en el admin.
- No pausa ni reinicia negocios, ni enseña su CPU, su memoria o sus conexiones: un solo servicio sirve a todos.
- No pausa, avisa ni borra un negocio gratuito porque nadie lo use, ni lo despierta al volver: sin un servidor por
  negocio no hay nada que dormir, y no hay borrado por inactividad hasta medir lo que cuesta uno ocioso.
- No conecta un dominio raíz (minegocio.es): ni admite CNAME ni la entrada de ERPlora tiene una IP fija que dar.
- No sirve la aplicación ni la entrada por el dominio propio: la cookie de sesión no llega a otro dominio.
- No entra sola en un negocio ya existente al abrir la Entrada, tampoco con uno solo: elige la persona.
- No tiene una página con las personas de todos los negocios: cada negocio enseña las suyas en «Miembros» (el
  panel es Negocios, Tienda, Facturación y Cuenta).
- No enseña la actividad reciente de las personas ni cuántas están conectadas: la actividad vive dentro del negocio.
- Nadie se sale solo de un negocio: lo quitan el propietario o un administrador, como en Square, Toast o Shopify.
- No da de alta a empleados que solo usen un PIN en la caja: toda persona entra en el negocio por «Miembros», con su
  cuenta, y su PIN o su placa se ponen dentro del negocio.
- No da de alta, no comprueba ni quita en erplora.com a las personas que se añaden o se quitan dentro del negocio:
  quién tiene cuenta y acceso se decide en «Miembros» (HUBS-F24 a HUBS-F28) y el negocio lo recibe en su foto
  (HUBS-F31); la entrada de cada persona la comprueba erplora.com al saltar al negocio.
- No firma un permiso para comprobarlo sin conexión: el negocio en la nube guarda su foto y no pregunta en cada venta;
  el permiso firmado de una aplicación que trabaje sin conexión llegará con el modo local.
- No enseña una página con las aplicaciones instaladas en cada negocio: las encendidas viven en el negocio y las de
  pago se ven en Tienda › Módulos (BILLING-F31).
- No clasifica las aplicaciones en unidades funcionales, categorías ni subcategorías: cada aplicación declara su
  sección y sus tipos de negocio (APPS-F06).
- La propiedad no se da cambiando el rol: solo con un traspaso que la otra persona acepta.
