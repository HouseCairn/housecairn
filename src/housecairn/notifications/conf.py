"""The settings of notifications, paired with their variables (docs/adr/0035, 0043).

Added to `housecairn.instance.registry` at the end of that module; like it, this module
imports no model, since `housecairn.settings` reads it before the database exists.
"""

from django.utils.translation import gettext_lazy as _

from housecairn.instance.registry import Kind, Section, Setting

SETTINGS: tuple[Setting, ...] = (
    Setting(
        "notifications_enabled",
        "HOUSECAIRN_NOTIFICATIONS_ENABLED",
        "HOUSECAIRN_NOTIFICATIONS_ENABLED",
        Kind.BOOL,
        Section.NOTIFICATIONS,
        _("Notifications"),
        _("Reminders by ntfy, Telegram, email and more. Off: nothing is sent."),
        False,
    ),
    Setting(
        "notifications_interval",
        "HOUSECAIRN_NOTIFICATIONS_INTERVAL",
        "HOUSECAIRN_NOTIFICATIONS_INTERVAL",
        Kind.INT,
        Section.NOTIFICATIONS,
        _("Check for reminders every (minutes)"),
        _("From 1 to 60."),
        5,
        minimum=1,
        maximum=60,
    ),
    Setting(
        "notifications_private_networks",
        "HOUSECAIRN_NOTIFICATIONS_PRIVATE_NETWORKS",
        "HOUSECAIRN_NOTIFICATIONS_PRIVATE_NETWORKS",
        Kind.BOOL,
        Section.NOTIFICATIONS,
        _("Channels on the local network"),
        _("Any account can then make the server call your local network."),
        False,
        detail=_(
            "For a nearby ntfy or Gotify. Loopback and cloud metadata addresses stay refused."
        ),
    ),
    Setting(
        "webpush_enabled",
        "HOUSECAIRN_WEBPUSH_ENABLED",
        "HOUSECAIRN_WEBPUSH_ENABLED",
        Kind.BOOL,
        Section.NOTIFICATIONS,
        _("Notifications on the device"),
        _("The browser's push service sees when one is sent, not its content."),
        False,
        detail=_("Google, Mozilla or Apple, depending on each person's browser."),
    ),
    Setting(
        "webpush_discreet",
        "HOUSECAIRN_WEBPUSH_DISCREET",
        "HOUSECAIRN_WEBPUSH_DISCREET",
        Kind.BOOL,
        Section.NOTIFICATIONS,
        _("Discreet notifications on the device"),
        _("No task title or home name, even on a locked screen."),
        True,
    ),
)
