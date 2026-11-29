"""What HouseCairn adds to the second factors of django-allauth (docs/adr/0098).

- A code of the authenticator app opens one sign-in only, whatever the web process: the
  forms below record its time step in the database (`second_factor.use_code`). The cache
  django-allauth marks used codes in is the memory of one process by default.
- The last second factor of an account stays while a home of the account requires one.
- The TOTP secret and the seed of the recovery codes are encrypted in the database, with a
  key of their own derived from `SECRET_KEY` (docs/adr/0101). django-allauth passes them
  through `encrypt` and `decrypt` of this adapter, and nothing else.
"""

from typing import Any

from allauth.mfa.adapter import DefaultMFAAdapter, get_adapter
from allauth.mfa.base import forms as mfa_forms
from allauth.mfa.base.internal.flows import check_rate_limit
from allauth.mfa.models import Authenticator
from allauth.mfa.recovery_codes import views as recovery_views
from allauth.mfa.totp.forms import ActivateTOTPForm
from allauth.mfa.webauthn import views as webauthn_views
from django.contrib import messages
from django.http import HttpRequest, HttpResponse, HttpResponseBase, HttpResponseRedirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic.edit import FormView

from housecairn.accounts import second_factor
from housecairn.instance.crypto import AUTHENTICATORS, SecretUnreadableError

LAST_FACTOR_KEPT = _(
    "A home you belong to requires a second factor. Add another one, an authenticator app "
    "or a passkey, before you remove this one; or ask an owner of the home to lift the rule."
)


class MFAAdapter(DefaultMFAAdapter):  # type: ignore[misc]
    error_messages = {
        **DefaultMFAAdapter.error_messages,
        "cannot_delete_authenticator": LAST_FACTOR_KEPT,
    }

    def can_delete_authenticator(self, authenticator: Authenticator) -> bool:
        return second_factor.may_remove(authenticator)

    def encrypt(self, text: str) -> str:
        return AUTHENTICATORS.encrypt(text)

    def decrypt(self, encrypted_text: str) -> str:
        """The secret in the clear; `SecretUnreadableError` if no key of the instance opens it.

        Never the stored value as it is: a value in the clear (not migrated) or sealed with a
        key the instance lost is refused, so that no code is ever checked against a guess.
        """
        try:
            return AUTHENTICATORS.decrypt(encrypted_text)
        except SecretUnreadableError as exc:
            raise UnreadableFactorError from exc


class UnreadableFactorError(SecretUnreadableError):
    """A secret of a second factor sealed with a key the instance no longer has.

    In a template, the value that needs it renders empty instead of failing the page: the
    page of the second factors counts no recovery code, and offers to generate new ones.
    """

    silent_variable_failure = True


UNREADABLE_CODES = _(
    "Your recovery codes were made with a key this instance no longer has. Generate new ones."
)


class _UsedOnce:
    """For the forms that check a code: a valid code of the app is refused the second time.

    The check of django-allauth (`BaseAuthenticateForm.clean_code`), with one change: the
    step of a code of the app is recorded before the count of failed tries is cleared. Asked
    after, a code used already but still valid cleared that count, so replaying it gave
    an attacker fresh tries against the limit.
    """

    authenticator: Authenticator
    user: Any
    cleaned_data: dict[str, Any]

    def clean_code(self) -> str:
        clear_failures = check_rate_limit(self.user)
        code: str = self.cleaned_data["code"]
        main: Authenticator | None = None
        for authenticator in Authenticator.objects.filter(user=self.user).exclude(
            type=Authenticator.Type.WEBAUTHN  # a passkey checks no typed code
        ):
            if main is None or authenticator.type == Authenticator.Type.TOTP:
                main = authenticator  # the failure is told to one authenticator, the app
            try:
                valid = authenticator.wrap().validate_code(code)
            except SecretUnreadableError:
                valid = False  # sealed with a key the instance no longer has
            if not valid:
                continue
            if authenticator.type == Authenticator.Type.TOTP and not second_factor.use_code(
                authenticator, code
            ):
                break  # used already: a failed try, still counted
            authenticator.user = self.user
            self.authenticator = authenticator
            clear_failures()
            return code
        if main is not None:
            self._emit_authentication_failed(main)  # type: ignore[attr-defined]
        raise get_adapter().validation_error("incorrect_code")


class AuthenticateForm(_UsedOnce, mfa_forms.AuthenticateForm):  # type: ignore[misc]
    """The second step of a sign-in."""


class ReauthenticateForm(_UsedOnce, mfa_forms.ReauthenticateForm):  # type: ignore[misc]
    """The code asked again before a sensitive change."""


class ActivateForm(ActivateTOTPForm):  # type: ignore[misc]
    """Turning the app on: the code typed to confirm it is used up as well."""

    def clean_code(self) -> str:
        code: str = super().clean_code()
        second_factor.note_activation(self.user, self.secret, code)
        return code


class RemoveWebAuthnView(webauthn_views.RemoveWebAuthnView):  # type: ignore[misc]
    """Removing a passkey or a security key, refused if it is the last factor a home needs.

    django-allauth asks its adapter before turning the app off, not before removing a key.
    """

    def form_valid(self, form: Any) -> HttpResponse:
        if not get_adapter().can_delete_authenticator(self.get_object()):
            messages.error(self.request, LAST_FACTOR_KEPT)
            return HttpResponseRedirect(self.get_success_url())
        response: HttpResponse = super().form_valid(form)
        return response


remove_webauthn = RemoveWebAuthnView.as_view()


class GenerateRecoveryCodesView(recovery_views.GenerateRecoveryCodesView):  # type: ignore[misc]
    """Generating recovery codes, also when the former ones can no longer be read."""

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        try:
            context: dict[str, Any] = super().get_context_data(**kwargs)
        except UnreadableFactorError:
            context = FormView.get_context_data(self, **kwargs)
            context["unused_code_count"] = 0
        return context


class ViewRecoveryCodesView(recovery_views.ViewRecoveryCodesView):  # type: ignore[misc]
    """The recovery codes; to their generation, with the reason, if they cannot be read."""

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        try:
            response: HttpResponse = super().get(request, *args, **kwargs)
        except UnreadableFactorError:
            messages.error(request, UNREADABLE_CODES)
            return HttpResponseRedirect(reverse("mfa_generate_recovery_codes"))
        return response


class DownloadRecoveryCodesView(recovery_views.DownloadRecoveryCodesView):  # type: ignore[misc]
    """The file of the recovery codes; to their generation if they cannot be read."""

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        try:
            response: HttpResponseBase = super().dispatch(request, *args, **kwargs)
        except UnreadableFactorError:
            messages.error(request, UNREADABLE_CODES)
            return HttpResponseRedirect(reverse("mfa_generate_recovery_codes"))
        return response


generate_recovery_codes = GenerateRecoveryCodesView.as_view()
view_recovery_codes = ViewRecoveryCodesView.as_view()
download_recovery_codes = DownloadRecoveryCodesView.as_view()
