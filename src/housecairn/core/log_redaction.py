"""Keep the secrets that travel in an address out of the logs (docs/adr/0052).

Some addresses are a credential: whoever reads them in a log can read a calendar, accept an
invitation, create the invited account, confirm an address or choose a new password.
`SECRET_ROUTES` lists them; it is the only list, read by the masking below and by the test
that walks every route of the application (`tests/test_secret_urls_in_logs.py`), which fails on a
route whose parameter looks like a secret and is not listed here.

The application writes an address in its process logs in several places: the access line of
gunicorn (request line and Referer), its error log ("Error handling request <uri>"), the
`django.request` warning of a 4xx or 5xx answer and its traceback, and anything a library
logs. Every handler of the process carries `RedactSecrets`, and the access line of gunicorn
is redacted atom by atom. The reverse proxy writes the address too, and is not ours to
change: the guide says how to configure it.
"""

import logging
import re
from dataclasses import dataclass
from functools import partial
from typing import Any
from urllib.parse import unquote

MASK = "***"
# A slash, as written or percent-encoded by a client: gunicorn writes the request line as
# received.
_SLASH = r"(?:/|%2F)"
# One path segment: it stops at a slash (encoded or not), at the query string or fragment,
# and at what cannot be in an address written in a log line (space, quote, angle bracket).
_SEGMENT = r"(?:(?!%2F){stop}[^/?#\s\"'<>])+"
# How many times a value is percent-decoded when looking for an address inside it.
_DECODE_LIMIT = 5


def _literal(segment: str) -> str:
    """`segment` as a pattern, each character as written or percent-encoded (Django decodes the
    path before it routes it, so `/%6Aoin/` is `/join/`)."""
    return "".join(f"(?:{re.escape(c)}|%{ord(c):02X})" for c in segment)


def _decoded(value: str) -> str:
    """`value` percent-decoded until it no longer changes, at most `_DECODE_LIMIT` times."""
    for _ in range(_DECODE_LIMIT):
        step = unquote(value.replace("+", " "))
        if step == value:
            break
        value = step
    return value


@dataclass(frozen=True)
class SecretRoute:
    """A route whose address carries a secret.

    `url_name`: the name `reverse()` knows. `prefix`: the fixed segments that come before the
    secret, kept in the log. `params`: the URL parameters that are, or are part of, the
    secret segment. `suffix`: what follows the secret in the same segment (".ics"), kept.
    `query`: the names of the parameters of the query string that carry a secret.
    """

    url_name: str
    prefix: tuple[str, ...]
    params: tuple[str, ...] = ()
    suffix: str = ""
    query: tuple[str, ...] = ()
    why: str = ""

    def pattern(self) -> re.Pattern[str]:
        head = _SLASH + _SLASH.join(_literal(segment) for segment in self.prefix) + _SLASH
        if self.query:
            # The path up to the query string is kept; the query string is masked by key.
            return re.compile(f"({head}[^?#\\s\"'<>]*\\?)([^#\\s\"'<>]*)", re.IGNORECASE)
        # The suffix is optional: the address without it answers 404, and is still logged.
        suffix = _literal(self.suffix) if self.suffix else ""
        stop = f"(?!{suffix})" if self.suffix else ""
        optional = f"(?:{suffix})?" if self.suffix else ""
        return re.compile(f"({head})({_SEGMENT.format(stop=stop)})({optional})", re.IGNORECASE)


SECRET_ROUTES: tuple[SecretRoute, ...] = (
    SecretRoute(
        "calendar:feed",
        ("calendar", "feed"),
        params=("token",),
        suffix=".ics",
        why="the address of a calendar feed is its credential (docs/adr/0052)",
    ),
    SecretRoute(
        "invitation",
        ("invitations",),
        params=("token",),
        why="a home invitation joins the home, or creates the invited account",
    ),
    SecretRoute(
        "instance-invitation",
        ("join",),
        params=("token",),
        why="an instance invitation creates the account of the invited address",
    ),
    SecretRoute(
        "account_confirm_email",
        ("accounts", "confirm-email"),
        params=("key",),
        why="the key confirms an email address",
    ),
    SecretRoute(
        "account_reset_password_from_key",
        ("accounts", "password", "reset", "key"),
        params=("uidb36", "key"),
        why="the key sets a new password for the account",
    ),
    SecretRoute(
        "openid_connect_callback",
        ("login", "callback"),
        params=(),
        query=("code", "state"),
        why="the authorization code of the sign-in provider, exchanged for its tokens",
    ),
)

_PATTERNS = tuple((route, route.pattern()) for route in SECRET_ROUTES)


def _mask_query(query: str, keys: tuple[str, ...]) -> str:
    wanted = {key.lower() for key in keys}
    parts = []
    for part in query.split("&"):
        name, sep, _value = part.partition("=")
        parts.append(f"{name}={MASK}" if sep and _decoded(name).lower() in wanted else part)
    return "&".join(parts)


def _query_replacement(keys: tuple[str, ...], match: re.Match[str]) -> str:
    return match.group(1) + _mask_query(match.group(2), keys)


_QUERY = re.compile(r"(\?)([^#\s\"'<>]*)")


def _hides_secret_route(value: str) -> bool:
    decoded = _decoded(value)
    if unquote(decoded.replace("+", " ")) != decoded:
        return True  # still encoded after the limit: nobody writes an address this way
    return _redact_routes(decoded) != decoded


def _mask_next(match: re.Match[str]) -> str:
    """A `next` whose value, decoded as far as it goes, is an address of `SECRET_ROUTES`.

    The route patterns already mask a value written plainly or encoded once and keep the path
    around the mark; this catches the encodings they do not read (`%252F`) and masks the value.
    """
    parts = []
    for part in match.group(2).split("&"):
        name, sep, value = part.partition("=")
        if sep and _decoded(name).lower() == "next" and _hides_secret_route(value):
            part = f"{name}={MASK}"
        parts.append(part)
    return match.group(1) + "&".join(parts)


def _redact_routes(text: str) -> str:
    for route, pattern in _PATTERNS:
        if route.query:
            text = pattern.sub(partial(_query_replacement, route.query), text)
        else:
            text = pattern.sub(lambda m: m.group(1) + MASK + m.group(3), text)
    return text


def redact(text: str) -> str:
    """`text` with the secret of any address of `SECRET_ROUTES` replaced by `***`."""
    return _QUERY.sub(_mask_next, _redact_routes(text))


class RedactSecrets(logging.Filter):
    """A handler filter: whatever a record says, an address of `SECRET_ROUTES` is masked.

    The message, the traceback and the stack are all covered: an exception can quote the
    address it failed on.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True  # a record that cannot be formatted is the handler's to report
        masked = redact(message)
        if masked != message:
            record.msg, record.args = masked, None
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            record.exc_text = redact(record.exc_text)
        if record.stack_info:
            record.stack_info = redact(record.stack_info)
        return True


def redact_atoms(atoms: dict[str, Any]) -> dict[str, Any]:
    """The text atoms of a gunicorn access line (`%(r)s`, `%(U)s`, headers...), redacted.

    The query string alone (`%(q)s`) does not say which route it belongs to: it is masked
    as part of its path, then cut back.
    """
    redacted = {k: redact(v) if isinstance(v, str) else v for k, v in atoms.items()}
    path, query = atoms.get("U"), atoms.get("q")
    if isinstance(path, str) and isinstance(query, str) and query:
        redacted["q"] = redact(f"{path}?{query}").partition("?")[2]
    return redacted
