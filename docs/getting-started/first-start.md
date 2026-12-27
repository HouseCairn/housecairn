# First start

HouseCairn creates no account and has no default password. Until it has an administrator, it
writes a one-time code in its log at each start. You use that code to create the first
account. The steps below follow this order: read the code, create the administrator, then
create your home.

This page assumes you [installed HouseCairn](install.md) and that the container is **healthy**.

## 1. Read the code in the log

```sh
docker compose logs housecairn | grep -A4 "no administrator yet"
```

It looks like this:

```text
HouseCairn has no administrator yet.
  Open https://home.example.com/setup/
  First-account code: 7QKF-3MZB-XJ2D-VR5L-HN6P-WT4C-ES8A-YG3U
  The code works once and expires in 60 minutes; a new one is written
  at each start, or by running: manage setup_code
```

The address comes from `HOUSECAIRN_SITE_URL`. If you did not set it, the log says "on the
address of your instance": add `/setup/` to the address of your server.

- **The code expired?** A new one is written at each start. Without restarting, run
  `docker compose exec housecairn python -m housecairn.entrypoint manage setup_code`.
- **Running as a Home Assistant add-on?** The log is the **Log** tab of the add-on. It has no
  command line, so this screen is the way to create the first account.

## 2. Create the administrator

Open the address, then give the code, your name, your email address and a password. HouseCairn
creates the administrator account and signs you in. See [First account](../screens/first-account.md).

The code works once. If it is refused because of the address or the password, it stays usable
until it expires.

## 3. Create your home

The administrator account goes straight to [Add a home](../screens/new-home.md). It asks three
short questions: the name of the home, its rooms, and its common equipment. The rooms and the equipment can be skipped and opened again later; the name is needed to make the home. The home then opens on **To do**, with its upkeep tasks
already dated. [Set up my home in 10 minutes](../i-want/set-up-home.md) goes through it.

Then invite the people of your household from the [household](../screens/household.md#invite-someone)
screen. Sign-up from the web page stays closed unless you set `HOUSECAIRN_SIGNUP_OPEN=true`, so
people join by invitation. An account with no home sees a welcome page with **Add a home**.

## Other ways to make the first administrator

### Single sign-on (OpenID Connect)

Set `OIDC_SERVER_URL`, `OIDC_CLIENT_ID` and `OIDC_CLIENT_SECRET`, and preferably
`HOUSECAIRN_BOOTSTRAP_ADMIN_EMAIL`. The first person to sign in through the provider becomes
the administrator. If the address is set, only an identity with that verified address can. See
[Single sign-on](../administration/oidc.md).

The first-account screen and single sign-on both create the first administrator, and the first
to do it closes the other. If you rely on single sign-on, set `HOUSECAIRN_SETUP_SCREEN=false`.
Then nobody who can read the log can create an administrator before you sign in.

### A local account from the command line

```sh
docker compose exec housecairn python -m housecairn.entrypoint manage createsuperuser
```

This also closes the first-account screen. To switch the screen off without creating an
account, set `HOUSECAIRN_SETUP_SCREEN=false`. It is never available once an administrator
exists.

## Later sign-ins

Open the address of your server and sign in with your account.
