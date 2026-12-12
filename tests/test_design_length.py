# ruff: noqa: E501  (the lists hold the strings whole, as the catalogs do)
"""The length of the words on screen (design/patterns.md, Words, rule 11).

Every string of the web catalogs, in English (`msgid`) and in French (`msgstr`), holds 25
words at most, and the French holds at most 20 % more words than the English (from 10 English
words). One explicit list stands outside both rules: `LONG_ALLOWED`, legal texts that cannot
be shorter and the content of help on demand (a `components/how_counted.html` block, a page of
the guide), each with its reason; a security text stays, under the ceiling. The test fails on a string listed but no
longer long, so the list holds only what needs it.

Words are counted as a reader sees them: a placeholder (`%(size)s`, `{name}`) is one word,
markup is not a word.
"""

import re
from collections.abc import Iterator
from pathlib import Path

from babel.messages.pofile import read_po
from django.conf import settings

MAX_WORDS = 25
# The French may be 20 % longer than the English; under this many English words the share
# says little ("Undo" / "Annuler l'action"), so the rule starts here.
RATIO = 1.2
RATIO_FROM = 10

_PLACEHOLDER = re.compile(r"%\([a-z_]+\)[sd]|%[sd]|\{[a-z_]+\}")
_MARKUP = re.compile(r"<[^>]+>")
_WORD = re.compile(r"\w")


def words(text: str) -> int:
    """How many words a reader sees in `text`."""
    text = _PLACEHOLDER.sub(" X ", _MARKUP.sub(" ", text))
    return sum(1 for token in text.split() if _WORD.search(token))


def catalogs() -> list[Path]:
    return sorted(Path(settings.BASE_DIR).glob("*/locale/fr/LC_MESSAGES/django.po"))


def entries() -> Iterator[tuple[str, str, str]]:
    """(app, English, French) for each string and each plural form of every catalog."""
    for path in catalogs():
        app = path.parts[-5]
        with path.open("rb") as handle:
            catalog = read_po(handle)
        for message in catalog:
            if not message.id:
                continue
            english = message.id if isinstance(message.id, tuple) else (message.id,)
            french = message.string if isinstance(message.string, tuple) else (message.string,)
            for i, text in enumerate(english):
                translated = french[min(i, len(french) - 1)] if french else ""
                yield app, text, translated or ""
            # A French plural form with no English twin (a third form) is checked alone.
            for text in french[len(english) :]:
                yield app, english[-1], text or ""


# Legal texts that cannot be shorter, and the content of help on demand: their length is
# the point. Each entry: the English string, then why it stays long.
LONG_ALLOWED: dict[str, str] = {
    'The barcode lookup reads open databases, when the administrator turns it on: <a href="%(opf)s" rel="noopener noreferrer">Open Products Facts</a>, then <a href="%(off)s" rel="noopener noreferrer">Open Food Facts</a>. Their data is available under the <a href="%(odbl)s" rel="license noopener noreferrer">Open Database License (ODbL)</a>.': "legal: the sources and licence of the lookup",
    'The photos of Open Products Facts and Open Food Facts are under the <a href="%(ccbysa)s" rel="license noopener noreferrer">Creative Commons Attribution-ShareAlike 3.0</a> licence: each one is shown with its source and its author.': "legal: the licence of the photos",
}


def too_long() -> dict[str, str]:
    """The English of every string over the ceiling in either language, with its app."""
    found: dict[str, str] = {}
    for app, english, french in entries():
        if words(english) > MAX_WORDS or words(french) > MAX_WORDS:
            found[english] = app
    return found


def french_too_long() -> dict[str, str]:
    """The English of every string whose French is more than 20 % longer, with its app."""
    found: dict[str, str] = {}
    for app, english, french in entries():
        count = words(english)
        if count >= RATIO_FROM and french and words(french) > count * RATIO:
            found[english] = app
    return found


def test_the_count_of_words() -> None:
    assert words("JPEG, PNG or WebP, %(size)s max. Location data is removed.") == 10
    assert words('<a href="x">Open</a> the {name} — now') == 4
    assert words("") == 0


def test_no_string_holds_more_than_25_words() -> None:
    new = {text: app for text, app in too_long().items() if text not in LONG_ALLOWED}
    assert not new, (
        "Over 25 words (design/patterns.md, Words): shorten them, or move the explanation "
        f"to help on demand: {new}"
    )


def test_the_lists_of_long_strings_only_shrink() -> None:
    long = too_long().keys() | french_too_long().keys()
    stale = sorted(LONG_ALLOWED.keys() - long)
    assert not stale, f"Listed but no longer too long: remove them from the list: {stale}"


def test_the_french_is_at_most_20_percent_longer() -> None:
    new = {text: app for text, app in french_too_long().items() if text not in LONG_ALLOWED}
    assert not new, f"French more than 20 % longer than the English: shorten both: {new}"


def test_only_legal_texts_and_help_stay_long() -> None:
    """The wording audit is done: nothing waits for a later lot, and every exception says
    why it is legal or help."""
    kinds = {reason.split(":")[0] for reason in LONG_ALLOWED.values()}
    assert kinds <= {"legal", "help"}, kinds
