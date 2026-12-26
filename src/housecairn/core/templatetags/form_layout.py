"""The fields of a form, the main ones in the card and the others folded (design guide, Forms).

`{% form_fields form folded="phone,email" legend="More details" %}` draws the hidden fields,
then every field that is not folded, then one fold with the others. The fold opens when a
folded field is refused or, on an edit form, holds something other than what a new record would
hold (its default): a value the person chose is never hidden from them, and a default is not a
choice. Without `folded` it draws every field, as `form.as_p` does.
"""

from typing import Any

from django import template

register = template.Library()


_EMPTY: tuple[Any, ...] = (None, "", [], (), False)


def _default(form: Any, field: Any) -> Any:
    """What a new record holds in this field: the default of the model field, else the form's."""
    model = getattr(getattr(form, "_meta", None), "model", None)
    if model is not None:
        try:
            model_field = model._meta.get_field(field.name)
        except Exception:  # a form field that is not a column
            model_field = None
        if model_field is not None and model_field.has_default():
            return model_field.get_default()
    return field.field.initial


def _filled(form: Any, field: Any) -> bool:
    """True when the field holds something other than what a new record holds."""
    value, default = field.value(), _default(form, field)
    if value in _EMPTY and default in _EMPTY:
        return False
    return str(value) != str(default)


@register.inclusion_tag("components/form_fields.html", takes_context=True)
def form_fields(context: Any, form: Any, folded: str = "", legend: str = "") -> dict[str, Any]:
    names = {name.strip() for name in folded.split(",") if name.strip()}
    visible = list(form.visible_fields())
    secondary = [field for field in visible if field.name in names]
    primary = [field for field in visible if field.name not in names]
    editing = getattr(getattr(form, "instance", None), "pk", None) is not None
    is_open = any(field.errors or (editing and _filled(form, field)) for field in secondary)
    return {
        "form": form,
        "hidden": form.hidden_fields(),
        "primary": primary,
        "secondary": secondary,
        "legend": legend,
        "is_open": is_open,
        "autosave": context.get("autosave"),
    }
