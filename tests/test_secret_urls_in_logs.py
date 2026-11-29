"""No secret of an address reaches a process log (core/log_redaction.py).

The routes are read from the URL configuration itself, allauth and the admin included: a
route whose parameter looks like a secret must be declared in `SECRET_ROUTES`, or named
here as not secret with the reason. Each declared route is then checked in the real access
line of gunicorn (request line and Referer), in its error log, and in the real
`django.request` warning, through the handlers the settings install.
"""

import datetime
import io
import logging
from collections.abc import Iterator
from typing import Any

import pytest
from django.http import HttpResponse, HttpResponseNotFound
from django.test import Client, RequestFactory, override_settings
from django.urls import URLPattern, URLResolver, get_resolver, path, reverse
from django.urls.converters import IntConverter, SlugConverter, UUIDConverter
from django.urls.resolvers import RegexPattern, RoutePattern
from django.utils.log import log_response
from gunicorn.config import Config

from housecairn.core import log_redaction
from housecairn.core.gunicorn_logging import Logger
from housecairn.core.log_redaction import MASK, SECRET_ROUTES, SecretRoute

# What a secret is called in a route. Any of these names must be declared, whatever its
# converter; so must any parameter of free text that is not a database identifier.
SECRET_NAMES = frozenset(
    {"token", "key", "secret", "code", "signature", "sig", "uidb36", "otp", "nonce", "hash"}
)
# Parameters that look like a secret and are not one, with the reason.
NOT_SECRET = {
    ("label-open", "code"): "the code of a QR label: it opens nothing without a membership",
    ("api-v1:label-resolve", "code"): "the code of a QR label, read by a signed-in member",
    ("barcodes:photo", "code"): "a product barcode (EAN), printed on the product",
    ("api-v1:home-barcode", "code"): "a product barcode (EAN), printed on the product",
    ("api-v1:home-barcode-photo", "code"): "a product barcode (EAN), printed on the product",
    ("api-v1:instance-setting-reset", "key"): "the name of an instance setting",
    ("admin:app_list", "app_label"): "the name of a Django app",
    ("admin:<catch-all>", "url"): "the admin's catch-all, answers 404",
    ("api-v1:home-export-csv", "entity"): "the name of an exported table",
}
SAMPLES = {
    "token": "hcn_s3cr3t-Tok_en0123456789abcdefghijklmnop",
    "key": "Mg:1tAbCd:Zx9_s3cr3tKeyValue0123456789",
    "uidb36": "k9q2x7",
}
QUERY_SAMPLES = {"code": "c0de-0f-the-pr0vider-0123456789", "state": "st4te-0123456789abcdef"}
OTHER = {"provider_id": "example"}
FREE_CONVERTERS = (IntConverter, UUIDConverter, SlugConverter)


def _routes(
    patterns: list[Any], prefix: str = "", namespace: str = "", params: dict[str, Any] | None = None
) -> Iterator[tuple[str, str, dict[str, Any]]]:
    """(name, pattern, {parameter: converter or "regex"}) for every route, nested ones too."""
    for entry in patterns:
        found = dict(params or {})
        pattern = entry.pattern
        if isinstance(pattern, RoutePattern):
            found.update(pattern.converters)
        elif isinstance(pattern, RegexPattern):
            found.update(dict.fromkeys(pattern.regex.groupindex, "regex"))
        text = prefix + str(pattern)
        if isinstance(entry, URLResolver):
            inner = f"{namespace}{entry.namespace}:" if entry.namespace else namespace
            yield from _routes(entry.url_patterns, text, inner, found)
        elif isinstance(entry, URLPattern):
            name = f"{namespace}{entry.name}" if entry.name else f"{namespace}<catch-all>"
            yield name, text, found


def _looks_secret(name: str, converter: Any) -> bool:
    if name in SECRET_NAMES:
        return True
    if name == "pk" or name.endswith("_id"):
        return False
    return not isinstance(converter, FREE_CONVERTERS)


