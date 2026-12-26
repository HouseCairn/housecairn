"""Web pages of Paperless-ngx: its setting, and taking a document's paper away (ADR 0114)."""

from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import FormView

from housecairn.core import navigation
from housecairn.homes import services as home_services
from housecairn.rooms.views import HomeRoomsMixin
from housecairn.tasks import paperless
from housecairn.tasks.forms.paperless import PaperlessForm
from housecairn.tasks.models import PaperlessDocument


class PaperlessSettingsView(HomeRoomsMixin, FormView[PaperlessForm]):
    """Whether the home receives documents from Paperless-ngx: changed by a manager."""

    template_name = "tasks/paperless.html"
    form_class = PaperlessForm

    @property
    def may_change(self) -> bool:
        return self.home.archived_at is None and home_services.is_owner(
            self.request.user, self.home
        )

    def get_form_kwargs(self) -> dict[str, Any]:
        return {**super().get_form_kwargs(), "instance": paperless.connection_of(self.home)}

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        connection = paperless.connection_of(self.home)
        webhook = self.request.build_absolute_uri(
            reverse("api-v1:home-paperless-webhook", kwargs={"home_id": self.home.id})
        )
        return super().get_context_data(
            **self.page(
                connection=connection,
                on=bool(connection and connection.enabled),
                may_change=self.may_change,
                webhook=webhook,
                example_target=self.request.build_absolute_uri(
                    reverse("homes:detail", kwargs={"home_id": self.home.id})
                ),
            ),
            **kwargs,
        )

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not self.may_change:
            raise PermissionDenied
        return super().post(request, *args, **kwargs)

    def form_valid(self, form: PaperlessForm) -> HttpResponse:
        try:
            paperless.set_connection(
                self.request.user,
                self.home,
                enabled=form.cleaned_data["enabled"],
                url=form.cleaned_data["url"] or "",
            )
        except ValidationError as exc:
            form.add_error(None, exc)
            return self.form_invalid(form)
        messages.success(self.request, _("Paperless-ngx settings saved."))
        return redirect(reverse("tasks:paperless", kwargs={"home_id": self.home.id}))


class PaperlessDocumentDeleteView(HomeRoomsMixin, View):
    """Take the paper of a document away; the document stays in Paperless-ngx."""

    require_write = True
    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        paper: PaperlessDocument = get_object_or_404(
            paperless.documents_of(self.home), id=self.kwargs["document_id"]
        )
        paperless.delete_document(request.user, paper)
        messages.success(request, _("Paper taken away. The document stays in Paperless-ngx."))
        if paper.item is not None:
            default = reverse(
                "rooms:item-detail", kwargs={"home_id": self.home.id, "item_id": paper.item_id}
            )
        else:
            default = reverse("homes:detail", kwargs={"home_id": self.home.id})
        return redirect(navigation.back_url(request, default))
