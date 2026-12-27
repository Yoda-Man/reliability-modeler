"""
Sentry Connector — pull raw failure events from Sentry and normalize them
into the shape the analysis pipeline expects:
    (t_hours, cat_list, t0, fault_categories)
where cat_list = [(iso, hours, categories, desc), ...]

Usage:
    from modeler.sentry import load_sentry_failures
    t_hours, cat_list, t0, categories, truncated = load_sentry_failures(
        org="my-org", project="my-project",
        auth_token=os.environ["SENTRY_AUTH_TOKEN"],
        config_path=Path("fault_categories.conf"),
        days=30,
        multi_label=False,
    )

Requires:
    - a personal or integration token with `event:read`, `project:read` and `org:read`
    - SENTRY_BASE_URL    (self-hosted Sentry only)
"""

from __future__ import annotations

import email.utils
import http.client
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from .data import load_fault_categories, categorize_description, matches_keywords

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://sentry.io/api/0/"
PAGE_SIZE = 100  # Sentry's max page size for the events endpoint
MAX_PAGES = 50   # hard safety cap: 50 pages * 100 = 5000 events
MAX_PROJECT_PAGES = 20  # orgs rarely exceed 2000 projects
DEFAULT_MAX_PROJECTS = 50  # cap for "all projects" aggregation
REQUEST_TIMEOUT_SECONDS = 30
MAX_RETRIES = 3          # retries after the first attempt for 429 / 5xx
BACKOFF_BASE_SECONDS = 1.0
MAX_BACKOFF_SECONDS = 30.0
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}
_SLUG_RE = re.compile(r'^[a-zA-Z0-9._-]+$')
_EVENT_ID_RE = re.compile(r'^[0-9a-fA-F]{32}$')
SAMPLES_PER_CATEGORY = 5      # event references kept per category for on-demand context
IGNORE_CATEGORY = "ignore"     # taxonomy lines named "Ignore" mark noise to leave out
BURST_WINDOW_HOURS = 24
BURST_MIN_EVENTS = 20
BURST_SHARE = 0.8             # an issue is a burst when this share of its events fall in one window
MAX_CONTEXT_FRAMES = 8        # stack frames returned per exception
MAX_TEXT = 500                # truncation for messages and code lines
# Only these tags are passed on; others (user, url, server_name, ...) may hold personal or internal data.
_SAFE_TAGS = {"environment", "release", "level", "handled", "mechanism", "transaction",
              "runtime", "runtime.name", "os.name", "browser.name", "device.family"}


class SentryError(Exception):
    """Raised when the Sentry API returns an error or auth fails."""


class SentryCancelled(SentryError):
    """Raised when a fetch is abandoned because its cancel event was set."""


def _sleep(seconds: float, cancel_event: Optional[threading.Event]) -> None:
    """Sleep that wakes early (and raises) when the fetch is cancelled."""
    if cancel_event is None:
        time.sleep(seconds)
        return
    if cancel_event.wait(seconds):
        raise SentryCancelled("Sentry fetch cancelled")


def _check_cancelled(cancel_event: Optional[threading.Event]) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise SentryCancelled("Sentry fetch cancelled")


