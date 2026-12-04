"""Account → Profile: the account's first and last name."""

from live.context import OperationContext
from live.operations import AI, operation
from live.outbox import record_event

from accounts import events
from accounts.queries import account_lookup, account_profile
from accounts.schemas import ProfileOut, ProfileUpdateIn


@operation(
    "accounts.profile.update",
    kind="command",
    permission="accounts.manage",
    input=ProfileUpdateIn,
    output=ProfileOut,
    repeatable=True,  # Only its database: a cut before the COMMIT runs it again (live.database_cut).
    ai=AI(
        description="Changes the account's first name, last name or both.",
        asks={
            "en": ("change my name to Lena Ruiz", "my surname is wrong, it's García", "update my last name"),
            "es": ("cambia mi nombre a Lena Ruiz", "mi apellido está mal, es García", "ponme de apellido Martínez"),
        },
    ),
)
def profile_update(ctx: OperationContext, data: ProfileUpdateIn) -> dict:
    """Change the names sent, trimmed, and nothing else: an empty last name clears it. The sign-in email has its own
    door, ``accounts.email.change``."""
    user = account_lookup.account_of(ctx)
    names = {field: name.strip() for field, name in data.model_dump(exclude_none=True).items()}
    for field, name in names.items():
        setattr(user, field, name)
    user.save(update_fields=list(names))
    record_event(ctx, events.PROFILE_UPDATED)
    return account_profile.profile_of(user, ctx.request)
