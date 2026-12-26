"""What each logbook is for, and the blocks it holds (docs/adr/0112).

One generator, one PDF, several uses. A use chooses its blocks and their order; what is
personal is left out of every use unless the person ticks the box (`content.Options`).
"""

from django.db import models
from django.utils.translation import gettext_lazy as _


class Usage(models.TextChoices):
    SALE = "sale", _("Sale")
    INSURANCE = "insurance", _("Insurance")
    RENTAL = "rental", _("Tenant")
    YEAR = "year", _("Year in review")
    EMERGENCY = "emergency", _("Emergency sheet")
    CLAIM = "claim", _("Claim file")


class Block(models.TextChoices):
    """The blocks a logbook may hold, in the words of their heading."""

    CLAIM = "claim", _("Declaring the damage")
    SCOPE = "scope", _("Concerned")
    SUMMARY = "summary", _("The year")
    DESCRIPTION = "description", _("The home")
    EMERGENCY = "emergency", _("In an emergency")
    CONTACTS = "contacts", _("Contractors")
    DIAGNOSTICS = "diagnostics", _("Diagnostics")
    WORKS = "works", _("Works received")
    EQUIPMENT = "equipment", _("Equipment")
    HISTORY = "history", _("Upkeep done")
    PAPERS = "papers", _("Papers")
    PHOTOS = "photos", _("Photos")


B = Block
# The blocks of each use, in their order. A block with nothing in it is left out.
BLOCKS: dict[str, tuple[Block, ...]] = {
    Usage.SALE: (B.DESCRIPTION, B.DIAGNOSTICS, B.WORKS, B.EQUIPMENT, B.HISTORY, B.PAPERS),
    Usage.INSURANCE: (B.DESCRIPTION, B.EQUIPMENT, B.PAPERS, B.PHOTOS),
    Usage.RENTAL: (B.DESCRIPTION, B.EMERGENCY, B.CONTACTS, B.DIAGNOSTICS, B.EQUIPMENT, B.PAPERS),
    Usage.YEAR: (B.SUMMARY, B.HISTORY, B.WORKS, B.DIAGNOSTICS),
    Usage.EMERGENCY: (B.EMERGENCY, B.CONTACTS, B.DESCRIPTION),
    Usage.CLAIM: (B.CLAIM, B.SCOPE, B.EQUIPMENT, B.PHOTOS, B.PAPERS, B.HISTORY),
}

# The uses that read like the logbook of the home, and so say what it is not in France.
NOT_THE_CIL = frozenset({Usage.SALE, Usage.INSURANCE, Usage.RENTAL, Usage.YEAR})


class Damage(models.TextChoices):
    """What happened, for a claim file: it sets the deadline written at its top."""

    WATER = "water", _("Water damage")
    FIRE = "fire", _("Fire or explosion")
    THEFT = "theft", _("Theft or break-in")
    DISASTER = "disaster", _("Natural disaster")
    OTHER = "other", _("Other damage")


# The deadline to declare each damage to the insurer in France, as Service-Public states it
# (read on 2026-12-26; docs/adr/0112 has the pages). The contract may give longer, never less.
DEADLINES: dict[str, object] = {
    Damage.WATER: _(
        "In France, declare it to your insurer within 5 working days of finding it, "
        "or the longer time of your contract."
    ),
    Damage.FIRE: _(
        "In France, declare it to your insurer within 5 working days, "
        "or the longer time of your contract."
    ),
    Damage.THEFT: _(
        "In France, declare it to your insurer within 2 working days of finding it, "
        "and file a complaint."
    ),
    Damage.DISASTER: _(
        "In France, declare it to your insurer within 30 days of the decree in the Journal "
        "officiel."
    ),
    Damage.OTHER: _("Declare it to your insurer within the time of your contract."),
}
