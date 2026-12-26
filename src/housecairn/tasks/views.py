"""Web views of tasks, occurrences and attachments. Rules live in `services`."""

import datetime
from collections.abc import Iterable
from functools import cached_property
from typing import Any, cast
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import UUID

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import prefetch_related_objects
from django.http import HttpRequest, HttpResponse
from django.http.response import HttpResponseBase
from django.shortcuts import get_object_or_404, redirect
from django.template.loader import render_to_string
from django.template.response import TemplateResponse
from django.urls import Resolver404, reverse
from django.utils import translation
from django.utils.html import escape
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.utils.translation import pgettext
from django.views import View
from django.views.generic import FormView, TemplateView

from housecairn.accounts import names
from housecairn.core import dates, navigation, offline
from housecairn.core.autosave import AutosaveMixin
from housecairn.core.form_errors import banner_messages
from housecairn.core.language import instance_default
from housecairn.core.prefix import in_application, resolve_url
from housecairn.core.redirects import has_safe_shape
from housecairn.guide.prefill import PrefillMixin
from housecairn.homes import current
from housecairn.homes.models import Home
from housecairn.homes.scoping import open_homes_for_request
from housecairn.instance.middleware import asked_language
from housecairn.projects import services as project_services
from housecairn.projects.models import ProjectStatus
from housecairn.reports import services as report_services
from housecairn.rooms import conf, overview
from housecairn.rooms import services as room_services
from housecairn.rooms.models import Item, Room
from housecairn.rooms.views import HomeRoomsMixin
from housecairn.stock import services as stock_services
from housecairn.stock import to_buy
from housecairn.tasks import agenda, costs, forms, in_place, services, usage
from housecairn.tasks import materials as material_services
from housecairn.tasks.files import attachment_response
from housecairn.tasks.forms.materials import BaseMaterialFormSet, MaterialLineForm
from housecairn.tasks.models import Attachment, Occurrence, PaperKind, Status, Task

PAGE_SIZE = 30
# The button "Add a line" of the materials, for the form without script.
MORE_LINES = "materials-add"
# How many photos of the item or the room the page of a task shows; the sheet has them all.
PLACE_PHOTOS = 6


class EntryView(LoginRequiredMixin, TemplateView):
    """The Tasks entry of the navigation: the tasks of the current home.

    No home to open: the page that offers to add one (docs/developer/design-guide.md,
    "Current home").
    """

    template_name = "tasks/choose_home.html"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        target = current.section_root(request, "tasks:list")
        if target:
            return redirect(target)
        return self.render_to_response({"homes": []})


class HomeTasksMixin(HomeRoomsMixin):
    """A page of one home: the home from the address, and whether the user may write."""

    def get_task(self) -> Task:
        task: Task = get_object_or_404(services.tasks_of(self.home), id=self.kwargs["task_id"])
        return task

    def get_occurrence(self) -> Occurrence:
        occurrence: Occurrence = get_object_or_404(
            services.occurrences_of(self.home),
            id=self.kwargs["occurrence_id"],
            task_id=self.kwargs["task_id"],
        )
        return occurrence


def _url(name: str, **kwargs: object) -> str:
    return reverse(f"tasks:{name}", kwargs=kwargs)


def _with_query(url: str, drop: tuple[str, ...], add: list[tuple[str, str]] | None = None) -> str:
    """The address, without the query keys `drop` and with the pairs `add` at the end."""
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query) if k not in drop]
    return urlunsplit(parts._replace(query=urlencode(query + (add or []))))


def _errors(form: Any, exc: ValidationError) -> None:
    form.add_error(None, exc)


# ---------- the list ----------


class TaskListView(HomeTasksMixin, TemplateView):
    template_name = "tasks/task_list.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        status = "done" if self.request.GET.get("status") == "done" else "open"
        if status == "done":
            # Done is the history (docs/adr/0017): what was done or skipped, filtered.
            history = _history(self.home, self.request)
            return super().get_context_data(
                **self.page(
                    status=status,
                    status_choices=_status_choices(),
                    filters_count=sum(
                        1 for key in HISTORY_FILTERS if key != "q" and self.request.GET.get(key)
                    ),
                    **history,
                ),
                **kwargs,
            )
        day = services.today()
        show_hidden = self.request.GET.get("hidden") == "1" and status == "open"
        if status == "open":
            rows = services.open_occurrences(self.home, day=day, include_hidden=show_hidden)
        else:
            rows = services.done(self.home)
        room_id = self.request.GET.get("room", "")
        room = None
        if room_id:
            room = (
                services.rooms_for_forms(self.home).filter(pk=room_id).first()
                if _is_uuid(room_id)
                else None
            )
            rows = rows.filter(task__room=room) if room else rows.none()
        page = Paginator(rows, PAGE_SIZE).get_page(self.request.GET.get("page"))
        if status == "open":
            report_services.mark_photo_reports(self.home, self.request.user, page.object_list)
        hidden = 0
        if status == "open" and not show_hidden:
            hidden = (
                services.open_occurrences(self.home, day=day, include_hidden=True).count()
                - services.open_occurrences(self.home, day=day).count()
            )
        return super().get_context_data(
            **self.page(
                status=status,
                status_choices=_status_choices(),
                filters_count=1 if room else 0,
                page=page,
                today=day,
                rooms=services.rooms_for_forms(self.home),
                room=room,
                show_hidden=show_hidden,
                hidden_count=hidden,
                show_hidden_url=_with_query(
                    self.request.get_full_path(), ("undo", "hidden"), [("hidden", "1")]
                ),
                row_next=navigation.current_path(self.request),
            ),
            **kwargs,
        )


