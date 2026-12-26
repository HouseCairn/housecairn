from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class LogbookConfig(AppConfig):
    """The logbook of a home as one PDF, for a sale, an insurer, a tenant (docs/adr/0116).

    No model: it reads the other apps.
    """

    name = "housecairn.logbook"
    label = "logbook"
    verbose_name = _("Logbook")