def undeclared(patterns: list[Any]) -> list[str]:
    declared = {(route.url_name, p) for route in SECRET_ROUTES for p in route.params}
    return sorted(
        f"{name} <{param}> in {text}"
        for name, text, params in _routes(patterns)
        for param, converter in params.items()
        if _looks_secret(param, converter)
        and (name, param) not in declared
        and (name, param) not in NOT_SECRET
    )


def _view(_request: Any, **_kwargs: Any) -> HttpResponse:
    return HttpResponse()


class TestEveryRouteIsClassified:
    def test_no_route_carries_an_undeclared_secret(self) -> None:
        assert undeclared(get_resolver().url_patterns) == []

    def test_a_new_route_with_a_secret_fails_the_check(self) -> None:
        patterns = [
            path("share/<str:token>/", _view, name="share"),
            path("open/<str:anything>/", _view, name="open"),
            path("rooms/<uuid:room_id>/", _view, name="room"),
            path("w/<slug:key>/", _view, name="by-key"),
        ]
        assert undeclared(patterns) == [
            "by-key <key> in w/<slug:key>/",
            "open <anything> in open/<str:anything>/",
            "share <token> in share/<str:token>/",
        ]

    def test_every_declared_route_exists(self) -> None:
        known = {name for name, _text, _params in _routes(get_resolver().url_patterns)}
        assert {route.url_name for route in SECRET_ROUTES} <= known

    def test_every_exception_is_a_real_route(self) -> None:
        found = {
            (name, param)
            for name, _text, params in _routes(get_resolver().url_patterns)
            for param in params
        }
        assert set(NOT_SECRET) <= found


def address(route: SecretRoute) -> str:
    """The address of `route` with sample secrets, as a client would request it."""
    kwargs = {p: SAMPLES[p] for p in route.params}
    url = reverse(route.url_name, kwargs={**kwargs, **_others(route)})
    if route.query:
        url += "?" + "&".join(f"{k}={QUERY_SAMPLES[k]}" for k in route.query) + "&lang=fr"
    return url


def _others(route: SecretRoute) -> dict[str, str]:
    return {"provider_id": OTHER["provider_id"]} if route.query else {}


def secrets_of(route: SecretRoute) -> list[str]:
    return [SAMPLES[p] for p in route.params] + [QUERY_SAMPLES[k] for k in route.query]


def kept(route: SecretRoute) -> str:
    """What the masked address keeps: the prefix and the mark, or the masked query."""
    if route.query:
        return "&".join(f"{k}={MASK}" for k in route.query) + "&lang=fr"
    return "/" + "/".join(route.prefix) + "/" + MASK + route.suffix


ROUTES = pytest.mark.parametrize("route", SECRET_ROUTES, ids=lambda r: r.url_name)


class _Resp:
    status = "404 Not Found"
    headers: list[tuple[str, str]] = []
    sent = 12


def gunicorn_access_line(capsys: pytest.CaptureFixture[str], url: str, **config: str) -> str:
    cfg = Config()
    cfg.set("accesslog", "-")
    for name, value in config.items():
        cfg.set(name, value)
    logger = Logger(cfg)
    path_info, _, query = url.partition("?")
    referer = f"https://h.example.com{url}"

    class _Req:
        headers = [("REFERER", referer)]

    environ = {
        "REMOTE_ADDR": "192.0.2.7",
        "REQUEST_METHOD": "GET",
        "RAW_URI": url,
        "PATH_INFO": path_info,
        "QUERY_STRING": query,
        "SERVER_PROTOCOL": "HTTP/1.1",
        "HTTP_REFERER": referer,
    }
    logger.access(_Resp(), _Req(), environ, datetime.timedelta(milliseconds=5))
    return capsys.readouterr().out


