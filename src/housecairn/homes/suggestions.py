"""Tasks the sheet of the home suggests, from what it says the home has (docs/adr/0109).

A suggestion is a piece of equipment of the library (`tasks/task_templates.yaml`) with the
reason the sheet gives for it. It is offered while the home does not have the equipment yet
(`onboarding.is_added`) and made by the same function as the first use
(`onboarding.add_equipment`): the item in its room and its dated tasks. Nothing is asked: the
suggestions come from the answers already on the sheet, and an empty sheet suggests nothing.
"""

from dataclasses import dataclass
from typing import Any

from django.utils.translation import gettext_lazy as _

from housecairn.homes import onboarding
from housecairn.homes.models import Dwelling, Heating, Home, HotWater, Sewage
from housecairn.tasks import task_templates


@dataclass(frozen=True)
class Suggestion:
    equipment_id: str
    name: str
    reason: str
    tasks: int


# (field, value) of the sheet -> the equipment of the library it implies, with the reason said.
# Only what the answer implies: a house has gutters, a pellet stove needs its upkeep. A garden
# or a heating by electricity implies nothing sure, so it suggests nothing.
RULES: tuple[tuple[str, Any, str, Any], ...] = (
    ("dwelling", Dwelling.HOUSE, "gutters", _("You live in a house")),
    ("heating", Heating.GAS, "boiler", _("Your heating runs on gas")),
    ("heating", Heating.OIL, "boiler", _("Your heating runs on oil")),
    ("heating", Heating.WOOD, "fireplace", _("You heat with wood")),
    ("heating", Heating.PELLETS, "pellet-stove", _("You heat with pellets")),
    ("heating", Heating.HEAT_PUMP, "heat-pump", _("You heat with a heat pump")),
    ("hot_water", HotWater.ELECTRIC, "water-heater", _("You have an electric hot water tank")),
    ("hot_water", HotWater.GAS, "water-heater", _("Your hot water runs on gas")),
    (
        "hot_water",
        HotWater.HEAT_PUMP,
        "heat-pump-water",
        _("Your hot water comes from a heat pump"),
    ),
    ("sewage", Sewage.SEPTIC, "septic-tank", _("You have a septic tank")),
    ("sewage", Sewage.MICROSTATION, "microstation", _("You have a micro-station")),
    ("has_pool", True, "pool", _("You have a swimming pool")),
)


def for_home(home: Home) -> list[Suggestion]:
    """The suggestions the sheet makes for `home` that it has not followed yet."""
    library = task_templates.library()
    known = {e.id: e for e in library.equipment}
    found: dict[str, Suggestion] = {}
    for field, value, equipment_id, reason in RULES:
        if getattr(home, field) != value or equipment_id in found or equipment_id not in known:
            continue
        if onboarding.is_added(home, equipment_id):
            continue
        found[equipment_id] = Suggestion(
            equipment_id=equipment_id,
            name=known[equipment_id].name.get(),
            reason=str(reason),
            tasks=len(library.of_equipment(equipment_id)),
        )
    return list(found.values())


def ids_for(home: Home) -> list[str]:
    return [s.equipment_id for s in for_home(home)]
