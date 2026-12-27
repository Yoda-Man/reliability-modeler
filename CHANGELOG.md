# Changelog

All notable changes to the **Reliability Modeler** project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.17.1] - 2026-12-27

### Changed
- The UI runs on Node.js 26 (long-term support). React 19.3.1, Recharts 3.11.3, Lucide 1.96.0 and Tailwind CSS 4.3.5.
- FastAPI 0.169.0, and refreshed base images. The MCP server uses `mcp` 2.4.1 and `httpx2` 2.18.2; run `pip install -r mcp_server/requirements.txt` again to update it.
- Build and test tools: TypeScript 6, Vite 8, Vitest 5 and jsdom 31. This clears the advisories published for `cross-spawn`, `minimatch` and `vitest`, none of which are part of the images.

### Fixed
- `make push` and the release workflow move `latest` only after both images are published. An interrupted release no longer pairs the API of one version with the UI of another.
- `make hub-docs` says whether Docker Hub rejected the token or its permissions, and ignores stray spaces around the token.

## [2.17.0] - 2026-12-27

The specifications now also cover settings, backups, deployment, history, network queries and the documents themselves. 2.16.0 was never published to Docker Hub, so upgrading from 2.15.0 brings the changes of both.

### Fixed: figures
- **Trends** no longer call runs "Stable (0%)" when they were measured differently and cannot be compared.
- The change in failure rate is computed from unrounded figures. MTBF from 2,000 h to 4,000 h was reported as 20% fewer failures; it is 50%.
- The MTBF chart includes the newest failures.
- The risk landscape leaves out categories whose centrality is unknown, instead of placing them at 0.01.
- The failure rate is right for periods under one hour, MTBF is N/A for a single failure, and small rates and shares no longer show as 0.

### Fixed: reliability
- One damaged record no longer breaks history, trends, briefs or reports. Its unusable figures are left out.
- Archived text can no longer put HTML into a report.
- A taxonomy line without a name or keywords is refused with its line number. It was accepted and then ignored.
- Removing old results accepts 7 to 36,500 days; huge values caused an internal error.
- Invented HTTP methods can no longer grow the metrics without limit.
- `backup.sh` and `restore.sh` use `COMPOSE_PROJECT_NAME` from `.env`, as Compose does.
- The archive returns to the last page that exists after runs expire, and old Sentry list errors disappear.
- Settings, search and page buttons have names for screen readers.

### Changed
- The failure network is described as categories that occur together or follow one another. It never showed cause, and the text no longer says so.
- GraphQL `graphJson` nodes carry `isKeystone` and `isBridge`.

### Documentation
- Every document and in-app page was checked against the code. Among the corrections: error messages that do not exist, wrong causes for "No failure events found", a "Certification Ready V2.8.0" label, and a privacy page that did not mention connected AI agents.
- Tests now compare the documents with the code: versions, settings and defaults, routes, agent tools, make targets and links.

## [2.16.0] - 2026-12-22

The system now has written specifications (`openspec/`), and every scenario in them is tied to a test. Writing them exposed the defects below, none of which the previous 310 tests caught. **Upgrade soon: this release fixes security issues.**

### Security
- **Next.js 16.3.8 -> 16.5.3**, which fixes a critical remote code execution flaw in image optimization.
- **es-toolkit** (used by the charts) updated to fix a high-severity code injection flaw.
- **The Sentry token no longer follows redirects to other servers.** Redirects are only followed on the same server or between sentry.io servers, never to an unencrypted address.
- **Other websites can no longer act with your login.** The UI refuses changes that a browser sends from another site.

### Fixed: figures
- **Quiet time counts.** The observation period now ends when the data is read, not at the last failure. 100 failures on day 1 of 30 gave an MTBF of 0.24 h; it is now 7.2 h. Forecasts start from now. Trend verdicts do not compare earlier runs with new ones.
- **"Expected Failures" replaces "Predicted Residuals".** The old number was a 114-year total for Musa-Okumoto. The new one covers the forecast period you choose.
- **Models are only shown when reliability growth is statistically significant** (Laplace trend test, 95%). Before, purely random failures produced a forecast 46% of the time.
- **Short keywords match words**, so "Validation" is no longer filed under FileSystem because it contains "io".
- Keystones and bridges are only marked when a category stands out, and strong links are no longer treated as long distances.
- Cascade confidence is how often one failure is followed by the other.
- Issue counts cover the analysed period only; shares could add up to more than 100%.

### Fixed: reliability
- Connections that drop while Sentry's answer is being read are retried.
- Projects that cannot be read are named in a warning. If none can be read, the reason is shown instead of "no failures".
- When Ignore rules match everything, the message says so.
- The newest analysis and the order of trends no longer depend on file dates, which a restore can change.
- The default request limit is 120 a minute (was 30, shared by everyone using the UI).
- The UI and API log the same request identifier.

