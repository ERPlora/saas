"""``/features/``, ``/security/`` and ``/updates/``: the product's pages, without data.

The three templates live under ``public/templates/public/product/``. Only safe methods: a page that is only read
answers 405 to the rest.
"""

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_safe

from public import agent_copy


@require_safe
def features(request: HttpRequest) -> HttpResponse:
    return render(request, "public/product/features.html", {"agent_never": agent_copy.never_on_its_own()})


@require_safe
def security(request: HttpRequest) -> HttpResponse:
    return render(request, "public/product/security.html")


@require_safe
def updates(request: HttpRequest) -> HttpResponse:
    """The plain-language half of the update policy; clause 7 of the terms binds."""
    return render(request, "public/product/updates.html")
