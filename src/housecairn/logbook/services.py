"""Making a logbook, for the web and the API alike (docs/adr/0112)."""

from typing import Any

from django.utils import timezone

from housecairn.audit import services as audit
from housecairn.homes.models import Home
from housecairn.logbook import content, pdf


def make(actor: Any, home: Home, options: content.Options) -> bytes:
    """The PDF of the logbook of `home`, recorded in its activity log.

    The caller has checked that `actor` may read the home, and that the room or the item of a
    claim belongs to it.
    """
    document = pdf.render(content.build(home, options, timezone.localdate()))
    audit.record(
        "home.logbook",
        actor=actor,
        home_id=home.id,
        kind=options.usage,
        setting="personal" if options.personal else "masked",
    )
    return document
