# DECLARACIÓN RESPONSABLE DEL SISTEMA INFORMÁTICO DE FACTURACIÓN

## 1.a) Nombre del sistema informático a que se refiere esta declaración responsable

**ERPlora Hub**

## 1.b) Código identificador del sistema informático a que se refiere el apartado 1.a) de esta declaración responsable

**EC**

## 1.c) Identificador completo de la versión concreta del sistema informático a que se refiere esta declaración responsable

**2.0**

Es la versión que cada instalación declara en el campo `Version` de sus registros de facturación.

## 1.d) Componentes, hardware y software, de que consta el sistema informático a que se refiere esta declaración responsable, junto con una breve descripción de lo que hace dicho sistema informático y de sus principales funcionalidades

ERPlora Hub es un software de gestión para negocios que permite, entre otras cosas, vender en el
mostrador, expedir facturas y facturas simplificadas, consultarlas y remitir sus registros de
facturación a la Agencia Estatal de Administración Tributaria (AEAT). Se presta como servicio en la
nube (SaaS), en la infraestructura contratada por el productor en la Unión Europea. No incluye
hardware: se usa desde un navegador o desde la aplicación instalable.

Consta de los siguientes componentes de software, todos ellos del productor y todos en la versión 2.0:

1. **Núcleo de ejecución (runtime)** — gestiona los usuarios y sus permisos, guarda los datos de cada
   negocio y custodia, cifrado, el certificado electrónico del obligado tributario.
2. **Motor fiscal** — genera el registro de facturación, calcula su **huella SHA-256 encadenada**,
   compone el XML, lo valida contra los esquemas publicados por la AEAT y gestiona la cola de envío.
   **Es el único componente que construye registros de facturación.**
3. **Módulos funcionales** — facturación, ventas, impuestos y catálogo, entre otros. No intervienen
   en el cálculo de la huella ni en la remisión.
4. **Interfaz de usuario** — aplicación web y aplicación instalable, que son presentación del mismo
   sistema.
5. **Plano de control** — servicio del productor que gestiona la cuenta de cada cliente y publica
   esta declaración responsable. No construye ni conserva registros de facturación.
6. **Servicio de remisión** — servicio en la nube del productor por el que pasan todos los envíos.
   Forma parte indisociable del sistema y comparte su versión, la 2.0. Recibe de la instalación el XML ya construido, comprueba que el NIF del obligado
   que consta en él es el que declara la instalación, lo entrega a la AEAT **sin modificarlo** y
   devuelve su respuesta. **No genera registros, no los altera y no los conserva.**

Principales funcionalidades en relación con la normativa:

- **Registro de facturación por cada factura**, generado automáticamente al expedirla, sin que
  dependa de una decisión del usuario.
- **Encadenamiento**: cada registro incorpora la huella del registro anterior de la misma instalación
  y obligado, de modo que una alteración u omisión posterior es detectable.
- **Integridad e inalterabilidad**: el contenido de un registro generado no se modifica ni se borra;
  las correcciones se practican con registros de subsanación y facturas rectificativas, que quedan
  encadenados.
- **Trazabilidad y conservación**: se conservan los registros, el XML de cada uno, la huella SHA-256
  del envío en que salió, el identificador de ese envío y la respuesta de la AEAT.
- **Remisión automática a la AEAT**, con cola de reenvío ante falta de conexión o incidencia. El
  sistema no ofrece ninguna opción para excluir un registro de la remisión.
- **Código «QR» tributario** y mención «VERI\*FACTU» en las facturas expedidas.
- **Separación de entornos**: los registros de prueba y los reales pertenecen a cadenas distintas y se
  remiten a sistemas distintos de la AEAT. Una vez generado el primer registro real, la instalación no
  puede volver a pruebas.

## 1.e) Indicación de si el sistema informático a que se refiere esta declaración responsable se ha producido de tal manera que, a los efectos de cumplir con el Reglamento, solo pueda funcionar exclusivamente como «VERI\*FACTU»

**S** — Sí. Modalidad: `SOLO VERI*FACTU`.

## 1.f) Indicación de si el sistema informático a que se refiere esta declaración responsable permite ser usado por varios obligados tributarios o por un mismo usuario para dar soporte a la facturación de varios obligados tributarios

**S** — Sí. Cada negocio tiene su propia instalación, con su base de datos y su cadena de registros
independientes.

