"""The keys of the providers, read from the environment (``AIProvider.api_key``).

- ``assistant.provider.connection``: what the client of a provider needs to list its models: its
  API, its address and its key (a ``SecretStr``).
"""

from django.utils import translation
from django.utils.translation import gettext as _
from live.context import OperationContext
from live.errors import Conflict, NotFound
from live.operations import INTERNAL, operation

from assistant.models import AIProvider
from assistant.queries.gates import staff_with
from assistant.schemas import ConnectionOut, ProviderRef


@operation(
    "assistant.provider.connection",
    kind="query",
    permission="assistant.manage",
    input=ProviderRef,
    output=ConnectionOut,
    ai=INTERNAL,  # staff
)
def provider_connection(ctx: OperationContext, data: ProviderRef) -> dict:
    """The API, address and key of a provider (``view_aiprovider``). 404 ``assistant.provider_unknown``,
    409 ``assistant.no_key`` without its key in the environment."""
    staff_with(ctx, "assistant.view_aiprovider")
    with translation.override(ctx.language):
        provider = AIProvider.objects.filter(pk=data.id).first()
        if provider is None:
            raise NotFound(_("This provider does not exist."), code="assistant.provider_unknown")
        api_key = provider.api_key
        if not api_key:
            raise Conflict(
                _("This provider has no key in the environment: fill the variable its page names."),
                code="assistant.no_key",
            )
    return {
        "id": provider.pk,
        "name": str(provider),
        "kind": provider.kind,
        "base_url": provider.api_base,
        "api_key": api_key,
        "existing": sorted(provider.models.values_list("model_id", flat=True)),
    }
