# Sign-in providers

The OpenID Connect providers of the instance, reached from **Instance administration**.
Administrators only; anyone else gets a 404. See [Single sign-on](../administration/oidc.md).

- **Set by variables**: the provider of the `OIDC_*` variables, read only, with its issuer, client
  identifier, whether a client secret is set, and the number of linked accounts.
- **Declared here**: one row per provider, enabled or disabled; a row opens the provider.
- **Add a provider**: identifier, name, issuer, client identifier, client secret, PKCE and
  Enabled. The redirect URI to register at the provider is shown below the fields.

The page of a provider shows its redirect URI, the accounts linked to it and the homes that
require it. Leave the client secret empty to keep the stored one, unless you change the issuer: enter it again then. **Test the issuer** checks the
issuer typed and saves nothing. **Delete** is refused while a home requires the provider: disable
it instead.

Saving or deleting asks you to have signed in within the last five minutes. You cannot disable or
delete your own last way to sign in. An identity never joins an existing account by its address:
each person links it once signed in.