def _base_url(base_url: Optional[str]) -> str:
    return (base_url or os.getenv("SENTRY_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")


# sentry.io hosts organizations in regions (us.sentry.io, de.sentry.io); its
# control API lists every org the token can see, with each org's region URL.
CONTROL_API_URL = "https://sentry.io/api/0"
_org_region: Dict[str, str] = {}  # org slug -> region API base, learned from the control API


def _is_saas(url: str) -> bool:
    """True for sentry.io and its regional hosts; the token is only ever sent to these or SENTRY_BASE_URL."""
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return urllib.parse.urlparse(url).scheme == "https" and (host == "sentry.io" or host.endswith(".sentry.io"))


def list_sentry_organizations(
    auth_token: str,
    base_url: Optional[str] = None,
    cancel_event: Optional[threading.Event] = None,
) -> List[dict]:
    """
    List the organizations the token's user belongs to, across all sentry.io regions
    (or on a self-hosted SENTRY_BASE_URL). Each dict has slug, name and ``region``
    (the API base used for that org). Also records each org's region for later calls.
    """
    base = _base_url(base_url)
    root = CONTROL_API_URL if _is_saas(base) else base
    orgs, _ = _paginate(f"{root}/organizations/?member=1", auth_token, MAX_PROJECT_PAGES, "organization", cancel_event)
    result = []
    for o in orgs:
        if not isinstance(o, dict) or not _SLUG_RE.match(str(o.get("slug", ""))):
            continue
        region_url = str((o.get("links") or {}).get("regionUrl") or "")
        region = f"{region_url.rstrip('/')}/api/0" if _is_saas(base) and _is_saas(region_url) else base
        _org_region[o["slug"]] = region
        result.append({"slug": o["slug"], "name": o.get("name") or o["slug"], "region": region})
    logger.info("Sentry: token can see %d organizations", len(result))
    return result


def _org_base_url(
    org: str,
    auth_token: str,
    base_url: Optional[str],
    cancel_event: Optional[threading.Event] = None,
) -> str:
    """API base for ``org``: its region on sentry.io, otherwise the configured base."""
    base = _base_url(base_url)
    if not _is_saas(base):
        return base
    if org not in _org_region:
        try:
            list_sentry_organizations(auth_token, base_url, cancel_event)
        except SentryCancelled:
            raise
        except SentryError as e:
            logger.warning("Sentry: could not resolve region for org '%s' (%s); using %s", org, e, base)
    return _org_region.get(org, base)


def _validate_slug(value: str, name: str) -> str:
    """Validate a Sentry org/project slug (defense in depth against URL injection)."""
    if not value or not _SLUG_RE.match(value):
        raise SentryError(f"Invalid {name} slug: {value!r}")
    return value


def _retry_delay(attempt: int, retry_after: Optional[str]) -> float:
    """Seconds to wait before retry ``attempt`` (1-based), honouring Retry-After."""
    if retry_after:
        retry_after = retry_after.strip()
        try:
            return min(MAX_BACKOFF_SECONDS, max(0.0, float(retry_after)))
        except ValueError:
            try:
                when = email.utils.parsedate_to_datetime(retry_after)
                delta = (when - datetime.now(timezone.utc)).total_seconds()
                return min(MAX_BACKOFF_SECONDS, max(0.0, delta))
            except (TypeError, ValueError):
                pass
    return min(MAX_BACKOFF_SECONDS, BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)))


def _http_error_message(code: int, resource: str) -> str:
    if code == 401:
        return "Sentry authentication failed (401). Check the Sentry token is valid and not expired."
    if code == 403:
        return ("Sentry denied access (403). The token needs event:read, project:read and org:read; "
                "organization tokens (sntrys_) can't read events.")
    if code == 404:
        return ("Sentry event not found (404). Sentry may have deleted it." if resource == "event"
                else f"Sentry {resource} not found (404). Check the slug.")
    if code == 429:
        return "Sentry rate limit exceeded (429). Retry later or narrow the time window."
    return f"Sentry API error (HTTP {code})"


