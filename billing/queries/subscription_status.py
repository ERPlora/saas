"""The status of a row of Billing › Subscriptions in words: the ones its table shows and its download writes."""

from zoneinfo import ZoneInfo

from babel.dates import format_date
from django.conf import settings
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from hubs.models import Hub, Subscription
from hubs.queries import access_control


def status_of(subscription: Subscription) -> tuple[str, str]:
    """The row's status and its words: the business's once it was deleted, as its own page says it; «Until …» its
    last day while its plan ends with the period; else Stripe's."""
    hub = subscription.hub
    if hub.status == Hub.Status.DELETING:
        return hub.status, access_control.status_label(hub.status)
    if subscription.cancel_at_period_end and subscription.current_period_end is not None:
        return subscription.status, _("Until %(date)s") % {"date": _last_day(subscription.current_period_end, hub)}
    return subscription.status, str(Subscription.Status(subscription.status).label)


def _last_day(period_end, hub: Hub) -> str:
    """The business's own day of ``period_end``, written as the panel writes a day («23 dic 2027», «Dec 23, 2027»)."""
    day = timezone.localtime(period_end, ZoneInfo(hub.timezone)).date()
    return format_date(day, "medium", locale=translation.to_locale(translation.get_language() or settings.LANGUAGE_CODE))
