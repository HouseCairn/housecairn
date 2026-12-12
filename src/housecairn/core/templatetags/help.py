"""Help on demand (design/patterns.md, Words, rule 3)."""

from django import template

register = template.Library()


@register.simple_tag
def lines(*parts: object) -> str:
    """The parts joined one per line, the empty ones left out.

    `components/how_counted.html` shows one paragraph per line, so that each sentence of an
    explanation stays a short string of its own in the catalogs:
    `{% translate "One rule." as a %}{% translate "Another." as b %}{% lines a b as text %}`.
    """
    return "\n".join(str(part) for part in parts if part)
