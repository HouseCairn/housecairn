"""The two limits of a session, read from the environment by the settings (docs/adr/0095).

Kept apart from `accounts.sessions`, which needs Django loaded: the settings import this
module before anything else is ready.
"""

import logging
import os

logger = logging.getLogger("housecairn.accounts")

DAY = 24 * 3600
# Signed out after a week without a request, and a month after the sign-in in any case.
IDLE_DAYS_DEFAULT = 7
MAX_DAYS_DEFAULT = 30
# Bounds of both variables: a whole number of days from 1 to a year.
DAYS_MINIMUM = 1
DAYS_MAXIMUM = 365


def days_variable(name: str, default: int, environ: dict[str, str] | None = None) -> int:
    """A number of days from the environment; an empty or invalid value keeps `default`.

    An invalid value is written to the log at start-up: the instance still starts, with the
    default, which is the value this record justifies.
    """
    raw = (os.environ if environ is None else environ).get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        value = 0
    if DAYS_MINIMUM <= value <= DAYS_MAXIMUM:
        return value
    logger.warning(
        "%s is not valid: expected a whole number of days from %d to %d; %d is used.",
        name,
        DAYS_MINIMUM,
        DAYS_MAXIMUM,
        default,
    )
    return default


def cookie_age(idle_days: int, max_days: int) -> int:
    """Seconds a session lives without a request: the idle limit, never above the absolute."""
    return min(idle_days, max_days) * DAY
