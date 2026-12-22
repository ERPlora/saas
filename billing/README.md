# `billing` — lo que una cuenta paga a ERPlora y su IVA

App de plataforma del SaaS (`LiveAppConfig`, `kind = "platform"`), detrás de `hubs` en `INSTALLED_APPS`
(grafo `accounts ← hubs ← billing`, plan `knowledge/raw/plans/2026-10-13-panel-saas-unificado.md` §2 punto 15 y §3).
Lote **L2-A**: el motor de IVA de la UE, portado de `erplora-old/saas` `apps/dashboard/fiscal/` (`origin/develop`,
`c5ca8cae8`) con sus tests. Lote **L2-B**: Stripe (pago de planes y módulos, la suscripción de cada negocio, el
webhook único y el impago), portado de `hubs/subscriptions`, `hubs/main/webhooks.py`, `services/lifecycle.py` y
`apps/core/stripe_*`. Lote **L3-C**: las facturas de ERPlora a sus clientes (se registran del webhook, se numeran
aquí y las emite el hub de plataforma del Hub, `ERPlora/hub`) y la sección Facturación (Facturas · Suscripciones · Datos de
pago); detalle en «Facturas de ERPlora (L3-C)».

## Qué hay

| Pieza | Qué hace |
|---|---|
| `models/tax.py`, `models/oss_notices.py` | `TaxCategory` (qué se vende), `TaxRule` (tipo por país/región/categoría con vigencia; `is_subject=False` = no sujeta), `FiscalPolicy` (emisor, alta en el ROI, OSS y su umbral; una sola fila), `CompanyConfig` (identidad fiscal de ERPlora, la del solicitante de VIES; una sola fila), `VatCheck` (bitácora de VIES: cada consulta es una fila nueva, nunca se edita) y `OssNotice` (los avisos al equipo del 80 % y del cruce del umbral OSS, uno por año y tipo) |
| `vat.py` | Calificación: `quote_vat` (lo que se SUMA a un neto; `None` = no se vende), `resolve_vat` (reparte lo ya cobrado, concilia el cero de Stripe en una venta sujeta), `vat_rate_for`. Sin ORM: lee la tabla por `queries` |
| `vat_breakdown.py` | El desglose de un importe en base y cuota: los tratamientos (`domestic`, `oss`, `reverse_charge`, `not_subject`, `exempt`), `VatBreakdown`, `add_vat`, `split_gross` y el reparto de lo cobrado (`_breakdown`). Sin ORM ni consultas |
| `payer.py` | `Payer`: quién paga una venta (dónde está, su NIF y si VIES lo probó). Lo lee `queries.payer_of` y cada puerta que vende se lo da entero al motor. Sin ORM ni consultas |
| `vat_countries.py` | Dónde factura y vende ERPlora: los tipos generales de la UE-27 (`EU_VAT_RATES`, el respaldo de la tabla), `BILLING_COUNTRIES`, `SOLD_TO_COUNTRIES`, `tax_id_type_for` y la región fiscal de un código postal español. Sin ORM ni consultas |
| `vies.py` | Cliente REST de VIES como solicitante identificado; nunca lanza: red caída, timeout, HTTP ≥ 400, JSON roto o «válido sin número de consulta» = `unavailable` |
| `services/vat_clearance.py`, `services/payer_vat_numbers.py`, `services/sale_tax.py` | Las puertas: el veredicto de VIES (`check_vat_number`, `verify_customer_vat`, `clear_tax_id_for_stripe`, `record_manual_override`), el NIF del pagador (`validate_vat_for_profile` y la operación `billing.vat_check.run`) y el impuesto de una venta (`sale_quote`, `sale_tax_rates`, `require_billing_location`) |
| `queries/tax.py` | `tax_rule`, `fiscal_policy`, umbral OSS (`uses_destination_rate`/`destination_rate_applies`), `vies_requester`, `latest_vat_check`, `payer_of(hub)`; la operación `billing.tax.preview` |
| `stripe_tax_rates.py` | Qué `TaxRate` de Stripe necesita una venta (`TaxRateSpec`) y si uno existente lo es (`matches`). **No llama a Stripe**: el espejo (`TaxRate.list`/`create`, caché 24 h) es de L2-B (ver el docstring) |
| `seed.py` + `manage.py seed_tax_rules [--dry-run]` | Datos de hoy: tipos generales UE-27 de 2026, Canarias/Ceuta/Melilla no sujetas, Reino Unido no sujeto desde 2021-01-01, 6 categorías, la política y ERPlora (Modelo 036). Solo crea lo que falta; nunca pisa lo editado en el admin. Lo escribe también la migración `0002_seed_tax_data` |
| `admin/tax.py` | Tabla de tipos editable, política y empresa como filas únicas, bitácora de VIES de solo lectura con forzado manual (autor y motivo) y la acción «Comprobar ahora en VIES» |

## Operaciones

- `billing.vat_check.run` — `POST /api/billing/vat-check` `{vat_number, country?}` → `{vat_number, status,
  valid, name, address, consultation_number, checked_at, is_current, reverse_charge, manual_override}`.
  Permiso propio `billing.vat_check` (toda cuenta con sesión; `billing.manage` no se da a nadie por defecto).
  Reutiliza una prueba vigente; si no, consulta y anota una fila (evento `billing.vat_check.completed`).
  `status`: `verified` · `invalid` · `unavailable` · `national` · `outside_vies`. `reverse_charge` es lo que
  hará la venta, con la misma regla que el motor (`vat.reverse_charge_applies`: ROI, país de la UE distinto
  del emisor, país informado y prueba de VIES). Un NIF, NIE o CIF español se comprueba con python-stdnum, su
  carácter de control incluido. Errores: 422 `invalid_payload` (`fields.vat_number`), 429
  `billing.vat_check_throttled` o `billing.vat_check_in_progress` (una comprobación por persona a la vez),
  503 `billing.vat_check_not_recorded`. VIES caído es un 200 `unavailable`.
- `billing.tax.preview` — `GET /api/billing/tax-preview?country=&postal_code=&vat_number=&net=&category=plan|module`
  → tratamiento, tipo, cuota y total, `b2b`, `vat_status` (lo que diga la bitácora, más `absent` y
  `unchecked`) y `reverse_charge`. Consulta de solo lectura: nunca pregunta a VIES.

## Reglas que conviene saber

- **Código postal español**: solo cinco dígitos nombran provincia («3500» no es Las Palmas). Al vender, un
  lugar español sin código válido no se tarifica (409 `billing.billing_location_required`); al facturar lo
  ya cobrado, se trata como península (se cobra el IVA, con aviso en el log).
- **Reino Unido**: no sujeto; solo se vende a empresas (sin número de IVA británico, 409
  `billing.uk_business_required`).
- **Umbral OSS**: `queries.cross_border_b2c_cents` suma la base de las facturas B2C a otros estados de la UE emitidas
  aquí (L3-C; las rectificativas restan) a lo que `FiscalPolicy` guarda a mano del SaaS antiguo (año en curso
  y anterior, en céntimos). Sin esos importes el total es «desconocido» en el admin. Desde el año arrastrado
  (`oss_carried_year`) el total se sabe solo: los años siguientes son las facturas de aquí y el «año en curso»
  arrastrado pasa a ser el «año anterior», sin tocar el admin cada enero.
