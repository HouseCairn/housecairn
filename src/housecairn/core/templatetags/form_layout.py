"""The fields of a form, the main ones in the card and the others folded (design guide, Forms).

`{% form_fields form folded="phone,email" legend="More details" %}` draws the hidden fields,
then every field that is not folded, then one fold with the others. The fold opens when a
folded field is refused or, on an edit form, already filled in: a value is never hidden from
the person who edits it. Without `folded` it draws every field, as `form.as_p` does.
"""

from typing import Any

from django import template

register = template.Library()


def _filled(field: Any) -> bool:
    value = field.value()
    return value not in (None, "", [], (), False)


@register.inclusion_tag("components/form_fields.html", takes_context=True)
def form_fields(context: Any, form: Any, folded: str = "", legend: str = "") -> dict[str, Any]:
    names = {name.strip() for name in folded.split(",") if name.strip()}
    visible = list(form.visible_fields())
    secondary = [field for field in visible if field.name in names]
    primary = [field for field in visible if field.name not in names]
    editing = getattr(getattr(form, "instance", None), "pk", None) is not None
    is_open = any(field.errors or (editing and _filled(field)) for field in secondary)
    return {
        "form": form,
        "hidden": form.hidden_fields(),
        "primary": primary,
        "secondary": secondary,
        "legend": legend,
        "is_open": is_open,
        "autosave": context.get("autosave"),
    }
