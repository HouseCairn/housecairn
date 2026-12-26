"""The page that makes a logbook, and the PDF it returns (docs/adr/0108)."""

import uuid
from typing import Any

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.generic import TemplateView

from housecairn.audit import services as audit
from housecairn.logbook import content, pdf
from housecairn.logbook.forms import LogbookForm
from housecairn.logbook.usages import Usage
from housecairn.rooms import services as rooms
from housecairn.rooms.models import Item, Room
from housecairn.rooms.views import HomeRoomsMixin

# The uses, in the order of the page.
ORDER = (Usage.SALE, Usage.INSURANCE, Usage.RENTAL, Usage.YEAR, Usage.EMERGENCY, Usage.CLAIM)


def pdf_response(data: bytes, usage: str) -> HttpResponse:
    response = HttpResponse(data, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="housecairn-{usage}.pdf"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


def _uuid(value: object) -> uuid.UUID | None:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value)) if value else None
    except ValueError:
        raise Http404 from None


class LogbookView(HomeRoomsMixin, TemplateView):
    """`/h/<home id>/logbook/`: the uses, then the form of one, then the PDF.

    Every member of the home makes one, a view-only member included: it holds only what they
    can read. The example home of the guide has none, as it has no export (docs/adr/0084).
    """

    template_name = "logbook/logbook.html"
    # Making the PDF reads the home; an archived home still makes one (docs/adr/0089).
    archived_home_writes = True

    def get_home(self, *, allow_locked: bool = False) -> Any:
        home = super().get_home(allow_locked=allow_locked)
        if home.is_example:
            raise Http404
        return home

    def target(self, room_id: object, item_id: object) -> tuple[Room | None, Item | None]:
        """The room or item of a claim, read in this home only: another home's is a 404."""
        item_key, room_key = _uuid(item_id), _uuid(room_id)
        if item_key is not None:
            return None, get_object_or_404(rooms.items_of(self.home), id=item_key)
        if room_key is not None:
            return get_object_or_404(rooms.rooms_of(self.home), id=room_key), None
        return None, None

    def form(self, data: Any = None, initial: Any = None) -> LogbookForm:
        return LogbookForm(data, initial=initial, first_year=content.first_year(self.home))

    def context(self, usage: str, form: LogbookForm | None, room: Any, item: Any) -> Any:
        return self.page(
            usages=[(u, Usage(u).label) for u in ORDER],
            usage=usage,
            usage_label=Usage(usage).label if usage else "",
            form=form,
            room=room,
            item=item,
        )

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        usage = request.GET.get("usage", "")
        if usage not in Usage.values:
            return self.render_to_response(self.context("", None, None, None))
        room = item = None
        if usage == Usage.CLAIM:
            room, item = self.target(request.GET.get("room"), request.GET.get("item"))
        form = self.form(
            initial={
                "usage": usage,
                "room": room.id if room else None,
                "item": item.id if item else None,
            }
        )
        return self.render_to_response(self.context(usage, form, room, item))

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        form = self.form(request.POST)
        if not form.is_valid():
            usage = request.POST.get("usage", "")
            if usage not in Usage.values:
                return self.render_to_response(self.context("", None, None, None), status=400)
            return self.render_to_response(self.context(usage, form, None, None), status=400)
        data = form.cleaned_data
        room, item = self.target(data.get("room"), data.get("item"))
        options = content.Options(
            usage=data["usage"],
            personal=data["personal"],
            year=data.get("year"),
            room=room,
            item=item,
            damage=data.get("damage") or "",
        )
        document = pdf.render(content.build(self.home, options, timezone.localdate()))
        audit.record(
            "home.logbook",
            actor=request.user,
            home_id=self.home.id,
            kind=options.usage,
            setting="personal" if options.personal else "masked",
        )
        return pdf_response(document, options.usage)
