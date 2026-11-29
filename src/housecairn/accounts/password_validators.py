"""Password validator: words tied to the instance or to the account (ASVS V6.1.2, V6.2.11).

A password that holds the name of the application, of the instance, the host of its public
address, a part of the account's address, the display name or the name of one of the
account's homes is refused. The check is local: no word list and no network call.

The exact rule is written in `docs/administration/passwords.md`; the numbers here are the
ones it states.
"""

from __future__ import annotations

import ipaddress
import re
import unicodedata
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

# A word shorter than this is never looked for: 3 letters occur by chance in a random
# password of 12 characters or more (the minimum length), and refusing them would turn
# away a sound password for a coincidence. 4 letters is the shortest fragment that still
# names something (a first name, a street, a host), and the one the rule of the project
# set.
MIN_WORD_LENGTH = 4

PRODUCT_WORD = "housecairn"

# Simple leetspeak, folded back to the letter it imitates. "1" stands for "i" as well as
# for "l": both readings are tried.
_LEET = {"0": "o", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"}
_NOT_ALNUM = re.compile(r"[\W_]+")
_RUN = re.compile(r"[^\W_]+")


def _plain(text: str) -> str:
    """`text` without accents, in lower case (full case folding, NFKD)."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return stripped.casefold()


def _fold(text: str, one: str) -> str:
    return "".join(one if c == "1" else _LEET.get(c, c) for c in text)


def _words_of(value: str) -> set[str]:
    """The words a value gives: each run of letters and digits, and the whole value.

    The whole value, once its separators are gone ("Jo Li" gives "joli"), counts like a
    run; either one must reach `MIN_WORD_LENGTH`.
    """
    plain = _plain(value)
    runs = _RUN.findall(plain)
    found = {run for run in runs if len(run) >= MIN_WORD_LENGTH}
    whole = "".join(runs)
    if len(whole) >= MIN_WORD_LENGTH:
        found.add(whole)
    return found


def _host_words(host: str) -> set[str]:
    """Words of a host name: every label but the last (the suffix: com, org, fr, co.uk).

    A host with a single label (`localhost`) gives that label. An address is not a word.
    """
    host = host.strip().strip(".").lower()
    if not host:
        return set()
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        pass
    else:
        return set()
    labels = host.split(".")
    if len(labels) > 1:
        labels = labels[:-1]
    words: set[str] = set()
    for label in labels:
        words |= _words_of(label)
    return words


def _email_words(address: str) -> set[str]:
    local, _sep, domain = (address or "").strip().rpartition("@")
    if not _sep:
        return _words_of(address or "")
    return _words_of(local) | _host_words(domain)


def _site_host() -> str:
    site = getattr(settings, "HOUSECAIRN_SITE_URL", "") or ""
    if not site:
        return ""
    return urlsplit(site if "//" in site else f"//{site}").hostname or ""


def _home_names(user: Any) -> Iterable[str]:
    """Names of the homes of the account, none for an account that is not saved yet."""
    if user is None or getattr(user, "pk", None) is None or user._state.adding:
        return []
    from housecairn.homes.models import Home, Membership
    from housecairn.homes.services import real_homes

    # The example home of the guide is the application's own, not a name of the household.
    homes = Membership.objects.filter(user=user).values("home")
    return list(real_homes(Home.objects.filter(pk__in=homes)).values_list("name", flat=True))


def context_words(user: Any = None) -> set[str]:
    """Every word, folded to lower case without accents, a password may not hold."""
    from housecairn.instance.config import instance_name

    found = {PRODUCT_WORD}
    found |= _words_of(instance_name())
    found |= _host_words(_site_host())
    if user is not None:
        found |= _email_words(getattr(user, "email", "") or "")
        found |= _words_of(getattr(user, "display_name", "") or "")
        for name in _home_names(user):
            found |= _words_of(name)
    return {word for word in found if len(word) >= MIN_WORD_LENGTH}


def _variants(password: str) -> list[tuple[str, str]]:
    """The password as typed and with the separators out, once per reading of `1`."""
    plain = _plain(password)
    out = []
    for one in ("i", "l"):
        folded = _fold(plain, one)
        out.append((one, folded))
        out.append((one, _NOT_ALNUM.sub("", folded)))
    return out


class ContextWordValidator:
    """Refuse a password that holds a word tied to the instance or the account."""

    def validate(self, password: str, user: Any = None) -> None:
        words = context_words(user)
        for one, folded in _variants(password):
            for word in words:
                if _fold(word, one) in folded:
                    raise ValidationError(
                        _(
                            "This password contains a word tied to this instance or to your "
                            "account, such as the name of the application, your name or email "
                            "address, or the name of a home. Choose a password that does not."
                        ),
                        code="password_context_word",
                    )

    def get_help_text(self) -> str:
        return str(
            _(
                "Your password can't contain the name of the application or of the instance, "
                "your name or email address, or the name of one of your homes."
            )
        )