def _application_handlers() -> list[tuple[str, logging.Handler]]:
    """The handlers the settings install, on every logger of the process.

    pytest's own capture handlers are left out, and so are gunicorn's loggers: the web
    server installs those in its own process, and they have their tests above.
    """
    loggers = [logging.getLogger(), *logging.Logger.manager.loggerDict.values()]
    return [
        (logger.name, handler)
        for logger in loggers
        if isinstance(logger, logging.Logger) and not logger.name.startswith("gunicorn")
        for handler in logger.handlers
        if not type(handler).__module__.startswith("_pytest")
        and not isinstance(handler, logging.NullHandler)  # writes nothing
    ]


@pytest.fixture
def every_handler() -> Iterator[io.StringIO]:
    """Every stream handler of the application, writing to one buffer."""
    stream = io.StringIO()
    handlers = {h for _name, h in _application_handlers() if isinstance(h, logging.StreamHandler)}
    assert handlers
    saved = {handler: handler.stream for handler in handlers}
    for handler in handlers:
        handler.stream = stream
    yield stream
    for handler, original in saved.items():
        handler.stream = original


class TestEachDeclaredRoute:
    @ROUTES
    def test_the_gunicorn_access_line_and_its_referer(
        self, route: SecretRoute, capsys: pytest.CaptureFixture[str]
    ) -> None:
        out = gunicorn_access_line(capsys, address(route))
        for secret in secrets_of(route):
            assert secret not in out
        # The request line and the Referer of the default format, both masked.
        assert out.count(kept(route)) == 2

    @ROUTES
    def test_a_custom_access_format(
        self, route: SecretRoute, capsys: pytest.CaptureFixture[str]
    ) -> None:
        fmt = "%(U)s %(q)s %(r)s %(f)s %({referer}i)s %({raw_uri}e)s %({path_info}e)s"
        out = gunicorn_access_line(capsys, address(route), access_log_format=fmt)
        for secret in secrets_of(route):
            assert secret not in out

    @ROUTES
    def test_the_gunicorn_error_log(
        self, route: SecretRoute, capsys: pytest.CaptureFixture[str]
    ) -> None:
        cfg = Config()
        cfg.set("errorlog", "-")
        logger = Logger(cfg)
        url = address(route)
        try:
            raise RuntimeError(f"failed on {url}")
        except RuntimeError:
            logger.exception("Error handling request %s", url)
        err = capsys.readouterr().err
        assert "Error handling request" in err
        assert "RuntimeError: failed on" in err
        for secret in secrets_of(route):
            assert secret not in err
        assert err.count(kept(route)) == 2

    @ROUTES
    def test_the_django_request_warning(
        self, route: SecretRoute, every_handler: io.StringIO
    ) -> None:
        url = address(route)
        request = RequestFactory().get(url)
        log_response(
            "Not Found: %s", request.path, response=HttpResponseNotFound(), request=request
        )
        written = every_handler.getvalue()
        assert "Not Found: " in written
        for secret in secrets_of(route):
            assert secret not in written
        if not route.query:
            assert kept(route) in written

    @ROUTES
    def test_a_traceback_that_quotes_the_address(
        self, route: SecretRoute, every_handler: io.StringIO
    ) -> None:
        url = address(route)
        try:
            raise ValueError(f"cannot read {url}")
        except ValueError:
            logging.getLogger("django.request").exception("Internal Server Error: %s", "/x/")
        written = every_handler.getvalue()
        assert "ValueError: cannot read" in written
        for secret in secrets_of(route):
            assert secret not in written


