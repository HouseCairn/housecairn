"""The choices of one logbook (docs/adr/0112)."""

from typing import Any

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from housecairn.logbook.usages import Damage, Usage

FIRST_YEAR = 1900


class LogbookForm(forms.Form):
    """What the PDF is for, and whether it says what is personal: by default it does not."""

    usage = forms.ChoiceField(choices=Usage.choices, widget=forms.HiddenInput)
    year = forms.TypedChoiceField(label=_("Year"), coerce=int, required=False)
    damage = forms.ChoiceField(
        label=_("What happened"), choices=Damage.choices, initial=Damage.WATER, required=False
    )
    room = forms.UUIDField(required=False, widget=forms.HiddenInput)
    item = forms.UUIDField(required=False, widget=forms.HiddenInput)
    personal = forms.BooleanField(
        label=_("Include names, contacts, amounts, notes and photos"),
        required=False,
        initial=False,
    )

    def __init__(self, *args: Any, first_year: int | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        this_year = timezone.localdate().year
        # From the first year the home has something to say about, to this one.
        first = min(max(first_year or this_year, FIRST_YEAR), this_year)
        years = range(this_year, first - 1, -1)
        field = self.fields["year"]
        assert isinstance(field, forms.TypedChoiceField)  # noqa: S101 - narrows the type
        field.choices = [(year, str(year)) for year in years]
        field.initial = this_year

    def clean(self) -> dict[str, Any]:
        super().clean()
        data = self.cleaned_data
        usage = data.get("usage")
        if usage == Usage.YEAR and not data.get("year"):
            self.add_error("year", _("Choose a year."))
        if usage != Usage.YEAR:
            data["year"] = None
        if usage != Usage.CLAIM:
            data["room"] = data["item"] = None
            data["damage"] = Damage.OTHER
        elif not data.get("damage"):
            data["damage"] = Damage.WATER
        return data
