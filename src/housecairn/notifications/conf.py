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
        _(
            "People may add channels (ntfy, Telegram, email...) and receive reminders. "
            "Off: nothing is sent and no channel can be added or tested."
        ),
        False,
    ),
    Setting(
        "notifications_interval",
        "HOUSECAIRN_NOTIFICATIONS_INTERVAL",
        "HOUSECAIRN_NOTIFICATIONS_INTERVAL",
        Kind.INT,
        Section.NOTIFICATIONS,
        _("Check for reminders every (minutes)"),
        _("How often the background worker looks for reminders to send, from 1 to 60."),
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
        _(
            "For a nearby ntfy or Gotify. Any account can then make the server call private "
            "addresses; loopback and cloud metadata stay refused."
        ),
        False,
    ),
    Setting(
        "webpush_enabled",
        "HOUSECAIRN_WEBPUSH_ENABLED",
        "HOUSECAIRN_WEBPUSH_ENABLED",
        Kind.BOOL,
        Section.NOTIFICATIONS,
        _("Notifications on the device"),
        _(
            "Notifications on people's devices, through the browser's push service (Google, "
            "Mozilla or Apple), which sees when one is sent, not its content."
        ),
        False,
    ),
    Setting(
        "webpush_discreet",
        "HOUSECAIRN_WEBPUSH_DISCREET",
        "HOUSECAIRN_WEBPUSH_DISCREET",
        Kind.BOOL,
        Section.NOTIFICATIONS,
        _("Discreet notifications on the device"),
        _(
            "Says only that a task is due or a problem was reported: no task title or home "
            "name, even on a locked screen."
        ),
        True,
    ),
)
