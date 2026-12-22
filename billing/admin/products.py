"""Django admin of the physical products and their orders.

A product is written here, by hand, and its form checks in Stripe the price pasted on it (BILLING-F45): charged once,
in euros, net and of the product's amount. An order is Stripe's and the webhook's: nobody adds, edits or deletes it
here; «Mark as shipped» asks the tracking of each one and ships it through ``billing.order.ship`` (BILLING-F44), in
the channel of the business's owner, so their list of orders shows it at once.
"""

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.template.response import TemplateResponse
from django.utils.formats import number_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from live.context import OperationContext, Scope
from live.errors import OperationError

from base.money import format_euros
from billing.admin.payment_records import ReadOnlyAdmin
from billing.models import Product, ProductOrder
from billing.money import from_cents
from billing.schemas.products import OrderShipIn
from billing.services import price_checks, product_orders
from hubs.queries import membership


class ProductForm(forms.ModelForm):
    """Not saved with a Stripe price that would charge something else than the product says; checked only when its
    price or its Stripe ids change. Without Stripe (development) it is saved with a warning; with Stripe not
    answering nothing is saved and the admin asks to try again."""

    PRICE_FIELDS = ("stripe_price_id", "stripe_product_id", "price_cents")

    class Meta:
        model = Product
        fields = ("slug", "name_en", "name_es", "price_cents", "stripe_product_id", "stripe_price_id", "is_active")

    def clean(self):
        cleaned = super().clean()
        self.unchecked = ""
        if self.errors or not set(self.PRICE_FIELDS) & set(self.changed_data):
            return cleaned
        try:
            problems = price_checks.product_price_problems(
                price_id=cleaned.get("stripe_price_id") or "",
                cents=cleaned.get("price_cents") or 0,
                product=cleaned.get("stripe_product_id") or "",
            )
        except price_checks.PriceCheckSkipped as skipped:
            self.unchecked = str(skipped)
            return cleaned
        except price_checks.PriceCheckFailed as failed:
            raise forms.ValidationError(str(failed), code="price_check_failed") from failed
        for field, problem in problems.items():
            self.add_error(field, problem)
        return cleaned


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductForm
    list_display = ("slug", "name_en", "price", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("slug", "name_en", "name_es", "stripe_product_id")

    @admin.display(description=gettext_lazy("Price (VAT excluded)"), ordering="price_cents")
    def price(self, obj):
        return format_euros(from_cents(obj.price_cents))

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if getattr(form, "unchecked", ""):
            self.message_user(request, form.unchecked, messages.WARNING)


def staff_context(request, order: ProductOrder) -> OperationContext:
    """The member of the staff shipping, as the services see it: ``billing.manage``, the admin's language and the
    channel of the business's owner, whose list of orders re-runs."""
    owner = membership.owner_id(order.hub_id) if order.hub_id else None
    return OperationContext(
        scope=Scope("user", str(owner) if owner else "system"),
        actor=request.user,
        permissions=frozenset({"billing.manage"}),
        language=getattr(request, "LANGUAGE_CODE", None) or settings.LANGUAGE_CODE,
        request=request,
    )


@admin.register(ProductOrder)
class ProductOrderAdmin(ReadOnlyAdmin):
    list_display = ("paid_at", "product", "hub", "buyer", "status", "amount", "ship_to", "tracking", "shipped_at")
    list_filter = ("status", "product")
    list_select_related = ("product", "hub", "buyer")
    search_fields = ("hub__name", "hub__slug", "buyer__email", "shipping_name", "tracking", "stripe_session_id")
    exclude = ("client_secret", "selection")
    actions = ["mark_shipped"]

    @admin.display(description=gettext_lazy("Net amount"), ordering="net_cents")
    def amount(self, obj):
        return format_euros(from_cents(obj.net_cents))

    @admin.display(description=gettext_lazy("Ship to"))
    def ship_to(self, obj):
        return " ".join(part for part in (obj.shipping_postal_code, obj.shipping_city) if part)

    def has_ship_permission(self, request):
        """Shipping writes the order: it needs the change permission, although nothing of it is edited here."""
        return request.user.has_perm("billing.change_productorder")

    @admin.action(description=gettext_lazy("Mark as shipped"), permissions=["ship"])
    def mark_shipped(self, request, queryset):
        """First the tracking number of each order (blank when there is none), then each one shipped and said."""
        orders = list(queryset.select_related("product", "hub").order_by("paid_at"))
        if "apply" not in request.POST:
            return TemplateResponse(
                request,
                "admin/billing/productorder/ship.html",
                {**self.admin_site.each_context(request), "orders": orders, "opts": self.model._meta,
                 "title": _("Mark as shipped")},
            )
        shipped = 0
        for order in orders:
            data = OrderShipIn(order_id=order.id, tracking=request.POST.get(f"tracking-{order.pk}", ""))
            try:
                product_orders.order_ship(staff_context(request, order), data)
            except OperationError as refused:
                messages.error(request, _("%(order)s: %(reason)s") % {"order": order.id, "reason": refused.message})
                continue
            shipped += 1
        if shipped:
            shown = number_format(shipped, force_grouping=True)
            messages.success(request, _("%(count)s order(s) marked as shipped.") % {"count": shown})
        return None
