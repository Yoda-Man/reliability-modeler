# Reliability Modeler: User Manual

Version 2.17.1

## 1. Introduction

The **Reliability Modeler** analyses failure events pulled directly from **Sentry** to visualise and predict software reliability growth. It applies Non-Homogeneous Poisson Process (NHPP) models to your error events and turns them into technical and management insights.

The engine uses two NHPP models:
- **Goel-Okumoto (GO)**: models an exponential decrease in failure rate as faults are removed.
- **Musa-Okumoto (MO)**: a logarithmic model that often gives a more conservative estimate.

All data comes from your Sentry organisation; there is nothing to upload.

## 2. Logging in

Open the address your administrator gave you (by default `http://<server>:3000`). Your browser shows a **sign-in prompt**. Enter the username and password provided by your administrator (the default username is `admin`).

- The browser remembers the credentials for the session. To sign out, close all browser windows (or clear saved site credentials).
- If the prompt keeps reappearing, the username or password is wrong.
- If you see **"UI_PASSWORD not configured"**, the server has not been set up yet. Contact your administrator.

## 3. Getting started

1. Check the **System Status** badge at the bottom of the sidebar (see section 4).
2. Open the **Sentry** tab.
3. If **Sentry Connection** says *Not connected*, paste a Sentry token and click **Connect** (first time only). Create it in Sentry: avatar → **User Settings → Personal Tokens → Create New Token** with `event:read`, `project:read` and `org:read`. The token is checked with Sentry, stored privately on the server and never shown again. Organization tokens (`sntrys_`) can't read events and are refused.
4. Click the **Organization** field and pick one of your organisations (every organisation your token can see is listed, in any Sentry region), or type its slug.
5. Click the **Project** field and pick a project, or enable **"Analyze all projects"** to aggregate the whole organisation.
6. Set the **look-back window** (days) and **forecast horizon**, then click **Pull & Analyze**.

The analysis runs on the server (typically a few seconds, up to about four minutes for large organisations) and opens the **Dashboard** with your results.

## 4. System Status badge

The badge in the sidebar checks the server's health automatically.

| Badge | Meaning | What to do |
|-------|---------|------------|
| Green, "Operational" | Everything is working | Nothing |
| Amber, "Degraded" | The application works, but no Sentry token is connected, so new analyses will fail | Connect a token on the Sentry page, or contact your administrator |
| Red, "Error" or "API unreachable" | The server cannot be reached, or its storage is not usable | Wait a minute and reload; if it persists, contact your administrator |

## 5. Navigating the interface

### 5.1 Sentry
The entry point. Connect a Sentry token once, pick an organisation and project from the lists (or "all projects"), choose a time window and forecast horizon, and pull events from Sentry. A token set by your administrator (`SENTRY_AUTH_TOKEN`) takes precedence and can't be changed here.

### 5.2 Dashboard
The primary view for analysis results.
- **Key figures**: Total Failures, MTBF, Expected Failures, Best Model, Failure Rate. *N/A* means the figure cannot be computed, for example MTBF from a single failure.
- **Reliability Growth Projection**: observed failures vs. model predictions.
- **Failure Categories**: breakdown of failures by taxonomy.
- **MTBF Trend**: how reliability changes over the observation window.
- **Risk Landscape**: categories plotted by failure count and by how central they are in the failure network. Bigger dots combine both.
- **Failure Heatmap**: failures by day of week and hour of day, in your browser's time zone.
- **Fault Network Intelligence**: keystone categories and the most common cascade.
- **Charts marked "most recent 100 of ... events"** use the newest 100 events; the key figures and models use all of them.
- **Top Issues**: the Sentry issues behind the failures, ranked by event count. Each row is one bug: its share of all failures, where it happens (culprit or file), when it was last seen, a **burst** badge when most of its events came within 24 hours, and a link to it in Sentry. Fix from the top.
- **Warnings** (amber notes): when most failures fall in catch-all categories (refine the taxonomy), when one issue dominates (the forecast mostly reflects that bug), when an issue bursts, and how many events Ignore rules left out.
- **Failure Network**: an interactive graph of all categories. Bigger circles carry more failure traffic (PageRank); colours group categories that fail together; a solid ring marks a keystone and a dashed ring a bridge. Grey lines show how often two categories occur together; amber arrows show cascades (one failure type followed by another). Hover or tab to a category to highlight its links, click it to list what follows it and what it follows, and use the checkboxes to hide either edge type.
- **Project Breakdown**: which Sentry project contributes the most failures (when analysing "all projects").