## 1.g) Tipos de firma utilizados para firmar los registros de facturación y de evento en el caso de que el sistema informático a que se refiere esta declaración responsable no sea utilizado como «VERI\*FACTU»

No procede. El sistema solo puede utilizarse como «VERI\*FACTU», por lo que no firma electrónicamente
los registros de facturación ni genera registros de evento.

## 1.h) Razón social de la entidad productora del sistema informático a que se refiere esta declaración responsable

**ERPLORA CLOUD SL**

## 1.i) Número de identificación fiscal (NIF) español de la entidad productora del sistema informático a que se refiere esta declaración responsable

**B27593136**

## 1.j) Dirección postal completa de contacto de la entidad productora del sistema informático a que se refiere esta declaración responsable

Avda. de Lisboa, 17, 2º C — 28822 Coslada (Madrid), España

## 1.k) La entidad productora del sistema informático a que se refiere esta declaración responsable hace constar

Que dicho sistema informático, en la versión indicada en ella, cumple con lo dispuesto en el
artículo 29.2.j) de la Ley 58/2003, de 17 de diciembre, General Tributaria, en el Reglamento que
establece los requisitos que deben adoptar los sistemas y programas informáticos o electrónicos que
soporten los procesos de facturación de empresarios y profesionales, y la estandarización de formatos
de los registros de facturación, aprobado por el Real Decreto 1007/2023, de 5 de diciembre, en la
Orden HAC/1177/2024, de 17 de octubre, y en la sede electrónica de la Agencia Estatal de
Administración Tributaria para todo aquello que complete las especificaciones de dicha orden.

## 1.l) Fecha y lugar en los que la entidad productora del sistema informático suscribe esta declaración responsable

Fecha: **30 de diciembre de 2026**.

Lugar: **Coslada (Madrid), España**.

Firmado por el representante legal de ERPLORA CLOUD SL.

---

## Anexo

### 2.a) Otras formas de contacto con la entidad productora

Correo electrónico: legal@erplora.com

### 2.b) Direcciones de Internet de la entidad productora

- Sitio web: https://erplora.com
- Archivo de declaraciones responsables: https://erplora.com/es/legal/declaracion-responsable/

### 2.c) Cómo cumple el sistema las especificaciones

**Datos del sistema en cada registro de facturación** (bloque `SistemaInformatico`):

| Campo | Valor |
|---|---|
| `NombreRazon` | ERPLORA CLOUD SL |
| `NIF` | B27593136 |
| `NombreSistemaInformatico` | ERPlora Hub |
| `IdSistemaInformatico` | EC |
| `Version` | 2.0 |
| `NumeroInstalacion` | El identificador único del negocio en ERPlora |
| `TipoUsoPosibleSoloVerifactu` | S |
| `TipoUsoPosibleMultiOT` | S |

**Remisión a la AEAT con el certificado del obligado tributario.** Para remitir registros reales, el
obligado incorpora a su instalación su propio certificado electrónico, que se guarda **cifrado** en
su base de datos junto con su contraseña. En cada envío, la instalación entrega al servicio de
remisión el XML y ese certificado; el servicio abre con él la conexión **TLS mutua** con la AEAT,
entrega el XML y devuelve la respuesta. El servicio usa el certificado solo durante el envío y no lo
conserva. El productor remite los registros de sus propias facturas con su propio certificado.

**Paso al entorno real.** Una instalación empieza en el entorno de pruebas de la AEAT, cuyos registros
no tienen efectos tributarios. Solo puede pasar al entorno real con un certificado propio vigente que
la AEAT de pruebas haya aceptado. Sin él sigue en pruebas, donde los envíos pueden hacerse con el
certificado del productor. Si, ya en el entorno real, el certificado falta o caduca, los registros
pendientes esperan en la cola y el sistema no permite expedir facturas nuevas hasta que haya uno
vigente.

### 2.d) Otra información

- **Actualización**: la realiza el productor; el obligado no puede alterar los componentes del sistema
  ni elegir la versión que ejecuta.
- **Versiones**: esta declaración (**v2** del archivo) ampara la versión **2.0** del sistema. Las
  versiones anteriores están amparadas por la declaración **v1**, firmada el 8 de agosto de 2026, que se
  conserva (art. 13.3 del Reglamento). Lo que cambia es la remisión: el productor ya no ofrece remitir con un
  certificado suyo los registros reales de sus clientes.
