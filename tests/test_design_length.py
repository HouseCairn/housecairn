# ruff: noqa: E501  (the lists hold the strings whole, as the catalogs do)
"""The length of the words on screen (design/patterns.md, Words, rule 11).

Every string of the web catalogs, in English (`msgid`) and in French (`msgstr`), holds 25
words at most, and the French holds at most 20 % more words than the English. Two explicit
lists stand outside the ceiling:

- `LONG_ALLOWED`: legal and security texts, and the content of help on demand (a
  `components/how_counted.html` block, a page of the guide), each with its reason;
- `WAITING`: the long strings that a later lot of the wording audit rewrites, under the name
  of that lot. A lot that rewrites its strings removes them from the list; the test fails on a
  string listed but no longer long, so the list only shrinks.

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


# Legal and security texts, and the content of help on demand: their length is the point.
# Each entry: the English string, then why it stays long.
LONG_ALLOWED: dict[str, str] = {
    "This erases your account, your sign-in methods, your API tokens and the homes where you are the only member. It cannot be undone. Homes shared with others stay with them.": "security: confirmation before a deletion that cannot be undone",
    "The phone loses its access with its next request; its homes stay on it, and it says it was disconnected. This cannot be undone: you would connect it again.": "security: confirmation before a revocation that cannot be undone",
    "A phone was connected to your account with the HouseCairn mobile app. If it was not you, revoke it in Connected apps, on the page of your API tokens, and change your password.": "security: the alert of a new connection, with what to do",
    'The barcode lookup reads open databases, when the administrator turns it on: <a href="%(opf)s" rel="noopener noreferrer">Open Products Facts</a>, then <a href="%(off)s" rel="noopener noreferrer">Open Food Facts</a>. Their data is available under the <a href="%(odbl)s" rel="license noopener noreferrer">Open Database License (ODbL)</a>.': "legal: the sources and licence of the lookup",
    'The photos of Open Products Facts and Open Food Facts are under the <a href="%(ccbysa)s" rel="license noopener noreferrer">Creative Commons Attribution-ShareAlike 3.0</a> licence: each one is shown with its source and its author.': "legal: the licence of the photos",
}

# Long strings that a later lot of the audit rewrites (T5 me and sign-in,
# T6 administration and guide). Each lot empties its own.
WAITING: dict[str, str] = {
    "A home you belong to requires a second factor. Add another one, an authenticator app or a passkey, before you remove this one; or ask an owner of the home to lift the rule.": "T5 accounts",
    "No account on this instance matches this identity, and new accounts cannot be created through single sign-on. Ask the administrator of this instance for access.": "T5 accounts",
    "The check that you are not a robot did not complete. Wait a few seconds for it on the page, with JavaScript on, then try again.": "T5 accounts",
    "The confirmation email could not be sent, so the account was not created. Try again later, or ask the administrator to check the outgoing mail settings.": "T5 accounts",
    "This code is not valid: it is wrong, it has expired or it was used. Restart HouseCairn, or run “manage setup_code”, to get a new one.": "T5 accounts",
    "This instance has no administrator yet. Enter the code HouseCairn wrote in its log when it started, then create the account that will run the instance.": "T5 accounts",
    "This password contains a word tied to this instance or to your account, such as the name of the application, your name or email address, or the name of a home. Choose a password that does not.": "T5 accounts",
    "Your display name is what the other members of your homes see: on tasks you are in charge of, in the history and in the household. Without one, the first part of your address is shown.": "T5 accounts",
    "Your password can't contain the name of the application or of the instance, your name or email address, or the name of one of your homes.": "T5 accounts",
    "A token lets another tool, such as Home Assistant, use HouseCairn for you, in the homes you choose and with the rights you give it. It acts as you: keep it secret, give each tool its own, and revoke one you no longer use. A token cannot create or revoke tokens.": "T5 apitokens",
    "Each phone you connected with the HouseCairn mobile app, with the homes it sees and changes as you can. Revoke a phone you lost or no longer use.": "T5 apitokens",
    "People may connect the HouseCairn mobile app to their account, each phone with the homes they choose, and revoke it from their access page. Off: no phone can connect or sync; the connected phones stay listed and work again when it is turned back on.": "T5 apitokens",
    "Plain HTTP is accepted only on the IP address of the server on the local network, not on a name. Use HTTPS, or the server's local IP address.": "T5 apitokens",
    "Sign-ins to your account, refused sign-ins, and changes to its password, second factor and passkeys, with their date. Only you see it. It holds no password, code or address, and is deleted with your account.": "T5 audit",
    "A feed lets a calendar application (Google Calendar, Apple Calendar, Thunderbird, Home Assistant) show your tasks. Its address is a secret: anyone who has it sees the tasks of the feed, so share it with nobody. It shows titles, home, room, date and status, never notes, costs or files.": "T5 calendar",
    "The browsers where you are signed in. End a session you do not know, or one on a device you no longer use. The phones of the mobile app are under Connected apps.": "T5 core",
    "A notification on the device says only that a task is due or a problem was reported, with a link: no title of a task, no name of a home, on a locked screen either.": "T5 notifications",
    "Channels may send to private network addresses (a home or office network, or a name that resolves to one), for a ntfy or a Gotify next to the instance. Any person with an account can then make the server call such an address. Loopback, link-local and cloud metadata addresses stay refused.": "T5 notifications",
    "Notifications are blocked for this site in this browser, so it cannot receive reminders. To turn them back on, allow notifications for this site in the browser settings (the icon next to the address, or the site settings), then reload this page.": "T5 notifications",
    "Notifications on your phone or computer, through the push service of the browser: Google for Chrome and Edge, Mozilla for Firefox, Apple for Safari. On an iPhone, install the application first (Share, Add to Home Screen).": "T5 notifications",
    "Notifications reach this device through the push service of %(service)s. They are encrypted for the device: %(service)s sees when one is sent and its size, not what it says.": "T5 notifications",
    "On an iPhone or an iPad, install the application first: in Safari, select Share, then Add to Home Screen, and open it from the home screen. The offer comes back there.": "T5 notifications",
    "People may receive their notifications on a phone or a computer, through the push service of their browser: Google for Chrome, Edge and most others, Mozilla for Firefox, Apple for Safari. The message is encrypted for the device; the push service sees when it is sent, its size and the device.": "T5 notifications",
    "The address starts with the scheme of its service. Here is an example for each service, where its messages go, and a link to its page in the Apprise documentation, which lists its options.": "T5 notifications",
    "This address is on a private network, which this instance does not send to. An administrator of the instance can allow it: Settings, Notifications, Channels on the local network.": "T5 notifications",
    "%(count)s home(s) require this provider: it cannot be deleted. Disable it instead; the owners, or you from the instance page, can then remove the requirement.": "T6 instance",
    "Each home may hold %(files)s files taking %(space)s, deleted files included until they are purged. A home is shown by its identifier and its numbers only: you see no name, no member and no file.": "T6 instance",
    "Each setting can be set here or by an environment variable. A variable wins: the field is then locked and shows the value in force. Without a variable, the value you choose is stored and the default is shown.": "T6 instance",
    "OpenID Connect providers people can sign in with, as well as the built-in sign-in. A provider set by environment variables is shown read only. An identity never reaches an existing account through its address: each person links it once signed in.": "T6 instance",
    "People can no longer sign in with it; its identifier is never given to another provider. A provider that a home requires cannot be deleted: disable it instead.": "T6 instance",
    "These are set by environment variables only: the instance needs them before it has a database, or they could lock you out. Read only; no secret is shown.": "T6 instance",
    "You run this instance: accounts, invitations, sign-in providers. You see no home, no task and no document, and no member of a home you do not belong to.": "T6 instance",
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
    listed = LONG_ALLOWED.keys() | WAITING.keys()
    new = {text: app for text, app in too_long().items() if text not in listed}
    assert not new, (
        "Over 25 words (design/patterns.md, Words): shorten them, or move the explanation "
        f"to help on demand: {new}"
    )


def test_the_lists_of_long_strings_only_shrink() -> None:
    long = too_long().keys() | french_too_long().keys()
    stale = sorted((LONG_ALLOWED.keys() | WAITING.keys() | FRENCH_WAITING.keys()) - long)
    assert not stale, f"Listed but no longer too long: remove them from the list: {stale}"


def test_the_french_is_at_most_20_percent_longer() -> None:
    new = {
        text: app
        for text, app in french_too_long().items()
        if text not in FRENCH_WAITING and text not in LONG_ALLOWED
    }
    assert not new, f"French more than 20 % longer than the English: shorten both: {new}"


def test_a_string_is_not_on_two_lists() -> None:
    assert not LONG_ALLOWED.keys() & WAITING.keys()


# French more than 20 % longer than the English, waiting for the lot of its app.
FRENCH_WAITING: dict[str, str] = {
    "You typed your display name: sign-in providers do not change it.": "T5 accounts",
    "Sign-ins to your account, refused sign-ins, and changes to its password, second factor and passkeys, with their date. Only you see it. It holds no password, code or address, and is deleted with your account.": "T5 audit",
    "Passkey sign-in did not complete. You can try again or use your password.": "T5 core",
    "Your account was just signed in from a browser or device we had not seen before.": "T5 core",
    "Channels may send to private network addresses (a home or office network, or a name that resolves to one), for a ntfy or a Gotify next to the instance. Any person with an account can then make the server call such an address. Loopback, link-local and cloud metadata addresses stay refused.": "T5 notifications",
    "Demonstration instance: everything you enter here is public, and the instance is reset every night at %(time)s (%(zone)s).": "T6 demo",
    "This is a demonstration account: its password, address and access stay as they are.": "T6 demo",
    "This is a demonstration instance: the administration site can be read, not changed.": "T6 demo",
    "A secret cannot be empty: reset it to remove it.": "T6 instance",
    "Accounts are linked to this provider, so its issuer cannot change: declare a new provider for another issuer.": "T6 instance",
    "No provider yet: people sign in with a password or a passkey.": "T6 instance",
    "This instance cannot send email, so it cannot invite by link. Set up outgoing email to invite people.": "T6 instance",
    "This is a demonstration instance: its settings can be read, not changed.": "T6 instance",
    "Zero bits the browser must find before signing up, from 8 to 24; 16 takes a second.": "T6 instance",
    "closed: only invited people and the first administrator; open: anyone the provider accepts.": "T6 instance",
}
