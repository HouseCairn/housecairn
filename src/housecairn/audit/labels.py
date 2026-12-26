"""What each audit action says, in the language of the person reading the log."""

from collections.abc import Callable
from typing import Any

from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

LABELS: dict[str, Promise] = {
    # Home scope.
    "home.created": _("Home created"),
    "member.role_changed": _("Role changed to %(role)s"),
    "member.removed": _("Member removed"),
    "member.left": _("Member left"),
    "ownership.transferred": _("Manager role handed over"),
    "invitation.sent": _("Invitation sent (%(role)s)"),
    "invitation.resent": _("Invitation sent again"),
    "invitation.revoked": _("Invitation revoked"),
    "invitation.accepted": _("Invitation accepted (%(role)s)"),
    "sso.required": _("Sign-in through %(provider)s required"),
    "sso.lifted": _("Sign-in requirement removed"),
    "second_factor.required": _("Second factor required of the members"),
    "second_factor.lifted": _("Second factor requirement removed"),
    "home.exported": _("Home exported"),
    "home.logbook": _("Logbook made"),
    "home.archived": _("Home archived"),
    "home.unarchived": _("Home brought back from the archive"),
    "home.restored": _("Home restored from an archive"),
    "home.copied": _("Home restored as a copy of an archive"),
    "home.imported": _("Tables imported from CSV files"),
    "room.created": _("Room added: %(title)s"),
    "room.updated": _("Room changed: %(title)s"),
    "room.deleted": _("Room deleted: %(title)s"),
    "item.created": _("Item added: %(title)s"),
    "item.updated": _("Item changed: %(title)s"),
    "item.deleted": _("Item deleted: %(title)s"),
    "item.replaced": _("Item replaced: %(title)s"),
    "diagnostic.created": _("Diagnostic added: %(title)s"),
    "diagnostic.updated": _("Diagnostic changed: %(title)s"),
    "diagnostic.deleted": _("Diagnostic deleted: %(title)s"),
    "contractor.created": _("Contractor added: %(title)s"),
    "contractor.updated": _("Contractor changed: %(title)s"),
    "contractor.deleted": _("Contractor deleted: %(title)s"),
    "task.created": _("Task added: %(title)s"),
    "task.updated": _("Task changed: %(title)s"),
    "task.deleted": _("Task deleted: %(title)s"),
    "occurrence.done": _("Task marked done from a phone: %(title)s"),
    "occurrence.skipped": _("Task skipped this time from a phone: %(title)s"),
    "photo.added": _("Photo added to %(title)s"),
    "photo.deleted": _("Photo deleted from %(title)s"),
    "attachment.added": _("File added to the task %(title)s"),
    "attachment.deleted": _("File deleted from the task %(title)s"),
    "paperless.turned_on": _("Documents from Paperless-ngx turned on"),
    "paperless.turned_off": _("Documents from Paperless-ngx turned off"),
    "calendar.feed_created": _("Calendar feed created"),
    "calendar.feed_regenerated": _("Calendar feed given a new address"),
    "calendar.feed_revoked": _("Calendar feed revoked"),
    "label.revoked": _("QR label revoked: %(title)s"),
    "label.regenerated": _("QR label replaced by a new one: %(title)s"),
    "report.created": _("Problem reported: %(title)s"),
    "report.converted": _("Problem made into a task: %(title)s"),
    "report.closed": _("Problem closed: %(title)s"),
    "project.created": _("Project added: %(title)s"),
    "project.updated": _("Project changed: %(title)s"),
    "project.deleted": _("Project deleted: %(title)s"),
    "project.received": _("Works received in the project %(title)s"),
    "project.reception_removed": _("Reception of the works taken back in the project %(title)s"),
    "project.from_template": _("Project %(title)s made from a template"),
    "project.task_added": _("Task put in the project %(title)s"),
    "project.task_removed": _("Task taken out of the project %(title)s"),
    "budget_line.created": _("Budget line added to the project %(title)s"),
    "budget_line.updated": _("Budget line changed in the project %(title)s"),
    "budget_line.deleted": _("Budget line deleted from the project %(title)s"),
    "quote.created": _("Quote added to the project %(title)s"),
    "quote.updated": _("Quote changed in the project %(title)s"),
    "quote.accepted": _("Quote accepted in the project %(title)s"),
    "quote.deleted": _("Quote deleted from the project %(title)s"),
    "project_file.added": _("File added to the project %(title)s"),
    "project_file.deleted": _("File deleted from the project %(title)s"),
    "project_link.added": _("Link to %(domain)s added to the project %(title)s"),
    "project_link.deleted": _("Link to %(domain)s deleted from the project %(title)s"),
    "article.created": _("Stock item added: %(title)s"),
    "article.updated": _("Stock item changed: %(title)s"),
    "article.deleted": _("Stock item deleted: %(title)s"),
    "supplier.created": _("Supplier added: %(title)s"),
    "supplier.updated": _("Supplier changed: %(title)s"),
    "supplier.deleted": _("Supplier deleted: %(title)s"),
    "envelope.set": _("Yearly budget set for %(title)s"),
    # Instance scope.
    "instance_invitation.sent": _("Instance invitation sent"),
    "instance_invitation.resent": _("Instance invitation sent again"),
    "instance_invitation.revoked": _("Instance invitation revoked"),
    "instance_invitation.accepted": _("Instance invitation accepted"),
    "apitoken.created": _("API token created: %(title)s"),
    "apitoken.revoked": _("API token revoked: %(title)s"),
    "appconnection.created": _("Phone connected: %(title)s"),
    "appconnection.changed": _("Connected phone changed: %(title)s"),
    "appconnection.revoked": _("Connected phone revoked: %(title)s"),
    "account.created": _("Account created"),
    "account.email_verified": _("Email address verified by an administrator"),
    "account.email_primary": _("Primary email address changed by an administrator"),
    "account.deleted": _("Account deleted"),
    "instance.first_admin_created": _("First administrator created on the setup screen"),
    "home.deleted": _("A home was deleted"),
    "homes.unlocked": _("Sign-in requirement removed from %(count)s homes"),
    "settings.changed": _("Setting %(setting)s changed from %(old)s to %(new)s"),
    "settings.secret_changed": _("Secret setting %(setting)s changed"),
    "settings.reset": _("Setting %(setting)s reset to its default"),
    "provider.created": _("Sign-in provider %(provider)s added"),
    "provider.changed": _(
        "Sign-in provider %(provider)s: %(setting)s changed from %(old)s to %(new)s"
    ),
    "provider.secret_changed": _("Sign-in provider %(provider)s: client secret changed"),
    "provider.secret_cleared": _(
        "Sign-in provider %(provider)s: client secret cleared, the issuer changed"
    ),
    "provider.deleted": _("Sign-in provider %(provider)s deleted"),
    "admin.user_changed": _("Account changed in the administration site"),
    "admin.user_deleted": _("Account deleted in the administration site"),
    "signin.failed_unknown": _("%(count)s sign-ins refused in an hour: no account for the address"),
    # Account scope (docs/adr/0097).
    "signin.password": _("Signed in with the password"),
    "signin.password+mfa": _("Signed in with the password and %(kind)s"),
    "signin.passkey": _("Signed in with a passkey"),
    "signin.sso": _("Signed in through %(provider)s"),
    "signin.sso+mfa": _("Signed in through %(provider)s and %(kind)s"),
    "signin.other": _("Signed in"),
    "signin.other+mfa": _("Signed in with %(kind)s"),
    "signout": _("Signed out"),
    "mfa.totp_added": _("Authenticator app added"),
    "mfa.totp_removed": _("Authenticator app removed"),
    "mfa.recovery_codes_created": _("Recovery codes created"),
    "mfa.recovery_codes_regenerated": _("Recovery codes replaced by new ones"),
    "mfa.recovery_codes_removed": _("Recovery codes removed"),
    "passkey.added": _("Passkey added"),
    "passkey.removed": _("Passkey removed"),
    "password.changed": _("Password changed"),
    "password.set": _("Password set"),
    "password.reset": _("Password reset from the email link"),
    "appconnection.expired": _(
        "Connected phone signed out %(count)s days after its sign-in: %(title)s"
    ),
}