### 5.3 Trends
Cross-run comparison: is MTBF improving, stable or degrading between the first and last run of the same source? Runs made before version 2.16 measured time differently and are shown, but not compared with newer ones.

### 5.4 Logs Archive
A record of past analysis sessions, searchable and paginated. Each entry has an ID such as `AN-20261010-142233-a1b2c3` (date, UTC time and a short unique suffix). Older entries have IDs without the suffix; both work. Analyses older than the retention period (90 days by default) are removed automatically.

### 5.5 Configurations
- **Fault Taxonomy**: map keywords to categories (e.g. `Memory [leak, oom, heap]`). Keywords of up to 3 characters match whole words only, and 4-5 characters the start of a word. A line named `Ignore` (e.g. `Ignore [miner.invalid, origin http://5.]`) marks noise such as bot probes: matching events are left out of models, graphs and rankings and reported as ignored. A line without a name or keywords is refused, and the message gives its number.
- **Multi-Label Tagging**: allow a failure to belong to multiple categories.
- **Advanced Engine Settings**: optimisation algorithm and fitting tolerance, used for the Musa-Okumoto model.

Click **Save Changes** to apply. Saved settings persist across server restarts and upgrades.

### 5.6 Methodology
A guide to the underlying maths: GO vs. MO, AIC for model selection, and how to read intensity and expected failures.

## 6. Interpreting results

- **MTBF (higher is better)**: average hours between failures.
- **Expected Failures**: how many failures the best model expects in the forecast period if nothing changes.
- **AIC (lower is better)**: which model fits your data best; the "Best" badge marks the winner.
- **Keystone categories**: the categories that fail together with the most others, so good places to look first.
- **Cascades**: patterns like `Auth → Database → Memory`, where one kind of failure is regularly followed by another within two hours. This shows order, not proof of cause.

## 7. Error messages

When something fails, the affected panel shows a red error box with the message from the server, the HTTP status code and, where possible, a **Retry** button. Empty results ("nothing here yet") are shown differently from errors. If one panel fails, the rest of the application keeps working; if a whole view fails, reload the page.

| Message (or status) | Meaning | What to do |
|---------------------|---------|------------|
| "No failure events found" | Sentry returned no events for that org/project/window | Widen the window or choose another project |
| "No Sentry token" (HTTP 503) | No token is connected | Connect one on the Sentry page |
| HTTP 502 with a Sentry message | Sentry rejected or failed the request (token, permissions, slug, outage) | Follow the message; if it persists, contact your administrator |
| "No model could be fitted to this data" | Too few events, or failures are not clearly decreasing | Nothing is broken: judge by MTBF, Top Issues and Trends |
| HTTP 401 | The server rejected the request's credentials | Reload the page and sign in again; if it persists, contact your administrator |
| HTTP 413 "Request body too large" | Submitted data (usually a very large taxonomy) is too big | Shorten the taxonomy |
| HTTP 429 "Too many requests" | You sent many requests in a short time | Wait a minute and try again |
| HTTP 504 / "timed out" | The analysis took too long | Use a shorter window or a single project |
| Other HTTP 503 | The server is not ready (storage problem or not configured) | Contact your administrator |

When reporting a problem, include the time and, if you can, the **X-Request-ID** shown in your browser's developer tools (Network tab). It lets the administrator find the exact request in the logs.

## 8. Tips

- **Changes not reflected?** Click **Save Changes** in Configurations before running a new analysis.
- **Large organisations:** "Analyze all projects" covers up to 50 projects; analyse busy projects individually for more detail.

---
*Empowering data-driven software releases.*
