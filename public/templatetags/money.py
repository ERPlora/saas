"""``{{ plan.price_monthly|euros }}``: an amount of the public web in the page's language, «€29.99» or «29,99 €»."""

from django import template

from base.money import format_euros

register = template.Library()


@register.filter
def euros(amount) -> str:
    return format_euros(amount, trim_cents=True)
