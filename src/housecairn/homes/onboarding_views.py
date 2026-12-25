"""Web views of the first use of a home, in three steps (docs/adr/0103). Rules in `onboarding`.

Step 1 makes the home, step 2 its rooms, step 3 its equipment and dated tasks, then Today
opens with a sentence that sums up the plan. Each step is a plain form: it works without
JavaScript, may be skipped, opened again later from its address, or sent twice.
"""

import uuid
from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import ngettext
from django.views import View

from housecairn.core.dates import weekday_day
from housecairn.homes import forms, onboarding, services
from housecairn.homes.models import Home
from housecairn.homes.scoping import WebHomeScopedMixin, homes_for_request
from housecairn.tasks import task_templates

STEPS = 3


def rooms_url(home: Home) -> str:
    return reverse("homes:start-rooms", kwargs={"home_id": home.pk})


def equipment_url(home: Home) -> str:
    return reverse("homes:start-equipment", kwargs={"home_id": home.pk})


def today_url(home: Home) -> str:
    return reverse("tasks:today", kwargs={"home_id": home.pk})


class StartView(LoginRequiredMixin, View):
    """Step 1: the name of the home; its currency and hemisphere come from the browser."""

    template_name = "homes/onboarding_name.html"
    http_method_names = ["get", "post"]

    def render(self, form: forms.StartForm, status: int = 200) -> HttpResponse:
        return TemplateResponse(
            self.request,
            self.template_name,
            {
                "form": form,
                "step": 1,
                "steps": STEPS,
                # Folded unless one of them needs a correction.
                "open_details": bool(form.errors.get("currency") or form.errors.get("hemisphere")),
            },
            status=status,
        ).render()

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        initial = {**onboarding.defaults_for(request), "home_id": uuid.uuid4()}
        return self.render(forms.StartForm(initial=initial))

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = forms.StartForm(request.POST)
        if not form.is_valid():
            return self.render(form)
        data = form.cleaned_data
        made = self.made_before(data["home_id"])
        if made is not None:
            return redirect(rooms_url(made))
        # An identifier already taken by a home of someone else: a new one, never theirs.
        taken = Home.all_objects.filter(pk=data["home_id"]).exists()
        try:
            with transaction.atomic():
                home = services.create_home(
                    request.user,  # type: ignore[arg-type]
                    name=data["name"],
                    currency=data["currency"],
                    hemisphere=data["hemisphere"],
                    home_id=None if taken else data["home_id"],
                )
        except IntegrityError:
            # The same page sent twice at once: the other send made the home.
            made = self.made_before(data["home_id"])
            if made is None:
                raise
            return redirect(rooms_url(made))
        return redirect(rooms_url(home))

    def made_before(self, home_id: uuid.UUID) -> Home | None:
        """The home this page already made, by an earlier send of it."""
        home: Home | None = homes_for_request(self.request).filter(pk=home_id).first()
        if home is not None and services.is_owner(self.request.user, home):
            return home
        return None


class StepView(WebHomeScopedMixin, View):
    """A step after the first: for those who may write in the home, never the example one."""

    http_method_names = ["get", "post"]
    include_example = False
    template_name = ""
    step = 0

    def open_home(self) -> None:
        """The home of the address; 403 for a role that only reads (docs/adr/0103)."""
        self.home = self.get_home()
        if not services.can_write(self.request.user, self.home):
            raise PermissionDenied

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.open_home()
        return self.show()

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.open_home()
        return self.send()

    def show(self) -> HttpResponse:  # pragma: no cover - abstract
        raise NotImplementedError

    def send(self) -> HttpResponse:  # pragma: no cover - abstract
        raise NotImplementedError

    def render(self, status: int = 200, **context: Any) -> HttpResponse:
        return TemplateResponse(
            self.request,
            self.template_name,
            {"home": self.home, "step": self.step, "steps": STEPS, **context},
            status=status,
        ).render()


class StartRoomsView(StepView):
    """Step 2: the rooms of the home, ticked in one go and made in one send."""

    template_name = "homes/onboarding_rooms.html"
    step = 2

    def show(self) -> HttpResponse:
        present = onboarding.kinds_of(self.home)
        bedrooms = onboarding.bedroom_count(self.home)
        if not present:
            present, bedrooms = set(onboarding.SUGGESTED_KINDS), 1
        initial = {"kinds": sorted(present), "bedrooms": bedrooms}
        return self.render(form=forms.RoomsForm(initial=initial))

    def send(self) -> HttpResponse:
        if "skip" in self.request.POST:
            return redirect(equipment_url(self.home))
        form = forms.RoomsForm(self.request.POST)
        if not form.is_valid():
            return self.render(form=form)
        onboarding.add_rooms(
            self.request.user,
            self.home,
            form.cleaned_data["kinds"],
            form.cleaned_data.get("bedrooms") or 0,
        )
        return redirect(equipment_url(self.home))


class StartEquipmentView(StepView):
    """Step 3: the equipment; each makes its item in its room and its dated upkeep tasks."""

    template_name = "homes/onboarding_equipment.html"
    step = 3

    def tiles(self, form: forms.EquipmentForm) -> list[dict[str, Any]]:
        library = task_templates.library()
        chosen = set(form["equipment"].value() or [])
        return [
            {
                "id": equipment.id,
                "name": equipment.name.get(),
                "tasks": len(library.of_equipment(equipment.id)),
                "added": onboarding.is_added(self.home, equipment.id),
                "checked": equipment.id in chosen,
            }
            for equipment in library.equipment
        ]

    def show(self) -> HttpResponse:
        form = forms.EquipmentForm()
        return self.render(form=form, tiles=self.tiles(form))

    def send(self) -> HttpResponse:
        request = self.request
        chosen: list[str] = []
        if "skip" not in request.POST:
            form = forms.EquipmentForm(request.POST)
            if not form.is_valid():
                return self.render(form=form, tiles=self.tiles(form))
            chosen = form.cleaned_data["equipment"]
        plan = onboarding.add_equipment(request.user, self.home, chosen)
        messages.success(request, summary(self.home, plan))
        return redirect(today_url(self.home))


def summary(home: Home, plan: onboarding.Plan) -> str:
    """The sentence Today opens with after the first use: the plan, and its first task."""
    count = len(plan.tasks)
    if not count:
        return _("%(home)s is ready.") % {"home": home.name}
    if plan.first is None or plan.first_on is None:
        return ngettext(
            "Your plan is ready: %(count)s task.",
            "Your plan is ready: %(count)s tasks.",
            count,
        ) % {"count": count}
    return ngettext(
        "Your plan is ready: %(count)s task. First, on %(day)s: %(title)s.",
        "Your plan is ready: %(count)s tasks. First, on %(day)s: %(title)s.",
        count,
    ) % {"count": count, "title": plan.first.title, "day": weekday_day(plan.first_on)}
