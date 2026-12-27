# Install with Docker Compose

HouseCairn ships as a single container image, `ghcr.io/housecairn/housecairn`, for
`linux/amd64` and `linux/arm64`. It holds the web server, the background worker and the
static files. Everything it writes goes to one volume, `/data`.

On Coolify, use its own Compose file instead: see [Deploy with Coolify](../administration/coolify.md).

The steps, in order: check the requirements, fetch the two files, edit the settings, start the
container, point your reverse proxy at it, then check that it answers.

## Requirements

- A machine with Docker Engine 25.0 or later and the Compose plugin (`docker compose`)
  2.24.0 or later. Check with `docker version --format '{{.Server.Version}}'` and
  `docker compose version`.
  - Engine 25.0 is needed for the health check of the image, which runs every 2 seconds
    while the container starts
    ([`--start-interval`](https://docs.docker.com/reference/dockerfile/#healthcheck)).
  - Compose 2.24.0 is needed because the example `compose.yaml` marks `deploy/postgres.env` as
    optional
    ([`required: false`](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/#use-the-env_file-attribute)).
- A host name for HouseCairn, such as `housecairn.example.com`, that points to your machine.
- A reverse proxy that serves that name over HTTPS (Caddy, Traefik, nginx...). HouseCairn
  listens on plain HTTP, port 8000, and redirects every request to HTTPS. It expects the
  proxy to set `X-Forwarded-Proto`. See [Reverse proxy](../administration/reverse-proxy.md).

## Get the files

Fetch `compose.yaml` and `deploy/production.env.example` from the repository, in the same
layout:

```sh
mkdir -p housecairn/deploy && cd housecairn
curl -fsSLO https://raw.githubusercontent.com/HouseCairn/housecairn/main/compose.yaml
curl -fsSL -o deploy/production.env \
  https://raw.githubusercontent.com/HouseCairn/housecairn/main/deploy/production.env.example
```

## Set your address and key

Edit `deploy/production.env`. Replace `housecairn.example.com` with your own host name in three
places. The form is not the same in each:

| Variable | Value | Why |
| --- | --- | --- |
| `ALLOWED_HOSTS` | `housecairn.example.com`, the name alone | The names the server answers to. |
| `CSRF_TRUSTED_ORIGINS` | `https://housecairn.example.com`, with `https://` | The addresses that may send forms. A value without `https://` is refused. |
| `HOUSECAIRN_SITE_URL` | `https://housecairn.example.com`, with `https://` | The links of emails and of printed QR labels. It is also the address the first-account message shows. |

A wrong `ALLOWED_HOSTS` gets a "refused host name" page; a wrong `CSRF_TRUSTED_ORIGINS` makes every form refused. The full list is in
[Environment variables](../administration/variables.md).

Then set the key and the proxy:

- **`SECRET_KEY`**: a key of your own, made with
  `python -c "import secrets; print(secrets.token_urlsafe(50))"`. It encrypts the secrets
  stored in the database. [Backups](../administration/backup.md#the-secret-key) leave it out, so
  keep a copy of it apart from them. Left empty, a key is made in `/data/secret_key` at the
  first start: keep a copy of that file apart in the same way.
- **`HOUSECAIRN_FORWARDED_ALLOW_IPS`**: the address of your reverse proxy. Keep `192.0.2.1`
  when the proxy runs on this machine: it is the gateway of the network fixed in
  `compose.yaml`. If the value is wrong, the browser reports too many redirects.

## Pick the version

`compose.yaml` names a released version, pinned by its digest
(`ghcr.io/housecairn/housecairn:X.Y.Z@sha256:...`). To install a later one, change both the
version and the digest. [Verify the image](../security/verify-image.md) before the first start.

## Start it

```sh
docker compose up -d
docker compose ps          # STATUS shows "healthy" after a few seconds
docker compose logs -f housecairn
```

On every start, the container makes the secret key if it is missing, applies the database
migrations, then starts the web server (two processes by default) and the task worker. If
either stops, the container stops and Compose restarts it.

## Point your reverse proxy at it

Send your host name to `http://127.0.0.1:8000`. To run the proxy itself in Compose (Caddy or
Traefik), use the example in
[Reverse proxy](../administration/reverse-proxy.md#caddy-or-traefik-in-docker-compose). It also
gives the value of `HOUSECAIRN_FORWARDED_ALLOW_IPS` for each case.

## Check that it works

1. `docker compose ps` shows **healthy**.
2. Open `https://housecairn.example.com/healthz` in a browser, with your own name. The page
   answers `{"status": "ok"}`.
3. Open `https://housecairn.example.com/` with your own name. You see the sign-in page, without a
   certificate warning.

If the browser reports too many redirects, check `HOUSECAIRN_FORWARDED_ALLOW_IPS`. If a form
refuses you, check `CSRF_TRUSTED_ORIGINS`.

## What comes next

While HouseCairn has no administrator, it writes a one-time code in its log. Go on with
[First start](first-start.md): create the administrator, then your home.
