"""Single sign-on providers, as far as homes are concerned (docs/adr/0021).

A home can also require a second factor on the account of each member (docs/adr/0098);
`signed_in_providers` carries that too, so that every check of a home sees both rules.

Providers are declared by the instance administrator only (the `OIDC_*`
variables, read by django-allauth). A home can require one of them; whether a
request satisfies that is read from the authentication records django-allauth
keeps in the session, never from anything the client sends.
"""

from dataclasses import dataclass

from allauth.account.authentication import get_authentication_records
from allauth.socialaccount.adapter import get_adapter
from django.http import HttpRequest
from rest_framework.request import Request

from housecairn.accounts import second_factor as account_factors
from housecairn.apitokens.credentials import (
    Credential,
    api_token_of,
    connection_of,
    credential_of,
)


class SignIn(frozenset[str]):
    """The providers a request signed in through, and whether its account has a second factor.

    What the rules of a home are checked against (docs/adr/0021, 0098). A plain frozenset
    of providers stands for a request without a second factor: whatever builds one without
    `signed_in_providers` (the calendar feed) opens no home that requires one.
    """

    second_factor: bool

    def __new__(cls, providers: frozenset[str] = frozenset(), *, second_factor: bool) -> "SignIn":
        made = super().__new__(cls, providers)
        made.second_factor = second_factor
        return made

    def __reduce__(self) -> tuple[object, ...]:
        return (_sign_in, (frozenset(self), self.second_factor))


def _sign_in(providers: frozenset[str], second_factor: bool) -> SignIn:
    return SignIn(providers, second_factor=second_factor)


def has_second_factor(sign_in: frozenset[str]) -> bool:
    return bool(getattr(sign_in, "second_factor", False))


@dataclass(frozen=True)
class Provider:
    id: str
    name: str


def declared_providers(request: HttpRequest | Request | None = None) -> list[Provider]:
    """The providers this instance offers, in declaration order."""
    apps = get_adapter().list_apps(request)
    return [Provider(id=app.provider_id or app.provider, name=app.name) for app in apps]


def provider_named(provider_id: str, request: HttpRequest | Request | None = None) -> Provider:
    """The declared provider with this identifier; a placeholder if it is gone."""
    for provider in declared_providers(request):
        if provider.id == provider_id:
            return provider
    return Provider(id=provider_id, name=provider_id)


def signed_in_providers(request: HttpRequest | Request) -> SignIn:
    """Providers through which this session signed in, and whether the account has a second factor.

    A request authenticated by an API token has at most the provider recorded on
    the token: the one the session that created it had signed in through, when a
    home of the token required it (docs/adr/0057). A token made without one has
    none, and opens no home that requires a provider. The second factor is the one of
    the account now, whatever the credential (docs/adr/0098): a token of an account
    without one opens no home that requires one.
    """
    user = getattr(request, "user", None)
    second_factor = account_factors.has_second_factor(user)
    credential = credential_of(request)
    if credential is not Credential.SESSION:
        # An API token or a connection: the provider recorded when it was made.
        token = api_token_of(request) or connection_of(request)
        assert token is not None  # noqa: S101 - not a session, so one of the two
        providers = (
            frozenset({token.signed_in_provider}) if token.signed_in_provider else frozenset()
        )
        return SignIn(providers, second_factor=second_factor)
    if user is None or not user.is_authenticated:
        return SignIn(second_factor=False)
    session_request = request._request if isinstance(request, Request) else request
    records = get_authentication_records(session_request, user)
    providers = frozenset(
        record["provider"]
        for record in records
        if isinstance(record, dict)
        and record.get("method") == "socialaccount"
        and isinstance(record.get("provider"), str)
    )
    return SignIn(providers, second_factor=second_factor)
