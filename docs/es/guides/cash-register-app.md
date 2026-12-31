# ¿Puede una app hacer de caja registradora en un bar?

Sí: una app de caja registradora en una tableta cobra, imprime el tique con VeriFactu, abre el cajón y cuadra la caja al cerrar. Qué necesitas y qué mirar.

La respuesta corta: sí. Una tableta con una app de caja registradora hace lo mismo que la caja de toda la vida (cobrar, imprimir el tique, abrir el cajón y sacar el cierre del día) y además guarda cada venta para buscarla, reimprimirla o devolverla. Lo que cambia es la ley: para la Agencia Tributaria, la caja que imprime tiques es un sistema de facturación, y tiene que cumplir VeriFactu.

Esta guía la escribe el equipo que hace ERPlora, que tiene una app de caja registradora. Por eso te contamos también lo que no hace.

## ¿Mi caja registradora tiene que cumplir VeriFactu?

Si tu bar tiene que emitir tiques, sí. En sus preguntas frecuentes, la Agencia Tributaria dice que quien usa «una caja para registrar las ventas realizadas e imprimir para cada una de ellas lo que debería ser una factura simplificada» está sujeto al reglamento, y que tiene que cumplirlo «bien adaptando las cajas registradoras (si esto fuera posible), bien adquiriendo algún sistema informático de facturación (SIF) adaptado». Tras el Real Decreto-ley 43/2026, el plazo es antes del 6 de octubre de 2028.

Si tributas en módulos (el régimen simplificado del IVA), en general no tienes que emitir factura, y esas mismas preguntas frecuentes explican cuándo te afecta igual. Pregúntalo a tu gestoría antes de decidir. Las reglas completas están en nuestra [guía de VeriFactu](/es/guias/que-es-verifactu/).

## ¿Qué hace la app que hacía la caja?

- **Cobrar**: con [Ventas / TPV](/es/apps/sale/) tocas los productos y cobras en efectivo, con tarjeta o repartido entre varios medios. En la barra, la cuenta de una mesa sigue abierta mientras toman.
- **El tique**: [Impresión](/es/apps/printing/) lo saca por la impresora de tiques de red, con su código QR.
- **El cajón**: si lo conectas a la impresora de tiques, se abre solo al cobrar en efectivo; con tarjeta no se abre, porque no hay nada que guardar.
- **El cierre del día**: con [Caja](/es/apps/cash_register/) abres el turno con el fondo del cajón, los cobros en efectivo se apuntan solos, apuntas a mano las entradas y salidas (el cambio que traes, un pago a un proveedor) y al cerrar cuentas el cajón por billetes y monedas. Caja compara lo que debería haber con lo que has contado, guarda la diferencia y te imprime el informe parcial (X) o el cierre (Z).

## ¿Y el registro para la Agencia Tributaria?

De eso se encarga [VeriFactu](/es/apps/verifactu/): cada tique se convierte en su registro, encadenado al anterior, y se envía a la Agencia Tributaria; lo que no puede salir en el momento espera en la cola y sale solo después. Para enviarlos de verdad, el negocio sube su propio certificado digital; mientras tanto, la app trabaja contra el entorno de pruebas de la Agencia. Nuestra declaración responsable es pública: [declaración responsable de ERPlora](/es/legal/declaracion-responsable/).

## ¿Qué necesito además de la app?

- **Una tableta o un ordenador**: ERPlora funciona en tabletas Android, en ordenadores con Windows y en el navegador. Los modelos que te valen están en [dispositivos](/es/dispositivos/).
- **Una impresora de tiques de red** y, si quieres que se abra solo, un cajón conectado a ella.
- **El datáfono de tu banco**. La app no se conecta al datáfono: cobras en él y confirmas el cobro en la pantalla.

## ¿Y si tengo barra y terraza?

Puedes cobrar desde varias tabletas a la vez; cuántas entran en cada plan está en la [página de precios](/es/precios/), que es la que vale. Lo que tienes que saber es que Caja lleva un solo turno abierto para todo el bar: el efectivo de todas las tabletas va al mismo turno y se cuenta junto. Dos cajones con su propio cierre cada uno, abiertos a la vez, todavía no se puede.

## ¿Qué no hace?

- No se conecta al datáfono.
- No abre el cajón sin una venta: si tienes que abrirlo para dar cambio, se abre a mano.
- No sirve en el País Vasco ni en Navarra, que tienen sus propios sistemas de facturación.

Si buscas un programa gratis para empezar, mira la guía del [TPV gratis para un bar](/es/guias/tpv-gratis-bar-verifactu/); si tu local es de comida rápida, la del [software de comida rápida](/es/guias/software-comida-rapida-para-llevar/). Lo que ERPlora hace para cada tipo de local está en sus páginas de [bar](/es/sectores/bar/) y de [restaurante](/es/sectores/restaurant/).

## ¿Cómo lo hemos comprobado?

En la fecha de actualización de arriba leímos las páginas de la Agencia Tributaria que enlazamos en las fuentes; las frases entre comillas son suyas. Lo que contamos de ERPlora sale de cómo funciona cada app en esa misma fecha.

## Fuentes

- AEAT: [Preguntas frecuentes: ámbito de aplicación, con las cajas registradoras](https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/cuestiones-generales-ambitos-aplicacion.html), fecha de consulta: 31 de diciembre de 2026.
- AEAT: [Nota informativa sobre la ampliación del plazo](https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/nota-informativa-ampliacion-plazo-adaptacion-facturacion.html), fecha de consulta: 31 de diciembre de 2026.
- AEAT: [Preguntas frecuentes: declaración responsable](https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/certificacion-sistemas-informaticos-declaracion-responsable.html), fecha de consulta: 31 de diciembre de 2026.

<!-- faq -->
## Preguntas frecuentes

### ¿Puedo seguir con mi caja registradora de siempre?

Solo si su fabricante la adapta a VeriFactu y te da su declaración responsable. Pregúntaselo a quien te la vendió; si la respuesta es que no, toca cambiarla por un programa adaptado.

### ¿La app abre el cajón del dinero?

Sí, si el cajón va conectado a la impresora de tiques: se abre al cobrar en efectivo, después de imprimir el tique.

### ¿Saca el cierre de caja (Z) como mi caja de ahora?

Sí. Al cerrar el turno, Caja guarda lo que debería haber, lo que has contado y la diferencia, y te imprime el cierre (Z); durante el turno puedes sacar el informe parcial (X).

### ¿Cuántas tabletas puedo usar a la vez?

Depende del plan. Lo que incluye cada uno está en la [página de precios](/es/precios/).
