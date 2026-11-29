"""Django's message storage, its cookie named like the other cookies (docs/adr/0099).

Django keeps the messages for the next page in a cookie named `messages`, then in the
session when they do not fit. The cookie takes the name `settings.HOUSECAIRN_MESSAGES_COOKIE_NAME`,
`__Host-messages` at the root over HTTPS; its flags stay Django's (those of the session cookie).
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.contrib.messages.storage import cookie, fallback, session


class CookieStorage(cookie.CookieStorage):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.cookie_name = settings.HOUSECAIRN_MESSAGES_COOKIE_NAME


class FallbackStorage(fallback.FallbackStorage):
    storage_classes = (CookieStorage, session.SessionStorage)