def _status_choices() -> list[tuple[str, str]]:
    """The tabs of All: what is to do, what was done (design/patterns.md, "Filters and search")."""
    return [
        ("open", pgettext("task filter", "Not done")),
        ("done", pgettext("task filter", "Done")),
    ]


def _is_uuid(raw: str) -> bool:
    try:
        UUID(raw)
    except ValueError:
        return False
    return True


# ---------- tasks ----------


class TaskFormMixin(HomeTasksMixin, FormView[Any]):
    require_write = True
    template_name = "tasks/task_form.html"
    form_class = forms.TaskForm
    with_files = True

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs = super().get_form_kwargs()
        kwargs.update(home=self.home, with_files=self.with_files)
        if self.more_lines:
            # "Add a line" without script: the form again with what was typed, nothing checked.
            kwargs.pop("data", None)
            kwargs.pop("files", None)
            kwargs["initial"] = {**kwargs.get("initial", {}), **self.typed()}
        return kwargs

    @cached_property
    def more_lines(self) -> bool:
        """The button "Add a line" (without script) sent the form: show it again, longer."""
        return self.request.method == "POST" and MORE_LINES in self.request.POST

    def typed(self) -> dict[str, Any]:
        """The values of the task form as they were sent, to show them again as they are."""
        blank = forms.TaskForm(home=self.home, with_files=False)
        return {
            name: field.widget.value_from_datadict(
                self.request.POST, self.request.FILES, blank.add_prefix(name)
            )
            for name, field in blank.fields.items()
        }

    def material_initial(self) -> list[dict[str, Any]]:
        return []

    def typed_materials(self) -> list[dict[str, Any]]:
        """The lines of the formset as they were sent (every one, empty ones too)."""
        try:
            count = int(self.request.POST.get("materials-TOTAL_FORMS", "0"))
        except ValueError:
            count = 0
        count = min(max(count, 0), material_services.MAX_MATERIALS_PER_TASK)
        fields = MaterialLineForm.base_fields
        return [
            {
                name: field.widget.value_from_datadict(
                    self.request.POST, self.request.FILES, f"materials-{index}-{name}"
                )
                for name, field in fields.items()
            }
            for index in range(count)
        ]

    @cached_property
    def materials(self) -> BaseMaterialFormSet:
        """The stock items of the task, a formset next to the form (docs/adr/0046)."""
        bound = self.request.method == "POST" and not self.more_lines
        formset = forms.MaterialFormSet(
            self.request.POST if bound else None,
            prefix="materials",
            initial=self.typed_materials() if self.more_lines else self.material_initial(),
            form_kwargs={"articles": stock_services.articles_of(self.home)},
        )
        return cast(BaseMaterialFormSet, formset)

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        from housecairn.budget import services as budget_services

        # The stock items saved on the task: priced, they replace the material budget.
        task = self.get_task() if "task_id" in self.kwargs else None
        plan = budget_services.stock_plan_of(task) if task else budget_services.StockPlan()
        return super().get_context_data(
            **self.page(materials=self.materials, stock_plan=plan), **kwargs
        )

    @cached_property
    def materials_sent(self) -> bool:
        """The form carried the stock items; a request without them leaves them as they are."""
        return "materials-TOTAL_FORMS" in self.request.POST

    def save_materials(self, task: Task) -> None:
        if self.materials_sent:
            # A stock item made here fits the equipment of the task, when it has one.
            fits = [task.item] if task.item is not None else []
            lines = [
                (
                    stock_services.create_article(
                        self.request.user, self.home, compatible_items=fits, **target
                    )
                    if isinstance(target, dict)
                    else target,
                    quantity,
                )
                for target, quantity in self.materials.lines()
            ]
            material_services.set_materials(self.request.user, task, lines)

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if self.more_lines:
            return self.render_to_response(self.get_context_data())
        form = self.get_form()
        valid = form.is_valid()
        if self.materials_sent:
            valid = self.materials.is_valid() and valid  # both are checked, to show both
        return self.form_valid(form) if valid else self.form_invalid(form)

    def split(self, form: forms.TaskForm) -> tuple[dict[str, Any], dict[str, Any]]:
        """Fields of the task, and the rest (date, new contractor, files)."""
        data = dict(form.cleaned_data)
        keys = ("due_on", "new_contractor", "new_room", "new_item", "uploads")
        extra = {key: data.pop(key, None) for key in keys}
        return data, extra

    def place_of(self, data: dict[str, Any], extra: dict[str, Any]) -> None:
        """ "Add a room…" or "Add an item…" chosen: the new ones are made here, with the task."""
        if extra["new_room"]:
            data["room"] = room_services.create_room(
                self.request.user, self.home, **extra["new_room"]
            )
        if extra["new_item"]:
            data["item"] = room_services.create_item(
                self.request.user, data["room"], **extra["new_item"]
            )

    def contractor_of(self, data: dict[str, Any], extra: dict[str, Any]) -> None:
        """ "Add a contractor…" chosen: the new one is made here, with the task."""
        if extra["new_contractor"]:
            data["contractor"] = services.create_contractor(
                self.request.user, self.home, **extra["new_contractor"]
            )


