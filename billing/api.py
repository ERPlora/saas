"""Ninja routes of billing: each route calls exactly one operation and holds no logic.

Under ``/api/billing/`` with the API's session auth (an anonymous visitor gets the 401 envelope); a POST
needs the CSRF token. No path parameters: the input is the query string (GET) or the body (POST). What a
business pays is its owner's: each operation checks the role. Stripe's webhook is not here: it is
``billing.webhooks`` (Stripe signs it; no session).

The Billing section: ERPlora's invoices (list, detail, the PDF of the platform hub, the CSV of the
filtered list and «Pay»), the subscriptions and the payment details. The PDF and the CSV are answered as the
file itself (``Content-Disposition: attachment``); the operation returns its name, type and bytes.
"""

from live.ninja import bind, run_operation
from ninja import Query, Router

from base.downloads import binary_answer, file_response
from billing import queries
from billing.schemas.checkout import CheckoutConfirmIn, CheckoutStartIn
from billing.schemas.common import HubIn
from billing.schemas.invoices import InvoiceByIdIn, InvoiceFilterIn, InvoiceListIn
from billing.schemas.payment_methods import PaymentMethodIn
from billing.schemas.products import OrderListIn, OrderStartIn
from billing.schemas.promo_codes import PromoCheckIn
from billing.schemas.store import StoreCatalogIn
from billing.schemas.stripe_pages import InvoicePayIn, PortalOpenIn
from billing.schemas.subscription_changes import ModuleIn, PlanChangeIn
from billing.schemas.subscriptions import SubscriptionListIn
from billing.schemas.tax import TaxPreviewIn, VatCheckIn
from billing.services import (
    checkouts,
    hand_overs,
    module_cancellations,
    payer_vat_numbers,
    plan_changes,
    product_orders,
    stripe_pages,
)

router = Router(tags=["billing"])


@bind(router, "billing.vat_check.run", "/billing/vat-check")
async def vat_check_run(request, data: VatCheckIn):
    return await run_operation(request, payer_vat_numbers.vat_check_run, data)


@bind(router, "billing.tax.preview", "/billing/tax-preview")
async def tax_preview(request, params: Query[TaxPreviewIn]):
    return await run_operation(request, queries.tax_preview, params)


@bind(router, "billing.promo.check", "/billing/promo-check")
async def promo_check(request, params: Query[PromoCheckIn]):
    return await run_operation(request, queries.promo_check, params)


@bind(router, "billing.checkout.start", "/billing/checkout/start")
async def checkout_start(request, data: CheckoutStartIn):
    return await run_operation(request, checkouts.checkout_start, data)


@bind(router, "billing.checkout.confirm", "/billing/checkout/confirm")
async def checkout_confirm(request, data: CheckoutConfirmIn):
    return await run_operation(request, plan_changes.checkout_confirm, data)


@bind(router, "billing.plan.change", "/billing/plan/change")
async def plan_change(request, data: PlanChangeIn):
    return await run_operation(request, plan_changes.plan_change, data)


@bind(router, "billing.plan.cancel", "/billing/plan/cancel")
async def plan_cancel(request, data: HubIn):
    return await run_operation(request, plan_changes.plan_cancel, data)


@bind(router, "billing.plan.keep", "/billing/plan/keep")
async def plan_keep(request, data: HubIn):
    return await run_operation(request, plan_changes.plan_keep, data)


@bind(router, "billing.plan.take_over", "/billing/plan/take-over")
async def plan_take_over(request, data: HubIn):
    return await run_operation(request, hand_overs.plan_take_over, data)


@bind(router, "billing.module.cancel", "/billing/module/cancel")
async def module_cancel(request, data: ModuleIn):
    return await run_operation(request, module_cancellations.module_cancel, data)


@bind(router, "billing.module.keep", "/billing/module/keep")
async def module_keep(request, data: ModuleIn):
    return await run_operation(request, module_cancellations.module_keep, data)


@bind(router, "billing.portal.open", "/billing/portal")
async def portal_open(request, data: PortalOpenIn):
    return await run_operation(request, stripe_pages.portal_open, data)


@bind(router, "billing.store.catalog", "/billing/store")
async def store_catalog(request, params: Query[StoreCatalogIn]):
    return await run_operation(request, queries.store_catalog, params)


# --- The physical products: what is on sale is public (``auth=None``), for the public web ----------------


@bind(router, "billing.product.list", "/billing/products", auth=None)
async def product_list(request):
    return await run_operation(request, queries.product_list)


@bind(router, "billing.order.start", "/billing/orders/start")
async def order_start(request, data: OrderStartIn):
    return await run_operation(request, product_orders.order_start, data)


@bind(router, "billing.order.list", "/billing/orders")
async def order_list(request, params: Query[OrderListIn]):
    return await run_operation(request, queries.order_list, params)


# --- The Billing section -------------------------------------------------------------------------------


@bind(router, "billing.invoice.list", "/billing/invoices")
async def invoice_list(request, params: Query[InvoiceListIn]):
    return await run_operation(request, queries.invoice_list, params)


@bind(router, "billing.invoice.get", "/billing/invoices/detail")
async def invoice_get(request, params: Query[InvoiceByIdIn]):
    return await run_operation(request, queries.invoice_get, params)


@bind(router, "billing.invoice.pdf", "/billing/invoices/pdf", openapi_extra=binary_answer("application/pdf"))
async def invoice_pdf(request, params: Query[InvoiceByIdIn]):
    return file_response(await run_operation(request, queries.invoice_pdf, params))


@bind(router, "billing.invoice.csv", "/billing/invoices/csv", openapi_extra=binary_answer("text/csv"))
async def invoice_csv(request, params: Query[InvoiceFilterIn]):
    return file_response(await run_operation(request, queries.invoice_csv, params))


@bind(router, "billing.invoice.pay", "/billing/invoices/pay")
async def invoice_pay(request, data: InvoicePayIn):
    return await run_operation(request, stripe_pages.invoice_pay, data)


@bind(router, "billing.subscription.list", "/billing/subscriptions")
async def subscription_list(request, params: Query[SubscriptionListIn]):
    return await run_operation(request, queries.subscription_list, params)


@bind(router, "billing.payment_method.get", "/billing/payment-method")
async def payment_method_get(request, params: Query[PaymentMethodIn]):
    return await run_operation(request, queries.payment_method_get, params)