class TestTheProcessLogs:
    def test_every_handler_masks(self) -> None:
        bare = [
            f"{name}: {handler!r}"
            for name, handler in _application_handlers()
            if not any(isinstance(f, log_redaction.RedactSecrets) for f in handler.filters)
        ]
        assert bare == []

    def test_gunicorn_installs_the_mask_on_both_its_logs(self) -> None:
        cfg = Config()
        cfg.set("accesslog", "-")
        cfg.set("errorlog", "-")
        logger = Logger(cfg)
        for log in (logger.error_log, logger.access_log):
            assert log.handlers
            for handler in log.handlers:
                assert any(isinstance(f, log_redaction.RedactSecrets) for f in handler.filters)
        logger.reopen_files()
        logger.setup(cfg)  # what gunicorn does on a reload: the mask stays, once
        for handler in logger.error_log.handlers:
            assert sum(isinstance(f, log_redaction.RedactSecrets) for f in handler.filters) == 1

    def test_django_writes_through_the_root_handler_only(self) -> None:
        # Django's defaults would add a console handler with DEBUG on, and a mail handler.
        assert logging.getLogger("django").handlers == []
        assert logging.getLogger("django").propagate

    def test_the_task_worker_writes_through_the_root_handler(self) -> None:
        import django_q.conf  # noqa: F401 - the module that would add its own handler

        worker = logging.getLogger("django-q")
        assert all(
            any(isinstance(f, log_redaction.RedactSecrets) for f in h.filters)
            for h in worker.handlers
        )
        assert worker.handlers or worker.propagate

    @pytest.mark.django_db
    @override_settings(DEBUG=True)
    def test_with_debug_on_no_copy_is_written_in_clear(self, every_handler: io.StringIO) -> None:
        url = reverse("instance-invitation", kwargs={"token": SAMPLES["token"]})
        Client().get(url)
        written = every_handler.getvalue()
        assert "/join/***/" in written
        assert SAMPLES["token"] not in written

    @pytest.mark.django_db
    @pytest.mark.parametrize("name", ["instance-invitation", "invitation"])
    def test_a_404_on_an_invitation_is_logged_without_its_secret(
        self, name: str, every_handler: io.StringIO
    ) -> None:
        url = reverse(name, kwargs={"token": SAMPLES["token"]})
        assert Client().get(url).status_code == 404
        written = every_handler.getvalue()
        assert "Not Found: " in written
        assert SAMPLES["token"] not in written


class TestTheMask:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("/join/abc_DEF-123/", "/join/***/"),
            ("%2Fjoin%2Fabc_DEF-123%2F", "%2Fjoin%2F***%2F"),
            ("/accounts/confirm-email/Mg%3A1t%3AZx9/", "/accounts/confirm-email/***/"),
            ("/accounts/password/reset/key/k9-abc-def/", "/accounts/password/reset/key/***/"),
            ("/invitations/tok?next=/a/", "/invitations/***?next=/a/"),
            ("/app/join/tok/", "/app/join/***/"),
            (
                "/accounts/oidc/x/login/callback/?state=s&code=c&iss=https://id.example.com",
                "/accounts/oidc/x/login/callback/?state=***&code=***&iss=https://id.example.com",
            ),
            ("/joined/", "/joined/"),
            ("/join/", "/join/"),
            ("/accounts/confirm-email/", "/accounts/confirm-email/"),
            ("/accounts/oidc/x/login/?process=login", "/accounts/oidc/x/login/?process=login"),
        ],
    )
    def test_the_secret_only(self, text: str, expected: str) -> None:
        assert log_redaction.redact(text) == expected

    @ROUTES
    def test_masking_twice_changes_nothing(self, route: SecretRoute) -> None:
        once = log_redaction.redact(address(route))
        assert log_redaction.redact(once) == once


def _variants(route: SecretRoute) -> dict[str, str]:
    """Other ways to write the address of a path route that the application still answers to,
    or answers 404 to: the secret is in the log line all the same."""
    url = address(route)
    first = route.prefix[0]
    encoded_first = f"%{ord(first[0]):02X}" + first[1:]
    return {
        "as reversed": url,
        "without the suffix": url.removesuffix(route.suffix),
        "without the final slash": url.rstrip("/"),
        "one more segment": url.rstrip("/") + "/more/",
        "upper case": url.upper(),
        "an encoded letter in the prefix": url.replace(first, encoded_first, 1),
    }