### Changed
- **Python 3.15** and current versions of all Python packages.
- **BREAKING for API clients:** `total_expected_failures` is `null` for Musa-Okumoto. Use the new `expected_failures`.
- The default rules file no longer files "unexpected token" under Authentication. Existing installations keep their own rules.

### Added
- Specifications for 11 capabilities, with a test that fails when a scenario is not covered.
- Logo, banner and Docker Hub overview page (`docs/`), published with `make hub-docs`, and image metadata (title, description, author, license, links).

## [2.15.0] - 2026-10-20

Agent-oriented analysis, driven by a real run in which two errors caused 98% of the failures.

### Added
- **Top issues.** Failures are ranked by Sentry issue (`groupID`, already in the event list, so no extra Sentry calls): count, share, culprit, file location, first/last seen, burst flag, Sentry link. In the ingest response (`top_issues`), `GET /analyses/{id}/issues`, and a **Top Issues** card on the Dashboard.
- **Issue stack traces:** `GET /analyses/{id}/issues/{group_id}/context`.
- **One-call brief for agents:** `GET /analyses/{id}/brief` (verdict, MTBF, best model and expected remaining failures, trend for that source, top issues, keystones, warnings, ignored noise, next steps).
- **Warnings** (`warnings` in the response, amber notes on the Dashboard): catch-all categories hold most failures (with example errors to write rules for); one issue dominates the model; an issue bursts (≥80% of ≥20 events within 24 h); noise was ignored.
- **Ignore rules:** a taxonomy line named `Ignore [...]` leaves matching events (bot probes, scanners) out of the timeline, models, graphs and rankings; they are counted in `ignored`.
- MCP tools `get_analysis_brief` (recommended first call), `list_top_issues`, `get_issue_context`.

### Changed
- **Better descriptions for events without a real message.** When Sentry falls back to a function name as the title (`metadata.synthetic`), the description becomes "<type> in <function> (<file>)", and an HTML error page returned by an upstream service is flagged, so these events are categorised (previously "Uncategorized").
- The per-analysis event file (`output/samples/<id>.json`) now also holds issues, warnings, model summary and keystones.

## [2.14.0] - 2026-10-19

### Added
- **Stack traces for AI agents.** Each analysis now keeps the IDs of up to 5 recent events per failure category (`output/samples/<id>.json`, pruned with the other output). `GET /analyses/{id}/context?category=` fetches those events live from Sentry and returns what's needed to fix the bug: exception chain (type, message), culprit, release, environment, the top 8 stack frames (file, function, line, code line, app code first) and a link to the event in Sentry. Local variables, request bodies, user data, breadcrumbs and unsafe tags are never included; stack traces are not stored. `id` may be `latest`.
- MCP tools `list_keystone_failures` (categories ranked by PageRank, keystone/bridge flags, default newest analysis) and `get_failure_context` (the stack traces above). Together: "find the keystone failure and fix it".

### Changed
- Sentry page: the Claude Code registration command on the AI Agents page uses `$(pwd)` and works as pasted.
- Clearer Sentry 401/403 messages (name the required scopes and the `sntrys_` limitation).

## [2.13.0] - 2026-10-19

### Added
- **Connect Sentry from the UI.** A "Sentry Connection" card on the Sentry page takes a token, checks it with Sentry before saving, and stores it in the `config_data` volume (`/app/config/sentry_token`, mode 0600). It is never returned to the browser or logged. Organization tokens (`sntrys_`) are refused with an explanation. A token in `SENTRY_AUTH_TOKEN` still wins and can't be changed from the UI. New endpoints `GET/POST /config/sentry`.
- **All organizations, all regions.** The app looks up each sentry.io organization's region (US or EU) automatically, so one token works for every organization; `SENTRY_BASE_URL` is now only needed for self-hosted Sentry. Region URLs are only trusted on `https://*.sentry.io`. New endpoint `GET /ingest/sentry/organizations`.
- **Organization and project pickers** on the Sentry page, listing everything the token can see (typing a slug still works).
- MCP tool `list_sentry_organizations`.

### Changed
- `SENTRY_AUTH_TOKEN` is now optional; docs, `.env.example`, runbook and privacy policy updated. Backups of `config_data` include a UI-connected token.
- `web/ui/.nvmrc` and `engines` pin Node 22 for local development.

## [2.12.0] - 2026-10-19

### Added
- **Failure Network view** on the Dashboard: an interactive graph of every fault category, drawn from the existing `graph_json` (no API change, no new dependency).
  - Nodes sized by PageRank and coloured by community; keystone (solid ring) and bridge (dashed ring) markers.
  - Co-occurrence links weighted by frequency; the 25 strongest cascades as arrows weighted by confidence, curved so opposite directions don't overlap.
  - Hover or keyboard focus highlights a category's links; click pins a panel with PageRank, weighted degree, and what it triggers / is triggered by (confidence, average latency).
  - Toggles for each edge type, a legend, and screen-reader labels.
- README screenshot of the new view (`docs/screenshots/network.png`).