class TaskCreateView(PrefillMixin, TaskFormMixin):
    prefill_fields = (
        "title",
        "procedure",
        "repeats",
        "repeat_from",
        "repeat_interval",
        "repeat_unit",
        "due_on",
        "duration_value",
        "duration_unit",
    )

    def get_initial(self) -> dict[str, Any]:
        initial: dict[str, Any] = {}
        item = self._pick(Item, "item")
        room = self._pick(Room, "room")
        if item:
            initial["item"], initial["room"] = item, item.room
            if item.contract_contractor_id:  # the provider of its maintenance contract
                initial["contractor"] = item.contract_contractor_id
        elif room:
            initial["room"] = room
        return initial

    def _pick(self, model: type[Item] | type[Room], key: str) -> Any:
        raw = self.request.GET.get(key, "")
        if not _is_uuid(raw):
            return None
        return model.objects.filter(home=self.home, pk=raw).first()

    def form_valid(self, form: forms.TaskForm) -> HttpResponse:
        data, extra = self.split(form)
        try:
            # One unit: a form refused leaves no contractor, and no audit line, behind.
            with transaction.atomic():
                self.contractor_of(data, extra)
                self.place_of(data, extra)
                task = services.create_task(
                    self.request.user, self.home, due_on=extra["due_on"], **data
                )
                self.save_materials(task)
        except ValidationError as exc:
            _errors(form, exc)
            return self.form_invalid(form)
        refused = []
        for upload in extra["uploads"] or []:
            try:
                services.add_attachment(self.request.user, task, upload=upload)
            except ValidationError as exc:
                refused.append(f"{upload.name}: {' '.join(exc.messages)}")
        first = services.open_occurrence_of(task)
        due = first.due_on if first else None
        target = navigation.after_create(
            self.request,
            _url("detail", home_id=self.home.id, task_id=task.id),
            "tasks:list",
            # Said where it is: the page the person comes back to may not show it.
            added=_("Task added, due %(date)s") % {"date": dates.day(due)}
            if due
            else _("Task added"),
            saved=_("Task added."),
        )
        for line in refused:
            messages.error(self.request, _("File not added: %(reason)s") % {"reason": line})
        return redirect(target)


class RepeatSummaryView(HomeTasksMixin, View):
    """The sentence of the repetition for the values typed in the task form (HTMX).

    The form asks for it as its fields change; the words are those of the server, in the
    language of the person. Nothing is read or written but the home's hemisphere.
    """

    require_write = True

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = forms.TaskForm(data=request.GET, home=self.home, with_files=False)
        response = HttpResponse(escape(forms.repeat_summary(form, self.home)))
        response["Cache-Control"] = "no-store"
        return response


class TaskDetailView(HomeTasksMixin, TemplateView):
    template_name = "tasks/task_detail.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        task = self.get_task()
        current = services.open_occurrence_of(task)
        closed = costs.attach(
            services.occurrences_of(self.home)
            .filter(task=task, status__in=[Status.DONE, Status.SKIPPED])
            .order_by("-completed_on", "-updated_at", "-id")[:20]
        )
        attachments = list(task.attachments.all())
        # The proof of a time is shown under it in the history (docs/adr/0106).
        for done in closed:
            proofs = [a for a in attachments if a.occurrence_id == done.id]
            done.proofs = proofs  # type: ignore[attr-defined]
        place = task.item or task.room
        prefetch_related_objects(
            [task], report_services.reports_of_task(self.home, self.request.user)
        )
        reports: list[Any] = task.visible_reports  # type: ignore[attr-defined]
        reporters = report_services.reporter_labels(reports)
        for report in reports:
            report.reporter_label = reporters[report.id]
        materials = list(material_services.materials_of(task))
        # The lines the home lacks come with the row of To buy, to say "Bought" where it is read.
        to_buy_by_article = {row.article.pk: row for row in to_buy.rows_of(self.home)}
        return super().get_context_data(
            **self.page(
                task=task,
                reports=reports,
                place=place,
                place_is_item=task.item is not None,
                place_photos=list(
                    room_services.photos_for(place).filter(home=self.home)[:PLACE_PHOTOS]
                )
                if place is not None
                else [],
                current=current,
                use=usage.progress(task, current),
                reading_form=forms.ReadingForm(unit=task.usage_unit) if task.counts_use else None,
                booking=current is not None
                and task.contractor_id is not None
                and services.needs_booking(current, services.today()),
                last_closed=closed[0] if closed and current is None else None,
                history=closed,
                today=services.today(),
                next_dates=services.upcoming_dates(task),
                materials=materials,
                material_rows=[
                    (line, to_buy_by_article.get(line.article_id)) for line in materials
                ],
                material_form=forms.MaterialSaveForm(
                    articles=stock_services.articles_of(self.home)
                ),
                images=[a for a in attachments if a.is_image],
                documents=[a for a in attachments if not a.is_image],
            ),
            **kwargs,
        )