- **Tipo de la suscripción viva** (`services.live_rates.retax_subscription`, BILLING-F02/F06, erplora-old/saas#2293): al guardar los datos
  de facturación (`hubs.billing_profile.update`, tras el COMMIT, en `services.live_rates.retax_payer`, que antes pone los
  datos en el cliente de Stripe con `services.stripe_customers.push_payer_to_stripe`, BILLING-F01: los mismos parámetros que
  `ensure_customer`, nada si el pagador aún no es cliente; un fallo se anota `billing.customer_push_failed` y no
  impide el recálculo) y cada día (`manage.py retax_subscriptions`),
  cada item de una suscripción `active`/`trialing`/`past_due` recibe los `TaxRate` que el motor da hoy, sin
  prorrateo. Quitar un tipo es `tax_rates: ""` (una lista vacía la descarta el SDK y Stripe deja el tipo viejo;
  comprobado contra la API de prueba). Con una bajada programada (`PlanChangeSchedule`), la primera factura del
  plan nuevo la cobra la fase siguiente del calendario con los items que se fijaron al programarla:
  `_retax_schedule` re-declara cada fase que aún no terminó con los tipos de hoy (la actual conserva su
  `start_date`, su `trial_end` y su `end_date`; `end_behavior: release`; sin prorrateo). En las fases un tipo se
  quita con `tax_rates: []` y cambiar la fase actual cambia la suscripción en el acto (comprobado contra la API
  de prueba); un precio que ningún plan ni módulo tiene conserva su tipo. Un lugar que no se vende queda
  `refused` y el comando sale con error.
- **Avisos de la OSS** (`services.oss_notices.note_oss_threshold`, BILLING-F06, erplora-old/saas#2297/#2299): cada factura cobrada que
  cuenta para el umbral (B2C a otro estado de la UE, sin NIF-IVA comprobado) mira el total del año; la que lo
  lleva por encima del 80 % (`oss.OSS_WARNING_PERCENT`, que también lee el correo) anota un `OssNotice` `near`
  y la que lo cruza (o la primera del año si el anterior cerró por encima) uno `crossed`, cada uno una vez al
  año (único por `(year, kind)`;
  el cruce primero, así un salto directo solo avisa del cruce). Sin avisos con el alta voluntaria en la OSS.
  El correo va a `SUPPORT_EMAIL` tras el COMMIT (cabecera `X-ERPlora-Notice: billing.oss_near|crossed`); uno
  que no salió se reenvía en `retax_subscriptions`, que sale con error mientras quede alguno
  (`notices_failed`). Anotar el aviso nunca rompe el cobro (`_note_oss_threshold_quietly`). Admin de solo
  lectura «Avisos de la OSS».

## VIES

- Por entorno: `VIES_ENDPOINT` (REST de la Comisión), `VIES_CONNECT_TIMEOUT_SECONDS` (3) y
  `VIES_TIMEOUT_SECONDS` (5); presupuesto por persona `VAT_CHECK_RATE` (`20/m`) y global
  `VAT_CHECK_GLOBAL_RATE` (`60/m`). Solo gasta presupuesto una consulta que de verdad sale hacia VIES.
- Como mucho 3 consultas a la vez por proceso (cada una tiene una conexión de BD esperando); la cuarta es
  `unavailable` en el acto, sin esperar.
- Sin cola de revalidación (ronda 11: sin `django.tasks`): solo se reutiliza una prueba vigente; lo demás se
  vuelve a preguntar en la siguiente necesidad.
- En los tests nunca se llama al servicio real: el `conftest.py` raíz apunta `VIES_ENDPOINT` a un puerto
  cerrado y `billing/tests/vies_double.py` falsea solo la red con respuestas grabadas.

## Stripe (L2-B)

**Una suscripción de Stripe por negocio**, con items: el plan y los módulos comprados, a precio **neto** más
**nuestros** `TaxRate` (uno por item, del motor de IVA; nunca `automatic_tax`). PLAN-SAAS §3.2–§3.4 y §4.

| Pieza | Qué hace |
|---|---|
| `stripe_service.py` | La única puerta a Stripe (el único módulo que importa `stripe`): `client()` con la clave del entorno (restringida `rk_live_` en prod; sin clave no se llama a nada), 1 reintento y `STRIPE_TIMEOUT_SECONDS`; devuelve dicts; errores `StripeUnavailable` (red, 429, 5xx) y `StripeRefused` (tarjeta, objeto inexistente, configuración); espejo de `TaxRate` (`tax_rate_ids`: reutiliza uno exacto y exclusivo, crea el que falta, 24 h en caché, nunca crea a ciegas si el listado falla); firma del webhook |
| `stripe_payments.py` | Lo que Stripe cobró y devolvió de una factura: la factura que pagó un cobro, las devoluciones de una factura o de un cargo, la tarjeta que paga y por qué falló un cobro |
| `stripe_keys.py`, `stripe_period.py`, `stripe_checkout.py`, `stripe_test_clocks.py` | Modo de una clave (`sk_`/`rk_`), periodo de la suscripción (en el item desde la API de 2025), `ui_mode = embedded_page` y `metadata.kind`, relojes de prueba (rechaza una clave live) |
| `models/discounts.py`, `discount_terms.py`, `stripe_coupons.py` | `Discount`, las condiciones de un descuento (ver «Descuentos y códigos promocionales»): lo que quita de un importe, a qué planes y periodicidades se aplica, su nombre y su cupón espejo en Stripe |
| `models/promo_codes.py`, `models/payments.py` | `PromoCode` (días de prueba, ADR-0107, o un `Discount`), `CheckoutAttempt` (un Embedded Checkout por intención; la misma selección reutiliza su sesión abierta), `WebhookEvent` (cada evento una vez) y `PaymentFailure` (por qué no se cobró una renovación) |
| `webhooks.py` | `POST /webhooks/stripe/`: firma de Stripe → reclamo del evento (`services/webhook_events.py`) → `services.webhook_dispatch.process_stripe_event`, que lo entrega a su manejador: el checkout (`services/checkout_webhooks.py`), la factura pagada o sin cobrar (`services/invoice_webhooks.py`), la suscripción y la tarjeta del pagador (`services/subscription_webhooks.py`); el negocio del que habla un evento, en `services/webhook_targets.py` |
| `management/commands/sweep_unpaid.py` | `saas-cron`: impagos que Stripe dejó de reintentar, suscripciones de negocios eliminados, pagadores de cuentas eliminadas (`payers_forgotten`) y usos de códigos reservados por pagos que ya no se pueden completar (`promo_holds_released`) |
| `management/commands/retax_subscriptions.py` | `saas-cron` (diaria): el tipo de hoy en cada suscripción viva y en las fases de su bajada programada (cambio de dirección no empujado, umbral OSS) y el reenvío de los avisos de la OSS que no salieron |
| `management/commands/audit_stripe_webhooks.py` | `saas-cron` (diaria, 05:40 UTC, `ERPlora/aws#21`) o a mano (`--base-url` para otro entorno): Stripe manda a `/webhooks/stripe/` exactamente `STRIPE_WEBHOOK_EVENTS` (BILLING-F39) |

### Operaciones (solo el propietario del negocio; permiso `billing.pay`)

- `billing.checkout.start` — `POST /api/billing/checkout/start` `{hub_id, plan|module, interval, promo_code}`.
  Negocio sin suscripción de Stripe (Gratis): Embedded Checkout → `{flow: "checkout", client_secret, session_id,
  publishable_key}`. Con suscripción: `{flow: "confirm", preview: {amount_due_cents, tax_cents, currency,
  proration_date}}` (`invoices.create_preview`). Un plan comprado durante una prueba conserva los días que le
  quedan (`trial_end`); un código promocional los sustituye si da más; menos de 48 h no se arrastran. Desde el
  2026-10-15 ningún plan trae prueba (el plan Gratis es la entrada): el mecanismo queda dormido hasta que el staff
  dé días de prueba a un plan en el admin. Un código con **descuento** (ver «Descuentos y códigos promocionales»)
  abre la sesión con el cupón del descuento en `discounts` y `payment_method_collection="always"`, sin `trial_end`
  (ni el de la prueba del alta). Un código solo vale al comprar un plan: en la compra de un módulo no se lee.
- `billing.checkout.confirm` — añade un módulo a la suscripción con el prorrateo de la vista previa: se cobra ya
  (`always_invoice`) o no se añade (`error_if_incomplete`; tarjeta rechazada → 409 `billing.card_declined`).
- `billing.plan.change` — cambia el precio del item del plan (y, si cambia la periodicidad, el de cada módulo),
  igual: ahora o nada. Gratis no es un cambio: 409 `billing.plan_is_free` (se cancela).
- `billing.plan.cancel` / `billing.plan.keep` — `cancel_at_period_end`; al vencer, el negocio vuelve a Gratis.
  `keep` con una factura sin pagar → 409 `billing.invoice_unpaid`.
- `billing.module.cancel` / `billing.module.keep` — el item sale sin prorrateo y el módulo vale hasta fin de
  periodo (`valid_until` en la foto); si es lo último que cobra la suscripción, se cancela al fin de periodo.
  `keep` de un módulo que ya no se vende (`Module.is_active` apagado) → 409 `billing.module_off_sale` (erplora-old/saas#2589:
  se cancela, nunca se recompra deshaciendo); uno terminado → 409 `billing.module_ended`. Un módulo terminado
  (`valid_until` pasado) ya no sale en la foto, en `billing.subscription.list` ni en la Tienda, que lo vuelve a
  vender; el aviso de Stripe de la renovación que ya no lo cobra borra su fila (BILLING-F34).
- `billing.portal.open` — sesión del Customer Portal (tarjetas y recibos de Stripe); `{url}`.
- `billing.promo.check` — `GET /api/billing/promo-check?code=` → `{code, valid, trial_days, discount}`: los días
  de prueba, o las condiciones del descuento (`DiscountOut`: `percent_off` o `amount_off_cents` con `currency`,
  `duration`, `duration_in_months` y `applies_to` con los planes y las periodicidades); presupuesto por persona
  `PROMO_CHECK_RATE` (429 `billing.promo_check_throttled`). El texto («Gratis durante 6 meses», «20 % de
  descuento en el primer pago») y el precio «después» los pone el panel (`frontend/discount-text.ts`) desde las
  condiciones y el catálogo.

### Descuentos y códigos promocionales

Dos piezas, con los nombres de Stripe:

- **`Discount`** (el cupón): quita un porcentaje (`percent_off`, 1–100) **o** un importe (`amount_off_cents`, en
  `eur`), durante `once` (el primer pago), `repeating` (`duration_in_months`, 1–36, solo con esa duración) o
  `forever`, y se aplica a los planes que nombra (`plans`; ninguno = todos los de pago), nunca a un módulo. Todo lo
  comprueba la base de datos y el admin.
- **`PromoCode`** (lo que escribe el cliente): da `trial_days` (1–365) **o** un `Discount`, nunca los dos; con su
  vigencia, su tope de usos y si está activo. Un descuento puede tener varios códigos; un código canjeable pide
  también que su descuento esté activo.

En el admin, **Facturación › Descuentos** lleva sus códigos debajo. Usado un código (o reservado por un pago
abierto), las condiciones del descuento (importe, duración, planes) y el código, su descuento y sus días quedan de
solo lectura, y ni el descuento ni el código se borran: se desactivan. Lo protege también la base de datos
(`PromoRedemption.promo` y `PromoCode.discount` son `PROTECT`): borrar un código usado se llevaría sus usos, y el mismo
negocio y pagador podrían volver a usarlo. La migración `0012_discounts` no se deshace mientras exista un código con
descuento.

**El cupón de Stripe es un espejo** que no se guarda: id `erp-discount-<descuento>-<huella>` (12 hex del descuento y
8 de la huella de sus condiciones y de los productos de Stripe de sus planes; `billing/stripe_coupons.py`), con un
nombre de hasta 40 caracteres («Free for 6 months»). Cada pago con un código lo pide a Stripe: el primero lo crea y
a los demás Stripe les dice que ya existe (`resource_already_exists`), que no es un error. Mismas condiciones y
productos, mismo cupón en test y en live; otros planes, otro cupón. Un plan sin `stripe_product_id` → 503
`billing.payments_unavailable` y un ERROR en el log. La clave restringida `rk_live_` necesita escribir cupones.

**Al empezar a pagar** (`billing.checkout.start`), antes de llamar a Stripe:

- un descuento `repeating` solo con la facturación mensual (Stripe descontaría el año entero) → 409
  `billing.discount_monthly_only`; `once` y `forever` valen con las dos;
- un plan que el descuento no nombra → 409 `billing.discount_plan_not_covered`;
- en un cambio de plan de un negocio que ya paga, un código con descuento → 409
  `billing.promo_discount_new_subscription_only` (los días de prueba sí se honran);
- un código que el negocio ya no puede usar (agotado, usado por él o por su pagador, apagado o caducado desde que el
  panel lo comprobó) → 409 `billing.promo_not_available` («quítalo para pagar sin él»): nunca se quita en silencio,
  porque el panel ya prometió lo que da.

**El uso se reserva al abrir la sesión** (`services/promo_holds.py`), porque es entonces cuando el cupón entra en
ella: una fila de `PromoRedemption` con `held_until` (25 h; Stripe cierra la sesión a las 24 h) y el pago que la
abrió. El tope va en el `WHERE` del `UPDATE` que suma el uso, que además retiene la fila del código hasta el COMMIT;
detrás de ese cerrojo se comprueba el «una vez por negocio y por pagador», así que dos pagos abiertos a la vez nunca
se llevan el último uso ni dos negocios del mismo pagador el mismo código. El pago completado convierte la reserva en
uso, con la suscripción de Stripe que pagó y `discount_ends_at`, el fin del descuento en la suscripción viva
(`retrieve_subscription` la lee con `expand=["discounts"]`; vacío en `once` y en `forever`). Un pago que se cierra
sin cobrar devuelve el uso: el aviso `checkout.session.expired` o `async_payment_failed`, otro pago del mismo negocio
que lo sustituye (`_expire_other_sessions`), el cambio de dueño (`expire_open_checkouts`) o el reembolso de quien ya
no era el dueño. Una reserva cuya sesión ya no se puede pagar la devuelve la siguiente reserva del mismo código o
`sweep_unpaid` (cada hora), así que ninguna se queda para siempre; si aun así el pago llega después, cuenta como uso,
porque Stripe ya dio el descuento.

**Lo que cubre un descuento es lo que cubre su cupón**: el uso guarda el cupón y los productos de Stripe con los que
se creó (`stripe_coupon_id`, `stripe_products`). Un plan creado después no lo descuenta Stripe, aunque el descuento
sea para todos los planes, y el panel tampoco lo promete.

**Mientras dura, el descuento sigue a la suscripción** (capturado de la cuenta de test con relojes de prueba en
`tests/fixtures/discounts/`):

- subir de plan: el prorrateo llega ya descontado y la renovación sigue con el descuento;
- bajar de plan (al final del periodo, con un schedule): cada fase lleva los mismos `discounts`
  (`{"discount": "di_…"}`), así que el descuento conserva su fin; `retax_subscriptions` los mantiene al rehacer las
  fases (`services/discounts.py`);
- comprar un módulo: el módulo se cobra entero (ni el prorrateo ni su renovación se descuentan);
- pasar a anual con un descuento `repeating` vivo → 409 `billing.discount_blocks_annual` con la fecha; con uno
  `forever`, sí, y se descuenta cada año;
- cancelar, siempre;
- cambiar de dueño: el descuento se dio al negocio, así que sigue en la suscripción del nuevo dueño
  (`billing.plan.take_over`). Una Checkout Session acepta un cupón, nunca un descuento que ya corre (Stripe contesta
  `parameter_unknown` a `discounts[0][discount]`), así que no se puede fijar su fin: uno `forever` sigue con el mismo
  cupón; uno `repeating`, con un cupón espejo de los meses enteros que le quedan, redondeando hacia abajo, y ninguno
  si le queda menos de un mes (así nunca pasa de su fin); uno `once` ya gastado no vuelve. El uso pasa a la
  suscripción nueva, con su fin (o ya terminado si no pasó nada).

**Un plan que el cupón no cubre** (uno que el descuento no nombra, o creado después) no se bloquea: el cliente puede
cambiar a él. Stripe deja de descontar, la vista previa enseña el precio real y la próxima factura lo cobra entero;
`billing.subscription.list` no enseña el descuento.

`billing.subscription.list` da `discount` (`{code, ends_at, terms}`) mientras la suscripción lo lleva (uno `once`,
tras su pago, ya no; uno `repeating`, hasta su fin) en el plan que factura, el de una bajada que espera incluido, si
su cupón cubre el producto de ese plan; y resta de la próxima factura lo que quita del plan antes del IVA si sigue
vivo en la renovación, como hace Stripe.

**Las facturas.** La línea de Stripe trae su `amount` antes del descuento y `discount_amounts` con lo que quitó; el
porcentaje se redondea al céntimo, la mitad hacia arriba (el 20 % de 29,99 € son 6,00 €) y un importe mayor que el precio deja
la línea a 0. `billing.invoice.record` registra también la de total 0 con subtotal mayor que 0
(`services/invoice_discounts.py`); la de una prueba (subtotal 0) sigue sin factura. `InvoiceLine.discount_cents`
guarda el descuento sin IVA y `net_cents` la base ya descontada; `vat_breakdown._breakdown` no concilia ni avisa de «cobrado
sin IVA» cuando no se cobró nada. La factura con descuento, también la de 0 €, se numera, se manda al hub de
plataforma (cada línea lleva `discount_cents`, siempre positivo y sin IVA: el hub le pone el signo de la línea y, en
una línea OSS, su tipo) y sale en la lista, la ficha, el PDF, el CSV, el admin, el ZIP de PDF, el correo y el
informe para la gestoría. Al acabar el descuento se cobra el precio normal sin hacer nada.

Lo que cambia la suscripción se lee de vuelta de Stripe y lo escribe `hubs.subscription.apply` (una app escribe
en otra solo por sus operaciones), que sube `state_version` y empuja la foto al Hub tras el COMMIT.

### Guardas de dinero (en este orden; ninguna llama a Stripe)

1. Sin clave usable: 503 `billing.payments_unavailable` (en live solo vale una clave **restringida**
   `rk_live_`; la secreta `sk_live_` se rechaza y `check --deploy` falla con `billing.E001`; en producción con
   `DEBUG` apagado una clave de test tampoco vale, `billing.E003`, para no vender planes por tarjetas de prueba). Con clave live,
   **sin ruta que envíe la factura** (reglas de trabajo §15): 409 `billing.invoicing_unavailable` mientras
   `PLATFORM_INVOICING_ENABLED` esté apagado (por defecto) o el hub de plataforma no conteste
   `GET /internal/platform/invoices/health` → 200 `{"status": "ok"}` (la respuesta buena se guarda 5 min; una mala
   se vuelve a preguntar la próxima vez). Después, **el total OSS sin cargar** (`oss_carried_year` vacío o
   posterior al año): 409 `billing.oss_total_unknown`. Una clave de test no mueve dinero real y no se frena.
   Antes de todo, la cuenta debe ser el **pagador** del negocio (`BillingProfile.owner`) y la suscripción debe
   cobrarse a su cliente de Stripe: tras un traspaso, 409 `billing.payer_required`.
2. Factura sin pagar (suscripción `past_due`/`unpaid` o negocio suspendido): 409 `billing.invoice_unpaid`.
3. Lugar del pagador (409 `billing.billing_location_required`), consumidor del Reino Unido, territorio sin regla.
4. Renovación de más de 400 € con IVA sin NIF del pagador (factura completa, RD 1619/2012 art. 4): 409
   `billing.tax_id_required`.
5. El NIF-IVA solo llega al cliente de Stripe si VIES lo probó (o es nacional); Stripe no lo recoge
   (`tax_id_collection` apagado). Queda como su único identificador fiscal (`stripe_tax_ids.keep_only`): los
   anteriores, y uno que ya no puede viajar, se borran antes de añadir el actual, porque Stripe los imprime todos en
   sus facturas y recibos y rechaza el sexto. Un rechazo al borrar se anota `billing.stripe_tax_id_not_removed` y
   no para la venta; Stripe sin contestar pide reintentar el pago (al guardar los datos, `billing.customer_push_failed`).

### Webhook

Eventos a suscribir en Stripe: **`billing.services.webhook_dispatch.STRIPE_WEBHOOK_EVENTS`**, la única lista (15 hoy: los de
checkout, las facturas y sus rectificativas, las suscripciones y el cliente), que sale de la tabla que los reparte;
`manage.py audit_stripe_webhooks` la compara con el destino de Stripe (cada día a las 05:40 UTC: ver «aws») y
dice qué falta y qué sobra (BILLING-F39). Sin firma válida, 400; sin `STRIPE_WEBHOOK_SECRET`, 503;
duplicado, 200 `duplicate`; en curso en otra entrega, 409; fallo, 500 (Stripe reintenta). Siempre se lee la
suscripción **viva** con el negocio bloqueado (el mismo orden de bloqueo que las operaciones: negocio y después
`PaymentFailure`); si Stripe no contesta, **no se aplica nada**: 500 y Stripe reintenta. Una factura que llega antes que su
`checkout.session.completed` encuentra el negocio por el `hub_id` de los metadatos de su suscripción. Las filas de
`WebhookEvent` se olvidan a los 30 días (`manage.py purge_webhook_events`, BILLING-F37: Stripe solo reenvía 3 días).
Un aviso que nunca llega lo corrige `manage.py sync_subscriptions [--dry-run]` (BILLING-F38): relee cada suscripción
con id de Stripe, bajo el cerrojo del negocio, con el mismo `live_state` que el webhook, y escribe por
`hubs.subscription.apply` solo si algo cambió (y anota `billing.subscription_drift` con los campos); una que Stripe
no conoce (`resource_missing`) o no se pudo leer no se toca y hace fallar la pasada (`task_failed`). Un segundo
checkout pagado para un negocio que ya paga no se aplica: esa suscripción se cancela al momento con el tiempo no
usado como crédito, y queda un ERROR para soporte. `invoice.paid` además registra la factura de ERPlora (L3-C)
con `vat.resolve_vat` + `clear_tax_id_for_stripe`: una venta sujeta sin impuesto es un ERROR
`fiscal.vat.stripe_charged_no_tax_on_subject_sale` y la factura saca el IVA de lo cobrado.
Una nota de crédito se lee **viva** antes de volverse rectificativa (`credit_note_created`): el evento es la foto
de cuando se creó, y una nota anulada después no rectifica nada. `credit_note.voided` (BILLING-F26): Stripe solo
anula una nota de una factura abierta, y aquí la rectificativa nace solo de una cobrada, así que lo normal es que no
haya ninguna (`voided`). Si la hubiera, no se toca (lo enviado a la AEAT no se modifica): ERROR
`fiscal.credit.voided_after_rectifying` y correo a `SUPPORT_EMAIL` (`X-ERPlora-Notice: billing.credit_note_voided`)
para emitir a mano la factura que la anula (`needs_review`); si el correo no sale, 500 y Stripe reintenta.
Los endpoints de Stripe live y pre lo suscriben desde el 2026-10-28 (README de `ERPlora/aws`).

### Impago

7 días de gracia desde la **factura** fallida (no desde el periodo local): el negocio pasa a `past_due` («pago
pendiente», abre); pasados, o con `unpaid` de Stripe, `suspended`. Pagar lo devuelve a `active` al momento.
`unpaid_reason` en la fila de Negocios y en la página: `card_declined` (rechazo de verdad, tarjeta caducada o mal
escrita: «Pagar» espera a otra), `card_changed` (tarjeta nueva por el Portal: «Pagar» vuelve),
`authentication_required` y `payment_failed` (también los rechazos que la misma tarjeta puede pasar luego:
`insufficient_funds`, `try_again_later`…); `unpaid_since` y `pay_url` (solo para el **pagador**, no para el rol).
Un `payment_failed` reenviado de una factura ya pagada no la reabre.
**Avisos por correo** (BILLING-F16, erplora-old/saas#2593): tras el COMMIT de todo lo que deja el negocio en impago
(`apply_state` con `standing` `grace`/`suspended`), `notify_unpaid` escribe a quien paga (su correo de facturas o
el de su cuenta, en su idioma) una vez por factura no cobrada mientras dura la gracia (importe, día de la
suspensión y enlace a Facturación) y una vez al suspender (`PaymentFailure.notified_at` /
`suspension_notified_at`; cabecera `X-ERPlora-Notice`: `billing.payment_failed`, `billing.business_suspended`).
Un correo que no sale se reenvía en `sweep_unpaid` (`notified`, `mail_failed`; con `mail_failed` el comando falla).
El Hub no abre un negocio cuya foto dice `suspended`: 402 `base.hub_suspended`, también con sesión. `sweep_unpaid` repasa cada negocio en impago
con su factura abierta más antigua (si ya está pagada, aplica la suscripción viva) y cancela al momento la
suscripción de Stripe de todo negocio que se eliminó (`Subscription.cancel_requested_at`, que pone
`hubs.business.delete` y no deshace recuperarlo).

### Configuración

`STRIPE_SECRET_KEY` (`rk_live_` en producción), `STRIPE_PUBLISHABLE_KEY`, `STRIPE_WEBHOOK_SECRET`,
`STRIPE_PORTAL_CONFIGURATION` (`bpc_…`, solo tarjetas y recibos; sin ella el Portal no abre: 503
`billing.portal_unavailable`), `STRIPE_TIMEOUT_SECONDS` (10), `PROMO_CHECK_RATE` (`20/m`) y
`PLATFORM_INVOICING_ENABLED` (L3-C; apagado: una clave live no cobra). Un código
promocional vale una vez por negocio y por pagador (`PromoRedemption`). Los precios: `Plan.stripe_price_id` / `stripe_price_id_annual` (admin; al guardarlos, `plan_price_problems` los
comprueba en Stripe: activo, euros, periodicidad, importe del plan, `exclusive` y producto, BILLING-F28) y
`apps.Module.stripe_price_id_monthly` / `_annual`, netos (`tax_behavior = exclusive` en Stripe). En los tests
nunca se llama a Stripe: `billing/tests/stripe_double.py` sustituye a `stripe_service.client()`, que es el único
sitio que sustituyen, y los eventos se firman como los firma Stripe. Por eso todo módulo que llama a Stripe pide el
cliente a `stripe_service` en cada llamada (`stripe_service.client()`) y nunca lo importa por nombre: uno que lo
importara se saltaría el doble. Lo vigila `billing/tests/test_guardrails.py`.

**Modo explícito** (`STRIPE_EXPECTED_MODE`, PLAN-SAAS ronda 2026-11-09b): obligatorio sin `DEBUG`;
en local por defecto `test`, en prod `live` y en pre `test`. Ni `DEBUG` ni la etiqueta
`ERPLORA_ENVIRONMENT` saltan esta validación. Un modo live rechaza claves test (`billing.E003`),
y `sk_live_` sigue prohibida (`billing.E001`). La clave pública viaja en `publishable_key` con el
checkout, nunca se incorpora como variable de Vite.

**Stripe en pre** (`STRIPE_EXPECTED_MODE=test`, `pre.erplora.com`): solo modo test.
Quien empuja a la rama `pre` ejecuta código con los secretos de pre, así que una clave live
(`sk_live_`, `rk_live_` o `pk_live_`) falla `check --deploy` con `billing.E002` y `stripe_service.key_mode()` la
trata como ninguna (`UNKNOWN`: 503 `billing.payments_unavailable`, nunca un cobro real). En el secreto
`erplora/pre/saas` (lo carga `stripe-setup-pre.sh`, fuera del repo, gemelo de `stripe-setup-live.sh` en modo test):

- `STRIPE_SECRET_KEY`: una clave **restringida de test** `rk_test_…` con los mismos permisos que la live;
  `STRIPE_PUBLISHABLE_KEY`, la `pk_test_…`;
- `STRIPE_WEBHOOK_SECRET`: el `whsec_…` del endpoint de test `https://pre.erplora.com/webhooks/stripe/`, suscrito
  a los mismos eventos que prod (`STRIPE_WEBHOOK_EVENTS`, «Webhook»). Con pre apagado, Stripe reintenta hasta 3 días;
- `STRIPE_PORTAL_CONFIGURATION`: el `bpc_…` de un Customer Portal de test, solo tarjetas y recibos, como prod;
- los precios: los ids de Stripe **test** en cada `Plan` y `apps.Module`, desde el admin de pre. Se paga con las
  tarjetas de prueba de Stripe (`4242 4242 4242 4242`).

`PLATFORM_INVOICING_ENABLED` se queda en `false` en pre.

## Fuera de L2-A

- **L2-B (hecho)**: `hubs.billing_profile.update` llama a `validate_vat_for_profile` y exige cinco dígitos al
  código postal español; checkout con `TaxRateSpec` → `TaxRate` de Stripe; webhook con `resolve_vat`; la suma
  OSS desconocida frena toda venta con clave live (409 `billing.oss_total_unknown`); umbral de factura completa
  (400 € con IVA). El cliente de HMRC no se porta, a propósito
  (PLAN-SAAS §1.1: el Reino Unido se vende solo a empresas, y un número británico no se pregunta a VIES).
- **L3-C (hecho)**: `Invoice`; `queries.cross_border_b2c_cents` suma sus facturas (el tripwire se sustituyó por
  los dos tests portados de `fiscal/tests/test_tax_rules.py` y cuatro más) y las pruebas de la factura de
  `test_vies_contract`, `test_payer_vat_reaches_the_invoice` y `test_reverse_charge_switch` están en
  `test_invoice_recording` y `test_invoice_models`.

## Después de L2-B

- **L2-D (front)**: hecho, ver «La Tienda (L2-D)» abajo, con Trusted Types resuelto el 2026-10-14.
- **L2-C**: no hay `billing.module.list` ni `hubs.module.list`. La Tienda lee los módulos con `billing.store.catalog` y
  Suscripciones con `billing.subscription.list`; los items `source = plan` (módulos que trae el plan) los escribe
  `hubs.services.subscription_sync.sync_plan_modules` al cambiar de plan y cuando un módulo nuevo o con otro nivel llega a los negocios
  de su plan (HUBS-F34, `owe_module_rights`).
- **Eliminar un negocio** cancela su suscripción de Stripe en la siguiente pasada de `sweep_unpaid` (no en el
  acto: `hubs.business.delete` no llama a `billing`). **Mover el pagador** en un traspaso: hecho en HUBS-F28
  (`end_renewal_after_hand_over` al aceptar y «Mantenerlo con mi tarjeta», `billing.plan.take_over`; ver el README de
  `hubs`).
- **Eliminar la cuenta** (ACCOUNTS-F27, RGPD art. 17): `payer_leaving` (señal `account_deleting`) pone a cada
  pagador de la cuenta su fecha de purga (`forget_after`, `PAYER_RETENTION` = los 90 días de `Hub.RETENTION`) y
  tras el COMMIT `forget_departed_payer` borra el cliente de Stripe, desliga sus negocios y borra la ficha, salvo
  que algo aún se pueda cobrar: una suscripción que Stripe sigue cobrando o una factura sin pagar, que espera
  hasta su fecha de purga y entonces se anula en Stripe. Una suscripción viva solo llega aquí en un negocio
  **eliminado**, y la termina la siguiente pasada de `sweep_unpaid`; la de un negocio vivo no llega nunca: quien
  aún lo paga (su pagador, o la tarjeta que paga el plan tras un traspaso, `hubs.queries.payers.still_pays`) ni elimina
  su cuenta (409 `accounts.pays_businesses`) ni sale del negocio (409 `hubs.member_pays`). Las facturas emitidas
  guardan su copia del pagador. `sweep_unpaid` hace lo que el borrado no pudo (`payers_forgotten`; un fallo de
  Stripe cuenta en `errors`).
- **Configuración de Stripe** (a mano, una vez): endpoint `https://erplora.com/webhooks/stripe/` con los eventos
  de arriba; tras agotar los reintentos, «marcar la suscripción como impagada» (`unpaid`); Customer Portal solo
  con tarjetas y recibos (los cambios de plan van por el panel, que pone nuestros `TaxRate`); precios con
  `tax_behavior = exclusive` (no hay sincronización de productos: los ids se copian en el admin).
- **aws**: `sweep_unpaid` corre cada hora (`sweep-unpaid-hourly` en `stacks/prod/scheduler.tf`);
  `reconcile_platform_invoices` cada 15 minutos en el proceso `saas-worker` (`base/worker.py`, saas#305; L3-C);
  `sync_subscriptions` y `purge_webhook_events` cada noche (`sync-subscriptions-nightly`, 00:10 UTC, y
  `purge-webhook-events-nightly`, 00:50 UTC; FIX-AWS-BILLING-SYNC-AND-PURGE-NOT-SCHEDULED),
  `retax_subscriptions` cada día (`retax-subscriptions-daily`, 05:20 UTC;
  FIX-AWS-BILLING-DAILY-TASKS-NOT-SCHEDULED), y `audit_stripe_webhooks` a las 05:40 UTC
  (`audit-stripe-webhooks-daily`, `ERPlora/aws#21`, aplicada el 2026-10-28). Los tres endpoints del stack viejo en
  `erplora.com` (`/marketplace/webhooks/stripe/`, `/dashboard/billing/webhooks/stripe-connect/` y
  `/assistant/stripe/webhook/`; ids en el WORKBOOK, «Para quien lo mantiene») están `disabled` desde el 2026-10-28, y las
  ejecuciones del 29, 30 y 31 de octubre terminaron en `OK`, y por eso BILLING-F39 está `hecho`. La clave restringida `rk_live_` necesita leer *Webhook Endpoints* para esa auditoría: sin ese permiso, Stripe la
  rechaza y la tarea falla cada día (`task_failed`).

## La Tienda (L2-D)

Página `/dashboard/store/:tab` (`plans` | `modules` | `products`, `?business=<id>`) de `billing/frontend/` (maqueta `store.html`, ronda
17 §2.10–§2.11). Solo web: dentro de las apps y con `?surface=account` la propia página dice «La tienda no está
en la app» sin enlace y no carga nada (`<WebOnly>`; el `NotInAppPage` de `meta.webOnly` del shell no puede
decir ese texto).

- `billing.store.catalog` — `GET /api/billing/store?hub_id=` (query, solo el propietario; 409
  `hubs.business_deleted`) → cada `apps.Module` a la venta (`slug`, `tier`, precios netos en céntimos, si el
  negocio lo tiene, `source`, `valid_until`) y el plan del negocio (`plan`, `billing_interval`, `status`,
  `paying` = Stripe ya lo cobra, `cancel_at_period_end`, `current_period_end`, `trial_plan`, `trial_end`).
  Nombre, resumen e icono los pone la página con `apps.app.list` (`premium=true`), unidos por `slug == app.id`;
  sin app `premium` o sin `Module`, no se vende. Cubre la parte de la Tienda de `billing.module.list` de L2-C.
  Un módulo retirado que el negocio aún tiene sigue en la lista con `on_sale=false` y su `name`, `summary` e
  `icon_svg` (de `apps.queries.cards_of`, aunque la app ya no esté `listed`), para poder cancelarlo
  (BILLING-F31, erplora-old/saas#2589); a los demás negocios no se les ofrece.
- Compra: negocio sin suscripción de Stripe → `CheckoutModal` (datos de facturación antes del primer pago,
  `hubs.billing_profile.get/update`; Embedded Checkout con `createEmbeddedCheckoutPage({fetchClientSecret})`; al
  terminar, «Pagando…» y la página del negocio con un aviso). Negocio que paga → un diálogo por módulo con su
  prorrateo (`ProrationDialog`: `billing.checkout.start` → `billing.checkout.confirm`/`billing.plan.change`) y
  `AnnualSwitchDialog` (total con IVA); los dos confirman con el mismo botón (`planChangeLabel`). «Bajar a Gratis»
  abre el `CancelPlanDialog` de Suscripciones (`billing.plan.cancel`); «Mantener»
  (`billing.plan.keep`, `billing.module.keep`, sin cobro hoy). Con una factura sin pagar, nada que cobre en ese
  negocio. Código promocional: `billing.promo.check`.
- El pago incrustado es común a los dos diálogos de compra (`CheckoutModal` y `ProductCheckoutModal`): el marco con
  los datos de facturación (`CheckoutDialog`), el paso de pagar con «Facturar a», el sitio de Stripe, su error con
  «Reintentar» y «Pagando…» (`CheckoutPayStep`), quien paga (`checkout-payer.ts`) y el Embedded Checkout con un
  intento a la vez (`embedded-checkout.ts`).
- **Productos** (`ProductsTab`, `ProductCard`, `product-orders.ts`): los productos a la venta
  (`billing.product.list`, en el idioma de la persona) para el negocio elegido arriba. «Comprar» pide
  `billing.order.start` desde la propia tarjeta: con la sesión se abre `ProductCheckoutModal`; con un 409 que
  responden los datos de facturación, el diálogo se abre en ellos; cualquier otro rechazo
  (`billing.product_not_on_sale`, `billing.product_not_shipped_there`, `billing.not_on_sale`) se dice bajo su botón
  con las palabras del servidor. Con una factura sin pagar, «Comprar» está apagado. El enlace de la web pública,
  `/dashboard/store/products?buy=<identificador>`, empieza esa compra en cuanto conoce el negocio y los productos y
  quita `buy` de la dirección; al pagar, el diálogo va a `/dashboard/billing/orders?business=…&checkout=…`, como la
  vuelta de Stripe.
- «Cancelar el módulo» (`ModuleCard` lo emite, `CancelModuleDialog` lo confirma con un `ConfirmDialog`
  `store-cancel-module`: hasta cuándo funciona, que no se borra nada y que se deshace con «Mantener») →
  `billing.module.cancel`; un rechazo se queda en el diálogo con su motivo. Solo para un módulo comprado
  (`source=purchase`), nunca para uno que trae el plan.
- **Admin del catálogo** (`apps/admin.py`): un `Module` que algún negocio tiene no se borra (erplora-old/saas#2568; Stripe
  cobraría un precio que nadie vende): `get_deleted_objects` lo marca protegido con el negocio
  (`billing.queries.businesses_having_module`) y pide desmarcar «activo».
- **e2e**: `tests/e2e/panel/billing-apps.spec.ts` con `billing_apps_seed.py` (parte 2: módulos en todos sus estados,
  contratar, cancelar, terminado, llevar a otro negocio, la página de una factura, Suscripciones, planes y cambio de
  plan; Stripe en el borde de la API, como `store.spec.ts`).
- Stripe.js (`stripe-js.ts`): solo web, solo al abrir un pago, con el nonce de la página; su `src` es una cadena,
  como la de los trozos que carga el propio Stripe.js, y la admite la política `default` de Trusted Types (abajo).
- CSP (`base/csp.py`, aplicada por `base/spa.py` al HTML de la SPA salvo la superficie de cuenta): `script-src`
  `https://js.stripe.com https://*.js.stripe.com https://checkout.stripe.com`; `frame-src` `'self'` +
  `https://js.stripe.com https://*.js.stripe.com https://hooks.stripe.com https://checkout.stripe.com`;
  `connect-src https://api.stripe.com https://checkout.stripe.com https://merchant-ui-api.stripe.com`;
  `img-src https://*.stripe.com`; `trusted-types` queda como lo deja `live.csp`. La web pública nunca nombra
  Stripe.
- **Trusted Types (plan §7 punto 5, resuelto el 2026-10-14)**: el cargador de Stripe.js pone como `src` cadenas
  (`…/v3/fingerprinted/js/embedded-checkout-outer-*.js`, `…/trusted-types-checker-*.js`) y no crea política
  propia, así que las atiende la política `default` de la página. Un solo mecanismo: `frontend/main.ts` pasa
  `createShell({ trustedScriptOrigins: ['https://js.stripe.com'] })` y `default.createScriptURL` admite solo
  URL `https` de ese origen exacto (`@erplora/ui`, `shell/boot/trusted-types.boot.ts`); toda otra URL de script
  se rechaza. La `script-src` de cada página sigue decidiendo (la superficie de cuenta no nombra Stripe).
  Verificado con la CSP de producción en Chrome: Stripe.js inyecta sus trozos y el Embedded Checkout se crea y
  se monta sin ninguna violación.

## Facturas de ERPlora (L3-C)

El recibo de Stripe no es la factura legal (PLAN-SAAS §4, ADR-0478). La factura la **registra y numera el SaaS**
en la transacción del webhook y la **emite el hub de plataforma** del Hub, `ERPlora/hub` (su cadena VeriFactu, su QR y su
PDF). Aquí nunca se simula VeriFactu: sin respuesta del Hub la factura sigue «emitiéndose».

### Decisiones fiscales

- **Numera el SaaS**: contador propio por serie (`ERP-<año>-<5 cifras>`; las rectificativas, `ERPR-…`, serie
  propia, RD 1619/2012 art. 15.5), bloqueado en la transacción de la factura; la fecha de expedición se lee con el
  bloqueo ya tomado (un número posterior nunca lleva una fecha anterior) y el año nuevo vuelve a empezar en 1. El
  Hub recibe número y fecha (PLAN-SAAS §4, «Decidido (2026-10-14, L3-C)», que corrige el «devuelve número» de antes).
- **Se factura al cobrar** (PLAN-SAAS §4): una renovación sin pagar se lista «No cobrada», sin número, y se
  numera la misma fila al pagarla; anulada o incobrable en Stripe, `void`, sin factura.
- **Las bajadas esperan al final del periodo**: un plan más barato, o de anual a mensual, no se cobra ahora (eso
  abonaría lo no usado del caro: una factura de Stripe en negativo). Stripe lo guarda como *subscription
  schedule*: la fase actual acaba con el periodo pagado y la siguiente cobra los items nuevos sin prorrateo; el
  negocio conserva lo pagado hasta entonces (`PlanChangeSchedule`, `scheduled_change` en la API). Las subidas se
  cobran al momento. Mantener el plan deshace la bajada (en la fila de Suscripciones, en la tarjeta del plan
  actual de la Tienda y por la API, sin mirar las facturas: no cobra nada); cancelar la sustituye (gana Gratis);
  comprar o cancelar módulos espera a deshacerla (409 `billing.plan_change_pending`).
- **Todo lo devuelto es una rectificativa** con importes negativos, la calificación y el destinatario de la
  original y su tipo VeriFactu (`rectification_type`: R1 devoluciones, duplicados y cambios de precio, art. 80.1 y
  80.2 LIVA; R4 lo demás, como un cobro fraudulento) y su motivo (`rectification_reason`, la nota o el motivo de
  Stripe): una nota de crédito, una devolución hecha sin ella (`charge.refunded`: el bruto devuelto, con el IVA
  sacado al tipo de la original, una vez por devolución) o una factura de Stripe en negativo (heredada o manual:
  rectifica la factura cuyo periodo abona).
- **VIES al facturar**: el NIF-IVA se juzga a fecha del cobro con el último veredicto de VIES hasta entonces,
  aunque tenga más de los 30 días que exige una venta (la prueba viaja con la factura). Sin ningún veredicto y con
  VIES caído, la factura espera (500, Stripe reintenta): nunca IVA español en una venta B2B intracomunitaria
  porque VIES no contestaba. Solo se juzga un NIF de otro estado miembro.
- **Nada se factura distinto de lo cobrado**: si las líneas no suman lo que Stripe cobró o devolvió, 500 y
  ERROR `fiscal.invoice.lines_do_not_add_up`, sin número gastado. Un pago que no se puede colocar en un negocio
  (`billing.unplaced_payment`), una rectificativa sin su factura todavía (`fiscal.credit.unknown_invoice`) o VIES
  caído sin prueba (`billing.invoice_waits_for_vies`): 500, Stripe reintenta; nunca un «unknown» silencioso. El
  primer cobro de un checkout duplicado se factura a su negocio.
- **Cobrar en live exige ruta de envío** (reglas de trabajo §15): `PLATFORM_INVOICING_ENABLED` y la salud del hub
  de plataforma (ver «Guardas de dinero»).

| Pieza | Qué hace |
|---|---|
| `models/invoices.py`, `models/plan_changes.py` | `Invoice` (factura o rectificativa; pago `open`/`paid`/`void`; estado fiscal `issuing`/`issued`/`accepted`/`accepted_with_errors`/`rejected`, el del Hub; el pagador copiado el día de la emisión; importes en céntimos, `net + tax = total`; pagada ⇔ numerada, en la BD; `stripe_source_id`, `rectification_type`, `rectification_reason` en las rectificativas), `InvoiceLine` (una por línea de Stripe, con su categoría, tipo, base y cuota sellados; `item_kind`/`item_slug` dicen qué plan o módulo cobra), `InvoiceCounter` (año y último número por serie) y `PlanChangeSchedule` (la bajada que espera) |
| `services/invoice_numbering.py`, `services/invoice_recording.py`, `services/rectifying_invoices.py`, `services/platform_invoices.py` (y lo que comparten: `services/invoice_sealing.py`, `services/invoice_events.py`) | `issue_number`; las operaciones internas `billing.invoice.record` (la factura desde Stripe), `billing.credit_note.record` y `billing.refund.record` (las rectificativas) y `billing.invoice.apply_fiscal_status`; `post_platform_invoice`, `refresh_platform_invoice`, `send_invoice_mail` y `reconcile_platform_invoices` (la emisión por el hub de plataforma). `expire_open_checkouts` (tras el COMMIT de un traspaso) está en `services/hand_overs.py` y `billing.invoice.pay` en `services/stripe_pages.py`; `billing.checkout.refund_record` (un pago de quien ya no es propietario, cancelado y devuelto por el webhook) está en `services/checkout_webhooks.py` e `invoicing_available` en `services/payment_gates.py` |
| `queries/invoices.py`, `queries/subscriptions.py` | `billing.invoice.list`, `.get`, `.pdf`, `.csv`, `billing.subscription.list`, `billing.payment_method.get` |
| `live.py` | Facturas y Suscripciones son vivas; un evento de una factura llega al canal de su pagador y al del propietario de su negocio. La tarjeta no es viva (pregunta a Stripe) |
| `emails.py` | El aviso al pagador cuando el Hub la emite (texto plano en su idioma, con enlace a Facturación) |
| `management/commands/reconcile_platform_invoices.py` | La pasada a mano; el `saas-worker` corre la misma cada 15 min (`services.platform_invoices.reconcile_platform_invoices_exclusively`): reintenta lo que el Hub debe y los correos que no salieron |

### Productos físicos (BILLING-F42 a BILLING-F45)

Un producto de pago único con el envío incluido (hoy, el dock de tableta) se compra para un negocio sin construir una
tienda: cada producto es una fila `billing.Product` y cada compra, un `billing.ProductOrder` con su propio checkout.

| Pieza | Qué hace |
|---|---|
| `models/products.py` | `Product` (identificador, nombre en inglés y español, precio neto en céntimos, ids de Stripe, «A la venta», que nace apagado) y `ProductOrder` (`pending` → `paid` → `shipped`, o `cancelled` si el pago caduca; la dirección de envío y el teléfono que recoge Stripe, el seguimiento) |
| `services/product_orders.py` | `billing.order.start`: el propietario y pagador abre un Checkout incrustado en `mode=payment` con nuestro IVA de `product.hardware` en la línea, `shipping_address_collection` solo a España, el teléfono y `invoice_creation` con `metadata.hub_id`; un pagador de Canarias, Ceuta, Melilla o de otro país, 409 `billing.product_not_shipped_there`. `billing.order.ship` (el admin): enviado con su seguimiento y correo a quien lo compró |
| `services/product_order_webhooks.py` | El checkout de un pedido (`CheckoutKind.PRODUCT_ORDER`, desde `checkout_webhooks`): pagado una sola vez (`billing.order.mark_paid`, interna) con la dirección de `collected_information.shipping_details` y aviso a `SUPPORT_EMAIL` tras el COMMIT; caducado o fallido, cancelado |
| `queries/products.py` | `billing.product.list` (también anónima, solo los que están a la venta) y `billing.order.list` (los pagados y enviados de un negocio, solo su propietario) |
| `admin/products.py`, `order_emails.py` | El admin del producto comprueba su precio en Stripe (`price_checks.product_price_problems`: de pago único, en euros, neto, del importe y del producto); el de pedidos solo lee y «Marcar como enviado» pide el seguimiento de cada uno |

La factura no tiene camino propio: `invoice.paid` no encuentra suscripción y `_invoice_paid_elsewhere` reconoce el
negocio por `metadata.hub_id` (`tests/test_invoice_one_off.py`, con la factura real capturada). Su línea queda como
`other` con la categoría de la suscripción y el mismo tipo; la devolución en Stripe hace la rectificativa como
cualquier cobro.

### Contrato con el hub de plataforma (lo implementa el carril Hub; firma HMAC v1 + v2 como todo `/internal`)

- `GET /internal/platform/invoices/health` — 200 `{"status": "ok"}` cuando el Hub emite facturas: abre el cobro
  en live (con `PLATFORM_INVOICING_ENABLED`). Cualquier otra respuesta lo cierra.
- `POST /internal/platform/invoices` — idempotente por `id`: repetirla devuelve lo que el Hub tiene. Cuerpo:
  `{id, kind: "invoice"|"credit_note", series, number, issued_on, stripe_invoice_id, stripe_source_id,
  rectification: null | {type: "R1"|"R2"|"R3"|"R4", reason}, currency, language, net_cents, tax_cents,
  total_cents, tax_treatment, tax_country, tax_rate: "21.00", vat_included_reconciled,
  vat_included_because_unverified, business: {id, name}, recipient: {name, tax_id, tax_id_type, tax_id_verified,
  vat_consultation_number, address, city, postal_code, country, email}, lines: [{position, description,
  item_kind, item_slug, quantity, proration, period_start, period_end, tax_category, tax_treatment, tax_rate,
  net_cents, tax_cents, total_cents}], rectifies: null | {id, number, issued_on}}`. Respuesta 200/201:
  `{status: "issuing"|"issued"|"accepted"|"accepted_with_errors"|"rejected", qr: "<contenido del QR>",
  error?: {code, message}}`. 4xx = negativa (se guarda su `code`, se reintenta y el comando falla); 5xx o sin
  respuesta = se reintenta.
- `GET /internal/platform/invoices/{id}` — la misma respuesta: el SaaS pregunta por las `issued` y `rejected`
  hasta que la AEAT acepta (una rechazada la corrige el Hub con un registro nuevo; su siguiente respuesta manda).
- `GET /internal/platform/invoices/{id}/pdf` — el PDF (`application/pdf`); 404 si no la tiene. El SaaS no lo
  guarda: lo pide al descargarlo (PLAN-SAAS §3.6 punto 7) y al mandar el correo de la factura, que lo lleva
  adjunto y sin enlaces; sin el PDF el correo no sale y queda pendiente para la pasada siguiente.

### Reintentos

`reconcile_platform_invoices` (lock `hashtext('erplora.saas.reconcile_platform_invoices')`): vuelve a mandar cada
«emitiéndose» cuya espera pasó (15 min tras el primer fallo, el doble cada vez, como mucho 6 h), pregunta por las
emitidas y rechazadas, cuenta como `stuck` las que llevan más de 1 h emitiéndose y envía los correos de las
emitidas que no salieron. Sale con error si queda algo `unreachable`, `refused`, `rejected`, `stuck`,
`mail_failed` o `errors`. En el admin (con `billing.change_invoice`), «Reenviar al hub de plataforma» y
«Reenviar el correo de la factura».

### Operaciones (permiso `billing.view` para leer, `billing.pay` para pagar)

Ve una factura la cuenta que la pagó (su pagador ese día) y el propietario actual del negocio; nadie más (404).

- `billing.invoice.list` — `GET /api/billing/invoices?hub_id=&status=paid|open|void&year=&search=&limit=&offset=`
  → `{rows, total, limit, offset}`; por fila: `number` (null sin pagar) y `reference` (el número de Stripe),
  `date`, `business {id, name}` (el nombre de la factura), importes en céntimos, `payment_status(_label)`,
  `fiscal_status(_label)`, `pay_blocked_reason` (`card_change_required` | `payer_required`), `actions`
  (`pay`, `pdf`, la fija primero), `can {pay, pdf}`, `rectification` (`null` en una factura; en una
  rectificativa, `{type: "R1"|"R2"|"R3"|"R4", reason}`) y `stripe_source_id` (`cn_…`/`re_…` de la rectificativa;
  vacío en una factura). Viva. Expuesta a las claves con `billing.read`.
- `billing.invoice.get` — `GET /api/billing/invoices/detail?id=` → la fila más líneas, destinatario, `rectifies` y QR.
  Viva (`billing/live.py`): la página de una factura pasa de «Emitiéndose» a su número y su QR sola.
- `billing.invoice.pdf` — `GET /api/billing/invoices/pdf?id=` → el fichero del Hub; 404
  `billing.invoice_not_issued` hasta que el Hub la emite; Hub caído, 503 `billing.platform_unavailable`.
- `billing.invoice.csv` — `GET /api/billing/invoices/csv?<filtros>` → «Descargar Excel» de todo lo filtrado:
  UTF-8 **con BOM** (sin él Excel rompe los acentos) y, en español, `;` y coma decimal (lo que espera Excel en
  ese idioma); en inglés, `,` y punto. Fechas ISO. Una celda de texto que empieza por `= + - @` lleva `'`
  delante (inyección de fórmulas). Decidido frente al SaaS antiguo, que no ponía BOM.
- `billing.invoice.pay` — `POST /api/billing/invoices/pay {id}` → `{url}` (la página de Stripe); solo su pagador
  (409 `billing.payer_required`); tarjeta rechazada sin cambiar, 409 `billing.card_change_required`; ya pagada,
  409 `billing.invoice_paid`; anulada, 409 `billing.invoice_void`.
- `billing.subscription.list` — `GET /api/billing/subscriptions` → una fila por negocio que Stripe cobra (del
  propietario o del pagador): plan y módulos a precio neto, `next_invoice {date, total_cents con IVA, currency}`
  (null si se cancela o si el negocio se eliminó; `total_cents` null sin lugar del pagador; con una bajada que espera,
  el importe del plan y el periodo nuevos, con sus módulos a ese precio, y null si ese plan salió del catálogo, porque
  Stripe cobra ese día los items nuevos: `plan` y `modules` siguen diciendo lo de hoy), estado (el de Stripe, o
  `deleting` con la etiqueta del negocio si se eliminó, hasta que el barrido la termina), `cancelling`, `ends_at`,
  `cancel_requested`, `unpaid_invoice_id`, `scheduled_change` (la bajada que espera), `actions` (`view_invoice`
  primero si hay una sin cobrar; si no, `change_plan` o `keep_plan`; `cancel_plan`; `view_invoices`) y `can`.
  Cambiar/cancelar/mantener: el propietario que paga. Viva. Filtros `?hub_id=` (uno ajeno da la lista vacía) y
  `?status=` (el de la suscripción; un negocio eliminado no sale); expuesta a las claves con `billing.read` (BILLING-F18, la API de
  suscripciones del SaaS antiguo). Un módulo terminado no sale.
- `billing.payment_method.get` — `GET /api/billing/payment-method?hub_id=` → por pagador de la cuenta, sus
  negocios, `billed` si Stripe le cobra el plan de alguno (si no, son los negocios para los que guarda los datos:
  antes del primer pago, o con el plan aún en la tarjeta del pagador anterior), la tarjeta (`brand`, `last4`,
  `exp_month`, `exp_year`; la de la suscripción o la del cliente), `unavailable` si Stripe no contesta y el último
  cobro fallido. 10 min en caché; `customer.updated` la olvida.
- Cambiar la tarjeta: `billing.portal.open` (Customer Portal).

### Las páginas de Facturación (L3-C front)

`/dashboard/billing/:tab` (`invoices` | `subscriptions` | `payment` | `orders`; `/dashboard/billing` abre Facturas conservando la consulta, que es
también la vuelta del Customer Portal) en `billing/frontend/` (maqueta `billing.html`, ronda 17 §2.6, §2.7 y §2.11).
No vende, así que está en todas las superficies: en las apps y con `?surface=account` se ven facturas y
suscripciones y se editan los datos fiscales; pagar, cambiar la tarjeta y cambiar, mantener o cancelar el plan
son solo web, y en su lugar se dice, sin enlace, cómo hacerlo desde el navegador.

- **El impago, en la campana** (`notices.ts` sobre `unpaid.ts`; `frontend/main.ts` lo pasa a `createShell` como
  `actionNotices`): un aviso del centro de avisos de `@erplora/ui` por negocio en `past_due` o `suspended`
  (`hubs.business.list`), con el importe de su factura no cobrada (`billing.invoice.list` con `status=open`, viva),
  «quedan N días» o «suspendido» y el plazo de 7 días (`graceEnd`). En la web, a quien paga el negocio (lo dice su
  factura, `payer_required`, o sin ella `is_payer`): «Pagar la factura · …» (`usePayInvoice`, solo con `pay_url` y
  `can.pay`) y «Cambiar tarjeta» (Customer Portal); con `card_change_required` solo «Cambiar tarjeta», porque el
  servidor no deja pagar hasta cambiarla, y con `card_changed` el aviso lo dice y «Pagar» vuelve. A quien no paga,
  sin botones y el porqué; en las apps, cómo pagar desde el navegador. Si una de las dos consultas
  falla, el panel de la campana lo dice con «Reintentar». Ninguna pantalla pinta un aviso de impago propio.
- **Pagar** (`pay.ts`, `PayInvoiceButton`): `billing.invoice.pay` → la página de Stripe, navegación de primer nivel.
  Un pago a la vez en Facturación (`providePaying`): «Pagando…» desde el clic hasta salir, sin doble cobro. La
  factura se recuerda en `sessionStorage` y, cuando sale de las no cobradas (en cualquier pantalla del panel, en otra
  pestaña o al volver de Stripe), se pregunta `billing.invoice.get` y, pagada, «Factura pagada: … vuelve a estar al día».
- **Pedidos** (`OrdersTab`, `OrdersTable`): los pedidos pagados y enviados (`billing.order.list`, viva) del negocio
  elegido en la barra de la tabla, entre los que la cuenta es propietaria (`?business=`, o el primero); sin negocio
  propio, la pestaña lo dice. La vuelta del pago (`?checkout=`) dice con un aviso que el pago se ha completado y el
  pedido sale en cuanto el webhook lo marca pagado. «Descargar» escribe la dirección por partes y el estado en
  palabras.
- **Facturas** (`InvoicesTab`): `DataTable` de servidor, ordenada en el servidor por cualquier columna
  (`useServerTable` y `useLiveList` de `@erplora/ui/components`); filtros negocio (también `?business=`; uno ajeno enseña todas y lo
  dice; uno en Gratis dice que no tiene), estado y año tras el embudo de la tabla (`filterFields`), guardados en la
  dirección; búsqueda por número; «Pagar» fija (solo web) y PDF si `can.pdf`; si no, «Emitiéndose». Una
  rectificativa dice su tipo y su motivo («Rectificativa R1 · <motivo>», o solo «Rectificativa R4» sin motivo; sin
  tipo, la etiqueta del servidor) y la factura que rectifica (de `billing.invoice.get`: la lista no lo trae), que
  la busca. Selección con «Descargar PDF (n)» (las que aún se emiten se dicen en un aviso) y «Descargar Excel» (el CSV
  de lo filtrado). El PDF de una fila o de la selección, lo que aún se emite y la nota de lo seleccionado viven en
  `invoice-pdfs.ts` (`useInvoicePdfs`, `useSelectedPdfs`).
- **Una factura** (`/dashboard/billing/invoices/:id`, `pages/InvoicePage.vue`, BILLING-F36): `billing.invoice.get` viva;
  número (o «no cobrada»), fecha, negocio, cobro, estado VeriFactu, líneas con periodo, «Prorrateado», base e IVA,
  totales y destinatario sellado. «Descargar PDF» con `can.pdf`, «Pagar» (solo web) si no se cobró, enlace a la
  factura que rectifica (`invoice-rectified-link`) y «Atrás» a Facturas. Se abre con «Ver la factura» (`view`) de
  cada fila de Facturas. Un error o un 404 se dicen igual: «No hemos podido cargar esta factura» con «Reintentar».
- **Admin de facturas** (`billing/admin/invoices.py`, `InvoiceAdmin`): campo «PDF» con «Descargar el PDF» de cualquier
  factura emitida (`<id>/pdf/`, `queries.platform_invoice_pdf`, con `view_invoice`); sin emitir, lo dice; Hub
  caído, vuelve a la factura con el motivo. La acción «Descargar los PDF (ZIP)» (`download_pdfs`, con `view_invoice`)
  baja en un ZIP los de las facturas elegidas, cada uno pedido al Hub igual; las que no tienen PDF (emitiéndose o
  que el Hub no devuelve) se nombran con su motivo en el aviso del admin y en `not-included.txt` dentro del ZIP, y
  sin ningún PDF no hay ZIP, solo el aviso. `PromoRedemption`, `InvoiceCounter` y `PlanChangeSchedule` se ven en el
  admin de solo lectura (`ReadOnlyAdmin`): los escriben el cobro, la numeración y el cambio de plan.
- **Descuentos y códigos** (BILLING-F12; `billing/admin/discounts.py`, `DiscountAdmin`, con sus códigos debajo, y
  `billing/admin/promo_codes.py`, `PromoCodeAdmin`): lo que queda fijo tras el primer uso, en «Descuentos y códigos
  promocionales». Cada cambio de un descuento, también el de sus planes, queda en el historial (`billing/auditlog.py`).
- **Clientes de pago** (BILLING-F41; `billing/admin/paying_customers.py`, `PayingCustomerAdmin`): lista de solo
  lectura de los negocios que Stripe cobra hoy, con filtros por plan, estado y país y «Descargar Excel» de lo que
  enseña; la ve quien puede ver las suscripciones. La lectura vive en `billing/queries/paying_customers.py` y el
  proxy `PayingCustomer` de `hubs.Subscription`, en `billing/models/paying_customers.py`; el Excel usa el mismo
  escritor que el de facturas (`rows_csv`, en `billing/queries/invoices.py`).
- **Descargas**: el fichero lo pide el SDK (`fetchFile` de `@erplora/ui/sdk`, con su `Accept` y la cookie de
  sesión) y `browser.ts` lo guarda con un enlace del mismo origen solo si la respuesta es ese fichero; no hay
  `fetch` propio (el SPA solo llega al servidor por el SDK, regla de eslint, y `api.call` lee JSON). Sin red, el
  aviso es el de `network_error` del panel, en el idioma de la persona. El 404 de un PDF sin emitir no se ve: la
  fila solo ofrece el PDF con `can.pdf`.
- **Suscripciones** (`SubscriptionsTab`, `CancelPlanDialog`): una fila por negocio en una `DataTable` de servidor, con
  búsqueda por negocio y orden por negocio, próxima factura o estado; plan y módulos a precio neto (nombres de
  `apps.app.list`), «(hasta el …)» en una línea, bajada programada (`scheduled_change`, con el texto de la Tienda: `scheduled-change.ts`), próxima
  factura con IVA y estado. Acciones del servidor: la que encabeza la fila, con su icono y su texto («Ver la factura»,
  «Mantenerlo con mi tarjeta», «Mantener el plan» o «Cambiar plan», que nunca coinciden; donde no cabe, como en el
  teléfono, pasa al «⋮» y se sigue viendo el estado), «Ver facturas» y «Cancelar plan» en «⋮», con un diálogo (el mismo que abre la Tienda) que habla de ese negocio: fechas, módulos que se apagan, límites
  de Gratis frente a las personas que tiene (`hubs.business.get`) y la factura sin pagar que sigue pendiente
  (`billing.invoice.list`).
- **Datos de pago** (`PaymentTab`, `PaymentMethodCard`, `BillingProfileCard`, `BillingProfileModal`): por pagador,
  la tarjeta (`billing.payment_method.get`; si Stripe no contesta, se dice) con su último cobro fallido y «Cambiar
  tarjeta» (solo web); sin tarjeta ni negocio cobrado, solo «Aún no hay ninguna tarjeta guardada.»; y los datos de facturación (`hubs.billing_profile.get/update` por el primer negocio que paga),
  editables en un diálogo con el formulario de la Tienda y la comprobación en VIES al escribir (`billing.vat_check.run`).
- **La columna de acciones** la mide la propia `DataTable` de `@erplora/ui` (`max-content` hasta medirla y después el
  ancho de sus botones, `DataTable.actions.test.ts`), sin reglas propias en Facturas ni en Suscripciones;
  `billing.spec.ts` sigue vigilando que los botones no pisen la columna anterior («actions over the previous column»).
- **Importes**: `formatAmount` (`invoices.ts`, también en los avisos de impago de Negocios) y `formatCents`/`formatEuros`
  (`format.ts`, la Tienda) escriben con `formatMoney` de `@erplora/ui`, el mismo de la tarjeta del asistente: millares
  desde cuatro cifras («1.234,56 €», saas#228). No hay `Intl.NumberFormat` propio para el dinero.
  Lo que escribe el servidor (la web pública, los correos, el admin) sale igual de `format_euros` (`base/money.py`;
  `|euros` en una plantilla), y `tests/test_guardrails_amounts.py` caza un «€» puesto a mano. El precio que Stripe mete
  en el texto de una línea («a €29.99/mes») lo reescribe `line_text` al leer la factura: la línea guarda, y el negocio
  de plataforma recibe, el texto de Stripe tal cual.
- **e2e**: `tests/e2e/panel/billing.spec.ts` con `billing_seed.py` (cuatro negocios: facturas pagada y emitida,
  pagada emitiéndose, no cobrada con tarjeta rechazada y no cobrada con fallo blando; Gratis sin facturas).
  `tests/e2e/panel/billing-downgrade.spec.ts` recorre la bajada programada (BILLING-F11, BILLING-F14, HUBS-F32, HUBS-F34) sobre
  esa misma semilla; las rutas que llaman a Stripe corren en `billing_stripe_played.py serve`, un proceso aparte con Stripe
  doblado, uno solo para toda la spec (Django arranca una vez y contesta una línea JSON por llamada): con la máquina
  cargada, un Python por llamada dejaba el aviso fuera de los 15 s de la prueba (saas#328).

### Estado (L3-C)

- **Carril Hub**: hecho. El Hub sirve las cuatro rutas `/internal/platform/…` de arriba (`base/internal.py` y la app
  `invoice`; las facturas del hub de plataforma, VERIFACTU-G10…G14, `ERPlora/hub#133`). `Hub.is_platform` no hace
  falta en el SaaS: la ruta no lleva negocio.
- **aws**: `reconcile_platform_invoices` corre cada 15 minutos en el servicio `saas-worker` (aws#59, saas#305).
  En el código de `aws`, `PLATFORM_INVOICING_ENABLED` está en `true` en prod (`stacks/prod/apps.tf`, desde aws#90,
  fijado por `stacks/prod/tests/deploy.tftest.hcl`) y en `false` en pre (`pre_apps.tf`): en prod una clave live cobra
  mientras el hub de plataforma conteste `GET /internal/platform/invoices/health`; en pre, 409
  `billing.invoicing_unavailable`.
- **PLAN-SAAS**: las decisiones fiscales de arriba (número del SaaS, bajadas al final del periodo, VIES al facturar)
  están en PLAN-SAAS §4, «Decidido (2026-10-14, L3-C)»; el cierre de la app, en PLAN-SAAS §13.
- Una nota de crédito anulada en Stripe (`credit_note.voided`) se trata como dice «Webhook» (BILLING-F26): nunca se
  vuelve rectificativa y la ya registrada no se toca.
