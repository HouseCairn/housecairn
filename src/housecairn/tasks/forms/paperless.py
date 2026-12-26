"""The form of the connection to Paperless-ngx (docs/adr/0114)."""

from typing import Any

from django import forms
from django.utils.translation import gettext_lazy as _

from housecairn.core.forms import LabelAboveMixin
from housecairn.tasks.models import PaperlessConnection


class PaperlessForm(LabelAboveMixin, forms.ModelForm[PaperlessConnection]):
    class Meta:
        model = PaperlessConnection
        fields = ["enabled", "url"]
        labels = {
            "enabled": _("Receive documents from Paperless-ngx"),
            "url": _("Address of Paperless-ngx"),
        }
        help_texts = {"url": _("The papers link to it.")}
        widgets = {
            "url": forms.URLInput(attrs={"placeholder": "https://paperless.example.com"}),
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["url"].required = False
