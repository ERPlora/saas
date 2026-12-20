"""The physical products ERPlora sells once (the tablet dock) and the orders that buy them for a business."""

from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from live.models import UUIDModel

from hubs.models.translated_fields import TranslatedFields


class Product(TranslatedFields, UUIDModel):
    """A physical product sold at a one-off net price, shipping included. Off sale until the staff tick «On sale»,
    once its Stripe price is pasted and checked."""

    slug = models.SlugField(_("identifier"), max_length=50, unique=True)
    name_en = models.CharField(_("name (English)"), max_length=120)
    name_es = models.CharField(_("name (Spanish)"), max_length=120, blank=True)
    price_cents = models.PositiveIntegerField(
        _("price (cents)"), help_text=_("Net price in euro cents, VAT excluded, shipping included.")
    )
    stripe_product_id = models.CharField(_("Stripe product"), max_length=255, blank=True)
    stripe_price_id = models.CharField(_("Stripe price"), max_length=255, blank=True)
    is_active = models.BooleanField(
        _("on sale"), default=False, help_text=_("The owners can buy it and the public web shows it.")
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["slug"]
        verbose_name = _("product")
        verbose_name_plural = _("products")

    def __str__(self):
        return self.translated("name")


class ProductOrder(UUIDModel):
    """One unit of a product bought for a business: its own Embedded Checkout, paid once by the webhook, then
    shipped by the staff."""

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending payment")
        PAID = "paid", _("Paid")
        SHIPPED = "shipped", _("Shipped")
        CANCELLED = "cancelled", _("Cancelled")

    #: Stripe keeps a Checkout Session open 24 hours; reuse it a bit less, so it never expires in hand.
    REUSE_FOR = timedelta(hours=23)

    hub = models.ForeignKey(
        "hubs.Hub",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="product_orders",
        verbose_name=_("business"),
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="product_orders",
        verbose_name=_("bought by"),
    )
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="orders", verbose_name=_("product")
    )
    net_cents = models.PositiveIntegerField(_("net amount (cents)"))
    status = models.CharField(_("status"), max_length=12, choices=Status.choices, default=Status.PENDING)
    #: The Stripe price, language and tax rates the session was opened with: the same selection reuses it.
    selection = models.CharField(_("selection"), max_length=255, blank=True)
    stripe_session_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    client_secret = models.CharField(max_length=512, blank=True)
    stripe_invoice_id = models.CharField(_("Stripe invoice"), max_length=255, blank=True)
    shipping_name = models.CharField(_("ship to"), max_length=255, blank=True)
    shipping_line1 = models.CharField(_("address"), max_length=255, blank=True)
    shipping_line2 = models.CharField(_("address (line 2)"), max_length=255, blank=True)
    shipping_postal_code = models.CharField(_("postal code"), max_length=20, blank=True)
    shipping_city = models.CharField(_("city"), max_length=120, blank=True)
    shipping_state = models.CharField(_("province"), max_length=120, blank=True)
    shipping_country = models.CharField(_("country"), max_length=2, blank=True)
    shipping_phone = models.CharField(_("phone"), max_length=40, blank=True)
    tracking = models.CharField(_("tracking number"), max_length=120, blank=True)
    created_at = models.DateTimeField(_("opened at"), auto_now_add=True)
    paid_at = models.DateTimeField(_("paid at"), null=True, blank=True)
    shipped_at = models.DateTimeField(_("shipped at"), null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("order")
        verbose_name_plural = _("orders")
        indexes = [models.Index(fields=["hub", "status"])]

    def __str__(self):
        return f"{self.product_id} {self.hub_id} ({self.status})"