class TaskEditView(PrefillMixin, AutosaveMixin, TaskFormMixin):
    prefill_fields = (
        "title",
        "procedure",
        "repeats",
        "repeat_from",
        "repeat_interval",
        "repeat_unit",
        "due_on",
        "duration_value",
        "duration_unit",
    )
    with_files = False

    def autosave_forms(self, form: forms.TaskForm) -> list[Any]:
        return [form, *self.materials.forms] if self.materials_sent else [form]

    def autosave_changed(self, form: forms.TaskForm) -> bool:
        return form.has_changed() or (self.materials_sent and self.materials.has_changed())

    def autosave_extra(self, form: forms.TaskForm) -> str:
        """The material budget follows the stock items just saved: calculated, or typed again."""
        if not (self.materials_sent and self.materials.has_changed()):
            return ""
        from housecairn.budget import services as budget_services

        return render_to_string(
            "tasks/_material_budget.html",
            {
                "form": form,
                "home": self.home,
                "stock_plan": budget_services.stock_plan_of(self.get_task()),
                "autosave": True,
                "oob": True,
            },
            request=self.request,
        )

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs = super().get_form_kwargs()
        kwargs["instance"] = self.get_task()
        return kwargs

    def material_initial(self) -> list[dict[str, Any]]:
        return [
            {"article": line.article_id, "quantity": line.quantity}
            for line in material_services.materials_of(self.get_task())
        ]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return super().get_context_data(task=self.get_task(), **kwargs)

    def form_valid(self, form: forms.TaskForm) -> HttpResponse:
        task = self.get_task()
        data, extra = self.split(form)
        try:
            with transaction.atomic():
                self.contractor_of(data, extra)
                self.place_of(data, extra)
                services.update_task(self.request.user, task, due_on=extra["due_on"], **data)
                self.save_materials(task)
        except ValidationError as exc:
            _errors(form, exc)
            return self.form_invalid(form)
        messages.success(self.request, _("Task saved."))
        return redirect(
            navigation.back_url(self.request, _url("detail", home_id=self.home.id, task_id=task.id))
        )


class TaskDeleteView(HomeTasksMixin, TemplateView):
    """A page that asks, then a POST that deletes: no script is needed to confirm."""

    require_write = True
    template_name = "tasks/confirm_delete.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        task = self.get_task()
        cancel_url = _url("detail", home_id=self.home.id, task_id=task.id)
        return super().get_context_data(
            **self.page(task=task, cancel_url=navigation.back_url(self.request, cancel_url)),
            **kwargs,
        )

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        task = self.get_task()
        gone = [task.id, *task.occurrences.values_list("id", flat=True)]
        gone += list(task.attachments.values_list("id", flat=True))
        title = task.title
        services.delete_task(request.user, task)
        messages.success(request, _("Task deleted: %(title)s") % {"title": title})
        parent = _url("list", home_id=self.home.id)
        return redirect(navigation.after_delete(request, parent, gone))


class MaterialSaveView(HomeTasksMixin, View):
    """Add a stock item to the task, or change its quantity (the form of the task page)."""

    require_write = True
    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        task = self.get_task()
        form = forms.MaterialSaveForm(request.POST, articles=stock_services.articles_of(self.home))
        target = redirect("tasks:detail", home_id=self.home.id, task_id=task.id)
        if not form.is_valid():
            for message in banner_messages(form):
                messages.error(request, message)
            return target
        try:
            material_services.save_material(
                request.user, task, form.cleaned_data["article"], form.cleaned_data["quantity"]
            )
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
            return target
        messages.success(request, _("Stock item saved on the task."))
        return target


class ReadingAddView(HomeTasksMixin, View):
    """A value read on the counter of a task by use, from its page (docs/adr/0113)."""

    require_write = True
    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        task = self.get_task()
        target = redirect("tasks:detail", home_id=self.home.id, task_id=task.id)
        if not task.counts_use:
            messages.error(request, _("This task does not come back by use."))
            return target
        form = forms.ReadingForm(request.POST, unit=task.usage_unit)
        if not form.is_valid():
            for message in banner_messages(form):
                messages.error(request, message)
            return target
        try:
            usage.record_reading(request.user, task, value=form.cleaned_data["value"])
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
            return target
        messages.success(request, _("Reading saved."))
        return target


class MaterialRemoveView(HomeTasksMixin, View):
    require_write = True
    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        task = self.get_task()
        line = get_object_or_404(
            material_services.materials_of(task), id=self.kwargs["material_id"]
        )
        material_services.remove_material(request.user, line)
        messages.success(request, _("Stock item removed from the task."))
        return redirect("tasks:detail", home_id=self.home.id, task_id=task.id)


# ---------- occurrences ----------


class OccurrenceActionView(HomeTasksMixin, View):
    """A button that acts in place (docs/developer/design-guide.md, "Actions in place").

    From a row, with HTMX, the answer is the row itself and the undo banner, swapped out
    of band into `#undo-region`: the page does not reload and the address does not change.
    Without script, a redirect to `next#occ-<id>`, the banner kept in the session for
    that one page, never in the address.
    """

    require_write = True
    http_method_names = ["post"]

    def act(self, occurrence: Occurrence) -> tuple[Occurrence | None, str]:
        """Do it: the occurrence to offer an undo for, if any, and a line to show."""
        raise NotImplementedError  # pragma: no cover

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        occurrence = self.get_occurrence()
        default = _url("detail", home_id=self.home.id, task_id=occurrence.task_id)
        back = navigation.back_url(request, default)
        banner: Occurrence | None = None
        notice = error = ""
        try:
            banner, notice = self.act(occurrence)
        except ValidationError as exc:
            error = " ".join(exc.messages)
        origin = in_place.origin(request)
        if origin is not None:
            return self.fragment(origin, occurrence, back, banner, error or notice)
        in_place.forget(request)
        if error:
            messages.error(request, error)
        elif banner is not None:
            in_place.remember(request, banner, back, notice)
        elif notice:
            messages.success(request, notice)
        return redirect(f"{back}#{in_place.anchor(occurrence.id)}")

    def fragment(
        self,
        origin: str,
        occurrence: Occurrence,
        back: str,
        banner: Occurrence | None,
        notice: str,
    ) -> HttpResponse:
        """The row as it is now and the content of the undo region, one of them out of band."""
        current = (
            services.occurrences_of(self.home)
            .select_related("task", "task__room", "task__item", "task__assignee")
            .get(pk=occurrence.pk)
        )
        report_services.mark_photo_reports(self.home, self.request.user, [current])
        prefs = agenda.preferences_of(self.request.user)  # type: ignore[arg-type]
        return TemplateResponse(
            self.request,
            "tasks/_in_place.html",
            self.page(
                origin=origin,
                # As the page shows it: Today names the person unless grouped by person.
                show_person=navigation.route_name(back) == "tasks:today"
                and prefs.today_group != "person",
                occurrence=current,
                today=services.today(),
                row_next=back,
                undo=banner,
                undo_return=back,
                notice=notice,
                in_place=True,
                # The focus: the Done button back after an undo, else the row itself.
                focus="done" if current.is_open else "row",
            ),
        )


