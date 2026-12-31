"""What the public web says of the agent next to the assistant: its replies a month and the questions of ``/pricing/``.

The assistant helps the person who has ERPlora open and is on every plan; the agent works with nobody in front, has its
own replies a month and comes with the paid plans only. The figures are the plan's (``agent_replies_per_month``) and
those of the capacity levels on sale (``hubs.plan.list``), never typed here.
"""

from __future__ import annotations

from django.utils.formats import number_format
from django.utils.text import get_text_list
from django.utils.translation import gettext as _
from django.utils.translation import ngettext, pgettext

from base.money import format_euros


def replies_a_month(count: int) -> str:
    """``1,000 replies a month``; ``""`` for 0, which is «no agent», never «unlimited»."""
    if count <= 0:
        return ""
    return ngettext("%(count)s reply a month", "%(count)s replies a month", count) % {
        "count": number_format(count, force_grouping=True)
    }


def never_on_its_own() -> str:
    """What the platform keeps from the agent, said the same on ``/features/`` and in the FAQ of ``/pricing/``."""
    return _(
        "It never charges, refunds, voids sales or invoices, issues invoices or sends anything to the tax "
        "agency. Cancelling an appointment or a table waits for someone on your team to say yes. If it does "
        "not know something, it says so, tells your team and steps aside. And when someone on your "
        "team writes to the customer, the agent goes quiet."
    )


def bigger_plan() -> str:
    return _(
        "Move up to a plan with more replies: you do it from your dashboard in one click and the "
        "difference is prorated."
    )


def _more_replies(levels) -> str:
    """How a business gets more replies: a bigger plan and, while there are any on sale, the capacity levels."""
    if not levels:
        return bigger_plan()
    offers = [
        _("%(replies)s for %(price)s")
        % {
            "replies": replies_a_month(level.replies_per_month),
            "price": format_euros(level.price_monthly, trim_cents=True),
        }
        for level in levels
    ]
    capacity = _(
        "Or, on a paid plan, add more capacity from the Store: %(levels)s, a fixed monthly price without "
        "VAT. It takes the place of the replies of your plan, and you have one at a time."
    ) % {"levels": get_text_list(offers, pgettext("between the last two of a list", "or"))}
    return f"{bigger_plan()} {capacity}"


def questions(levels) -> list[dict[str, str]]:
    """The questions on the assistant and the agent, for the FAQ of ``/pricing/``."""
    return [
        {
            "key": "assistant_agent",
            "question": _("What is the difference between the assistant and the agent?"),
            "answer": _(
                "The assistant helps you work: you open it from any screen, it can only do what you can do, "
                "and it asks you to confirm before it changes anything. It uses the messages of your plan and is on "
                "every plan, Free included. The agent works for you when nobody is there: it answers your "
                "customers on WhatsApp and does the steps you give it in your automations. It has its own "
                "replies each month, apart from the assistant's messages, and comes with the paid plans."
            ),
        },
        {
            "key": "agent_never",
            "question": _("What does the agent never do on its own?"),
            "answer": never_on_its_own(),
        },
        {
            "key": "agent_quota",
            "question": _("What happens if the agent runs out of replies?"),
            "answer": _(
                "Nothing extra is charged. The customer who writes gets a short apology, and the conversation is "
                "flagged for your team to answer. Your replies come back when the new month starts."
            ),
        },
        {
            "key": "agent_more",
            "question": _("How do I get more replies from the agent?"),
            "answer": _more_replies(levels),
        },
    ]