## [2.11.1] - 2026-10-16

### Fixed
- **Analysis archive order:** runs created in the same minute now list newest first (`/logs` breaks ties by analysis ID, which embeds the second).
- **`truncated` for single projects:** a single project that hits Sentry's per-project event cap now reports `truncated: true` (previously only "all projects" runs did).
- **AI Agents page and MCP docs:** `list_analyses` described as returning run summaries (not model fits); analysis time updated to ~4 min.

### Added
- MCP `run_analysis` accepts `future_hours`, so agents can choose the forecast horizon.

### Docs
- README rewritten and verified against the code, with screenshots (`docs/screenshots/`).

## [2.11.0] - 2026-10-16

Fixes from the full-repo audit.

### Fixed — model accuracy
- **Goel-Okumoto fit stopped at its starting guess** on large data (L-BFGS-B returned a = 1.1·n; ~7% error in expected total failures, AIC off by >1,100). GO now profiles out `a` exactly and searches `b` in 1-D; MO profiles out θ. All solvers now reach the optimum.
- **Impossible fits are no longer reported.** No fit for zero time span, a parameter on its search bound, or no reliability growth (mean event time ≥ T/2). `models` can be empty; the Dashboard shows "No model could be fitted" instead of crashing.
- Standard errors removed (the calculation never worked and nothing used them).

### Fixed — stability and data
- "All projects" graph build no longer runs out of memory (120k events: +944 MB → +35 MB).
- GraphQL cache bounded by total events; disk reads no longer fill memory; max 10 graph-building fields per request.
- A timed-out analysis now stops and is not archived.
- Per-project Sentry event cap no longer skews merged timelines; response carries `truncated`.
- `restore.sh` verifies the whole archive and stages extraction before touching live volumes (a truncated backup used to wipe data). Backups are created mode 0600.
- Release workflow runs only from `main` or a matching `v*` tag, after the test suite.

### Fixed — correctness of displayed numbers
- `/trends` groups runs per source (`groups`); top-level keys describe the most recent source.
- Time-proximity graph weights stay within 0–1; insight text counts real neighbours.
- HTML report and trends share one MTBF/rate calculation ("n/a" for < 2 failures or zero duration).
- Dashboard: "Recent" events are the newest 100 (`categorized_total` gives the full count), charts say when they show a sample, MTBF trend no longer vanishes on large runs.
- Forecast horizon moved into the Sentry form; the Dashboard shows the horizon actually used (`future_hours`).
- Category names containing commas are rejected.

### Security
- Next.js no longer buffers 10 MB of unauthenticated uploads (cap 1 MiB); chunked POSTs without Content-Length get 411.
- Client-supplied `X-Forwarded-For` is ignored unless `TRUST_PROXY=true`.
- MCP server never sends the local `.env` login to a different `RM_URL`.

### Changed
- Compose CPU/memory limits configurable (`API_CPUS`, `UI_CPUS`, `API_MEMORY`, `UI_MEMORY`); API default 1 CPU (was 2) so it starts on 1-vCPU hosts.
- Proxy timeout 250 s, browser 260 s, MCP client 260 s.
- MCP server honours `UI_PORT` and strips inline `.env` comments like compose.
- Removed unused UI controls, `clsx`/`tailwind-merge`, `run_unit_tests.sh/.bat`; root `requirements.txt` now includes `web/api/requirements.txt`.

## [2.10.0] - 2026-10-16

### Added
- **MCP server** (`mcp_server/`): feeds failure data to AI agents (Claude Code, Codex, Yodaman, any MCP client) over stdio. Five tools: `list_analyses`, `get_trends`, `list_sentry_projects`, `run_analysis`, `graphql` (read-only). Wraps the running stack through the UI proxy, reading the UI login from the repo `.env`; no secrets in agent configs. Plots and raw graph dumps are stripped from results.
- **"AI Agents (MCP)" page in the UI** with copyable setup steps for each client.
- CI job running the MCP server tests.

No breaking changes; upgrade by setting `IMAGE_TAG=2.10.0`.

## [2.9.0] - 2026-10-10

Production-readiness release. **Contains breaking changes**; read "Upgrade notes" and RUNBOOK.md section 2 before upgrading.

### Breaking
- **`RELIABILITY_API_KEY` is mandatory.** The API refuses to start without it (dev-only escape hatch: `ALLOW_INSECURE_NO_AUTH=true`). Every route except `/health` and `/health/live` requires the key, including `/docs`, `/redoc`, `/openapi.json` and `/metrics`.
- **`UI_PASSWORD` is mandatory.** The UI enforces HTTP Basic auth on every route except `/healthz`; without a password it answers 503 "UI_PASSWORD not configured". `docker compose` refuses to start if either variable is missing.
- **API port 8000 is no longer published** to the host. All access goes through the UI proxy on port 3000 (or from inside the compose network).
- **Analysis ID format** is now `AN-YYYYMMDD-HHMMSS-<6 hex>` (UTC, unique). Old IDs are still accepted.