def short_message(short: Iterable[material_services.Shortage]) -> str:
    """What the stock could not give when a task was marked done, one line."""
    listed = ", ".join(
        _("%(name)s: %(drawn)s of %(wanted)s")
        % {
            "name": s.article.name,
            "drawn": stock_services.plain(s.drawn),
            "wanted": stock_services.plain(s.wanted),
        }
        for s in short
    )
    return _("Not enough in stock, the stock is at zero: %(list)s.") % {"list": listed}


class OccurrenceCompleteView(OccurrenceActionView):
    def act(self, occurrence: Occurrence) -> tuple[Occurrence | None, str]:
        closing = services.complete(self.request.user, occurrence)
        return closing.occurrence, short_message(closing.short) if closing.short else ""


class OccurrenceSkipView(OccurrenceActionView):
    def act(self, occurrence: Occurrence) -> tuple[Occurrence | None, str]:
        return services.skip(self.request.user, occurrence).occurrence, ""


class OccurrenceUndoView(OccurrenceActionView):
    def act(self, occurrence: Occurrence) -> tuple[Occurrence | None, str]:
        services.undo(self.request.user, occurrence)
        return None, _("Undone: %(title)s is back to do.") % {"title": occurrence.task.title}


class OccurrenceTakeView(OccurrenceActionView):
    """The person who asks takes care of the task (docs/adr/0110)."""

    def act(self, occurrence: Occurrence) -> tuple[Occurrence | None, str]:
        services.take(self.request.user, occurrence)
        return None, _("You take care of this task.")


class OccurrenceReleaseView(OccurrenceActionView):
    def act(self, occurrence: Occurrence) -> tuple[Occurrence | None, str]:
        services.release(self.request.user, occurrence)
        return None, _("Nobody takes care of this task now.")


class OccurrenceUnpostponeView(HomeTasksMixin, View):
    """The Undo of a postponement: the date, the status and the first date as they were.

    What to put back is the signed token of the banner, tied to this occurrence, and it is
    refused once the occurrence has moved again since the postponement it belongs to.
    """

    require_write = True
    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        occurrence = self.get_occurrence()
        back = navigation.back_url(
            request, _url("detail", home_id=self.home.id, task_id=occurrence.task_id)
        )
        try:
            kept = in_place.unseal(request.POST.get(in_place.RESTORE_FIELD, ""), occurrence.pk)
            if kept is None:
                raise ValidationError(_("This postponement can no longer be undone."))
            services.unpostpone(
                request.user,
                occurrence,
                due_on=_parse_date(kept["due_on"]),
                status=kept["status"],
                postponed_from=_parse_date(kept["postponed_from"]),
                posted_on=_parse_date(kept["posted_on"]),
            )
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            messages.success(
                request, _("Undone: %(title)s is back to do.") % {"title": occurrence.task.title}
            )
        return redirect(back)


def _parse_date(raw: str) -> datetime.date | None:
    """A date posted back by a banner; empty is no date, a wrong one is refused."""
    if not raw:
        return None
    try:
        return datetime.date.fromisoformat(raw)
    except ValueError:
        raise ValidationError(_("Enter a valid date.")) from None


class OccurrenceAppointmentView(HomeTasksMixin, FormView[Any]):
    """The day the contractor comes; an empty date takes it back (docs/adr/0110)."""

    require_write = True
    template_name = "tasks/appointment_form.html"
    form_class = forms.AppointmentForm

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        occurrence = self.get_occurrence()
        return super().get_context_data(
            **self.page(task=occurrence.task, occurrence=occurrence), **kwargs
        )

    def get_initial(self) -> dict[str, Any]:
        return {"appointment_on": self.get_occurrence().appointment_on}

    def form_valid(self, form: forms.AppointmentForm) -> HttpResponse:
        occurrence = self.get_occurrence()
        try:
            services.set_appointment(
                self.request.user, occurrence, form.cleaned_data["appointment_on"]
            )
        except ValidationError as exc:
            _errors(form, exc)
            return self.form_invalid(form)
        messages.success(self.request, _("Appointment saved."))
        return redirect("tasks:detail", home_id=self.home.id, task_id=occurrence.task_id)