# Entries that count what happened in an hour (docs/adr/0097): a sentence per number.
COUNTED: dict[str, Callable[[int], str]] = {
    "signin.failed": lambda n: ngettext(
        "%(count)s failed sign-in: wrong password",
        "%(count)s failed sign-ins: wrong password",
        n,
    ),
    "signin.code_failed": lambda n: ngettext(
        "%(count)s failed sign-in: wrong second-factor code",
        "%(count)s failed sign-ins: wrong second-factor code",
        n,
    ),
}

# The second factor of a sign-in (`kind`), as the sentences above say it.
FACTORS: dict[str, Promise] = {
    "totp": _("the authenticator app"),
    "recovery_codes": _("a recovery code"),
    "webauthn": _("a passkey"),
}


def label(action: str, detail: dict[str, Any]) -> str:
    """The sentence for an entry; an unknown action is shown as its code."""
    from housecairn.homes.models import Role

    values = dict(detail)
    if action in COUNTED:
        count = int(values.get("count", 1))
        return COUNTED[action](count) % {"count": count}
    if values.get("kind") in FACTORS:
        # A sign-in with a second factor has its own sentence; a refused code names it.
        values["kind"] = str(FACTORS[values["kind"]])
        action = f"{action}+mfa" if f"{action}+mfa" in LABELS else action
    template = LABELS.get(action)
    if template is None:
        return action
    for key in ("role", "previous_role"):
        if key in values and values[key] in Role.values:
            values[key] = Role(values[key]).label
    try:
        return str(template) % values
    except (KeyError, TypeError):
        return str(template).split(" (")[0].split(" %(")[0]
