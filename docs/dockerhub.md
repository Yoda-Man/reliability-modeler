![Reliability Modeler](https://raw.githubusercontent.com/Yoda-Man/reliability-modeler/main/docs/banner.png)

**Reliability Modeler** pulls your errors from Sentry, tells you whether reliability is improving, forecasts the failures still to come, and ranks the bugs to fix first. It is self-hosted, open source (MIT) and ready for AI agents.

![Dashboard](https://raw.githubusercontent.com/Yoda-Man/reliability-modeler/main/docs/screenshots/dashboard.png)

## What you get

- **Top issues**: one row per Sentry issue, with its share of all failures, location and a link to Sentry.
- **Reliability forecasts**: Goel-Okumoto and Musa-Okumoto growth models, with MTBF and the failures to expect in the period you choose. If no model fits your data, it says so.
- **Failure network**: which kinds of failure occur together or follow one another, and which are the most connected.
- **Trends**: MTBF and failure rate across runs, for each project.
- **AI agents**: an MCP server gives Claude Code, Codex and other clients the ranked issues and stack traces.

## Images

Run both together. Browsers only ever talk to the UI.

| Image | Role | Port |
|---|---|---|
| [`trustaldo/reliability-modeler-ui`](https://hub.docker.com/r/trustaldo/reliability-modeler-ui) | Web dashboard, login and API proxy (Next.js) | 3000, published |
| [`trustaldo/reliability-modeler-api`](https://hub.docker.com/r/trustaldo/reliability-modeler-api) | Analysis engine and REST/GraphQL API (FastAPI) | 8000, internal only |

**Tags:** `latest` and one tag per release, such as `2.17.0`. Pin a release in production.
**Platforms:** `linux/amd64`, `linux/arm64`

## Quick start

You need Docker with Compose. In an empty folder:

```bash
curl -fsSLO https://raw.githubusercontent.com/Yoda-Man/reliability-modeler/main/docker-compose.yml

cat > .env <<ENV
RELIABILITY_API_KEY=$(openssl rand -hex 32)
UI_PASSWORD=$(openssl rand -hex 12)
ENV

docker compose up -d
grep UI_PASSWORD .env
```

Open <http://localhost:3000> and sign in as `admin` with that password. On the **Sentry** page, paste a Sentry personal token (scopes `event:read`, `project:read`, `org:read`), pick a project and choose **Pull & Analyze**.

## Configuration

| Variable | Required | Purpose |
|---|---|---|
| `RELIABILITY_API_KEY` | yes | Secret shared by the UI and the API |
| `UI_PASSWORD` | yes | Password for the web login |
| `UI_USERNAME` | no | Login name (default `admin`) |
| `UI_PORT` | no | Host port (default `3000`) |
| `SENTRY_AUTH_TOKEN` | no | Sentry token, instead of connecting it in the UI |
| `SENTRY_BASE_URL` | no | Self-hosted Sentry only; US and EU regions are found automatically |
| `RETENTION_DAYS` | no | Days to keep results (default `90`, `0` keeps everything) |
| `IMAGE_TAG` | no | Release to run (default `latest`) |

[All settings](https://github.com/Yoda-Man/reliability-modeler/blob/main/.env.example)

**Your data** lives in two volumes: `output_data` (results) and `config_data` (settings, failure categories and any token saved in the UI). Back up both.

## Security

- Login on the UI, and an API key on every API route except the health checks.
- Both containers run as non-root users. The Compose file drops all Linux capabilities and publishes only the UI.
- Stack traces are read from Sentry on demand and never stored. Local variables and user details are left out.
- Built for an internal network or VPN. Put HTTPS in front before exposing it more widely.

## Links

[Source code](https://github.com/Yoda-Man/reliability-modeler) · [User manual](https://github.com/Yoda-Man/reliability-modeler/blob/main/USER_MANUAL.md) · [Operations runbook](https://github.com/Yoda-Man/reliability-modeler/blob/main/RUNBOOK.md) · [Changelog](https://github.com/Yoda-Man/reliability-modeler/blob/main/CHANGELOG.md) · [Report a problem](https://github.com/Yoda-Man/reliability-modeler/issues)

Maintained by Marwa Trust Mutemasango. MIT licensed.