class OccurrencePostponeView(HomeTasksMixin, FormView[Any]):
    require_write = True
    template_name = "tasks/postpone_form.html"
    form_class = forms.PostponeForm

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        occurrence = self.get_occurrence()
        proofs = list(occurrence.attachments.all())
        return super().get_context_data(
            **self.page(
                task=occurrence.task,
                occurrence=occurrence,
                proofs=proofs,
                proof_images=[a for a in proofs if a.is_image],
                proof_documents=[a for a in proofs if not a.is_image],
            ),
            **kwargs,
        )

    def get_initial(self) -> dict[str, Any]:
        return {"due_on": services.today() + datetime.timedelta(days=1)}

    def form_valid(self, form: forms.PostponeForm) -> HttpResponse:
        occurrence = self.get_occurrence()
        # What it was, for the Undo of the banner (the date, the status, the first date).
        before = {
            "due_on": occurrence.due_on.isoformat() if occurrence.due_on else "",
            "status": str(occurrence.status),
            "postponed_from": occurrence.postponed_from.isoformat()
            if occurrence.postponed_from
            else "",
        }
        try:
            moved = services.postpone(self.request.user, occurrence, form.cleaned_data["due_on"])
        except ValidationError as exc:
            _errors(form, exc)
            return self.form_invalid(form)
        # The date the postponement set: Undo only takes back this one, not a later one.
        before["posted_on"] = moved.due_on.isoformat() if moved.due_on else ""
        in_place.remember(
            self.request,
            moved,
            _url("detail", home_id=self.home.id, task_id=occurrence.task_id),
            restore=before,
        )
        return redirect("tasks:detail", home_id=self.home.id, task_id=occurrence.task_id)


class OccurrenceEditView(HomeTasksMixin, FormView[Any]):
    """The details of a task that is done: the date, the real cost, a note."""

    require_write = True
    template_name = "tasks/completion_form.html"
    form_class = forms.CompletionForm

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs = super().get_form_kwargs()
        occurrence = self.get_occurrence()
        kwargs.update(instance=occurrence, draws=material_services.draws_of(occurrence))
        if usage.takes_closing_reading(occurrence):
            kwargs["unit"] = occurrence.task.usage_unit
        return kwargs

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        occurrence = self.get_occurrence()
        proofs = list(occurrence.attachments.all())
        return super().get_context_data(
            **self.page(
                task=occurrence.task,
                occurrence=occurrence,
                proofs=proofs,
                proof_images=[a for a in proofs if a.is_image],
                proof_documents=[a for a in proofs if not a.is_image],
            ),
            **kwargs,
        )

    def form_valid(self, form: forms.CompletionForm) -> HttpResponse:
        occurrence = self.get_occurrence()
        try:
            services.update_occurrence(
                self.request.user,
                occurrence,
                used=form.used(),
                reading=form.reading(),
                **form.completion(),
            )
        except ValidationError as exc:
            _errors(form, exc)
            return self.form_invalid(form)
        messages.success(self.request, _("Details saved."))
        return redirect("tasks:detail", home_id=self.home.id, task_id=occurrence.task_id)


# ---------- Today, My home, History, display preferences ----------


SIDE_PROJECTS = 3
SIDE_ROOMS = 6


def _side_projects(home: Home) -> list[dict[str, Any]]:
    """The projects going on: room, tasks done out of all, planned amount (second column)."""
    found = list(
        project_services.search_projects(home)
        .filter(status__in=(ProjectStatus.IN_PROGRESS, ProjectStatus.PLANNED))
        .prefetch_related("rooms")[:SIDE_PROJECTS]
    )
    if not found:
        return []
    totals = project_services.amounts_by_project(found)
    progress = project_services.task_progress(found)
    rows = []
    for project in found:
        done, total = progress[project.id]
        rooms = sorted(project.rooms.all(), key=lambda room: room.name.casefold())
        rows.append(
            {
                "project": project,
                "amounts": totals[project.id],
                "room": rooms[0] if rooms else None,
                "total": total,
                "done": done,
            }
        )
    return rows


def _side_rooms(home: Home, day: datetime.date) -> list[tuple[Room, Any]]:
    """The first rooms of the home with their state: the tiles of the second column."""
    rooms = list(room_services.rooms_of(home)[:SIDE_ROOMS])
    if not rooms:
        return []
    summary = overview.overview(home, day=day)
    return [(room, summary.rooms.get(room.id, overview.RoomState())) for room in rooms]


class TodayView(HomeTasksMixin, TemplateView):
    """What to do in a home, laid out as the person asked (docs/adr/0037)."""

    template_name = "tasks/today.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        day = services.today()
        prefs = agenda.preferences_of(self.request.user)  # type: ignore[arg-type]
        sections = agenda.today_sections(self.home, prefs, day=day)
        if prefs.today_group == "urgency":
            sections = agenda.by_week(sections, day)
        report_services.mark_photo_reports(
            self.home, self.request.user, [row for section in sections for row in section.rows]
        )
        # The empty state says what waits without a date, and offers to finish the first use
        # of a home that has neither room nor task (docs/adr/0103).
        undated = 0
        unset = False
        if not sections:
            undated = services.open_occurrences(self.home, day=day).filter(due_on=None).count()
            unset = (
                not self.home.is_example
                and not Task.objects.filter(home=self.home).exists()
                and not services.rooms_for_forms(self.home).exists()
            )
        return super().get_context_data(
            **self.page(
                sections=sections,
                undated=undated,
                unset=unset,
                prefs=prefs,
                show_person=prefs.today_group != "person",
                today=day,
                restock=agenda.restock_notice(self.home, day=day),
                summary=agenda.today_summary(self.home, day=day),
                side_projects=_side_projects(self.home),
                side_rooms=_side_rooms(self.home, day),
                row_next=navigation.current_path(self.request),
            ),
            **kwargs,
        )


class MyHomeView(LoginRequiredMixin, TemplateView):
    """Today of all the homes of the person together: the choice "All homes" of the selector."""

    template_name = "tasks/my_home.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        homes = current.for_request(self.request).homes
        return super().get_context_data(
            homes=homes,
            digests=agenda.my_home(self.request.user, homes, day=services.today()),  # type: ignore[arg-type]
            today=services.today(),
            **kwargs,
        )