### Added
- UI login (Basic auth, constant-time compare, `UI_USERNAME` default `admin`) and `/healthz` liveness route.
- Persistent `config_data` volume at `/app/config` for `fault_categories.conf` and `settings.json`, seeded from the bundled default (`/app/defaults/fault_categories.conf`) on first start. New `CONFIG_DIR`, `OUTPUT_DIR`, `DEFAULT_CONFIG_PATH` settings.
- Deep health check: `/health` reports `checks` (output writable, config readable, Sentry token configured) with `ok` / `degraded` / `error` (503); `/health/live` for container health checks.
- Prometheus `/metrics`: `rm_http_requests_total`, `rm_analyses_total`, `rm_analysis_duration_seconds_sum/_count`, `rm_ingest_failures_total`.
- Real JSON logging (`ts`, `level`, `logger`, `msg`, `request_id`).
- Configurable retention: `RETENTION_DAYS` (default 90; startup + daily prune; 0 disables).
- Request body limit `MAX_BODY_BYTES` (default 1 MiB) on all POST routes; stricter input validation.
- UI: live System Status badge, visible error states with HTTP status and retry, React error boundaries.
- UI proxy: forwards/generates `X-Request-ID`, sets `X-Forwarded-For`, GET/POST allowlist, 1 MiB body limit, `PROXY_TIMEOUT_MS`, binary-safe bodies, JSON error logging.
- Tests: API tests with FastAPI `TestClient`, UI tests with vitest; coverage floor of 75% in CI.
- `RUNBOOK.md` (deploy, upgrade, rollback, secret rotation, backup/restore, failure table, release procedure); `scripts/backup.sh`, `scripts/restore.sh`, `scripts/smoke-test.sh`.
- `release.yml` workflow: multi-arch (`linux/amd64`, `linux/arm64`) build and push to Docker Hub on `v*` tags or manual dispatch.

### Changed
- Single version source: `modeler/__init__.py` (`2.9.0`), used by the API, Makefile and release workflow.
- Analysis and GraphQL execution run off the event loop, so timeouts are enforced and `/health` stays responsive; plotting uses the matplotlib object API (no global pyplot state).
- All error responses use `{"detail": "..."}`; UI parses `detail` (then `error`).
- Sentry connector retries transient failures (429/5xx) with backoff.
- API image: `python:3.13-slim` pinned by digest, multi-stage build (no compiler in the runtime image), non-root, health check on `/health/live`, all API modules copied.
- Compose hardening: `IMAGE_TAG` / `DOCKERHUB_NAMESPACE`, `restart: unless-stopped`, health-based `depends_on`, CPU/memory limits, json-file log rotation (10 MB x 5), `no-new-privileges`, dropped capabilities, configurable `ALLOWED_ORIGINS`.
- Root `.dockerignore` keeps `.env`, `.git`, output and tool directories out of the build context.
- Makefile rewritten: `build`, `test`, `smoke`, multi-arch `push` (`:VERSION` + `:latest`), `up`/`down`/`logs`, `backup`/`restore`.
- CI overhaul: Python 3.13 (matches the image), coverage gate, integration tests against an authenticated API, UI lint/typecheck/test/build, `npm audit` and `pip-audit`, Docker build + smoke test, current action versions.
- Documentation rewritten: README, SUPPORT, USER_MANUAL, `.env.example`.

### Fixed
- Rate limiter: `X-Forwarded-For` is honoured only for requests authenticated with the API key (the UI proxy), so clients can no longer spoof their IP to evade limits.
- Cascade-chain extraction bug in the graph engine.
- Analysis ID collisions when two analyses started in the same second.

### Removed
- `Reference_Release/` (old Windows CLI build and sample CSV input). It remains available in git history.

### Upgrade notes
- Add `RELIABILITY_API_KEY` and `UI_PASSWORD` to `.env` (see `.env.example`), replace `docker-compose.yml`, then `docker compose up -d`.
- A customised taxonomy from 2.8.x lived inside the container; export it before upgrading and copy it into the new config volume (RUNBOOK.md section 2).
- Anything that called `http://<host>:8000` directly must use the UI proxy or the internal network.

## [2.8.1] - 2026-10-10

### Fixed
- **Sentry ingestion** — `_fetch_project_events` referenced an undefined `base` variable (NameError on every ingest since 2.8.0).
- **API image** — Dockerfile now copies `graphql_schema.py`; images since 2.7.1 crashed on startup.
- **UI build** — regenerated `package-lock.json` (was out of sync with package.json, `npm ci` failed); fixed two TypeScript errors from the recharts upgrade.
- **UI healthcheck** — probes `127.0.0.1` instead of `localhost` (resolved to IPv6, container reported unhealthy).

### Security
- Next.js 16.3.0 → 16.3.8 (critical advisory: RCE/SSRF in image optimization); `npm audit` now clean.

## [2.8.0] - 2026-08-17

