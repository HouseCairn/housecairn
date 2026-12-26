"""Forms of the home and household screens. Validation only; rules live in `services`."""

from typing import Any

from django import forms
from django.contrib.auth import password_validation
from django.utils.translation import gettext_lazy as _

from housecairn.core.forms import LabelAboveMixin
from housecairn.homes.models import DETAIL_FIELDS, DiagnosticKind, Hemisphere, Home, Role
from housecairn.homes.sso import Provider


class HomeForm(LabelAboveMixin, forms.ModelForm[Home]):
    class Meta:
        model = Home
        fields = ["name", "currency", "hemisphere"]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["hemisphere"].required = False
        # The help of the model describes the API; on screen, a few words (design/patterns.md).
        self.fields["currency"].help_text = ""
        self.fields["hemisphere"].help_text = _("Sets when seasons start.")

    def clean_hemisphere(self) -> str:
        """Left out, the hemisphere is the default one (a form posted by an older client)."""
        return str(
            self.cleaned_data.get("hemisphere") or self.instance.hemisphere or Hemisphere.NORTH
        )


_DATE = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class DetailsForm(LabelAboveMixin, forms.ModelForm[Home]):
    """The sheet of the home: what it is, what it heats with, where to cut the water.

    Everything is optional; the screen folds what is rarely filled in (docs/adr/0109).
    """

    class Meta:
        model = Home
        fields = list(DETAIL_FIELDS)
        widgets = {"emergency_notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for name in ("built_year", "floor_area"):
            self.fields[name].widget.attrs["inputmode"] = "numeric"
        self.fields["emergency_notes"].help_text = _("A neighbour or a sitter reads this first.")


class DiagnosticForm(LabelAboveMixin, forms.Form):
    """A property diagnostic: its type, its date, what it found, and a reminder."""

    kind = forms.ChoiceField(label=_("Type"), choices=DiagnosticKind.choices)
    title = forms.CharField(label=_("Name"), max_length=120, required=False)
    done_on = forms.DateField(label=_("Made on"), widget=_DATE)
    result = forms.CharField(label=_("Result"), max_length=60, required=False)
    remind = forms.BooleanField(label=_("Remind me before it runs out"), required=False)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["title"].help_text = _("For Other only.")
        self.fields["result"].help_text = _("A class from A to G for a DPE, or a few words.")


class NewHomeForm(HomeForm):
    """A new home, and the equipment it has: each checked adds its usual tasks (docs/adr/0049)."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        from housecairn.tasks.forms.templates import equipment_field

        super().__init__(*args, **kwargs)
        self.fields["equipment"] = equipment_field()


class StartForm(HomeForm):
    """Step 1 of the first use (docs/adr/0103): the name, with currency and seasons deduced.

    `home_id` is drawn when the page opens: a second send of the same page finds the home the
    first one made instead of making another.
    """

    home_id = forms.UUIDField(widget=forms.HiddenInput)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["name"].label = _("Name of the home")
        self.fields["name"].widget.attrs.update(
            {"placeholder": _("House, flat…"), "autocomplete": "off"}
        )


class RoomsForm(LabelAboveMixin, forms.Form):
    """Step 2 of the first use: the rooms, ticked in one go."""

    kinds = forms.MultipleChoiceField(
        label=_("Rooms"), widget=forms.CheckboxSelectMultiple, required=False
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        from housecairn.homes.onboarding import MAX_BEDROOMS, ROOM_KINDS
        from housecairn.rooms.models import RoomKind

        super().__init__(*args, **kwargs)
        field = self.fields["kinds"]
        assert isinstance(field, forms.ChoiceField)  # noqa: S101 - narrows the type
        field.choices = [(kind, RoomKind(kind).label) for kind in ROOM_KINDS]
        self.fields["bedrooms"] = forms.IntegerField(
            label=_("Bedrooms"), min_value=0, max_value=MAX_BEDROOMS, required=False
        )


class EquipmentForm(LabelAboveMixin, forms.Form):
    """Step 3 of the first use: the equipment of the home, each with its upkeep."""

    equipment = forms.MultipleChoiceField(
        label=_("Equipment"), widget=forms.CheckboxSelectMultiple, required=False
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        from housecairn.tasks import task_templates

        super().__init__(*args, **kwargs)
        field = self.fields["equipment"]
        assert isinstance(field, forms.ChoiceField)  # noqa: S101 - narrows the type
        field.choices = [(e.id, e.name.get()) for e in task_templates.library().equipment]


class InviteForm(LabelAboveMixin, forms.Form):
    email = forms.EmailField(label=_("Email address"), max_length=254)
    role = forms.ChoiceField(label=_("Role"), choices=Role.choices, initial=Role.MEMBER)


class RoleForm(LabelAboveMixin, forms.Form):
    role = forms.ChoiceField(label=_("Role"), choices=Role.choices)


class ProviderForm(LabelAboveMixin, forms.Form):
    provider = forms.ChoiceField(label=_("Sign-in required to open this home"), required=False)

    def __init__(self, *args: Any, providers: list[Provider], **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        choices: list[tuple[str, str]] = [("", str(_("No requirement")))]
        choices += [(p.id, p.name) for p in providers]
        field = self.fields["provider"]
        assert isinstance(field, forms.ChoiceField)  # noqa: S101 - narrows the type
        field.choices = choices


class SecondFactorForm(LabelAboveMixin, forms.Form):
    required = forms.BooleanField(
        label=_("Require a second factor to open this home"), required=False
    )


class InvitationSignupForm(LabelAboveMixin, forms.Form):
    """Password of the account created by accepting an invitation."""

    # Shown, not editable: the account takes the invited address.
    email = forms.EmailField(
        label=_("Email address"),
        disabled=True,
        required=False,
        widget=forms.EmailInput(attrs={"autocomplete": "username"}),
    )
    password1 = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label=_("Password (again)"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, *args: Any, email: str, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["email"].initial = email

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        first, second = data.get("password1"), data.get("password2")
        if first and second and first != second:
            raise forms.ValidationError(_("The two passwords differ."))
        if first:
            # The account does not exist yet: the invited address is all there is to compare.
            from housecairn.accounts.models import User

            candidate = User(email=self.fields["email"].initial or "")
            password_validation.validate_password(first, user=candidate)
        return data


class DeleteHomeForm(LabelAboveMixin, forms.Form):
    confirmation = forms.CharField(
        label=_("Type the name of the home to confirm"), max_length=120, strip=True
    )


class ImportForm(LabelAboveMixin, forms.Form):
    """CSV tables to import into a home, one optional file per table (docs/adr/0048).

    The confirmation sends back only `preview`, the signed token of the text the preview
    checked and kept on the server (`csv_import.keep_preview`), never the text itself.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        from housecairn.homes import csv_import

        super().__init__(*args, **kwargs)
        for name, entity in csv_import.entities().items():
            self.fields[name] = forms.FileField(
                label=entity.label,
                required=False,
                widget=forms.ClearableFileInput(attrs={"accept": ".csv,text/csv"}),
            )
        self.fields["preview"] = forms.CharField(
            required=False, max_length=500, widget=forms.HiddenInput
        )

    def texts(self) -> dict[str, str]:
        """The text of each table uploaded."""
        from housecairn.homes import csv_import

        uploads = {
            name: self.cleaned_data[name]
            for name in csv_import.entities()
            if self.cleaned_data.get(name)
        }
        return csv_import.texts_from_uploads(uploads) if uploads else {}


class RestoreForm(LabelAboveMixin, forms.Form):
    """The archive of a home, made by Export all data (docs/adr/0048)."""

    RESTORE = "restore"
    COPY = "copy"

    archive = forms.FileField(
        label=_("Archive of a home"),
        help_text=_("The zip file that Export all data gave, as it is."),
    )
    mode = forms.ChoiceField(
        label=_("How"),
        choices=[(RESTORE, _("Restore")), (COPY, _("Restore as a copy"))],
        initial=RESTORE,
        widget=forms.RadioSelect,
        required=False,
    )
    name = forms.CharField(
        label=_("Name of the copy"),
        help_text=_('Left empty: the name of the home followed by "(copy)".'),
        max_length=Home._meta.get_field("name").max_length or 120,
        required=False,
    )

    def clean_mode(self) -> str:
        """Left out, as by a form of before: the restore it always was."""
        return str(self.cleaned_data.get("mode") or self.RESTORE)