def _uuid_or_none(raw: str) -> UUID | None:
    try:
        return UUID(raw)
    except ValueError:
        return None


def _date_or_none(raw: str) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat(raw)
    except ValueError:
        return None


# The filters of the history, and the name each one has in the address of the list.
HISTORY_FILTERS = ("q", "room", "item", "contractor", "person", "outcome", "after", "before")


def _history(home: Home, request: HttpRequest) -> dict[str, Any]:
    """Everything that was done or skipped, filtered and searched, with its real cost."""
    params = request.GET
    outcome = params.get("outcome", "")
    selection = agenda.HistoryFilter(
        room=_uuid_or_none(params.get("room", "")),
        item=_uuid_or_none(params.get("item", "")),
        contractor=_uuid_or_none(params.get("contractor", "")),
        person=_uuid_or_none(params.get("person", "")),
        query=params.get("q", "").strip()[:200],
        status=outcome if outcome in ("done", "skipped") else "",
        after=_date_or_none(params.get("after", "")),
        before=_date_or_none(params.get("before", "")),
    )
    rows = agenda.history(home, selection)
    page = Paginator(rows, PAGE_SIZE).get_page(params.get("page"))
    page.object_list = costs.attach(page.object_list)
    kept = [(k, v) for k, v in params.items() if k in HISTORY_FILTERS and v]
    members = list(services.members_for_forms(home))
    shown = names.labels(members)
    people = [{"id": m.pk, "label": shown[m.pk]} for m in members]
    return {
        "page": page,
        "selection": selection,
        "cost": agenda.cost_of(rows),
        "rooms": services.rooms_for_forms(home),
        "items": services.items_for_forms(home),
        "contractors": services.contractors_of(home),
        "members": people,
        "query_string": urlencode([("status", "done"), *kept]),
        "filtered": bool(kept),
    }


class HistoryView(HomeTasksMixin, View):
    """The former address of the history: the Done filter of the task list (docs/adr/0017).

    The filters follow, the outcome under its new name (`status` became `outcome`).
    """

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        renamed = {"status": "outcome"}
        query = [("status", "done")] + [
            (renamed.get(k, k), v)
            for k, v in request.GET.items()
            if renamed.get(k, k) in (*HISTORY_FILTERS, "page") and v
        ]
        return redirect(f"{_url('list', home_id=self.home.id)}?{urlencode(query)}")


class PreferencesView(LoginRequiredMixin, FormView[Any]):
    """How the Today screen is laid out, for the person signed in."""

    template_name = "tasks/preferences.html"
    form_class = forms.PreferencesForm

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs = super().get_form_kwargs()
        kwargs["instance"] = agenda.preferences_of(self.request.user)  # type: ignore[arg-type]
        return kwargs

    def _next(self) -> str:
        target = self.request.POST.get("next") or self.request.GET.get("next", "")
        if (
            has_safe_shape(target)
            and url_has_allowed_host_and_scheme(
                target,
                allowed_hosts={self.request.get_host()},
                require_https=self.request.is_secure(),
            )
            and in_application(target)
        ):
            return target
        return reverse("index")

    def _home(self) -> Home | None:
        """The home the person came from, if `next` is a page of one they may open.

        Only for the tabs of its tasks; it reads nothing from the address but the home.
        """
        try:
            match = resolve_url(self._next())
        except Resolver404:
            return None
        home_id = match.kwargs.get("home_id")
        if home_id is None:
            return None
        return open_homes_for_request(self.request).filter(id=home_id).first()

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(next=self._next(), home=self._home(), **kwargs)
        form = context["form"]
        context["sections"] = [form["show_overdue"], form["show_upcoming"], form["show_season"]]
        return context

    def form_valid(self, form: forms.PreferencesForm) -> HttpResponse:
        before = translation.get_language()
        agenda.update_preferences(self.request.user, **form.cleaned_data)
        # The language chosen applies from this answer on: its message, and the page it
        # leads to. Automatic goes back to what the request asks for (docs/adr/0074).
        chosen = form.cleaned_data.get("language") or ""
        translation.activate(chosen or asked_language(self.request) or instance_default())
        self.request.LANGUAGE_CODE = translation.get_language()
        messages.success(self.request, _("Preferences saved."))
        response = redirect(self._next())
        if not chosen:
            # Automatic: the browser decides again, not a language chosen earlier.
            response.delete_cookie(
                settings.LANGUAGE_COOKIE_NAME,
                path=settings.LANGUAGE_COOKIE_PATH,
                samesite=settings.LANGUAGE_COOKIE_SAMESITE,
            )
        else:
            # Kept after signing out: the sign-in page speaks the same language.
            response.set_cookie(
                settings.LANGUAGE_COOKIE_NAME,
                chosen,
                max_age=settings.LANGUAGE_COOKIE_AGE,
                path=settings.LANGUAGE_COOKIE_PATH,
                secure=settings.LANGUAGE_COOKIE_SECURE,
                httponly=settings.LANGUAGE_COOKIE_HTTPONLY,
                samesite=settings.LANGUAGE_COOKIE_SAMESITE,
            )
        if translation.get_language() != before:
            # The pages kept for reading offline are in the former language.
            offline.purge_on_next_page(self.request)
        return response


# ---------- attachments ----------