### Security fixes (from full audit)
- **Authentication fixed** — removed the client-side `NEXT_PUBLIC_API_KEY` (was
  shipped in the JS bundle) and the GET bypass. Added a server-side Next.js proxy
  (`/api/[...path]/route.ts`) that injects `RELIABILITY_API_KEY` server-side.
  Auth now applies to all non-`/health` routes.
- **GraphQL path traversal fixed** — analysis IDs validated against
  `^AN-\d{8}-\d{6}$` before any disk access.
- **Sentry slug injection fixed** — org/project slugs validated + URL-encoded
  with `quote(safe='')`.
- **Error disclosure** — Sentry error bodies and URLs no longer echoed to clients.
- **Log-forging** — `X-Request-ID` sanitized to `[A-Za-z0-9-]`.
- **Introspection** — precise regex (`__schema\b|__type\b`) that no longer
  falsely blocks `__typename`.
- **Non-root** — API container now runs as a non-root `appuser`.

### Robustness fixes
- **Fail-open warning** — startup logs a prominent warning when auth is disabled.
- **`/logs/prune`** — `retention_days` validated (≥7), prunes logs + analyses + plots.
- **Unbounded `project=all`** — capped at 50 projects and the entire fetch is
  wrapped in `ANALYSIS_TIMEOUT_SECONDS`.
- **HTML report chart** — reliability plot is now persisted to `output/plots/`
  so executive reports actually embed the chart (was always empty).
- **Corrupt settings.json** — `load_persistent_settings` now falls back to defaults.
- **Dead code** — removed unused `_sentry_request`.
- **ROOT_DIR** — Docker flat-layout detection so write paths resolve to `/app`
  (fixes the compose volume mismatch).
- **GraphQL cross-analysis DoS** — capped to the 50 most recent analyses.

### Tests
- 4 new security tests (slug validation, path traversal rejection, introspection regex).
- 39/39 unit tests pass.
- *Correction (2026-10-10):* the 39 passing tests did not cover `_fetch_project_events` or the Docker image. 2.8.0 shipped with a `NameError` on every Sentry ingest and an API image that crashed on startup; both were fixed in 2.8.1.

## [2.7.2] - 2026-08-17

### Added — Cross-analysis GraphQL query
- `keystoneCategoriesAcross(limit)` — aggregates keystone categories across
  ALL analyses, ranking which fault category is *consistently* central over time.
  Returns `{node, keystoneCount, avgPagerank, totalAnalyses}`.
- 1 new unit test covering the cross-analysis aggregation.
- README: example query.

## [2.7.1] - 2026-08-17

### Added — GraphQL persistence
- Graph data is now persisted to `output/analyses/{id}.json`, so GraphQL can query
  **historical analyses** across restarts (previously in-memory only).
- New `availableAnalyses` GraphQL query lists all queryable analysis IDs.
- Added `list_available_analyses()` + disk fallback in `_get_categorized_data()`.
- 5 new unit tests covering persistence, disk fallback, and schema queries.

### Fixed
- **Numpy bool serialization** — `is_keystone`/`is_bridge` were `np.bool_` (not
  Python `bool`), which broke GraphQL Boolean serialization. Cast to `bool()`.

## [2.7.0] - 2026-08-17

### Major — Sentry-Only Simplification
- **Removed CSV upload** — deleted `/analyze` (file upload) and `/sample-data` endpoints.
- **Removed the CLI** — deleted `reliability_modeler.py` and its `export.py` module.
- **Removed CSV parsing** — `modeler/data.py` now keeps only `categorize_description()`
  and `load_fault_categories()` (used by the Sentry connector). `load_failure_data()` removed.
- **Sentry is the sole ingestion source** — `/ingest/sentry` and `/ingest/sentry/projects`.
- **UI**: removed `FileUpload` component; the **Sentry** tab is now the default entry point.
- **Dependencies**: removed `python-multipart` and `python-dateutil` (no longer needed).

### Fixed
- **GraphQL introspection crash** — `graphene.Schema(introspection=False)` was never a valid
  argument and would crash the API on startup. Replaced with query-level introspection
  rejection in the `/graphql` endpoint.

### Documentation
- Rewrote `README.md`, `SUPPORT.md`, and `USER_MANUAL.md` for the Sentry-only workflow.
- Removed stale `documentation/` HTML files referencing the CSV/CLI flow.

### Removed files
- `reliability_modeler.py`, `modeler/export.py`, `run_analysis.bat`, `build_release.bat`,
  `web/api/sample_data.csv`, `input/error_log.csv`, ad-hoc test scripts, and stale logs.

## [2.6.0] - 2026-08-17

### Added — Multi-Project Sentry
- **`list_sentry_projects()`** — lists all projects in a Sentry org
  (paginated via Link header).
- **`load_sentry_failures_all()`** — aggregates failure events across every
  project in an org into one system-wide reliability timeline, returning a
  per-project breakdown. Each event description is tagged with `[project: X]`.
