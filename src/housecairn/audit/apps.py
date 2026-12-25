from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class AuditConfig(AppConfig):
    name = "housecairn.audit"
    label = "audit"
    verbose_name = _("Activity log")

    def ready(self) -> None:
        # Sign-ins, second factors and passwords in the log of the account (docs/adr/0097).
        from housecairn.audit import signals  # noqa: F401
