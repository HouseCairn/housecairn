"""Encrypt the TOTP secrets and the recovery code seeds already stored (docs/adr/0101).

Forward, every value in the clear is sealed; a value that already carries the prefix of
`instance.crypto.AUTHENTICATORS` is left as it is, so running it again changes nothing.
Backward, every sealed value is opened again; one that no key of the instance opens stops
the migration rather than being left for the former code to read as a secret in the clear.
"""

from typing import Any

from django.db import migrations

from housecairn.instance.crypto import AUTHENTICATORS, SecretUnreadableError

# The values django-allauth 65 passes through `encrypt` and `decrypt` of its MFA adapter.
_FIELDS = {"totp": ("secret",), "recovery_codes": ("seed",)}
_LISTS = {"recovery_codes": ("migrated_codes",)}


def _convert(data: dict[str, Any], kind: str, change: Any) -> bool:
    changed = False
    for name in _FIELDS.get(kind, ()):
        value = data.get(name)
        if isinstance(value, str):
            new = change(value)
            changed |= new != value
            data[name] = new
    for name in _LISTS.get(kind, ()):
        values = data.get(name)
        if isinstance(values, list):
            new_list = [change(v) if isinstance(v, str) else v for v in values]
            changed |= new_list != values
            data[name] = new_list
    return changed


def seal(value: str) -> str:
    return value if AUTHENTICATORS.is_sealed(value) else AUTHENTICATORS.encrypt(value)


def unseal(value: str) -> str:
    if not AUTHENTICATORS.is_sealed(value):
        return value
    try:
        return AUTHENTICATORS.decrypt(value)
    except SecretUnreadableError as exc:
        raise RuntimeError(
            "An authenticator secret cannot be decrypted with SECRET_KEY or "
            "SECRET_KEY_FALLBACKS: start with the key it was sealed with to undo this migration."
        ) from exc


def _apply(apps: Any, change: Any) -> None:
    authenticator = apps.get_model("mfa", "Authenticator")
    for row in authenticator.objects.filter(type__in=list(_FIELDS)).iterator():
        data = dict(row.data or {})
        if _convert(data, row.type, change):
            row.data = data
            row.save(update_fields=["data"])


def encrypt_secrets(apps: Any, schema_editor: Any) -> None:
    _apply(apps, seal)


def decrypt_secrets(apps: Any, schema_editor: Any) -> None:
    _apply(apps, unseal)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0007_totp_step"),
        ("mfa", "0003_authenticator_type_uniq"),
    ]

    operations = [
        migrations.RunPython(encrypt_secrets, decrypt_secrets),
    ]