- **`GET /ingest/sentry/projects?org=X`** — list projects for the UI.
- **`POST /ingest/sentry`** now accepts `project: "all"` to aggregate every
  project, and returns a `projects` breakdown (sorted by failure count).
- **"Analyze all projects" toggle** in the Sentry tab.
- **Project Breakdown panel** in the Dashboard (horizontal bars, color-coded).
- **2 new unit tests** for `_normalize_raw_events`.

### Changed
- `load_sentry_failures` refactored to share `_fetch_project_events()` and
  `_normalize_raw_events()` helpers — single-project and multi-project paths
  are now consistent.
- Version bumped to 2.6.0.

## [2.5.0] - 2026-08-17

### Added — Sentry Integration
- **`modeler/sentry.py`** — connector that pulls failure events from the Sentry
  API and normalizes them into the exact same shape `load_failure_data()` produces,
  so the entire downstream pipeline (models, graphs, dashboard) works unchanged.
- **`POST /ingest/sentry`** endpoint — accepts `{org, project, days, future_hours}`,
  pulls events via cursor-paginated requests, and returns a full analysis.
- **Sentry tab in the UI** — org/project/days form + "Pull & Analyze" button,
  reuses the existing Dashboard. Setup requirements shown inline.
- **9 unit tests** for the connector (cursor parsing, timestamp parsing,
  description building with release/environment/exception context).

### Changed
- `run_analysis_pipeline` refactored into a core `_analyze_from_data()` that accepts
  pre-normalized data — enables non-CSV ingestion sources.
- Env vars documented: `SENTRY_AUTH_TOKEN`, `SENTRY_BASE_URL`,
  `NEXT_PUBLIC_API_KEY`, `ANALYSIS_TIMEOUT_SECONDS`.
- Version bumped to 2.5.0.

### Design notes
- Sentry events are counted as individual occurrences (not unique issues) for
  accurate MTBF math.
- Pagination capped at 50 pages (5000 events) with cursor-based Link-header parsing.
- Uses only stdlib (`urllib`) — no new runtime dependency.

## [2.4.0] - 2026-08-09

### Error Resilience
- **Request timeout** on `/analyze` — `asyncio.wait_for` with configurable
  `ANALYSIS_TIMEOUT_SECONDS` (default 120s). Prevents hung workers.
- **Atomic file writes** — log archives, config, and settings now use tmp-file +
  `os.fsync` + atomic rename to prevent corruption on concurrent writes.
- **Startup log pruning** — automatically removes log archives older than
  90 days on every container start. No more unbounded disk growth.

### Authentication UX
- **API key wired into UI** — all fetch calls in page.tsx, ConfigView, LogsView,
  and TrendsView now use a shared `apiFetch()` helper that injects `X-API-Key`
  when `NEXT_PUBLIC_API_KEY` is configured. UI no longer breaks when the API
  has auth enabled.
- **Shared API helper** (`web/ui/src/app/api.ts`) — single source for API URL,
  auth header, and 30s fetch timeout.

### Performance
- **Cached `/sample-data`** — first request computes and caches the result
  in memory. Subsequent requests return instantly.

### Testing
- **2 end-to-end smoke tests** — full pipeline (load → fit → export → verify)
  and CLI --help/--version verification.
- **20/20 tests pass** (18 unit + 2 e2e). Junk test artifacts cleaned.

### Changed
- Version bumped to 2.4.0 across CLI, API, and health endpoint.
- SUPPORT.md: documented `ANALYSIS_TIMEOUT_SECONDS` and `NEXT_PUBLIC_API_KEY`
  env vars, log pruning schedule.

## [2.3.4] - 2026-08-08

