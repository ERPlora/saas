"""The mail of an order of a physical product: the team's mailbox (``SUPPORT_EMAIL``) told what to ship and where once it
is paid, and its buyer told it is on its way once the staff ship it.

Branded like the rest of billing's mail (``base.emails``), sent after the COMMIT by ``billing.services``. One that cannot
leave is logged and reported as ``MailNotSent``: the order in the admin is the record. No database here: the caller
hands over the order with its business, buyer and product loaded.
"""

from django.conf import settings
from django.utils import translation
from django.utils.translation import gettext as _

from base.money import format_euros
from billing import emails, vat_countries
from billing.money import from_cents

#: The headers of the order's mail.
ORDER_PAID = "billing.order_paid"
ORDER_SHIPPED = "billing.order_shipped"


def _address(order) -> list[str]:
    """The shipping address as a label prints it, line by line, without the empty ones."""
    town = " ".join(part for part in (order.shipping_postal_code, order.shipping_city) if part)
    lines = [order.shipping_name, order.shipping_line1, order.shipping_line2, town, order.shipping_state]
    return [line for line in lines if line]


def _not_shipped_there(order) -> bool:
    """The Canary Islands, Ceuta and Melilla: Stripe offers all of Spain, and nothing is shipped there."""
    return order.shipping_country == "ES" and bool(
        vat_countries.spanish_region_for_postal_code(order.shipping_postal_code)
    )


def send_order_paid(order) -> None:
    """Tell the team's mailbox what to ship, for which business, to whom and where. ``MailNotSent`` when it cannot
    leave."""
    business = order.hub.name if order.hub else ""
    with translation.override(settings.LANGUAGE_CODE):
        product = order.product.translated("name")
        subject = _("Order paid: %(product)s for %(business)s") % {"product": product, "business": business}
        lines = [
            _("%(product)s was paid for %(business)s, %(amount)s without VAT.")
            % {"product": product, "business": business, "amount": format_euros(from_cents(order.net_cents))},
            _("Bought by: %(email)s") % {"email": order.buyer.email if order.buyer else "-"},
            _("Order: %(order)s") % {"order": order.id},
            "",
            _("Ship it to:"),
            *_address(order),
            _("Phone: %(phone)s") % {"phone": order.shipping_phone or "-"},
        ]
        if _not_shipped_there(order):
            lines += [
                "",
                _(
                    "This address is in the Canary Islands, Ceuta or Melilla, where we do not ship: refund the payment "
                    "in Stripe and its rectifying invoice is issued on its own."
                ),
            ]
    emails._send_notice(ORDER_PAID, subject, lines, settings.SUPPORT_EMAIL, language=settings.LANGUAGE_CODE)


def send_order_shipped(order) -> None:
    """Tell the buyer, in their language, that the order for their business is on its way: the tracking number when
    the staff gave one, and the address. ``MailNotSent`` when it cannot leave."""
    language = getattr(order.buyer, "language", "") or settings.LANGUAGE_CODE
    with translation.override(language):
        product = order.product.translated("name")
        business = order.hub.name if order.hub else ""
        subject = _("Your order of %(product)s is on its way") % {"product": product}
        lines = [_("We have shipped the %(product)s for %(business)s.") % {"product": product, "business": business}]
        if order.tracking:
            lines.append(_("Tracking number: %(tracking)s") % {"tracking": order.tracking})
        lines += ["", _("It goes to:"), *_address(order)]
    emails._send_notice(ORDER_SHIPPED, subject, lines, order.buyer.email, language=language)
