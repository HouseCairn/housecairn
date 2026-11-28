"""The log of the signed-in person's own account (docs/adr/0096)."""

from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.views.generic import TemplateView

from housecairn.audit import services


class AccountLogView(LoginRequiredMixin, TemplateView):
    """Sign-ins, refused sign-ins, second factors, passkeys and password of the account."""

    template_name = "audit/account.html"
    paginate_by = 50

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        entries = services.account_log(self.request.user)
        context["page"] = Paginator(entries, self.paginate_by).get_page(
            self.request.GET.get("page")
        )
        return context