### Security
- CORS `allow_headers` includes `X-API-Key` and `allow_methods` includes `OPTIONS` (browser auth was blocked).
- `analysis_id` HTML-escaped in the `/report/{id}/html` template.
- API key comparison uses `secrets.compare_digest()` (constant time).
- Rate-limit store prunes only expired entries instead of clearing everything.
- `/graphql` enforces a 256 KB body limit.
- Next.js security headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`.

### Added
- Docker `HEALTHCHECK` for the API (`/health`) and UI images.

### Changed
- Version strings in the API and health endpoint corrected.

## [2.3.3] - 2026-08-08

### Changed
- UI dependencies bumped: next 16.1.6 -> 16.3.0, react/react-dom 19.2.3 -> 19.2.8, recharts ^3.10.1, tailwind-merge ^3.6.0, eslint-config-next 16.3.0, tailwindcss ^4.3.3 and matching `@types`.
- Python dependencies verified at latest; held back lucide-react 1.x, eslint 10 and TypeScript 7 (breaking changes).

## [2.3.2] - 2026-08-08

> Note: this release mainly moved the UI image to Node 22 and wrote up the changelog. Most security and fix items below were delivered in 2.3.1 and are listed here as originally documented.

### Security
- **API key authentication** — `X-API-Key` header checked against `RELIABILITY_API_KEY`
  env var. GET + /health exempt. Disabled when env var unset.
- **Path traversal fix** — `/report/{id}/html` rejects `..`, `/`, `\` and verifies
  resolved path stays inside log directory.
- **Stored XSS fix** — HTML report escapes filename and date before template interpolation.
- **GraphQL introspection disabled** — `introspection=False` on schema.
- **Rate-limit store pruning** — auto-clears when exceeding 1000 entries (memory DoS).
- **CORS whitespace fix** — origins from env var now stripped properly.

### Changed
- **Node 22 LTS** — Docker UI image upgraded from `node:20-alpine` to `node:22-alpine`
  (EOL 2027 vs 2026). `@types/node` bumped to `^22`.
- **Python 3.13** — Docker API image corrected from `python:3.14-slim` (no stable release)
  to `python:3.13-slim`.
- **GraphQL import** — now try/except for both package-mode and flat Docker layout.
- **AIC formula** in export.py now uses explicit `2*2 - 2*ll` (consistent with CLI/API).
- **Plot error handling** — exceptions now log full tracebacks (`exc_info=True`).
- CLI argparse description corrected to v2.3.0.

### Fixed
- `/logs` pagination: limit clamped to 1-200, offset to 0-10000.
- `settings.json` added to `.gitignore` (prevents accidental commits).
- Dead `ContextVar` import removed from `run_analysis_pipeline`.
- README version reference corrected to Next.js 16.1.

### Added
- Three new `fit_model` unit tests (GO convergence, MO convergence, n<3 edge case).
- `RELIABILITY_API_KEY` documented in SUPPORT.md env vars table.

### Tests
- 18/18 pass (3 new `fit_model` tests).

## [2.3.1] - 2026-08-08

### Security (audit fixes)
- `/report/{id}/html` path-traversal fix and HTML escaping of filename/date (stored XSS).
- API key middleware (`X-API-Key` vs `RELIABILITY_API_KEY`; GET and `/health` exempt at the time).
- Rate-limit store pruning above 1000 entries; CORS origin whitespace stripping.
- GraphQL introspection disabled.

### Fixed
- API image base corrected from `python:3.14-slim` to `python:3.13-slim`.
- GraphQL import works in both package and flat Docker layouts.
- `/logs` limit/offset clamped; `settings.json` added to `.gitignore`; consistent AIC formula; plot errors log tracebacks.

### Tests
- 3 new `fit_model` tests (18 total).

## [2.3.0] - 2026-08-08

### Added
- **Trend Comparison** (`GET /trends` + TrendsView): cross-run MTBF and failure rate
  trend charts comparing all archived analyses. Shows improving/degrading/stable
  direction with percentage change. Run-by-run data table included.
- **Failure Heatmap**: day-of-week × hour-of-day grid in the Dashboard. Color
  intensity shows failure density — spot temporal patterns at a glance.
- **HTML Executive Report** (`GET /report/{id}/html`): self-contained,
  print-ready HTML report with KPIs, summary, and embedded chart. Can be
  saved and emailed by any external scheduler (cron, CI, etc.).
- **Trends nav item** in the sidebar — new "Trends" tab between Dashboard and Logs.

### Changed
- Dashboard now includes the Failure Heatmap panel below the Risk Bubble chart.

## [2.2.0] - 2026-08-08

### Added
- **Interactive Recharts dashboard** — category bar chart, MTBF trend area chart,
  risk bubble chart (failure count × centrality), all with hover/tooltip support.
- **Fault Network Intelligence panel** — keystone categories with PageRank scores,
  top cascade chain, community count, and graph density surfaced in the UI.
- **Risk Landscape bubble chart** — ScatterChart plotting categories by failure
  count (y-axis) × graph centrality (x-axis), bubble size = impact score.
- **MTBF Trend chart** — rolling-window MTBF over time using ComposedChart with
  area fill, showing whether reliability is improving or degrading.
- **5-KPI row** — added Failure Rate (failures/hour) as a fifth KPI card.

### Changed
- **Dashboard completely rewritten** — Recharts now renders interactive charts
  (BarChart, ScatterChart, ComposedChart, AreaChart) instead of only static PNGs.
- Model comparison panel now integrated alongside Graph Insight card.
- Recent failures list increased to 50 items with improved formatting.
- PNG plots retained as high-quality fallback for reliability growth and intensity.

## [2.1.0] - 2026-08-08

### Added
- **NetworkX graph analytics engine** (`modeler/graphs.py`): co-occurrence graph,
  temporal-proximity fallback, cascade graph, PageRank/betweenness centrality,
  Louvain community detection, cascade chain DFS extraction.
- **Graphene GraphQL endpoint** (`POST /graphql`): typed schema for querying
  failure graph data — `failureGraph`, `keystoneCategories`, `cascadeChains`.
- **Graph insights in export** — human_summary.txt now includes keystone
  categories, cascade chains, communities, and graph health metrics.
- 9 new unit tests for graph module (15/15 pass total).

## [2.0.3] - 2026-08-08

### Added
- `GET /logs` pagination (`{"total", "logs"}` with limit/offset) and `POST /logs/prune` (default 90 days); Logs view page controls.
- CI workflow (`.github/workflows/test.yml`): unit tests, API integration tests, Docker build of both images.
- SUPPORT.md section on config persistence (ephemeral storage risk, Kubernetes PVC example); startup warning when config is on temporary paths.

### Fixed
- Per-category "remaining failures" extrapolation now uses a practical forecast horizon instead of the unbounded asymptote (e.g. "117 more" instead of "76828 more").

### Documentation
- README notice that the application is for internal networks only.

## [2.0.2] - 2026-08-08

### Changed
- **Python 3.14 support** — upgraded all dependencies and Docker base image to Python 3.14.
  - numpy 1.26.4 → 2.5.1
  - scipy 1.13.1 → 1.18.0
  - matplotlib 3.9.2 → 3.11.1
  - pandas 2.2.3 → 3.0.5
  - fastapi 0.115.6 → 0.141.1
  - uvicorn 0.34.0 → 0.52.1
  - pytest 8.3.4 → 9.1.1
  - All unit tests (6/6) and full CLI pipeline pass on Python 3.14.

## [2.0.1] - 2026-08-08

### Security
- **Fixed path traversal** via uploaded filename — now uses UUID-based filenames.
- **Added config validation** on POST /config — taxonomy syntax and optimizer method are validated before writing.
- **Restricted CORS** — origins are now configurable via `ALLOWED_ORIGINS` env var, `allow_credentials` disabled.
- **Added rate limiting** — 30 requests per 60 seconds per client IP, configurable via env vars.
- **Sanitized error responses** — API no longer leaks internal tracebacks to clients.

### Added
- **`/health` endpoint** — returns `{"status": "ok", "version": "..."}` for load balancer probes.
- **Structured JSON logging** — API logs include timestamps, levels, and request IDs.
- **Request ID middleware** — every request gets an `X-Request-ID` header for correlation.
- **Integration test suite** — 13 tests covering `/health`, `/analyze`, `/config`, `/logs`, CORS, and error cases.
- **pytest.ini** — standard pytest configuration.
- **SUPPORT.md** — operational runbook with troubleshooting, deployment, and escalation procedures.
- **LICENSE** — MIT license added.
- **`--max-iter` CLI flag** — control optimizer iteration limit.
- **`--version` CLI flag** — prints version string.

### Changed
- **AIC formula unified** — both CLI and API now use `AIC = 2k - 2·ln(L)` via shared helper.
- **CLI exit codes** — `sys.exit(1)` on failure instead of `return` (exit code 0).
- **Dependency versions pinned** — all requirements now specify exact versions.
- **docker-compose.yml** — uses pre-built images with version tags, adds health-relevant env vars.
- **Hessian fallback** — uses pseudo-inverse when Hessian is singular (was crashing).
- **MO asymptote** — uses 1e6 hours instead of 1e9 for numerical stability.
- **Optimizer timeout** — added `maxiter` parameter (default 5000) to scipy minimize calls.
- **CSV parse errors** — now include row-level detail and percentage in log warnings.
- **Export module** — plots are generated after CSVs; failures are tracked and reported.

### Fixed
- **Cross-platform test runner** — tests now run via `python -m pytest` instead of PowerShell-only.
- **README version** — corrected Next.js version reference (14 → 16).
- **Removed dead `data_scrubbing` toggle** — was accepted but never implemented.

### Removed
- **`pyinstaller` from root requirements** — moved to dev-only concern.
- **`DOCKERHUB_USERNAME` from `.env`** — no real credentials in repo.

## [2.0.0] - 2026-02-21

### Added (Web Architecture)
-   **Containerized Web UI**: Full migration from CLI-only to a dual-tier Next.js and FastAPI architecture.
-   **Executive Dashboard**: Management-optimized UI with Recharts visualizations and real-time KPIs.
-   **Functional Log Archives**: Persistent analysis history with search and status tracking.
-   **Interactive Configurations**: Live-editor for fault taxonomy and analysis behavioral toggles.
-   **Advanced Engine Controls**: UI support for optimization algorithm selection and fitting tolerance.
-   **Methodology View**: Embedded documentation for GO and MO models directly in the app.
-   **Persistence Layer**: Introduced `settings.json` and automated log archiving in the Docker environment.
-   **CSV Format Guide**: Visual in-app guide for data ingestion.

## [1.0.0] - 2026-02-17

### Initial Release
-   **Reliability Modeler**: Core tool for fitting Goel-Okumoto and Musa-Okumoto models.
-   **Failure Intensity Visualization**: Stability charts showing failure rate over time.
-   **Release Build System**: Automated creation of standalone executables.
-   **Date-Based Output**: Automatic organization of results by date.
-   **Reporting**: Detailed CSVs, plots, and human-readable summaries.
