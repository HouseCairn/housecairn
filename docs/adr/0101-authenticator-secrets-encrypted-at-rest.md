# 0101. The secrets of the authenticator app and of the recovery codes are encrypted at rest

- Status: accepted
- Date: 2026-11-29

## Context

ASVS 5.0 V6.5.2 (level 2) asks that the secret a lookup secret, such as a recovery code, is
checked against be stored hashed or encrypted. django-allauth derives the ten recovery codes
of an account from a random seed (`RecoveryCodes.generate_codes`, HMAC-SHA1 of the seed), and
checks the codes of the authenticator app against a TOTP secret. Its default MFA adapter
stores both as they are: whoever read the database, or a copy of it in a backup, could make
every recovery code and every code of the app of every account.

Hashing is not possible: the seed must be read back to make the codes, and the TOTP secret
to check a code. django-allauth leaves a hook for this, `encrypt` and `decrypt` of the MFA
adapter. In django-allauth 65.21.1, the version of `uv.lock`, exactly these values pass
through it:

- the TOTP secret, `Authenticator.data["secret"]` of an authenticator of type `totp`
  (`TOTP.activate` seals it, `TOTP.validate_code` opens it);
- the seed of the recovery codes, `data["seed"]` of an authenticator of type
  `recovery_codes` (`RecoveryCodes.activate` and `generate_codes`);
- the codes brought over from another library, `data["migrated_codes"]` of the same
  authenticator, each code on its own (`_get_migrated_codes`). HouseCairn writes none; the
  migration below seals them all the same, since django-allauth opens them with `decrypt`.

Nothing else: the used-code mask, the date the codes were viewed, and the public keys of
passkeys and security keys are no secret, and are not passed through the hook.

HouseCairn already encrypts the secrets of its settings (ADR 0035): Fernet with a key derived
by HKDF-SHA256 from `SECRET_KEY`, a `MultiFernet` over `SECRET_KEY` and
`SECRET_KEY_FALLBACKS`, behind a `v1:` prefix. ASVS V11.1.1 noted that this context is the
only one, so that one derived key served every stored secret.

## Decision

**The MFA adapter of HouseCairn encrypts what django-allauth passes to it**, with the
encryption of the instance secrets and a key of its own. The decision is the maintainer's.

- **A use, a key.** `instance.crypto` now names each use by a `Purpose`: a prefix in the
  database and an HKDF context. The settings keep theirs (`v1:`,
  `housecairn instance settings secrets v1`); the secrets of the authenticators get
  `mfa1:` and `housecairn mfa authenticator secrets v1`. The same `SECRET_KEY` gives two
  unrelated keys: a value sealed for one use cannot be opened as the other, and the prefix
  says which use a value belongs to.
- **The hook.** `accounts.mfa.MFAAdapter.encrypt` and `decrypt` call that use. `decrypt`
  never returns a stored value as it is: a value without the prefix, or one that no key of
  the instance opens, raises `SecretUnreadableError`. Returning something would check codes
  against a known value (an empty or a guessed secret makes codes anyone can compute).
- **A secret that no key opens refuses the code, without an error.** The forms that check a
  code (`_UsedOnce`, ADR 0098) treat it as a wrong code: counted against the limit of
  failed tries, and the sign-in goes on with the other factors of the account. The screens
  of the recovery codes do not fail either: the adapter raises `UnreadableFactorError`,
  which a template renders empty (`silent_variable_failure`), so **Account security**
  counts no code and offers new ones; the pages that show, download or generate the codes
  are ours at the addresses of django-allauth (`accounts.mfa`, as for the removal of a key in
  ADR 0098), and lead to the generation of new codes with the reason.
- **The values stored before are sealed by a data migration**, `accounts.0008`. It seals each
  value in the clear and leaves a value that already has the prefix: run twice, it changes
  nothing. Backward, it opens each sealed value again; one that no key opens stops the
  migration with a message, rather than leaving a sealed value that the former code would
  read as a secret in the clear.
- **Rotation is the one of `SECRET_KEY`.** A value sealed with a key in
  `SECRET_KEY_FALLBACKS` is still read. Nothing is sealed again on its own: a secret takes
  the new key when the person sets the app or makes new codes.

## Consequences

- A copy of the database, or a backup without the secret key (ADR 0060), gives neither the
  recovery codes nor the codes of the app.
- **Losing the key now loses these factors too.** Removed from `SECRET_KEY_FALLBACKS`, or
  with an instance restored under another key, the former key leaves the authenticator apps
  and the recovery codes of every account unreadable: their codes are refused. Passkeys and
  security keys keep working, as their keys are public. A person with no other factor
  cannot finish signing in; the operator of the machine removes their app and codes with
  `manage.py shell`, and they set them again. Keep the former key in
  `SECRET_KEY_FALLBACKS` until everyone has set them again, or keep it for good.
- The fingerprint django-allauth makes for a trusted browser reads the stored seed. That
  feature is off in HouseCairn (`MFA_TRUST_ENABLED` is not set); were it turned on, the
  migration and every new set of codes would end the trust given before.
- **ASVS.** V6.5.2 is met in part: the seed of the recovery codes is encrypted rather than
  hashed since it must be read back, and the requirement asks for a salted hash of lookup
  secrets under 112 bits (the checklist says so). V11.1.1 is met in part: the secrets of the
  authenticators have a key of their own, still derived from the one `SECRET_KEY`.
- A later version of django-allauth that passes another value through the hook gets it
  encrypted as well; one that stores a new secret without the hook does not. The tests read
  the stored values of a TOTP and of recovery codes, so that the second case shows.
