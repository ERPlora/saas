"""Read operations of the public web.

``public.app.release``: which version of the installable app we publish (``GET
/api/v1/app/release/``). No permission: the installed app asks through its hub's runtime,
anonymously, so that a hub in demo, not yet enrolled or just woken up can still tell its till (a 401
would read as «nothing new»). It does not touch the ORM: the version is the
manifest the hub's release writes next to the installers, read by ``public.appdist``.

``indexnow_fingerprints``: what the daily IndexNow run last had accepted, for the ``indexnow_submit`` command and no
caller from outside.
"""

import time
from typing import Any

from live.context import OperationContext
from live.operations import INTERNAL, operation

from public import appdist
from public.models import IndexNowSubmission
from public.schemas import AppReleaseIn, AppReleaseOut


@operation(
    "public.app.release",
    kind="query",
    permission=None,
    input=AppReleaseIn,
    output=AppReleaseOut,
    ai=INTERNAL,  # public
)
def app_release(ctx: OperationContext, data: AppReleaseIn) -> dict[str, Any]:
    """``{"version": str | None}``: ``None`` whenever the bucket could not tell, never a guess."""
    bucket = int(time.time() // appdist.RELEASE_CACHE_TTL)
    return {"version": appdist.published_release(bucket)}


def indexnow_fingerprints(host: str, *, recipe: int) -> dict[str, str | None]:
    """The fingerprint of each address on ``host`` as IndexNow last accepted it, by address; ``None`` where another
    recipe than ``recipe`` computed it, which cannot be compared with today's."""
    rows = IndexNowSubmission.objects.filter(url__startswith=f"https://{host}/")
    return {
        url: fingerprint if kept_recipe == recipe else None
        for url, fingerprint, kept_recipe in rows.values_list("url", "fingerprint", "recipe")
    }