class _SameSentryRedirects(urllib.request.HTTPRedirectHandler):
    """urllib re-sends the Authorization header to wherever a redirect points. Follow
    redirects only within the same host (or between sentry.io hosts), never down to HTTP."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlparse(req.full_url), urllib.parse.urlparse(newurl)
        same_host = old.netloc == new.netloc or (old.hostname == new.hostname and new.scheme == "https")
        downgrade = old.scheme == "https" and new.scheme != "https"
        if downgrade or not (same_host or (_is_saas(req.full_url) and _is_saas(newurl))):
            raise SentryError(f"Sentry redirected to a different server ({new.hostname}); the token was not sent "
                              "there. Check SENTRY_BASE_URL.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_SameSentryRedirects)


def _sentry_get_page(
    url: str,
    auth_token: str,
    resource: str = "resource",
    cancel_event: Optional[threading.Event] = None,
    expect_list: bool = True,
) -> Tuple[list, Optional[str]]:
    """
    Perform a GET and return (json_list, next_cursor); with ``expect_list=False``
    the body must be a JSON object (e.g. one event) and is returned as is.

    Uses the Link header for pagination (Sentry's cursor-based pagination).
    Retries up to MAX_RETRIES times on 429 / 5xx and transient network errors,
    honouring Retry-After when present, otherwise exponential backoff.
    """
    attempt = 0
    while True:
        _check_cancelled(cancel_event)
        req = urllib.request.Request(url)
        req.add_header("Authorization", f"Bearer {auth_token}")
        req.add_header("Accept", "application/json")
        try:
            with _opener.open(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
                try:
                    data = json.loads(resp.read().decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as e:
                    raise SentryError("Sentry returned a malformed (non-JSON) response") from e
                if not isinstance(data, list if expect_list else dict):
                    raise SentryError("Sentry returned an unexpected response shape "
                                      f"(expected a {'list' if expect_list else 'JSON object'})")
                return data, _extract_next_cursor(resp.headers.get("Link", ""))
        except urllib.error.HTTPError as e:
            if e.code in _RETRYABLE_STATUS and attempt < MAX_RETRIES:
                attempt += 1
                delay = _retry_delay(attempt, e.headers.get("Retry-After") if e.headers else None)
                logger.warning("Sentry HTTP %d for %s; retry %d/%d in %.1fs",
                               e.code, resource, attempt, MAX_RETRIES, delay)
                _sleep(delay, cancel_event)
                continue
            raise SentryError(_http_error_message(e.code, resource)) from e
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:
            # The last three are raised as is when the connection fails while the body is being read.
            reason = getattr(e, "reason", None) or e or type(e).__name__
            if attempt < MAX_RETRIES:
                attempt += 1
                delay = _retry_delay(attempt, None)
                logger.warning("Sentry network error for %s (%s); retry %d/%d in %.1fs",
                               resource, reason, attempt, MAX_RETRIES, delay)
                _sleep(delay, cancel_event)
                continue
            raise SentryError(f"Sentry network error: {reason}") from e


def _paginate(
    url: str,
    auth_token: str,
    max_pages: int,
    resource: str,
    cancel_event: Optional[threading.Event] = None,
) -> Tuple[List[dict], bool]:
    """Follow cursor pagination. Returns (items, truncated)."""
    items: List[dict] = []
    next_cursor: Optional[str] = None
    pages = 0
    while pages < max_pages:
        page_url = url
        if next_cursor:
            sep = "&" if "?" in page_url else "?"
            page_url = f"{page_url}{sep}cursor={urllib.parse.quote(next_cursor, safe='')}"
        page, next_cursor = _sentry_get_page(page_url, auth_token, resource, cancel_event)
        if not page:
            return items, False
        items.extend(page)
        pages += 1
        if next_cursor is None:
            return items, False
    return items, next_cursor is not None


def _extract_next_cursor(link_header: str) -> Optional[str]:
    """
    Parse a Link header like:
      <...&cursor=123:0:1>; rel="next"; results="true"; cursor="123:0:1"
    Returns the cursor value, or None if there is no next page.
    Sentry always sends a next link; results="false" marks the end.
    """
    for part in link_header.split(","):
        if 'rel="next"' not in part:
            continue
        if 'results="false"' in part:
            return None
        start = part.find("<") + 1
        end = part.find(">")
        if start > 0 and end > start:
            url = part[start:end]
            parsed = urllib.parse.urlparse(url)
            qs = urllib.parse.parse_qs(parsed.query)
            if "cursor" in qs:
                return qs["cursor"][0]
    return None


def _parse_event_timestamp(event: dict) -> Optional[datetime]:
    """Extract and normalize an event timestamp. Sentry returns ISO-8601 UTC."""
    if not isinstance(event, dict):
        return None
    raw = event.get("dateCreated") or event.get("dateReceived")
    if not raw or not isinstance(raw, str):
        return None
    try:
        # Sentry timestamps are like "2025-08-01T12:34:56.789Z"
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _event_description(event: dict) -> str:
    """
    Build a human-readable description from a Sentry event.
    Priority: title > message > exception type > "Unknown error".
    Includes release + environment context so the keyword matcher can
    categorize richer data.
    """
    title = event.get("title") or ""
    message = event.get("message") or ""
    desc = title or message or "Unknown error"
    meta = event.get("metadata") if isinstance(event.get("metadata"), dict) else {}
    if meta.get("synthetic"):
        # Sentry had no real message and used the function name as the title; say what and where.
        where = event.get("location") or meta.get("filename")
        desc = f"{meta.get('type') or 'Error'} in {meta.get('function') or desc}" + (f" ({where})" if where else "")
    if str(meta.get("value") or "").lstrip()[:15].lower().startswith(("<!doctype html", "<html")):
        desc += " [upstream HTTP response was an HTML error page]"

    # Enrich with exception metadata if present
    if "exception" in event and isinstance(event["exception"], dict):
        values = event["exception"].get("values") or []
        if values and isinstance(values[0], dict):
            exc_type = values[0].get("type") or ""
            if exc_type:
                desc = f"{exc_type}: {desc}"

    release = event.get("release")
    environment = event.get("environment")
    if release:
        desc += f" [release: {release}]"
    if environment:
        desc += f" [environment: {environment}]"

    return desc


def _events_to_raw(events: List[dict], source: str, tag: Optional[str] = None) -> List[Tuple[datetime, str]]:
    """Convert Sentry events to (datetime, description) pairs.

    Events without a parseable timestamp are dropped; the number dropped is
    logged so data loss is visible in the logs.
    """
    raw: List[Tuple[datetime, str]] = []
    dropped = 0
    for event in events:
        dt = _parse_event_timestamp(event)
        if dt is None:
            dropped += 1
            continue
        desc = _event_description(event)
        raw.append((dt, f"[project: {tag}] {desc}" if tag else desc))
    if dropped:
        logger.warning("Sentry: dropped %d of %d events from %s with missing/unparseable timestamps",
                       dropped, len(events), source)
    return raw


def is_ignored(desc: str, fault_categories) -> bool:
    """True when ``desc`` matches a taxonomy line named Ignore, whatever its position in the file."""
    return any(str(name).lower() == IGNORE_CATEGORY and matches_keywords(desc or "", kws)
               for name, kws in fault_categories or [])


def _index_events(events: List[dict], project: str, fault_categories, multi_label: bool,
                  index: Dict, tag: Optional[str] = None) -> None:
    """
    Fill ``index`` in place from one project's events (newest first):
    ``samples``  category -> up to SAMPLES_PER_CATEGORY event refs, for stack-trace context;
    ``issues``   Sentry issue id -> title, culprit, location, category, count, first/last seen;
    ``ignored``  title -> times of events left out by Ignore rules.
    Events without a usable timestamp are not in the timeline, so they are not counted here either.
    Call :func:`finalize_event_index` once all projects are indexed.
    """
    samples = index.setdefault("samples", {})
    issues = index.setdefault("issues", {})
    ignored = index.setdefault("ignored", {})
    for event in sorted(events, key=lambda e: str(e.get("dateCreated") or ""), reverse=True):
        when = _parse_event_timestamp(event)
        if when is None:
            continue
        ts = when.timestamp()
        desc = _event_description(event)
        desc = f"[project: {tag}] {desc}" if tag else desc
        title = str(event.get("title") or desc)[:200]
        if is_ignored(desc, fault_categories):
            ignored.setdefault(title, []).append(ts)
            continue
        cats = categorize_description(desc, fault_categories, multi_label)
        cats = cats if isinstance(cats, list) else [cats]
        event_id = str(event.get("eventID") or event.get("id") or "")
        event_id = event_id if _EVENT_ID_RE.match(event_id) else ""
        date = when.isoformat()
        if event_id:
            for cat in cats:
                bucket = samples.setdefault(cat, [])
                if len(bucket) < SAMPLES_PER_CATEGORY:
                    bucket.append({"project": project, "event_id": event_id, "title": title, "date": date})
        group_id = str(event.get("groupID") or "")
        if not group_id.isdigit():
            continue
        issue = issues.get(group_id)
        if issue is None:
            issue = issues[group_id] = {
                "group_id": group_id, "project": project, "title": title,
                "culprit": event.get("culprit") or None, "location": event.get("location") or None,
                "category": cats[0], "sample_event_id": event_id or None,
                "_times": {},  # title variant -> event times
            }
        issue["_times"].setdefault(title, []).append(ts)


def issue_url(org: str, group_id: str, base_url: Optional[str] = None) -> Optional[str]:
    """Link to an issue in the Sentry UI (sentry.io only; self-hosted URLs vary)."""
    if _is_saas(_base_url(base_url)) and _SLUG_RE.match(org or "") and str(group_id).isdigit():
        return f"https://{org}.sentry.io/issues/{group_id}/"
    return None


def _is_burst(times: List[float]) -> bool:
    if len(times) < BURST_MIN_EVENTS:
        return False
    times = sorted(times)
    window, lo, most = BURST_WINDOW_HOURS * 3600, 0, 0
    for hi, t in enumerate(times):
        while t - times[lo] > window:
            lo += 1
        most = max(most, hi - lo + 1)
    return most >= BURST_SHARE * len(times)


def finalize_event_index(index: Dict, org: str, base_url: Optional[str] = None) -> Dict:
    """Turn the raw index into its stored form: issues ranked by count with burst flags and
    Sentry links, ignored titles reduced to the top 10. Events older than ``index["cutoff"]``
    (epoch seconds, set when the timeline was trimmed) are left out, as they are in the timeline."""
    cutoff = index.get("cutoff", float("-inf"))

    def kept(by_title: Dict[str, List[float]]) -> Dict[str, List[float]]:
        trimmed = {title: [t for t in times if t >= cutoff] for title, times in by_title.items()}
        return {title: times for title, times in trimmed.items() if times}

    def iso(ts: float) -> str:
        return datetime.fromtimestamp(ts, timezone.utc).isoformat()

    issues = []
    for issue in index.get("issues", {}).values():
        by_title = kept(issue["_times"])
        if not by_title:
            continue
        times = [t for ts in by_title.values() for t in ts]
        issues.append({
            **{k: v for k, v in issue.items() if k != "_times"},
            # Sentry groups variants (e.g. different CORS origins); show the most common one
            "title": max(by_title.items(), key=lambda kv: len(kv[1]))[0],
            "count": len(times), "first_seen": iso(min(times)), "last_seen": iso(max(times)),
            "burst": _is_burst(times), "sentry_url": issue_url(org, issue["group_id"], base_url),
        })
    issues.sort(key=lambda i: (-i["count"], i["title"]))
    ignored = {title: len(times) for title, times in kept(index.get("ignored") or {}).items()}
    top = sorted(ignored.items(), key=lambda kv: -kv[1])[:10]
    samples = {cat: [r for r in refs if datetime.fromisoformat(r["date"]).timestamp() >= cutoff]
               for cat, refs in index.get("samples", {}).items()}
    return {
        "samples": {cat: refs for cat, refs in samples.items() if refs},
        "issues": issues,
        "ignored": {"count": sum(ignored.values()), "top_titles": [{"title": t, "count": c} for t, c in top]},
        "skipped": index.get("skipped", []),
    }


def _clip(value, limit: int = MAX_TEXT) -> Optional[str]:
    if value is None:
        return None
    text = str(value)
    return text if len(text) <= limit else text[:limit] + "…"


def summarize_event(event: dict, org: str, base: str) -> dict:
    """
    Reduce a full Sentry event to what an engineer or AI agent needs to locate the bug:
    exception chain, top stack frames (own code first) with the failing code line,
    culprit, release and a few safe tags. Local variables, request data, user data
    and breadcrumbs are deliberately left out.
    """
    exceptions = []
    for entry in event.get("entries") or []:
        if not isinstance(entry, dict) or entry.get("type") != "exception":
            continue
        for value in ((entry.get("data") or {}).get("values") or [])[-3:]:
            frames = [f for f in ((value.get("stacktrace") or {}).get("frames") or []) if isinstance(f, dict)]
            own = [f for f in frames if f.get("inApp")] or frames
            top = own[-MAX_CONTEXT_FRAMES:][::-1]  # Sentry lists frames oldest call first; show the crash site first
            exceptions.append({
                "type": value.get("type"),
                "value": _clip(value.get("value")),
                "frames": [{
                    "file": f.get("filename") or f.get("absPath") or f.get("module"),
                    "function": f.get("function"),
                    "line": f.get("lineNo"),
                    "code": _clip(next((c[1] for c in f.get("context") or []
                                        if isinstance(c, list) and len(c) == 2 and c[0] == f.get("lineNo")), None), 300),
                    "in_app": bool(f.get("inApp")),
                } for f in top],
            })
    tags = {t.get("key"): _clip(t.get("value"), 200) for t in event.get("tags") or []
            if isinstance(t, dict) and t.get("key") in _SAFE_TAGS}
    event_id, group_id = str(event.get("eventID") or event.get("id") or ""), str(event.get("groupID") or "")
    release = event.get("release")
    return {
        "event_id": event_id,
        "date": event.get("dateCreated"),
        "title": _clip(event.get("title"), 300),
        "culprit": _clip(event.get("culprit"), 300),
        "platform": event.get("platform"),
        "release": (release.get("version") if isinstance(release, dict) else release) or tags.get("release"),
        "environment": tags.get("environment"),
        "tags": tags,
        "exceptions": exceptions,
        "sentry_url": (f"https://{org}.sentry.io/issues/{group_id}/events/{event_id}/"
                       if _is_saas(base) and group_id.isdigit() and _EVENT_ID_RE.match(event_id) else None),
    }


def get_event_context(
    org: str,
    project: str,
    event_id: str,
    auth_token: str,
    base_url: Optional[str] = None,
    cancel_event: Optional[threading.Event] = None,
) -> dict:
    """Fetch one Sentry event and return :func:`summarize_event` of it."""
    org = _validate_slug(org, "org")
    project = _validate_slug(project, "project")
    if not _EVENT_ID_RE.match(event_id or ""):
        raise SentryError(f"Invalid event id: {event_id!r}")
    base = _org_base_url(org, auth_token, base_url, cancel_event)
    url = (f"{base}/projects/{urllib.parse.quote(org, safe='')}/"
           f"{urllib.parse.quote(project, safe='')}/events/{event_id}/")
    event, _ = _sentry_get_page(url, auth_token, "event", cancel_event, expect_list=False)
    return summarize_event(event, org, base)


def list_sentry_projects(
    org: str,
    auth_token: str,
    base_url: Optional[str] = None,
    cancel_event: Optional[threading.Event] = None,
) -> List[dict]:
    """
    List all projects in a Sentry organization.

    Returns a list of dicts with keys like: slug, name, platform, status.
    """
    org = _validate_slug(org, "org")
    url = f"{_org_base_url(org, auth_token, base_url, cancel_event)}/organizations/{urllib.parse.quote(org, safe='')}/projects/"
    projects, truncated = _paginate(url, auth_token, MAX_PROJECT_PAGES, "organization", cancel_event)
    if truncated:
        logger.warning("Sentry: org '%s' project list truncated at %d pages", org, MAX_PROJECT_PAGES)
    logger.info("Sentry: found %d projects in org '%s'", len(projects), org)
    return projects


def _fetch_project_events(
    org: str,
    project: str,
    auth_token: str,
    base_url: str,
    days: int,
    cancel_event: Optional[threading.Event] = None,
) -> Tuple[List[dict], bool]:
    """Fetch raw event dicts for a single project, with pagination.

    Returns (events, truncated); ``truncated`` is True when the MAX_PAGES cap
    was hit, i.e. the oldest events in the window were not fetched (Sentry
    returns newest first).
    """
    org = _validate_slug(org, "org")
    project = _validate_slug(project, "project")
    base = base_url.rstrip("/")
    query_string = urllib.parse.urlencode({
        "full": "false",
        "limit": str(PAGE_SIZE),
        "statsPeriod": f"{int(days)}d",
    })
    url = (f"{base}/projects/{urllib.parse.quote(org, safe='')}/"
           f"{urllib.parse.quote(project, safe='')}/events/?{query_string}")

    events, truncated = _paginate(url, auth_token, MAX_PAGES, "project", cancel_event)
    if truncated:
        logger.warning("Sentry: %s hit MAX_PAGES (%d) — results truncated.", project, MAX_PAGES)
    return events, truncated


def _normalize_raw_events(
    raw_events: List[Tuple[datetime, str]],
    fault_categories: Optional[list],
    multi_label: bool,
) -> Tuple[np.ndarray, List[Tuple], datetime]:
    """Normalize (datetime, desc) pairs into (t_hours, cat_list, t0); events matching Ignore rules are dropped."""
    raw_events = [(dt, desc) for dt, desc in raw_events if not is_ignored(desc, fault_categories)]
    if not raw_events:
        return np.array([]), [], datetime.now(timezone.utc)

    raw_events.sort(key=lambda x: x[0])
    t0 = raw_events[0][0]

    failure_events = []
    for dt, desc in raw_events:
        cats = categorize_description(desc, fault_categories, multi_label)
        rel_hours = (dt - t0).total_seconds() / 3600.0
        if rel_hours >= 0:
            failure_events.append((dt, rel_hours, cats, desc))

    failure_events.sort(key=lambda x: x[1])
    t_hours = np.array([ev[1] for ev in failure_events])

    cat_list = []
    for ev in failure_events:
        dt_iso = ev[0].isoformat()
        time_h = round(ev[1], 4)
        cats_str = ", ".join(ev[2]) if isinstance(ev[2], list) else ev[2]
        cat_list.append((dt_iso, time_h, cats_str, ev[3]))

    return t_hours, cat_list, t0


def load_sentry_failures(
    org: str,
    project: str,
    auth_token: str,
    config_path: Path,
    days: int = 30,
    multi_label: bool = False,
    base_url: Optional[str] = None,
    cancel_event: Optional[threading.Event] = None,
    event_index: Optional[Dict] = None,
) -> Tuple[np.ndarray, List[Tuple], datetime, list, bool]:
    """
    Pull failure events from a single Sentry project and return the normalized
    tuple the analysis pipeline expects:
        (t_hours: np.ndarray, cat_list: [(iso, hours, categories, desc)], t0: datetime, fault_categories,
         truncated: bool)  # truncated = the per-project event cap was hit

    Raises TaxonomyError if the taxonomy cannot be loaded, SentryError on API
    failures and SentryCancelled if ``cancel_event`` is set mid-fetch.
    """
    fault_categories = load_fault_categories(config_path)
    org = _validate_slug(org, "org")
    base = _org_base_url(org, auth_token, base_url, cancel_event)
    all_events, truncated = _fetch_project_events(org, project, auth_token, base, days, cancel_event)

    if not all_events:
        logger.warning("Sentry: no events found for %s/%s in last %d days", org, project, days)
        return np.array([]), [], datetime.now(timezone.utc), fault_categories, False

    if event_index is not None:  # samples, issues and ignored noise; see _index_events
        _index_events(all_events, project, fault_categories, multi_label, event_index)
    raw_events = _events_to_raw(all_events, f"{org}/{project}")
    t_hours, cat_list, t0 = _normalize_raw_events(raw_events, fault_categories, multi_label)
    logger.info("Sentry: processed %d failure events from %s/%s", len(cat_list), org, project)
    return t_hours, cat_list, t0, fault_categories, truncated


def load_sentry_failures_all(
    org: str,
    auth_token: str,
    config_path: Path,
    days: int = 30,
    multi_label: bool = False,
    base_url: Optional[str] = None,
    max_projects: Optional[int] = None,
    cancel_event: Optional[threading.Event] = None,
    event_index: Optional[Dict] = None,
) -> Tuple[np.ndarray, List[Tuple], datetime, list, Dict[str, int], bool]:
    """
    Pull failure events from ALL projects in an org and aggregate them into a
    single system-wide timeline. Returns:
        (t_hours, cat_list, t0, fault_categories, project_counts, truncated)

    project_counts maps project name -> number of failure events, for a
    per-project breakdown. Each event description is tagged with its project.

    Each project is capped at MAX_PAGES * PAGE_SIZE events (newest first). If
    any project hit the cap, its history starts later than the others', which
    would skew the merged timeline; so every project is trimmed to start at
    the latest "oldest kept event" among the truncated projects, and
    ``truncated`` is True.

    Projects that cannot be read, or exceed the project limit, are listed with a
    reason in ``event_index["skipped"]``. If none can be read, SentryError is raised.
    """
    fault_categories = load_fault_categories(config_path)
    org = _validate_slug(org, "org")
    base = _org_base_url(org, auth_token, base_url, cancel_event)

    projects = list_sentry_projects(org, auth_token, base, cancel_event)
    if max_projects is None:
        max_projects = DEFAULT_MAX_PROJECTS
    if len(projects) > max_projects:
        logger.warning("Sentry: org '%s' has %d projects; only the first %d are analysed",
                       org, len(projects), max_projects)
    skipped = [{"project": str(p.get("slug", "")), "reason": f"over the limit of {max_projects} projects"}
               for p in projects[max_projects:] if isinstance(p, dict)]
    projects = projects[:max_projects]

    if not projects:
        logger.warning("Sentry: no projects found in org '%s'", org)
        return np.array([]), [], datetime.now(timezone.utc), fault_categories, {}, False

    per_project: List[Tuple[str, List[Tuple[datetime, str]]]] = []
    cutoff: Optional[datetime] = None
    last_error: Optional[SentryError] = None

    for p in projects:
        _check_cancelled(cancel_event)
        slug = p.get("slug", "") if isinstance(p, dict) else ""
        if not slug:
            continue
        name = p.get("name") or slug
        try:
            events, project_truncated = _fetch_project_events(org, slug, auth_token, base, days, cancel_event)
        except SentryCancelled:
            raise
        except SentryError as e:
            logger.warning("Sentry: skipping project %s: %s", slug, e)
            skipped.append({"project": slug, "reason": str(e)})
            last_error = e
            continue

        if event_index is not None:
            _index_events(events, slug, fault_categories, multi_label, event_index, tag=name)
        raw = _events_to_raw(events, f"{org}/{slug}", tag=name)
        per_project.append((name, raw))
        if project_truncated and raw:
            oldest = min(dt for dt, _ in raw)
            cutoff = oldest if cutoff is None else max(cutoff, oldest)
        logger.info("Sentry: %s (%s) -> %d events", name, slug, len(raw))

    if last_error is not None and not per_project:
        raise last_error
    if event_index is not None:
        event_index["skipped"] = skipped
        if cutoff is not None:
            event_index["cutoff"] = cutoff.timestamp()
    if cutoff is not None:
        logger.warning("Sentry: event cap hit in org '%s'; trimming every project's events to "
                       "start at %s so the merged timeline is not skewed", org, cutoff.isoformat())
    all_raw: List[Tuple[datetime, str]] = []
    project_counts: Dict[str, int] = {}
    for name, raw in per_project:
        if cutoff is not None:
            raw = [ev for ev in raw if ev[0] >= cutoff]
        all_raw.extend(raw)
        project_counts[name] = len(raw)
    truncated = cutoff is not None

    if not all_raw:
        logger.warning("Sentry: no events across %d projects in %s", len(projects), org)
        return np.array([]), [], datetime.now(timezone.utc), fault_categories, project_counts, truncated

    t_hours, cat_list, t0 = _normalize_raw_events(all_raw, fault_categories, multi_label)
    logger.info("Sentry: aggregated %d events across %d projects in %s",
                len(cat_list), len(project_counts), org)
    return t_hours, cat_list, t0, fault_categories, project_counts, truncated
