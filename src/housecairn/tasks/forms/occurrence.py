"""Forms of an occurrence: completion, postponement, attachments."""

from collections.abc import Iterable
from decimal import Decimal
from typing import Any
from uuid import UUID

from django import forms
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from housecairn.core.forms import LabelAboveMixin, MoneyField, QuantityField
from housecairn.tasks import costs, files
from housecairn.tasks.forms.fields import (
    _DATE,
    MultipleFileField,
    MultipleFileInput,
)
from housecairn.tasks.models import USAGE_MAX, MaterialDraw, Occurrence, PaperKind, UsageUnit


class CompletionForm(LabelAboveMixin, forms.ModelForm[Occurrence]):
    """The details of a task that is done: when, what it cost, a note."""

    actual_cost = MoneyField(label=_("Actual cost"), required=False)

    class Meta:
        model = Occurrence
        fields = ["completed_on", "actual_cost", "completion_note"]
        widgets = {
            "completed_on": _DATE,
            "completion_note": forms.Textarea(attrs={"rows": 3}),
        }
        labels = {"completion_note": _("Note")}

    USED_PREFIX = "used_"
    READING = "reading"

    def __init__(
        self,
        *args: Any,
        draws: Iterable[MaterialDraw] = (),
        unit: str = "",
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        if unit:
            # A task by use (docs/adr/0113): the counter when it was done starts the next time.
            self.fields[self.READING] = reading_field(unit, required=False)
        draws = list(draws)
        # With nothing typed, the plan kept at the closing counts (docs/adr/0091): what is
        # typed here replaces it; an empty field and 0 are not the same.
        planned = costs.planned_of(self.instance).known
        if draws:
            # The stock used is in the real cost already (docs/adr/0090): what is typed here
            # is the rest, added to it, so that it is not typed twice.
            self.fields["actual_cost"].label = gettext(
                "Other costs (labour, purchases outside the stock)"
            )
            self.fields["actual_cost"].help_text = (
                gettext("Empty: the estimate counts as paid. Don't include stock.")
                if planned
                else gettext("Added to the stock used, shown above: do not type the stock again.")
            )
        elif planned:
            self.fields["actual_cost"].help_text = gettext(
                "Empty: the estimate counts as paid. 0 means free."
            )
        # One field per stock item the closing took: the quantity really used.
        for draw in draws:
            name = f"{self.USED_PREFIX}{draw.article_id}"
            label = gettext("Used: %(name)s") % {"name": draw.article.name}
            if draw.article.unit_label:
                label = f"{label} ({draw.article.unit_label})"
            self.fields[name] = QuantityField(
                label=label,
                min_value=Decimal("0"),
                initial=draw.wanted,
                required=False,
                help_text=gettext("Taken from the stock when the task was marked done.")
                if not self.used_fields()
                else "",
            )

    def used_fields(self) -> list[str]:
        return [name for name in self.fields if name.startswith(self.USED_PREFIX)]

    def used(self) -> dict[UUID, Decimal]:
        """The quantities entered for the stock items, by article; an empty field is left alone."""
        found = {}
        for name in self.used_fields():
            value = self.cleaned_data.get(name)
            if value is not None:
                found[UUID(name.removeprefix(self.USED_PREFIX))] = value
        return found

    def completion(self) -> dict[str, Any]:
        """The details of the occurrence itself, without the stock items and the counter."""
        skipped = {*self.used_fields(), self.READING}
        return {k: v for k, v in self.cleaned_data.items() if k not in skipped}

    def reading(self) -> Decimal | None:
        """The counter typed for a task by use; None when there is none."""
        value: Decimal | None = self.cleaned_data.get(self.READING)
        return value


def reading_field(unit: str, *, required: bool = True) -> forms.DecimalField:
    """The value of a counter, in the unit of the task (docs/adr/0113)."""
    label = UsageUnit(unit).label if unit in UsageUnit.values else ""
    return forms.DecimalField(
        label=gettext("Counter (%(unit)s)") % {"unit": label} if label else gettext("Counter"),
        required=required,
        min_value=Decimal(0),
        max_value=USAGE_MAX,
        max_digits=12,
        decimal_places=2,
        localize=True,
        widget=forms.TextInput(attrs={"inputmode": "decimal", "autocomplete": "off"}),
        help_text=gettext("The value the counter shows now."),
    )


class ReadingForm(LabelAboveMixin, forms.Form):
    """A reading of the counter of a task by use, on its page (docs/adr/0113)."""

    def __init__(self, *args: Any, unit: str, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["value"] = reading_field(unit)


class PostponeForm(LabelAboveMixin, forms.Form):
    due_on = forms.DateField(label=_("New date"), widget=_DATE)


class AppointmentForm(LabelAboveMixin, forms.Form):
    """The day the contractor comes; empty takes the appointment back (docs/adr/0110)."""

    appointment_on = forms.DateField(label=_("Appointment on"), widget=_DATE, required=False)


class AttachmentForm(LabelAboveMixin, forms.Form):
    uploads = MultipleFileField(
        label=_("Photos and files"),
        widget=MultipleFileInput(attrs={"accept": files.ACCEPT_ATTRIBUTE}),
    )
    kind = forms.ChoiceField(
        label=_("Type"),
        required=False,
        choices=[("", _("Not specified")), *PaperKind.choices],
    )

    def clean(self) -> dict[str, Any]:
        data: dict[str, Any] = super().clean() or {}
        if not data.get("uploads") and "uploads" not in self.errors:
            self.add_error("uploads", _("Choose at least one file."))
        return data
