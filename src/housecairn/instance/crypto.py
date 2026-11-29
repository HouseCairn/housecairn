"""Encryption at rest of the secrets kept in the database (docs/adr/0035, docs/adr/0101).

The key is derived from the instance's `SECRET_KEY`, never stored. If the key changes the
stored secrets can no longer be read: they are then treated as not set, and the
administrator enters them again. `SECRET_KEY_FALLBACKS` lets a rotation keep them.

Each use has its own key: HKDF derives it from `SECRET_KEY` with a context string of that
use, and the stored value starts with a prefix of that use. A value sealed for one use is
never read by another.
"""

import base64
from dataclasses import dataclass
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings


class SecretUnreadableError(Exception):
    """The stored secret was encrypted with a key the instance no longer has."""


def _derive(key: str, info: bytes) -> Fernet:
    raw = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(key.encode())
    return Fernet(base64.urlsafe_b64encode(raw))


@lru_cache(maxsize=8)
def _cipher(keys: tuple[str, ...], info: bytes) -> MultiFernet:
    return MultiFernet([_derive(k, info) for k in keys])


def _keys() -> tuple[str, ...]:
    return (str(settings.SECRET_KEY), *(str(k) for k in settings.SECRET_KEY_FALLBACKS))


@dataclass(frozen=True)
class Purpose:
    """One use of the encryption: its prefix in the database and its HKDF context."""

    prefix: str
    info: bytes

    def is_sealed(self, stored: str) -> bool:
        """Whether `stored` is a value of this use, as opposed to a value in the clear."""
        return stored.startswith(self.prefix)

    def encrypt(self, plain: str) -> str:
        token = _cipher(_keys(), self.info).encrypt(plain.encode())
        return self.prefix + token.decode("ascii")

    def decrypt(self, stored: str) -> str:
        if not self.is_sealed(stored):
            raise SecretUnreadableError
        try:
            token = stored[len(self.prefix) :].encode("ascii")
            return _cipher(_keys(), self.info).decrypt(token).decode()
        except (InvalidToken, UnicodeError) as exc:
            raise SecretUnreadableError from exc


# The secrets of the instance settings, of the sign-in providers and of the notifications.
SETTINGS = Purpose(prefix="v1:", info=b"housecairn instance settings secrets v1")
# The TOTP secrets and the recovery code seeds of django-allauth (accounts.mfa).
AUTHENTICATORS = Purpose(prefix="mfa1:", info=b"housecairn mfa authenticator secrets v1")

PREFIX = SETTINGS.prefix


def encrypt(plain: str) -> str:
    return SETTINGS.encrypt(plain)


def decrypt(stored: str) -> str:
    return SETTINGS.decrypt(stored)