PATH_ROUTES = [route for route in SECRET_ROUTES if not route.query]
VARIANTS = pytest.mark.parametrize(
    ("route", "variant"),
    [(route, name) for route in PATH_ROUTES for name in _variants(route)],
    ids=lambda v: v.url_name if isinstance(v, SecretRoute) else v,
)


class TestEveryWayToWriteTheAddress:
    @VARIANTS
    def test_the_gunicorn_access_line(
        self, route: SecretRoute, variant: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        out = gunicorn_access_line(capsys, _variants(route)[variant])
        for secret in secrets_of(route):
            assert secret.lower() not in out.lower()
        assert MASK in out

    @VARIANTS
    def test_the_django_request_warning(
        self, route: SecretRoute, variant: str, every_handler: io.StringIO
    ) -> None:
        log_response("Not Found: %s", _variants(route)[variant], response=HttpResponseNotFound())
        written = every_handler.getvalue()
        assert "Not Found: " in written
        for secret in secrets_of(route):
            assert secret.lower() not in written.lower()

    def test_the_feed_without_its_suffix_is_masked_in_the_real_access_line(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        token = SAMPLES["token"]
        out = gunicorn_access_line(capsys, f"/calendar/feed/{token}")
        assert '"GET /calendar/feed/*** HTTP/1.1" 404' in out
        assert token not in out

    @pytest.mark.django_db
    def test_the_feed_without_its_suffix_is_masked_in_django_request(
        self, every_handler: io.StringIO
    ) -> None:
        token = SAMPLES["token"]
        assert Client().get(f"/calendar/feed/{token}").status_code == 404
        written = every_handler.getvalue()
        assert "Not Found: /calendar/feed/***" in written
        assert token not in written


CALLBACK = "/accounts/oidc/example/login/callback/"


class TestEncodedQueryKeysAndNext:
    @pytest.mark.parametrize(
        "query",
        [
            "%63ode={c}&state={s}",
            "code={c}&%73tate={s}",
            "%43ODE={c}&%53tate={s}",
            "%2563ode={c}&%2573tate={s}",
            "co%64e={c}&state={s}",
        ],
    )
    def test_the_callback_with_an_encoded_parameter_name(
        self, query: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code, state = QUERY_SAMPLES["code"], QUERY_SAMPLES["state"]
        out = gunicorn_access_line(capsys, f"{CALLBACK}?" + query.format(c=code, s=state))
        assert code not in out
        assert state not in out
        assert out.count("=***") >= 4  # request line, Referer; query atoms are not in the default

    @pytest.mark.parametrize(
        "value",
        [
            "/join/{t}/",
            "%2Fjoin%2F{t}%2F",
            "%252Fjoin%252F{t}%252F",
            "%25252Fjoin%25252F{t}",
            "%252Finvitations%252F{t}",
            "%252Faccounts%252Fconfirm-email%252F{t}%252F",
        ],
    )
    @pytest.mark.parametrize("name", ["next", "%6Eext", "NEXT"])
    def test_a_next_that_carries_an_address(
        self, name: str, value: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        token = SAMPLES["token"]
        url = f"/accounts/oidc/example/login/?{name}={value.format(t=token)}&process=login"
        out = gunicorn_access_line(capsys, url)
        assert token not in out
        assert "process=login" in out

    def test_a_next_that_carries_nothing_secret_is_kept(self) -> None:
        text = "/accounts/login/?next=%252Ftoday%252F&x=1"
        assert log_redaction.redact(text) == text

    def test_a_next_encoded_beyond_the_limit_is_masked(self) -> None:
        value = "/join/tok"
        for _ in range(12):
            value = value.replace("%", "%25").replace("/", "%2F")
        assert log_redaction.redact(f"/login/?next={value}") == "/login/?next=***"

    def test_the_django_request_warning_with_a_double_encoded_next(
        self, every_handler: io.StringIO
    ) -> None:
        token = SAMPLES["token"]
        log_response(
            "Not Found: %s", f"/x/?next=%252Fjoin%252F{token}", response=HttpResponseNotFound()
        )
        assert token not in every_handler.getvalue()
