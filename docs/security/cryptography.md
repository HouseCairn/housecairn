# Cryptography

Every use of cryptography in HouseCairn, with its algorithm, its key, where it
lives in the code and how the key is rotated. HouseCairn writes no cipher of its
own: it uses Django, [cryptography](https://cryptography.io/), django-allauth and
django-oauth-toolkit. TLS is left to the reverse proxy.

## Inventory

| Use | Algorithm and parameters | Key or secret | Where |
| --- | --- | --- | --- |
| Passwords | PBKDF2-HMAC-SHA256, 1,000,000 iterations, random salt (Django 5.2 default); a stored digest with fewer iterations is upgraded at the next sign-in. | None: one salt per password. | Django's `PBKDF2PasswordHasher`; rules in `src/housecairn/settings.py` (`AUTH_PASSWORD_VALIDATORS`) |
| Sessions, password reset links, signed values | HMAC-SHA256 (Django signing). | `SECRET_KEY`, then `SECRET_KEY_FALLBACKS`. | Django; `src/housecairn/settings.py` |
| Secrets at rest: SMTP password, client secrets of sign-in providers, notification channel addresses, Web Push private key and browser endpoints | Fernet (AES-128-CBC with HMAC-SHA256), behind a `v1:` prefix; key derived by HKDF-SHA256 with the context string `housecairn instance settings secrets v1`. | Derived from `SECRET_KEY` and each of `SECRET_KEY_FALLBACKS`, never stored. | `src/housecairn/instance/crypto.py`; callers in `src/housecairn/instance/settings_services.py`, `src/housecairn/instance/providers.py`, `src/housecairn/notifications/outbound.py`, `src/housecairn/notifications/devices.py` |
| API tokens (`hc_`) | 256 random bits (`secrets.token_urlsafe(32)`); only the SHA-256 digest is stored. | The token itself, shown once. | `src/housecairn/apitokens/services.py` |
| OAuth access (`hca_`) and refresh (`hcr_`) tokens of the mobile app | 256 random bits each; stored as SHA-256 digests. | The tokens, held by the app. | `src/housecairn/apitokens/oauth.py` |
| Calendar feed addresses, invitation links | 256 random bits; only the SHA-256 digest is stored. | The address or the link. | `src/housecairn/calendar/feeds.py`, `src/housecairn/homes/models.py` |
| OAuth authorization of the mobile app | Authorization code with PKCE, S256 only, valid 60 seconds. | Code verifier of the app. | `src/housecairn/settings.py` (`OAUTH2_PROVIDER`), [ADR 0078](../adr/0078-oauth-2-with-pkce-for-the-mobile-app.md) |
| Sign-in with an OpenID Connect provider | Authorization code with PKCE; ID token checked by django-allauth against the provider's keys. | Client secret of the provider (encrypted at rest when entered in the interface). | `src/housecairn/settings.py` (`SOCIALACCOUNT_PROVIDERS`), `src/housecairn/instance/providers.py`, [ADR 0021](../adr/0021-per-home-single-sign-on.md), [ADR 0041](../adr/0041-sign-in-providers-in-the-interface.md) |
| Secrets of the second factors: TOTP secret, seed of the recovery codes | Fernet, behind an `mfa1:` prefix; key derived by HKDF-SHA256 with its own context string, `housecairn mfa authenticator secrets v1`, so that it is not the key of the other stored secrets. | Derived from `SECRET_KEY` and each of `SECRET_KEY_FALLBACKS`, never stored. | `src/housecairn/instance/crypto.py` (`AUTHENTICATORS`), `src/housecairn/accounts/mfa.py` (`MFAAdapter.encrypt`, `decrypt`), migration `accounts.0008`, [ADR 0100](../adr/0100-authenticator-secrets-encrypted-at-rest.md) |
| Authenticator app codes | TOTP (RFC 6238), HMAC-SHA1, 6 digits, 30 seconds (django-allauth defaults). | A secret per person, encrypted at rest. | `allauth.mfa`; `src/housecairn/settings.py` (`MFA_*`) |
| Recovery codes | 10 codes derived by django-allauth from a secret per person (HMAC-SHA1 of a seed of 40 random bytes). | That seed, encrypted at rest. | `allauth.mfa` |
| Passkeys and security keys | WebAuthn: public key signatures checked by django-allauth (fido2); the private key never leaves the device. | The public key of each credential. | `allauth.mfa`; [ADR 0018](../adr/0018-sign-in-page-and-passkeys.md) |
| Notifications on the device | Web Push: message encryption `aes128gcm` (RFC 8291, ECDH P-256, HKDF-SHA256, AES-128-GCM) and VAPID (RFC 8292, ES256). | The instance's VAPID key pair (private key encrypted at rest), the keys of each browser. | `src/housecairn/notifications/webpush.py`, `src/housecairn/notifications/models.py`, [ADR 0066](../adr/0066-notifications-on-the-device-by-web-push.md) |
| Generated secret key | 50 random bytes (`secrets.token_urlsafe(50)`) in `/data/secret_key`, mode 600, when `SECRET_KEY` is not set. | `SECRET_KEY`. | `src/housecairn/entrypoint.py`, [ADR 0060](../adr/0060-secret-key-apart-from-the-backups.md) |
| Integrity of archives and files | SHA-256 digests of the parts of an export, of a backup and of the files of the sync API. | None. | `src/housecairn/instance/management/commands/backup_instance.py`, `src/housecairn/sync/files.py`, [ADR 0048](../adr/0048-export-format-and-restore.md) |
| Outgoing TLS | The default context of Python, certificates checked; the guarded fetch of link previews and Web Push also refuses anything below TLS 1.2. | Trust store of the image. | `src/housecairn/core/netguard.py`, `src/housecairn/settings.py` (`EMAIL_USE_TLS`, `EMAIL_USE_SSL`) |
| Incoming TLS | Terminated by the reverse proxy; HouseCairn sets HSTS and secure cookies. | The proxy's certificate. | [Reverse proxy](../administration/reverse-proxy.md), [ADR 0012](../adr/0012-configuration-and-security-defaults.md) |
| Image signature | Sigstore keyless signature of the build provenance and of the SBOM, by GitHub's attestations. | A short-lived certificate of the workflow's identity. | `.github/workflows/image.yml`, [Verify the image](verify-image.md), [ADR 0015](../adr/0015-container-image-and-publication.md) |

Random values come from `secrets`, the operating system's generator.

Each use of the encryption at rest has its own key: HKDF derives it from `SECRET_KEY` with
the context string of that use, and the stored value starts with the prefix of that use. A
value sealed for one use is never opened as another.

## Rotation

| Key or secret | How to rotate | What it changes |
| --- | --- | --- |
| `SECRET_KEY` | Set a new `SECRET_KEY` and put the old one in `SECRET_KEY_FALLBACKS`, then restart ([Rotate the key](../administration/settings.md#rotate-the-key)). | Signing and encryption use the new key; what the old key made stays readable while it is in `SECRET_KEY_FALLBACKS`. A secret saved again is encrypted with the new key; the secrets of the second factors take it when the person sets the app or makes new recovery codes. Removing the old key makes the secrets saved before unreadable: they are entered again, everyone signs in again, and the authenticator apps and recovery codes set before stop working. |
| SMTP password, client secret of a provider, notification channel | Enter it again in the interface, or change its variable. | The new value replaces the old one. |
| API token | Make a new token, then revoke the old one. | A revoked token answers 401 at once. |
| Tokens of the mobile app | Refresh tokens rotate at each use; end the connection from the account to revoke them all. | The app signs in again. |
| Calendar feed, invitation | Delete the feed or the invitation and make a new one. | The old address or link stops working. |
| Password, TOTP, recovery codes, passkeys | From the account pages, after re-authentication. | The old factor stops working. |
| VAPID key pair | Not rotated by the interface. A new key pair makes every subscribed device unreachable; they are deleted with it. | Devices subscribe again. |
| Image signature | Nothing to rotate: each build gets its own short-lived certificate. | None. |
