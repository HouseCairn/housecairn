"""Names of the cookies of the application: `__Host-` when a browser keeps it (docs/adr/0099).

A browser keeps a cookie whose name starts with `__Host-` only when it is `Secure`, has
`Path=/` and no `Domain`, and is set from a secure origin. Such a cookie cannot be
set nor overwritten by another host of the domain, nor by a page served over plain HTTP.

HouseCairn never sets a `Domain`. The path is `/` only when the application is served at the
root: `HOUSECAIRN_URL_PREFIX` limits every cookie to its prefix, and a prefix given by a
header (`HOUSECAIRN_URL_PREFIX_HEADER`) does the same for each request. So a cookie takes
the prefix when both are empty and it is `Secure`; otherwise it keeps its plain name, which
a browser keeps. The names are fixed at start-up, from the settings, so that a request
without the header and one with it read the same cookie.

This module imports nothing of Django: `settings.py` calls it.
"""

from __future__ import annotations

HOST_PREFIX = "__Host-"

# The names before this decision: a browser that still holds one is read once more, where
# losing it would do more than sign the person in again (`accounts.services.note_sign_in`).
SESSION = "sessionid"
CSRF = "csrftoken"
LANGUAGE = "django_language"
DEVICE = "housecairn_device"
MESSAGES = "messages"


def at_root(url_prefix: str, prefix_header: str) -> bool:
    """True when every cookie of the application has `Path=/`: no prefix, fixed or by header."""
    return not url_prefix and not prefix_header


def name(base: str, *, secure: bool, url_prefix: str, prefix_header: str) -> str:
    """`base` with the `__Host-` prefix when a browser keeps it under these settings."""
    if secure and at_root(url_prefix, prefix_header):
        return HOST_PREFIX + base
    return base
