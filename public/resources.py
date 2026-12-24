"""``/documentation/`` (a 301 to the help center) and ``/support/`` (the support routes).

The help center (``/help/``)
lives in ``public/help.py`` with the guides it renders. The support page reads ``SUPPORT_EMAIL``
from the context processor of the public web (one source for the footer, the help and here).
"""

from django.http import HttpRequest, HttpResponse, HttpResponsePermanentRedirect
from django.shortcuts import render
from django.views.decorators.http import require_safe

from public.language import reverse_without_language


@require_safe
def documentation(request: HttpRequest) -> HttpResponse:
    """The documentation that exists is the help center's guides, so this address, still linked from outside,
    leads there for good. Each app's own
    documentation is its tab in the app store (``/apps/<id>/docs/``)."""
    return HttpResponsePermanentRedirect(reverse_without_language("public:help"))


@require_safe
def support(request: HttpRequest) -> HttpResponse:
    """The routes to help: the guides, the contact form and the support address."""
    return render(request, "public/resources/support.html")