class AttachmentAddView(HomeTasksMixin, FormView[Any]):
    """Keep photos and files with a task, one of its occurrences (as a proof) or a piece of
    equipment (docs/adr/0034, 0106)."""

    require_write = True
    template_name = "tasks/attachment_form.html"
    form_class = forms.AttachmentForm

    @cached_property
    def target(self) -> tuple[Task | None, Item | None, Occurrence | None]:
        """What the papers are for, from the address: a task, an occurrence of it, or an item."""
        if "item_id" in self.kwargs:
            item = get_object_or_404(services.items_for_forms(self.home), id=self.kwargs["item_id"])
            return None, item, None
        if "task_id" not in self.kwargs:
            return None, None, None  # the home itself
        task = self.get_task()
        occurrence = self.get_occurrence() if "occurrence_id" in self.kwargs else None
        return task, None, occurrence

    def parent(self) -> tuple[str, str]:
        """The page the papers belong to, and its name: where Back and a success lead."""
        task, item, _occurrence = self.target
        if item is not None:
            return _item_url(self.home, item), item.name
        if task is None:
            return reverse("homes:detail", kwargs={"home_id": self.home.id}), self.home.name
        return _url("detail", home_id=self.home.id, task_id=task.id), task.title

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        # Refuse an oversized body before reading any of it (files of a few MB each).
        declared = int(request.META.get("CONTENT_LENGTH") or 0)
        if declared > conf.photo_max_bytes() * 5 + conf.MULTIPART_OVERHEAD:
            return HttpResponse(_("This file is too large."), status=413, content_type="text/plain")
        return super().post(request, *args, **kwargs)

    def get_initial(self) -> dict[str, Any]:
        # A file joined to one time of a task is its proof.
        return {"kind": PaperKind.PROOF} if self.target[2] is not None else {}

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        url, title = self.parent()
        _task, _item, occurrence = self.target
        return super().get_context_data(
            **self.page(
                parent_url=url,
                parent_title=title,
                proof=occurrence is not None,
                max_bytes=conf.photo_max_bytes(),
            ),
            **kwargs,
        )

    def form_valid(self, form: forms.AttachmentForm) -> HttpResponse:
        task, item, occurrence = self.target
        added = 0
        for upload in form.cleaned_data["uploads"]:
            try:
                services.add_attachment(
                    self.request.user,
                    task,
                    upload=upload,
                    occurrence=occurrence,
                    item=item,
                    kind=form.cleaned_data["kind"],
                    home=self.home,
                )
                added += 1
            except ValidationError as exc:
                form.add_error("uploads", f"{upload.name}: {' '.join(exc.messages)}")
        if form.errors:
            if added:
                messages.success(
                    self.request, _("Some files could not be added; the others are saved.")
                )
            return self.form_invalid(form)
        messages.success(self.request, _("Files added."))
        return redirect(navigation.back_url(self.request, self.parent()[0]))


def _item_url(home: Home, item: Item) -> str:
    return reverse("rooms:item-detail", kwargs={"home_id": home.id, "item_id": item.id})


class AttachmentFileView(HomeTasksMixin, View):
    """The file itself, or the thumbnail of an image: only to the members of its home."""

    thumbnail = False
    http_method_names = ["get", "head"]

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        attachment = get_object_or_404(
            services.attachments_of(self.home), id=self.kwargs["attachment_id"]
        )
        return attachment_response(attachment, thumbnail=self.thumbnail)


class AttachmentThumbnailView(AttachmentFileView):
    thumbnail = True


class AttachmentDeleteView(HomeTasksMixin, View):
    require_write = True
    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        attachment: Attachment = get_object_or_404(
            services.attachments_of(self.home), id=self.kwargs["attachment_id"]
        )
        services.delete_attachment(request.user, attachment)
        messages.success(request, _("File deleted."))
        if attachment.task_id is not None:
            default = _url("detail", home_id=self.home.id, task_id=attachment.task_id)
        elif attachment.item is not None:
            default = _item_url(self.home, attachment.item)
        else:
            default = reverse("homes:detail", kwargs={"home_id": self.home.id})
        return redirect(navigation.back_url(request, default))


class TemplateAddView(HomeTasksMixin, FormView[Any]):
    """Add from a template: tick common tasks of the library, they become tasks of the home.

    The library is `tasks/task_templates.yaml` (docs/adr/0049). Opened from the list of
    tasks with `next`, it goes back there after adding, with the tasks added.
    """

    require_write = True
    template_name = "tasks/task_templates.html"

    def get_form_class(self) -> type[Any]:
        from housecairn.tasks.forms.templates import TemplateForm

        return TemplateForm

    def get_initial(self) -> dict[str, Any]:
        """The room of the page it was opened from (`?room=`), when it is one of this home."""
        raw = self.request.GET.get("room", "")
        room = Room.objects.filter(home=self.home, pk=raw).first() if _is_uuid(raw) else None
        return {"room": room} if room else {}

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs = super().get_form_kwargs()
        kwargs["home"] = self.home
        return kwargs

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        from housecairn.tasks import task_templates

        found = task_templates.library()
        groups = [(equipment, found.of_equipment(equipment.id)) for equipment in found.equipment]
        return super().get_context_data(**self.page(groups=groups), **kwargs)

    def form_valid(self, form: Any) -> HttpResponse:
        from housecairn.tasks import task_templates

        try:
            tasks = task_templates.add_templates(
                self.request.user,
                self.home,
                form.cleaned_data["templates"],
                room=form.cleaned_data["room"],
                due_on=form.cleaned_data["due_on"],
            )
        except ValidationError as exc:
            _errors(form, exc)
            return self.form_invalid(form)
        messages.success(
            self.request,
            _("Tasks added: %(titles)s.") % {"titles": ", ".join(t.title for t in tasks)},
        )
        return redirect(navigation.back_url(self.request, _url("list", home_id=self.home.id)))
