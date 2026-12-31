"""«Model that answers» and «Model of the agent»: each policy on its page (the list opens the assistant's), saved with
``assistant.policy.update``; nobody adds nor deletes them. «Try a model» opens from them, and its run is
``model_tries``."""

from asgiref.sync import sync_to_async
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseNotAllowed, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from live.errors import OperationError

from assistant import queries, services
from assistant.admin.model_tries import (
    TRY_PERMISSIONS,
    TRY_PROMPT_MAX,
    event_stream,
    prepare_try,
    refused_try,
    too_many_tries,
    try_events,
)
from assistant.admin.staff import refusals, staff_context, staff_gate
from assistant.models import AIRoutingPolicy
from assistant.schemas import PolicyIn, PolicyShowIn

#: Each policy's page: its address, its title, what it says, what it says once saved, and the other policy's page.
PAGES = {
    AIRoutingPolicy.SLOT: {
        "url": "admin:assistant_airoutingpolicy_policy",
        "title": gettext_lazy("Model that answers"),
        "intro": gettext_lazy(
            "The model that answers every turn of the assistant, and the one that answers when its provider fails or "
            "cannot be used."
        ),
        "saved": gettext_lazy("The model that answers was saved."),
        "other": AIRoutingPolicy.AGENT_SLOT,
    },
    AIRoutingPolicy.AGENT_SLOT: {
        "url": "admin:assistant_airoutingpolicy_agent_policy",
        "title": gettext_lazy("Model of the agent"),
        "intro": gettext_lazy(
            "The model that answers every turn of the agent, which works for the business with nobody in front and "
            "always reasons, and the one that answers when its provider fails or cannot be used."
        ),
        "saved": gettext_lazy("The model of the agent was saved."),
        "other": AIRoutingPolicy.SLOT,
    },
}


@admin.register(AIRoutingPolicy)
class AIRoutingPolicyAdmin(admin.ModelAdmin):
    """The assistant's policy and the agent's: the list and its rows open «Model that answers»; nobody adds nor deletes
    them."""

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        wrap = self.admin_site.admin_view
        return [
            path("policy/", wrap(self.policy_view), name="assistant_airoutingpolicy_policy"),
            path("policy/agent/", wrap(self.agent_policy_view), name="assistant_airoutingpolicy_agent_policy"),
            path("policy/try/", wrap(self.try_view), name="assistant_airoutingpolicy_try"),
            path("policy/try/run/", self.try_run, name="assistant_airoutingpolicy_try_run"),
            *super().get_urls(),
        ]

    def changelist_view(self, request, extra_context=None):
        return HttpResponseRedirect(reverse("admin:assistant_airoutingpolicy_policy"))

    def change_view(self, request, object_id, form_url="", extra_context=None):
        return HttpResponseRedirect(reverse("admin:assistant_airoutingpolicy_policy"))

    def policy_view(self, request):
        return self.slot_view(request, AIRoutingPolicy.SLOT)

    def agent_policy_view(self, request):
        return self.slot_view(request, AIRoutingPolicy.AGENT_SLOT)

    def slot_view(self, request, slot: str):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        ctx = staff_context(request)
        if request.method == "POST":
            self.save_policy(request, ctx, slot)
            return HttpResponseRedirect(reverse(PAGES[slot]["url"]))
        return self.show_policy(request, ctx, slot)

    def save_policy(self, request, ctx, slot: str) -> None:
        """Save what the page posted as the staff member who clicks, and say how it went."""
        try:
            services.model_choice.policy_update(
                ctx,
                PolicyIn(
                    slot=slot,
                    active_model=request.POST.get("active_model") or None,
                    fallback_model=request.POST.get("fallback_model") or None,
                    normal_effort=request.POST.get("normal_effort") or None,
                    deep_effort=request.POST.get("deep_effort") or None,
                ),
            )
        except OperationError as refused:
            for message in refusals(refused):
                messages.error(request, message)
        except ValueError:
            messages.error(request, _("Choose the models from the list."))
        else:
            messages.success(request, PAGES[slot]["saved"])

    def show_policy(self, request, ctx, slot: str):
        page = PAGES[slot]
        shown = queries.routing_policy.policy_show(ctx, PolicyShowIn(slot=slot))
        choices = {choice.id for choice in shown.choices}
        other = PAGES[page["other"]]
        can_change = self.has_change_permission(request)
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": page["title"],
            "intro": page["intro"],
            "other_url": reverse(other["url"]),
            "other_title": other["title"],
            "models": [(choice.id, choice.label) for choice in shown.choices],
            "efforts": AIRoutingPolicy.Effort.choices if slot == AIRoutingPolicy.AGENT_SLOT else None,
            "shown": shown,
            "can_change": can_change,
            "readonly": not can_change,
            "try_url": reverse("admin:assistant_airoutingpolicy_try"),
            "active_missing": shown.active_model is not None and shown.active_model not in choices,
            "fallback_missing": shown.fallback_model is not None and shown.fallback_model not in choices,
        }
        return TemplateResponse(request, "admin/assistant/airoutingpolicy/policy.html", context)

    def try_view(self, request):
        if not self.has_change_permission(request):
            raise PermissionDenied
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": _("Try a model"),
            "policy_url": reverse("admin:assistant_airoutingpolicy_policy"),
            "run_url": reverse("admin:assistant_airoutingpolicy_try_run"),
            "choices": [{"id": model.pk, "label": queries.routing_policy.model_label(model)} for model in queries.routing_policy.choosable_models()],
            "prompt_max": TRY_PROMPT_MAX,
        }
        return TemplateResponse(request, "admin/assistant/airoutingpolicy/try.html", context)

    async def try_run(self, request):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        refused = await staff_gate(self.admin_site, request, TRY_PERMISSIONS)
        if refused is not None:
            return refused
        if await sync_to_async(too_many_tries)(request):
            return HttpResponse(
                _("Too many tries in a minute: wait a moment and try again."),
                status=429,
                content_type="text/plain; charset=utf-8",
            )
        ctx = await sync_to_async(staff_context)(request)
        prepared = await sync_to_async(prepare_try)(request, ctx)
        if isinstance(prepared, str):
            return event_stream(refused_try(prepared))
        return event_stream(try_events(*prepared))
