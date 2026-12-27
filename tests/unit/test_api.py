"""
API tests using FastAPI's TestClient — no network, no live server.

Sentry access is mocked by monkeypatching the loader functions the API
imports; CONFIG_DIR / OUTPUT_DIR point at per-test tmp dirs (see conftest).
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from conftest import API_KEY, REPO_ROOT

NEW_ID_RE = re.compile(r"^AN-\d{8}-\d{6}-[0-9a-f]{6}$")


def _synthetic_sentry(n=40, multi=False):
    """Return (t, categorized, t0, categories) like load_sentry_failures."""
    rng = np.random.default_rng(7)
    t = np.sort(rng.uniform(0, 200, n))
    t = np.round(t, 4)
    cats = ["Database", "Network", "Memory", "Authentication"]
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    categorized = []
    for i, th in enumerate(t):
        cat = cats[i % len(cats)]
        if multi and i % 3 == 0:
            cat = f"{cat}, Network" if cat != "Network" else "Network, Database"
        categorized.append((t0.isoformat(), float(th), cat, f"event {i}"))
    return t, categorized, t0, [("Database", {"db"})]


def _assert_detail(resp, status):
    assert resp.status_code == status, resp.text
    body = resp.json()
    assert isinstance(body.get("detail"), str) and body["detail"], body
    return body["detail"]


# ── Startup / auth ───────────────────────────────────────────────────────────

class TestAuth:
    # spec: access-control/No key configured
    def test_refuses_to_start_without_key(self, api_module, monkeypatch):
        monkeypatch.delenv("RELIABILITY_API_KEY", raising=False)
        monkeypatch.delenv("ALLOW_INSECURE_NO_AUTH", raising=False)
        with pytest.raises(RuntimeError, match="RELIABILITY_API_KEY"):
            api_module.load_api_key()

    def test_insecure_escape_hatch(self, api_module, monkeypatch, caplog):
        monkeypatch.delenv("RELIABILITY_API_KEY", raising=False)
        monkeypatch.setenv("ALLOW_INSECURE_NO_AUTH", "true")
        assert api_module.load_api_key() == ""
        assert "ALLOW_INSECURE_NO_AUTH" in caplog.text

    def test_key_loaded(self, api_module, monkeypatch):
        monkeypatch.setenv("RELIABILITY_API_KEY", " abc ")
        assert api_module.load_api_key() == "abc"

    # spec: access-control/Missing or wrong key
    @pytest.mark.parametrize("method,path", [
        ("GET", "/config"), ("POST", "/config"), ("GET", "/logs"), ("GET", "/trends"),
        ("POST", "/logs/prune"), ("POST", "/ingest/sentry"), ("GET", "/ingest/sentry/projects"), ("GET", "/ingest/sentry/organizations"), ("GET", "/config/sentry"), ("GET", "/analyses/latest/context?category=x"), ("GET", "/analyses/latest/issues"), ("GET", "/analyses/latest/brief"), ("POST", "/config/sentry"),
        ("POST", "/graphql"), ("GET", "/report/AN-20260101-000000/html"),
        ("GET", "/docs"), ("GET", "/redoc"), ("GET", "/openapi.json"), ("GET", "/metrics"),
    ])
    def test_401_without_key(self, anon_client, method, path):
        resp = anon_client.request(method, path)
        assert _assert_detail(resp, 401) == "Invalid or missing API key"
        assert resp.headers.get("X-Request-ID")

    # spec: access-control/Missing or wrong key
    def test_401_with_wrong_key(self, anon_client):
        _assert_detail(anon_client.get("/config", headers={"X-API-Key": "nope"}), 401)

    def test_health_endpoints_open(self, anon_client):
        assert anon_client.get("/health/live").json() == {"status": "ok"}
        assert anon_client.get("/health").status_code == 200

    @pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
    def test_docs_available_with_key(self, client, path):
        assert client.get(path).status_code == 200

    def test_insecure_mode_allows_anonymous(self, api_module, anon_client, monkeypatch):
        monkeypatch.setattr(api_module, "API_KEY", "")
        assert anon_client.get("/config").status_code == 200

    def test_cors_preflight_not_blocked(self, anon_client):
        resp = anon_client.options("/config", headers={
            "Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"})
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"


# ── Request id / error shape ─────────────────────────────────────────────────

class TestRequestIdAndErrors:
    def test_request_id_echoed_and_sanitized(self, client):
        resp = client.get("/health/live", headers={"X-Request-ID": "abc-123_<script>"})
        assert resp.headers["X-Request-ID"] == "abc-123script"

    def test_request_id_generated(self, client):
        rid = client.get("/health/live").headers["X-Request-ID"]
        assert re.fullmatch(r"[0-9a-f]{16}", rid)

    def test_unknown_route_uniform_404(self, client):
        assert _assert_detail(client.get("/nope"), 404) == "Not Found"

    def test_method_not_allowed_uniform(self, client):
        _assert_detail(client.put("/config"), 405)

    # spec: service-health/Unexpected error
    def test_unhandled_exception_sanitized_500(self, api_module, client, monkeypatch):
        def boom():
            raise RuntimeError("secret internals /etc/passwd")
        monkeypatch.setattr(api_module.metrics, "render", boom)
        resp = client.get("/metrics", headers={"X-Request-ID": "req-42"})
        detail = _assert_detail(resp, 500)
        assert "req-42" in detail
        assert "secret" not in resp.text
        assert resp.headers["X-Request-ID"] == "req-42"

    # spec: service-health/Invalid input
    def test_validation_errors_are_strings(self, client):
        detail = _assert_detail(client.post("/ingest/sentry", json={"project": "p"}), 422)
        assert "org" in detail


# ── Rate limiting ────────────────────────────────────────────────────────────

class TestRateLimit:
    # spec: access-control/Too many requests
    def test_limit_enforced(self, api_module, client, monkeypatch):
        monkeypatch.setattr(api_module, "RATE_LIMIT_PER_MINUTE", 3)
        for _ in range(3):
            assert client.get("/logs").status_code == 200
        resp = client.get("/logs")
        assert _assert_detail(resp, 429) == "Too many requests"
        assert resp.headers["Retry-After"] == "60"

    def test_liveness_exempt(self, api_module, client, monkeypatch):
        monkeypatch.setattr(api_module, "RATE_LIMIT_PER_MINUTE", 1)
        for _ in range(5):
            assert client.get("/health/live").status_code == 200

    # spec: access-control/Forged client address
    def test_xff_honoured_only_when_authenticated(self, api_module, client, anon_client, monkeypatch):
        monkeypatch.setattr(api_module, "RATE_LIMIT_PER_MINUTE", 2)
        # Authenticated (UI proxy): each forwarded client gets its own bucket.
        for ip in ("10.0.0.1", "10.0.0.2", "10.0.0.3"):
            for _ in range(2):
                assert client.get("/logs", headers={"X-Forwarded-For": ip}).status_code == 200
        # Unauthenticated: spoofed XFF does not create new buckets.
        api_module._rate_limit_store.clear()
        codes = [anon_client.get("/health", headers={"X-Forwarded-For": f"1.2.3.{i}"}).status_code
                 for i in range(4)]
        assert codes[:2] == [200, 200]
        assert codes[2:] == [429, 429]


# ── Body limit ───────────────────────────────────────────────────────────────

class TestBodyLimit:
    # spec: access-control/Oversized body
    def test_content_length_over_limit(self, api_module, client, monkeypatch):
        monkeypatch.setattr(api_module, "MAX_BODY_BYTES", 100)
        resp = client.post("/config", json={"content": "A [b]\n" * 50})
        assert "too large" in _assert_detail(resp, 413)

    # spec: access-control/Oversized body
    def test_chunked_body_over_limit(self, api_module, client, monkeypatch):
        monkeypatch.setattr(api_module, "MAX_BODY_BYTES", 100)

        def gen():
            for _ in range(10):
                yield b'{"content": "' + b"x" * 50 + b'"}'

        resp = client.post("/config", content=gen(), headers={"Content-Type": "application/json"})
        _assert_detail(resp, 413)

    def test_chunked_graphql_over_limit(self, api_module, client, monkeypatch):
        monkeypatch.setattr(api_module, "MAX_BODY_BYTES", 50)
        resp = client.post("/graphql", content=iter([b"x" * 40, b"y" * 40]))
        _assert_detail(resp, 413)

    def test_invalid_content_length(self, client):
        resp = client.post("/config", content=b"{}", headers={"Content-Length": "abc",
                                                              "Content-Type": "application/json"})
        assert resp.status_code in (400, 422)


# ── Health / metrics ─────────────────────────────────────────────────────────

class TestHealth:
    # spec: service-health/Not connected to Sentry
    def test_degraded_without_sentry_token(self, client):
        body = client.get("/health").json()
        assert body["status"] == "degraded"
        assert body["version"] == "2.17.1"
        assert body["checks"] == {"output_writable": True, "config_readable": True,
                                  "sentry_token_configured": False}
        assert body["timestamp"].endswith("+00:00")

    def test_ok_with_token(self, client, monkeypatch):
        monkeypatch.setenv("SENTRY_AUTH_TOKEN", "tok")
        resp = client.get("/health")
        assert resp.status_code == 200 and resp.json()["status"] == "ok"

    def test_503_when_taxonomy_missing(self, client, isolated_dirs):
        (isolated_dirs["config"] / "fault_categories.conf").unlink()
        resp = client.get("/health")
        assert resp.status_code == 503
        body = resp.json()
        assert body["status"] == "error"
        assert body["checks"]["config_readable"] is False

    # spec: service-health/Storage not writable
    def test_503_when_output_not_writable(self, client, tmp_path, monkeypatch):
        blocker = tmp_path / "blocker"
        blocker.write_text("not a dir")
        monkeypatch.setenv("OUTPUT_DIR", str(blocker))
        resp = client.get("/health")
        assert resp.status_code == 503
        assert resp.json()["checks"]["output_writable"] is False

    def test_version_single_source(self, api_module):
        import modeler
        assert api_module.app.version == modeler.__version__ == "2.17.1"


class TestMetrics:
    # spec: service-health/Metrics
    def test_prometheus_format(self, client):
        client.get("/health/live")
        client.get("/nope")
        resp = client.get("/metrics")
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/plain")
        text = resp.text
        assert re.search(r'rm_http_requests_total\{method="GET",status="200"\} \d+', text)
        assert re.search(r'rm_http_requests_total\{method="GET",status="404"\} \d+', text)
        for name in ("rm_analysis_duration_seconds_sum", "rm_analysis_duration_seconds_count",
                     "rm_ingest_failures_total", "# TYPE rm_analyses_total counter"):
            assert name in text


# ── Config ───────────────────────────────────────────────────────────────────

class TestConfig:
    # spec: failure-categorization/First start
    def test_startup_seeds_taxonomy(self, client, isolated_dirs):
        seeded = isolated_dirs["config"] / "fault_categories.conf"
        assert seeded.read_text() == (REPO_ROOT / "fault_categories.conf").read_text()
        body = client.get("/config").json()
        assert "Database" in body["content"]
        assert body["settings"] == {"multi_label": False, "optimization_method": "L-BFGS-B",
                                    "tolerance": 1e-6}

    # spec: failure-categorization/Restart keeps edits
    def test_seed_does_not_overwrite(self, api_module, isolated_dirs):
        cfg = isolated_dirs["config"]
        cfg.mkdir(parents=True)
        (cfg / "fault_categories.conf").write_text("Mine [x]\n")
        with TestClient(api_module.app, headers={"X-API-Key": API_KEY}) as c:
            assert c.get("/config").json()["content"] == "Mine [x]\n"

    def test_post_content_persists(self, client, isolated_dirs):
        content = "Database [db, sql]\nNetwork [http, timeout]\n"
        resp = client.post("/config", json={"content": content})
        assert resp.status_code == 200 and resp.json() == {"status": "success"}
        assert (isolated_dirs["config"] / "fault_categories.conf").read_text() == content
        assert client.get("/config").json()["content"] == content
        assert not [p for p in isolated_dirs["config"].iterdir() if p.name.endswith(".tmp")]

    # spec: analysis-settings/Setting saved
    def test_post_settings_persists(self, client, isolated_dirs):
        settings = {"multi_label": True, "optimization_method": "TNC", "tolerance": 1e-4}
        assert client.post("/config", json={"settings": settings}).status_code == 200
        saved = json.loads((isolated_dirs["config"] / "settings.json").read_text())
        assert saved == settings
        assert client.get("/config").json()["settings"] == settings

    @pytest.mark.parametrize("payload", [
        {"content": "not valid"},
        {"content": "# only comments\n"},
        {"content": 123},
        {"settings": {"optimization_method": "BFGS"}},
        {"settings": {"tolerance": -1}},
        {"settings": {"unknown": 1}},
        {"content": "A [b]", "extra": True},
        {},
    ])
    def test_post_invalid_rejected(self, client, payload):
        _assert_detail(client.post("/config", json=payload), 422)

    # spec: failure-categorization/Malformed rule
    def test_malformed_rule_names_the_line_and_keeps_the_old_rules(self, client):
        before = client.get("/config").json()["content"]
        detail = _assert_detail(client.post("/config", json={"content": "Database [db]\nbroken line"}), 422)
        assert "line 2" in detail
        assert client.get("/config").json()["content"] == before

    def test_comma_in_category_name_rejected(self, client, isolated_dirs):
        before = (isolated_dirs["config"] / "fault_categories.conf").read_text()
        detail = _assert_detail(client.post("/config", json={"content": "Network, DNS [dns]\n"}), 422)
        assert "must not contain ','" in detail and "line 1" in detail
        assert (isolated_dirs["config"] / "fault_categories.conf").read_text() == before

    def test_content_max_size(self, client):
        big = "A [b]\n" * 50000  # 300 KB > 256 KiB limit, < 1 MiB body limit
        _assert_detail(client.post("/config", json={"content": big}), 422)

    # spec: analysis-settings/Unreadable settings
    def test_corrupt_settings_file_falls_back(self, client, isolated_dirs):
        (isolated_dirs["config"] / "settings.json").write_text("{nope")
        assert client.get("/config").json()["settings"]["optimization_method"] == "L-BFGS-B"

    def test_settings_file_with_legacy_keys(self, client, isolated_dirs):
        (isolated_dirs["config"] / "settings.json").write_text(
            json.dumps({"multi_label": True, "legacy": 1}))
        assert client.get("/config").json()["settings"]["multi_label"] is True

    def test_get_config_when_missing(self, client, isolated_dirs):
        (isolated_dirs["config"] / "fault_categories.conf").unlink()
        assert client.get("/config").json()["content"] == ""

    # spec: analysis-settings/Storage refuses the change
    def test_save_failure_returns_500(self, api_module, client, monkeypatch):
        def fail(*_a, **_k):
            raise OSError("disk full")
        monkeypatch.setattr(api_module.rm_config, "atomic_write_text", fail)
        monkeypatch.setattr(api_module.rm_config, "atomic_write_json", fail)
        assert _assert_detail(client.post("/config", json={"content": "A [b]"}), 500) == \
            "Failed to save configuration"
        assert _assert_detail(client.post("/config", json={"settings": {}}), 500) == \
            "Failed to save settings"


# ── Sentry ingest ────────────────────────────────────────────────────────────

@pytest.fixture
def sentry_token(monkeypatch):
    monkeypatch.setenv("SENTRY_AUTH_TOKEN", "test-token")


class TestIngestValidation:
    # spec: failure-ingestion/Invalid request
    @pytest.mark.parametrize("payload", [
        {"project": "p"},
        {"org": "o"},
        {"org": "o", "project": "p", "days": 0},
        {"org": "o", "project": "p", "days": 91},
        {"org": "o", "project": "p", "days": "abc"},
        {"org": "o", "project": "p", "days": 1.5},
        {"org": "o", "project": "p", "future_hours": 0},
        {"org": "o", "project": "p", "future_hours": 100001},
        {"org": "../etc", "project": "p"},
        {"org": "o", "project": "p/q"},
        {"org": "o", "project": "p", "surprise": 1},
    ])
    def test_rejects_bad_payload(self, client, sentry_token, payload):
        _assert_detail(client.post("/ingest/sentry", json=payload), 422)

    def test_requires_token(self, client):
        detail = _assert_detail(client.post("/ingest/sentry", json={"org": "o", "project": "p"}), 503)
        assert "SENTRY_AUTH_TOKEN" in detail

    # spec: failure-categorization/Rules are missing
    def test_taxonomy_not_loaded(self, client, sentry_token, isolated_dirs):
        (isolated_dirs["config"] / "fault_categories.conf").write_text("# empty\n")
        resp = client.post("/ingest/sentry", json={"org": "o", "project": "p"})
        assert _assert_detail(resp, 500) == "taxonomy not loaded"


class TestIngestPipeline:
    def test_single_project_success(self, api_module, client, sentry_token, monkeypatch, isolated_dirs):
        calls = {}

        def fake(org, project, token, config_path, days, multi_label, cancel_event=None, event_index=None):
            calls.update(org=org, project=project, token=token, days=days, config_path=config_path)
            return (*_synthetic_sentry(), False)

        monkeypatch.setattr(api_module, "load_sentry_failures", fake)
        resp = client.post("/ingest/sentry", json={"org": "acme", "project": "web", "days": 7,
                                                   "future_hours": 500})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert NEW_ID_RE.match(body["id"])
        assert calls["token"] == "test-token" and calls["days"] == 7
        assert Path(calls["config_path"]) == isolated_dirs["config"] / "fault_categories.conf"
        assert body["summary"]["total_failures"] == 40
        assert {m["id"] for m in body["models"]} <= {"go", "mo"} and body["models"]
        assert set(body["plots"]) == {"reliability", "intensity", "categories"}
        assert body["graph_report"] is not None
        out = isolated_dirs["output"]
        assert (out / "logs" / f"{body['id']}.json").is_file()
        assert (out / "analyses" / f"{body['id']}.json").is_file()
        assert (out / "plots" / f"{body['id']}_reliability.png").is_file()
        assert list((out / "temp_plots").iterdir()) == []
        metrics = client.get("/metrics").text
        assert 'rm_analyses_total{result="success"} ' in metrics

        # Archive is visible through /logs, /trends and /report
        logs = client.get("/logs").json()
        assert logs["total"] == 1 and logs["logs"][0]["id"] == body["id"]
        report = client.get(f"/report/{body['id']}/html").json()
        assert body["id"] in report["html"] and "data:image/png;base64," in report["html"]

        # GraphQL sees the new analysis
        q = '{ cascadeChains(analysisId: "%s", limit: 3) { chain occurrenceCount } }' % body["id"]
        gql = client.post("/graphql", json={"query": q}).json()
        assert "errors" not in gql and isinstance(gql["data"]["cascadeChains"], list)

    def test_response_carries_recent_events_total_and_horizon(self, api_module, client, sentry_token,
                                                               monkeypatch):
        t, cat, t0, cats = _synthetic_sentry(n=150)
        monkeypatch.setattr(api_module, "load_sentry_failures", lambda *a, **k: (t, cat, t0, cats, False))
        body = client.post("/ingest/sentry", json={"org": "o", "project": "p", "future_hours": 250}).json()
        assert body["categorized_total"] == 150
        assert [list(r) for r in body["categorized_failures"]] == [list(r) for r in cat[-100:]]
        times = [r[1] for r in body["categorized_failures"]]
        assert times == sorted(times)  # still oldest -> newest
        assert body["future_hours"] == 250
        assert body["truncated"] is False

    # spec: reliability-forecast/No model fits
    def test_no_valid_fit_returns_empty_models(self, api_module, client, sentry_token, monkeypatch):
        """Evenly spaced events (constant rate) have no reliability-growth fit."""
        t = np.linspace(0, 720, 100)
        t0 = datetime.now(timezone.utc) - timedelta(hours=720)
        cat = [(t0.isoformat(), float(x), "Database" if i % 2 else "Network", "d") for i, x in enumerate(t)]
        monkeypatch.setattr(api_module, "load_sentry_failures", lambda *a, **k: (t, cat, t0, [], False))
        resp = client.post("/ingest/sentry", json={"org": "o", "project": "p"})
        assert resp.status_code == 200 and resp.json()["models"] == []

    def _ingest(self, api_module, client, monkeypatch, t, hours_ago, **payload):
        t0 = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
        cat = [(t0.isoformat(), float(x), "Database", "d") for x in t]
        monkeypatch.setattr(api_module, "load_sentry_failures", lambda *a, **k: (t, cat, t0, [], False))
        return client.post("/ingest/sentry", json={"org": "o", "project": "p", **payload}).json()

    # spec: reliability-forecast/Quiet since the last failure
    def test_quiet_time_counts_and_forecast_starts_now(self, api_module, client, sentry_token, monkeypatch):
        t = np.sort(np.random.default_rng(1).uniform(0, 24, 100))  # 100 failures on day 1, then silence
        body = self._ingest(api_module, client, monkeypatch, t, hours_ago=720, future_hours=500)
        assert body["summary"]["duration_hours"] == pytest.approx(720, abs=0.1)
        run = client.get("/trends").json()["runs"][0]
        assert run["mtbf_hours"] == pytest.approx(7.2, abs=0.01)
        go = next(m for m in body["models"] if m["id"] == "go")
        assert go["expected_failures"] < 1  # failures died out weeks ago

    # spec: reliability-forecast/Expected failures
    def test_expected_failures_cover_the_forecast_period(self, api_module, client, sentry_token, monkeypatch):
        T, lam, theta = 720.0, 3.0, 0.01  # exact quantiles of a Musa-Okumoto process
        n = int(np.log1p(lam * theta * T) / theta)
        t = np.expm1(theta * (np.arange(n) + 0.5)) / (lam * theta)
        body = self._ingest(api_module, client, monkeypatch, t, hours_ago=T, future_hours=1000)
        mo = next(m for m in body["models"] if m["id"] == "mo")
        truth = (np.log1p(lam * theta * (T + 1000)) - np.log1p(lam * theta * T)) / theta
        assert mo["expected_failures"] == pytest.approx(truth, rel=0.03)
        assert mo["total_expected_failures"] is None

    # spec: failure-ingestion/Some projects cannot be read
    def test_missing_projects_are_named_in_a_warning(self, api_module, client, sentry_token, monkeypatch):
        def fake_all(*a, event_index=None, **k):
            event_index["skipped"] = [{"project": "billing", "reason": "Sentry denied access (403)."}]
            return (*_synthetic_sentry(), {"web": 40}, False)
        monkeypatch.setattr(api_module, "load_sentry_failures_all", fake_all)
        warnings = client.post("/ingest/sentry", json={"org": "o", "project": "all"}).json()["warnings"]
        assert any(w["code"] == "projects_skipped" and "billing (Sentry denied access (403))" in w["message"]
                   for w in warnings)

    # spec: failure-ingestion/Everything is ignored
    def test_fully_ignored_data_is_explained(self, api_module, client, sentry_token, monkeypatch):
        def fake(*a, event_index=None, **k):
            event_index["ignored"] = {"probe": [0.0] * 7}
            return np.array([]), [], datetime.now(timezone.utc), [], False
        monkeypatch.setattr(api_module, "load_sentry_failures", fake)
        detail = _assert_detail(client.post("/ingest/sentry", json={"org": "o", "project": "p"}), 400)
        assert "All 7 events" in detail and "Ignore" in detail

    # spec: reliability-forecast/Analysis times out
    def test_timed_out_analysis_stops_and_is_not_archived(self, api_module, client, sentry_token,
                                                          monkeypatch, isolated_dirs):
        release, done, outcome = threading.Event(), threading.Event(), {}
        real_fit, real_run = api_module.fit_model, api_module._run_analysis

        def slow_fit(*a, **k):
            release.wait(5)
            return real_fit(*a, **k)

        def tracked_run(*a, **k):
            try:
                outcome["result"] = real_run(*a, **k)
            finally:
                done.set()

        monkeypatch.setattr(api_module, "load_sentry_failures", lambda *a, **k: (*_synthetic_sentry(), False))
        monkeypatch.setattr(api_module, "fit_model", slow_fit)
        monkeypatch.setattr(api_module, "_run_analysis", tracked_run)
        monkeypatch.setattr(api_module, "ANALYSIS_TIMEOUT_SECONDS", 0.3)
        assert "timed out" in _assert_detail(client.post("/ingest/sentry", json={"org": "o", "project": "p"}), 504)
        release.set()
        assert done.wait(10)
        assert outcome["result"] is None
        out = isolated_dirs["output"]
        for sub in ("logs", "analyses", "plots"):
            assert not (out / sub).exists() or list((out / sub).iterdir()) == [], sub

    def test_ids_are_unique(self, api_module):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        ids = {api_module.new_analysis_id(now) for _ in range(200)}
        assert len(ids) > 190
        assert all(NEW_ID_RE.match(i) for i in ids)

    def test_all_projects(self, api_module, client, sentry_token, monkeypatch):
        def fake_all(org, token, config_path, days, multi_label, cancel_event=None, event_index=None):
            t, cat, t0, cats = _synthetic_sentry(multi=True)
            return t, cat, t0, cats, {"api": 10, "web": 30}, False

        monkeypatch.setattr(api_module, "load_sentry_failures_all", fake_all)
        body = client.post("/ingest/sentry", json={"org": "acme", "project": "all"}).json()
        assert list(body["projects"].items()) == [("web", 30), ("api", 10)]
        assert body["truncated"] is False

    def test_all_projects_truncated_flag(self, api_module, client, sentry_token, monkeypatch):
        def fake_all(org, token, config_path, days, multi_label, cancel_event=None, event_index=None):
            t, cat, t0, cats = _synthetic_sentry()
            return t, cat, t0, cats, {"api": 40}, True

        monkeypatch.setattr(api_module, "load_sentry_failures_all", fake_all)
        assert client.post("/ingest/sentry", json={"org": "acme", "project": "all"}).json()["truncated"] is True

    def test_single_project_truncated_flag(self, api_module, client, sentry_token, monkeypatch):
        monkeypatch.setattr(api_module, "load_sentry_failures", lambda *a, **k: (*_synthetic_sentry(), True))
        assert client.post("/ingest/sentry", json={"org": "acme", "project": "p"}).json()["truncated"] is True

    # spec: failure-ingestion/No events
    def test_no_events(self, api_module, client, sentry_token, monkeypatch):
        monkeypatch.setattr(api_module, "load_sentry_failures",
                            lambda *a, **k: (np.array([]), [], datetime.now(timezone.utc), [], False))
        assert "No failure events" in _assert_detail(
            client.post("/ingest/sentry", json={"org": "o", "project": "p"}), 400)

    def test_sentry_error_502(self, api_module, client, sentry_token, monkeypatch):
        def fail(*a, **k):
            raise api_module.SentryError("Sentry authentication failed (401).")
        monkeypatch.setattr(api_module, "load_sentry_failures", fail)
        resp = client.post("/ingest/sentry", json={"org": "o", "project": "p"})
        assert "401" in _assert_detail(resp, 502)
        assert "rm_ingest_failures_total 1" in client.get("/metrics").text or \
            re.search(r"rm_ingest_failures_total [1-9]", client.get("/metrics").text)

    def test_sentry_cancelled_504(self, api_module, client, sentry_token, monkeypatch):
        def fail(*a, **k):
            raise api_module.SentryCancelled("cancelled")
        monkeypatch.setattr(api_module, "load_sentry_failures", fail)
        _assert_detail(client.post("/ingest/sentry", json={"org": "o", "project": "p"}), 504)

    def test_taxonomy_error_inside_loader(self, api_module, client, sentry_token, monkeypatch):
        def fail(*a, **k):
            raise api_module.TaxonomyError("gone")
        monkeypatch.setattr(api_module, "load_sentry_failures", fail)
        assert _assert_detail(client.post("/ingest/sentry", json={"org": "o", "project": "p"}),
                              500) == "taxonomy not loaded"

    # spec: failure-ingestion/Request times out while reading
    def test_fetch_timeout_sets_cancel_flag(self, api_module, client, sentry_token, monkeypatch):
        seen = {}

        def slow(*a, cancel_event=None, **k):
            seen["event"] = cancel_event
            cancel_event.wait(5)
            raise api_module.SentryCancelled("stopped")

        monkeypatch.setattr(api_module, "ANALYSIS_TIMEOUT_SECONDS", 0.2)
        monkeypatch.setattr(api_module, "load_sentry_failures", slow)
        started = time.monotonic()
        resp = client.post("/ingest/sentry", json={"org": "o", "project": "p"})
        assert "timed out" in _assert_detail(resp, 504)
        assert time.monotonic() - started < 3
        assert seen["event"].wait(2)

    def test_analysis_timeout_fires_while_loop_responsive(self, api_module, client, sentry_token,
                                                          monkeypatch):
        release = threading.Event()

        def slow_analysis(*a, **k):
            release.wait(5)
            return {}

        monkeypatch.setattr(api_module, "load_sentry_failures", lambda *a, **k: (*_synthetic_sentry(), False))
        monkeypatch.setattr(api_module, "_run_analysis", slow_analysis)
        monkeypatch.setattr(api_module, "ANALYSIS_TIMEOUT_SECONDS", 0.3)
        started = time.monotonic()
        resp = client.post("/ingest/sentry", json={"org": "o", "project": "p"})
        release.set()
        assert "timed out" in _assert_detail(resp, 504)
        assert time.monotonic() - started < 3
        assert 'rm_analyses_total{result="timeout"}' in client.get("/metrics").text

    def test_analysis_error_500_and_temp_cleanup(self, api_module, client, sentry_token,
                                                 monkeypatch, isolated_dirs):
        monkeypatch.setattr(api_module, "load_sentry_failures", lambda *a, **k: (*_synthetic_sentry(), False))

        def explode(*a, **k):
            raise RuntimeError("plot exploded")
        monkeypatch.setattr(api_module, "plot_categories", explode)
        resp = client.post("/ingest/sentry", json={"org": "o", "project": "p"})
        assert "Analysis failed" in _assert_detail(resp, 500)
        assert "exploded" not in resp.text
        assert list((isolated_dirs["output"] / "temp_plots").iterdir()) == []
        assert 'rm_analyses_total{result="error"}' in client.get("/metrics").text

    # spec: analysis-settings/Analysis uses the settings
    def test_settings_applied(self, api_module, client, sentry_token, monkeypatch):
        client.post("/config", json={"settings": {"multi_label": True, "optimization_method": "TNC",
                                                  "tolerance": 1e-5}})
        seen = {}

        def fake(org, project, token, config_path, days, multi_label, cancel_event=None, event_index=None):
            seen["multi_label"] = multi_label
            return (*_synthetic_sentry(), False)

        real_fit = api_module.fit_model

        def spy_fit(*a, **k):
            seen["method"] = k["method"]
            return real_fit(*a, **k)

        monkeypatch.setattr(api_module, "load_sentry_failures", fake)
        monkeypatch.setattr(api_module, "fit_model", spy_fit)
        assert client.post("/ingest/sentry", json={"org": "o", "project": "p"}).status_code == 200
        assert seen == {"multi_label": True, "method": "TNC"}

    def test_model_fit_failure_tolerated(self, api_module, client, sentry_token, monkeypatch):
        monkeypatch.setattr(api_module, "load_sentry_failures", lambda *a, **k: (*_synthetic_sentry(), False))

        def flaky(t, T, model_name, **k):
            if model_name == "go":
                raise ValueError("bad fit")
            return None, None, None
        monkeypatch.setattr(api_module, "fit_model", flaky)
        body = client.post("/ingest/sentry", json={"org": "o", "project": "p"}).json()
        assert body["models"] == []


class TestFailureContext:
    AID = "AN-20261019-120000-abcdef"
    REF = {"project": "web", "event_id": "a" * 32, "title": "db timeout", "date": "2026-10-19T12:00:00Z"}

    def _store(self, isolated_dirs, aid=None, samples=None):
        d = isolated_dirs["output"] / "samples"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{aid or self.AID}.json").write_text(json.dumps(
            {"org": "acme", "samples": samples or {"Database": [self.REF, dict(self.REF, event_id="b" * 32)]}}))

    def test_ingest_saves_samples_for_the_analysis(self, api_module, client, sentry_token, isolated_dirs, monkeypatch):
        def fake(org, project, token, config_path, days, multi_label, cancel_event=None, event_index=None):
            event_index.setdefault("samples", {})["Database"] = [self.REF]
            return (*_synthetic_sentry(), False)
        monkeypatch.setattr(api_module, "load_sentry_failures", fake)
        aid = client.post("/ingest/sentry", json={"org": "acme", "project": "web"}).json()["id"]
        saved = json.loads((isolated_dirs["output"] / "samples" / f"{aid}.json").read_text())
        assert saved["org"] == "acme" and saved["samples"] == {"Database": [self.REF]}
        assert saved["source"] == "sentry://acme/web (30d)" and saved["issues"] == []

    # spec: issue-insights/Some events are gone
    def test_returns_live_context_and_keeps_partial_results(self, api_module, client, sentry_token, isolated_dirs,
                                                            monkeypatch):
        self._store(isolated_dirs)
        calls = []

        def ctx(org, project, event_id, token, base, cancel):
            calls.append((org, project, event_id, token))
            if event_id == "b" * 32:
                raise api_module.SentryError("Sentry event not found (404). Check the slug.")
            return {"event_id": event_id, "exceptions": [{"type": "TimeoutError", "frames": []}]}
        monkeypatch.setattr(api_module, "get_event_context", ctx)
        body = client.get(f"/analyses/{self.AID}/context", params={"category": "Database"}).json()
        assert calls[0] == ("acme", "web", "a" * 32, "test-token")
        assert [e["event_id"] for e in body["events"]] == ["a" * 32]
        assert body["errors"] == [{"event_id": "b" * 32, "detail": "Sentry event not found (404). Check the slug."}]

    # spec: issue-insights/Newest analysis
    def test_latest_and_limit(self, api_module, client, sentry_token, isolated_dirs, monkeypatch):
        self._store(isolated_dirs)
        monkeypatch.setattr(api_module, "get_event_context", lambda o, p, e, *a: {"event_id": e})
        body = client.get("/analyses/latest/context", params={"category": "Database", "limit": 1}).json()
        assert body["analysis_id"] == self.AID and len(body["events"]) == 1

    def test_all_fetches_failing_is_502(self, api_module, client, sentry_token, isolated_dirs, monkeypatch):
        self._store(isolated_dirs)

        def fail(*a):
            raise api_module.SentryError("Sentry denied access (403).")
        monkeypatch.setattr(api_module, "get_event_context", fail)
        _assert_detail(client.get(f"/analyses/{self.AID}/context", params={"category": "Database"}), 502)

    # spec: issue-insights/Unknown category
    def test_unknown_category_lists_available(self, client, isolated_dirs):
        self._store(isolated_dirs)
        detail = _assert_detail(client.get(f"/analyses/{self.AID}/context", params={"category": "Nope"}), 404)
        assert "available: Database" in detail

    def test_missing_samples_and_bad_ids(self, client):
        assert "run a new analysis" in _assert_detail(
            client.get(f"/analyses/{self.AID}/context", params={"category": "Database"}), 404)
        assert "run an analysis first" in _assert_detail(
            client.get("/analyses/latest/context", params={"category": "Database"}), 404)
        _assert_detail(client.get("/analyses/AN-x/context", params={"category": "Database"}), 400)

    def test_requires_token(self, client, isolated_dirs):
        self._store(isolated_dirs)
        _assert_detail(client.get(f"/analyses/{self.AID}/context", params={"category": "Database"}), 503)

    # spec: analysis-history/Expired results
    def test_samples_are_pruned_with_retention(self, api_module, isolated_dirs):
        self._store(isolated_dirs)
        f = isolated_dirs["output"] / "samples" / f"{self.AID}.json"
        old = time.time() - 100 * 86400
        os.utime(f, (old, old))
        assert api_module.prune_output(90)["samples"] == [f.name]


class TestAgentInsights:
    AID = "AN-20261019-130000-abcdef"

    def _issue(self, gid, title, count, category="General Error", burst=False, share=None):
        return {"group_id": gid, "project": "node", "title": title, "culprit": "app in run", "location": "/app/x.js",
                "category": category, "count": count, "first_seen": "2026-10-01T00:00:00Z",
                "last_seen": "2026-10-19T00:00:00Z", "sample_event_id": gid.rjust(32, "0"), "burst": burst,
                "sentry_url": f"https://acme.sentry.io/issues/{gid}/", **({"share": share} if share is not None else {})}

    # spec: issue-insights/Catch-all categories dominate
    # spec: issue-insights/One issue dominates
    def test_ingest_returns_top_issues_warnings_and_ignored(self, api_module, client, sentry_token, isolated_dirs,
                                                            monkeypatch):
        t, cat, t0, cats = _synthetic_sentry(n=40)
        cat = [(r[0], r[1], "General Error", r[3]) for r in cat]

        def fake(org, project, token, config_path, days, multi_label, cancel_event=None, event_index=None):
            event_index["issues"] = {"1": dict(self._issue("1", "x", 0), _times={"Invariant failed": [0.0] * 30}),
                                     "2": dict(self._issue("2", "x", 0), _times={"CORS rejected": [0.0] * 10})}
            event_index["ignored"] = {"miner.invalid probe": [0.0] * 4}
            return t, cat, t0, cats, False
        monkeypatch.setattr(api_module, "load_sentry_failures", fake)
        body = client.post("/ingest/sentry", json={"org": "acme", "project": "node"}).json()
        assert [i["title"] for i in body["top_issues"]] == ["Invariant failed", "CORS rejected"]
        assert body["top_issues"][0]["share"] == 0.75 and body["top_issues"][0]["burst"] is True
        assert "sample_event_id" not in body["top_issues"][0]
        assert {w["code"] for w in body["warnings"]} == {"coarse_taxonomy", "dominant_issue", "burst", "noise_ignored"}
        assert body["ignored"] == {"count": 4, "top_titles": [{"title": "miner.invalid probe", "count": 4}]}
        saved = json.loads((isolated_dirs["output"] / "samples" / f"{body['id']}.json").read_text())
        assert saved["issues"][0]["sample_event_id"] and saved["warnings"] == body["warnings"]

    def _store(self, isolated_dirs, **extra):
        d = isolated_dirs["output"] / "samples"
        d.mkdir(parents=True, exist_ok=True)
        stored = {"org": "acme", "source": "sentry://acme/node (30d)", "samples": {},
                  "issues": [self._issue("1", "Invariant failed", 700, share=0.7),
                             self._issue("2", "CORS rejected", 280, category="Network", share=0.28)],
                  "ignored": {"count": 0, "top_titles": []},
                  "warnings": [{"code": "coarse_taxonomy", "message": "too coarse"}],
                  "future_hours": 500,
                  "models": [{"name": "Goel-Okumoto", "aic": 10.0, "total_expected_failures": 1100.0, "expected_failures": 40.0},
                             {"name": "Musa-Okumoto", "aic": 12.0, "total_expected_failures": None, "expected_failures": 90.0}],
                  "keystones": [{"name": "General Error", "pagerank": 0.5, "is_bridge": True}],
                  "top_cascade": None, **extra}
        (d / f"{self.AID}.json").write_text(json.dumps(stored))

    def test_issues_endpoint_and_limit(self, client, isolated_dirs):
        self._store(isolated_dirs)
        body = client.get("/analyses/latest/issues", params={"limit": 1}).json()
        assert body["analysis_id"] == self.AID and [i["group_id"] for i in body["issues"]] == ["1"]
        assert "sample_event_id" not in body["issues"][0]

    # spec: issue-insights/Analysis without event data
    def test_issues_missing_for_old_analyses(self, client, isolated_dirs):
        d = isolated_dirs["output"] / "samples"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{self.AID}.json").write_text(json.dumps({"org": "acme", "samples": {}}))
        assert "before 2.15" in _assert_detail(client.get(f"/analyses/{self.AID}/issues"), 404)

    # spec: issue-insights/Stack trace of an issue
    def test_issue_context_fetches_the_issue_sample(self, api_module, client, sentry_token, isolated_dirs,
                                                    monkeypatch):
        self._store(isolated_dirs)
        seen = []
        monkeypatch.setattr(api_module, "get_event_context",
                            lambda org, project, eid, *a: seen.append((org, project, eid)) or {"event_id": eid})
        body = client.get(f"/analyses/{self.AID}/issues/2/context").json()
        assert seen == [("acme", "node", "2".rjust(32, "0"))]
        assert body["issue"]["title"] == "CORS rejected" and body["event"]["event_id"] == "2".rjust(32, "0")
        _assert_detail(client.get(f"/analyses/{self.AID}/issues/999/context"), 404)

    # spec: issue-insights/Brief
    # spec: reliability-forecast/Best model
    def test_brief_combines_everything(self, client, isolated_dirs):
        self._store(isolated_dirs)
        _write_log(isolated_dirs["output"], self.AID, 1000, 660.0, file="sentry://acme/node (30d)")
        b = client.get("/analyses/latest/brief").json()
        assert b["analysis_id"] == self.AID and b["source"] == "sentry://acme/node (30d)"
        assert b["mtbf_hours"] == 0.66 and b["trend"] == "single_run"
        assert b["best_model"] == {"name": "Goel-Okumoto", "aic": 10.0, "forecast_hours": 500,
                                   "expected_failures": 40.0, "expected_remaining": 100.0}
        assert [i["group_id"] for i in b["top_issues"]] == ["1", "2"]
        assert b["next_steps"][0].startswith('Fix "Invariant failed" (700 events, 70%)')
        assert 'get_issue_context(group_id="1")' in b["next_steps"][0]
        assert any("taxonomy" in step for step in b["next_steps"])

    # spec: issue-insights/Tiny issues are not recommended
    def test_brief_only_recommends_issues_above_one_percent(self, client, isolated_dirs):
        self._store(isolated_dirs, issues=[self._issue("1", "Big", 700, share=0.7),
                                           self._issue("3", "Tiny", 4, share=0.004)])
        steps = client.get(f"/analyses/{self.AID}/brief").json()["next_steps"]
        assert any('"Big"' in st for st in steps) and not any('"Tiny"' in st for st in steps)

    # spec: reliability-forecast/No finite total
    @pytest.mark.parametrize("stored_total", [None, 1772.0])  # before 2.16 a 114-year total was stored
    def test_brief_gives_no_remaining_number_without_a_finite_total(self, client, isolated_dirs, stored_total):
        self._store(isolated_dirs, models=[{"name": "Musa-Okumoto", "aic": 1.0, "total_expected_failures": stored_total,
                                            "expected_failures": 90.0}])
        _write_log(isolated_dirs["output"], self.AID, 1000, 660.0)
        best = client.get("/analyses/latest/brief").json()["best_model"]
        assert best["expected_failures"] == 90.0 and best["expected_remaining"] is None

    def test_brief_without_models_says_so(self, client, isolated_dirs):
        self._store(isolated_dirs, models=[], warnings=[])
        steps = client.get(f"/analyses/{self.AID}/brief").json()["next_steps"]
        assert any("No reliability-growth model" in step for step in steps)

    # spec: issue-insights/Healthy analysis
    def test_warnings_quiet_for_healthy_analysis(self, api_module):
        cat = [("t", float(i), ["Database", "Network", "Memory"][i % 3], "d") for i in range(30)]
        issues = [dict(self._issue(str(g), f"bug {g}", 10, category="Database")) for g in range(3)]
        assert api_module._analysis_warnings(cat, issues, {"count": 0}, False) == []


class TestSentryTokenFromUI:
    TOKEN = "sntryu_abc123"

    def _accept(self, api_module, monkeypatch, seen=None):
        def fake(token, base, cancel):
            if seen is not None:
                seen.append(token)
            return [{"slug": "acme", "name": "Acme", "region": "https://de.sentry.io/api/0"}]
        monkeypatch.setattr(api_module, "list_sentry_organizations", fake)

    def test_status_when_nothing_configured(self, client):
        assert client.get("/config/sentry").json() == {"configured": False, "source": "none", "token_type": "none"}

    # spec: sentry-connection/Valid token is saved
    # spec: sentry-connection/Status hides the token
    def test_save_checks_with_sentry_stores_privately_and_never_echoes(self, api_module, client, isolated_dirs,
                                                                       monkeypatch):
        seen = []
        self._accept(api_module, monkeypatch, seen)
        resp = client.post("/config/sentry", json={"token": self.TOKEN})
        assert resp.status_code == 200
        assert resp.json() == {"configured": True, "source": "ui", "token_type": "personal", "organizations": 1}
        assert seen == [self.TOKEN]
        saved = isolated_dirs["config"] / "sentry_token"
        assert saved.read_text() == self.TOKEN
        assert saved.stat().st_mode & 0o777 == 0o600
        assert self.TOKEN not in client.get("/config/sentry").text
        assert client.get("/health").json()["checks"]["sentry_token_configured"] is True

    def test_saved_token_is_used_for_analysis(self, api_module, client, monkeypatch):
        self._accept(api_module, monkeypatch)
        client.post("/config/sentry", json={"token": self.TOKEN})
        used = {}

        def fake(org, project, token, *a, **k):
            used["token"] = token
            return (*_synthetic_sentry(), False)
        monkeypatch.setattr(api_module, "load_sentry_failures", fake)
        assert client.post("/ingest/sentry", json={"org": "acme", "project": "web"}).status_code == 200
        assert used["token"] == self.TOKEN

    # spec: sentry-connection/Environment token wins
    def test_environment_token_wins_and_cannot_be_overwritten(self, client, sentry_token):
        assert client.get("/config/sentry").json()["source"] == "environment"
        _assert_detail(client.post("/config/sentry", json={"token": self.TOKEN}), 409)

    # spec: sentry-connection/Organization token is explained
    def test_organization_token_rejected_with_explanation(self, client, isolated_dirs):
        detail = _assert_detail(client.post("/config/sentry", json={"token": "sntrys_xyz"}), 422)
        assert "organization token" in detail
        assert not (isolated_dirs["config"] / "sentry_token").exists()

    # spec: sentry-connection/Rejected token is not saved
    def test_token_sentry_rejects_is_not_saved(self, api_module, client, isolated_dirs, monkeypatch):
        def fail(*a):
            raise api_module.SentryError("Sentry authentication failed (401).")
        monkeypatch.setattr(api_module, "list_sentry_organizations", fail)
        assert "not saved" in _assert_detail(client.post("/config/sentry", json={"token": self.TOKEN}), 422)
        assert not (isolated_dirs["config"] / "sentry_token").exists()

    def test_malformed_token_rejected(self, client):
        assert client.post("/config/sentry", json={"token": "abc def\n"}).status_code == 422

    # spec: sentry-connection/Token can be removed
    def test_remove(self, api_module, client, isolated_dirs, monkeypatch):
        self._accept(api_module, monkeypatch)
        client.post("/config/sentry", json={"token": self.TOKEN})
        assert client.post("/config/sentry", json={"token": ""}).json()["configured"] is False
        assert not (isolated_dirs["config"] / "sentry_token").exists()


class TestSentryOrganizations:
    def test_requires_token(self, client):
        _assert_detail(client.get("/ingest/sentry/organizations"), 503)

    def test_lists_organizations(self, api_module, client, sentry_token, monkeypatch):
        orgs = [{"slug": "acme", "name": "Acme", "region": "https://de.sentry.io/api/0"}]
        monkeypatch.setattr(api_module, "list_sentry_organizations", lambda token, base, cancel: orgs)
        assert client.get("/ingest/sentry/organizations").json() == {"count": 1, "organizations": orgs}

    def test_sentry_error(self, api_module, client, sentry_token, monkeypatch):
        def fail(*a):
            raise api_module.SentryError("Sentry authentication failed (401).")
        monkeypatch.setattr(api_module, "list_sentry_organizations", fail)
        _assert_detail(client.get("/ingest/sentry/organizations"), 502)


class TestSentryProjects:
    def test_requires_org(self, client):
        _assert_detail(client.get("/ingest/sentry/projects"), 422)

    def test_invalid_org(self, client):
        _assert_detail(client.get("/ingest/sentry/projects", params={"org": "a/b"}), 422)

    def test_requires_token(self, client):
        _assert_detail(client.get("/ingest/sentry/projects", params={"org": "acme"}), 503)

    def test_lists_projects(self, api_module, client, sentry_token, monkeypatch):
        monkeypatch.setattr(api_module, "list_sentry_projects",
                            lambda org, token, base, cancel: [{"slug": "web", "name": "Web"},
                                                              {"slug": "api"}, "junk"])
        body = client.get("/ingest/sentry/projects", params={"org": "acme"}).json()
        assert body == {"org": "acme", "count": 3, "projects": [
            {"slug": "web", "name": "Web"}, {"slug": "api", "name": "api"}]}

    def test_sentry_error(self, api_module, client, sentry_token, monkeypatch):
        def fail(*a):
            raise api_module.SentryError("Sentry organization not found (404).")
        monkeypatch.setattr(api_module, "list_sentry_projects", fail)
        _assert_detail(client.get("/ingest/sentry/projects", params={"org": "acme"}), 502)

    def test_timeout(self, api_module, client, sentry_token, monkeypatch):
        def slow(org, token, base, cancel):
            cancel.wait(5)
            return []
        monkeypatch.setattr(api_module, "ANALYSIS_TIMEOUT_SECONDS", 0.2)
        monkeypatch.setattr(api_module, "list_sentry_projects", slow)
        _assert_detail(client.get("/ingest/sentry/projects", params={"org": "acme"}), 504)


# ── Logs / prune / trends ────────────────────────────────────────────────────

def _write_log(output_dir: Path, log_id: str, tf: int, dh: float, date="2026-01-01 00:00", mtime=None,
               file="sentry://x", **summary):
    d = output_dir / "logs"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{log_id}.json"
    p.write_text(json.dumps({"id": log_id, "date": date, "file": file, "status": "Completed",
                             "summary": {"total_failures": tf, "duration_hours": dh, **summary}}))
    if mtime is not None:
        os.utime(p, (mtime, mtime))
    return p


class TestLogsAndTrends:
    def test_logs_empty(self, client):
        assert client.get("/logs").json() == {"total": 0, "logs": []}

    # spec: analysis-history/Damaged record
    def test_logs_pagination_and_corrupt_skipped(self, client, isolated_dirs, caplog):
        out = isolated_dirs["output"]
        for i in range(5):
            _write_log(out, f"AN-2026010{i + 1}-000000", 10, 5.0, date=f"2026-01-0{i + 1} 00:00")
        (out / "logs" / "AN-20260109-000000.json").write_text("{corrupt")
        (out / "logs" / "AN-20260110-000000.json").write_text("[1, 2]")
        body = client.get("/logs", params={"limit": 2, "offset": 1}).json()
        assert body["total"] == 5
        assert [e["id"] for e in body["logs"]] == ["AN-20260104-000000", "AN-20260103-000000"]
        assert "corrupt" in caplog.text

    # spec: analysis-history/Runs in the same minute
    def test_logs_same_minute_newest_first(self, client, isolated_dirs):
        """Runs in the same minute share a 'date'; the ID's seconds must order them."""
        out = isolated_dirs["output"]
        ids = ["AN-20261016-172738-db2b50", "AN-20261016-172744-a45845", "AN-20261016-172741-7253ad"]
        for aid in ids:
            _write_log(out, aid, 10, 5.0, date="2026-10-16 17:27")
        assert [e["id"] for e in client.get("/logs").json()["logs"]] == sorted(ids, reverse=True)

    def test_trends(self, client, isolated_dirs):
        out = isolated_dirs["output"]
        assert client.get("/trends").json() == {"groups": [], "runs": [], "trend": "insufficient_data"}
        _write_log(out, "AN-20260101-000000", 10, 10.0, mtime=1000)
        assert client.get("/trends").json()["trend"] == "single_run"
        _write_log(out, "AN-20260102-000000", 5, 10.0, mtime=2000)
        body = client.get("/trends").json()
        assert body["trend"] == "improving" and body["num_runs"] == 2
        _write_log(out, "AN-20260103-000000", 40, 10.0, mtime=3000)
        assert client.get("/trends").json()["trend"] == "degrading"
        _write_log(out, "AN-20260104-000000", 10, 10.0, mtime=4000)
        assert client.get("/trends").json()["trend"] == "stable"

    # spec: analysis-history/Different projects
    def test_trends_grouped_by_source(self, client, isolated_dirs):
        out = isolated_dirs["output"]
        _write_log(out, "AN-20260101-000000", 10, 10.0, mtime=1000, file="sentry://o/web (30d)")
        _write_log(out, "AN-20260102-000000", 100, 10.0, mtime=2000, file="sentry://o/api (30d)")
        _write_log(out, "AN-20260103-000000", 5, 10.0, mtime=3000, file="sentry://o/web (30d)")
        _write_log(out, "AN-20260104-000000", 1, 10.0, mtime=4000, file="sentry://o/web (30d)")  # <2 failures
        body = client.get("/trends").json()
        assert [g["file"] for g in body["groups"]] == ["sentry://o/web (30d)", "sentry://o/api (30d)"]
        web, api = body["groups"]
        assert web["trend"] == "improving" and web["num_runs"] == 2 and web["mtbf_change_pct"] == 100.0
        assert api["trend"] == "single_run" and api["num_runs"] == 1
        # top-level keys describe the most recent run's group, not web-vs-api
        assert body["trend"] == "improving" and body["num_runs"] == 2
        assert len(body["runs"]) == 3

    # spec: analysis-history/Runs measured differently
    def test_trend_ignores_runs_measured_the_old_way(self, client, isolated_dirs):
        out = isolated_dirs["output"]
        _write_log(out, "AN-20260101-000000", 100, 24.0)
        _write_log(out, "AN-20260102-000000", 100, 720.0, observed_to="analysis")
        body = client.get("/trends").json()
        assert body["trend"] == "single_run" and len(body["runs"]) == 2
        _write_log(out, "AN-20260103-000000", 200, 720.0, observed_to="analysis")
        body = client.get("/trends").json()
        assert body["trend"] == "degrading" and body["mtbf_change_pct"] == -50.0

    # spec: analysis-history/Restored backup
    def test_order_does_not_depend_on_file_times(self, client, isolated_dirs):
        out = isolated_dirs["output"]
        _write_log(out, "AN-20260102-000000", 5, 10.0, mtime=1000)  # restored first
        _write_log(out, "AN-20260101-000000", 10, 10.0, mtime=9000)
        assert client.get("/trends").json()["trend"] == "improving"

    # spec: analysis-history/Figures are meaningless
    def test_mtbf_helper(self, api_module):
        assert api_module._mtbf_and_rate(10, 20.0) == (2.0, 0.5)
        assert api_module._mtbf_and_rate(1, 20.0) == (None, None)
        assert api_module._mtbf_and_rate(10, 0) == (None, None)
        assert api_module._mtbf_and_rate(None, None) == (None, None)

    # spec: analysis-history/Expired results
    def test_prune(self, api_module, client, isolated_dirs):
        out = isolated_dirs["output"]
        old = time.time() - 100 * 86400
        _write_log(out, "AN-20250101-000000", 1, 1.0, mtime=old)
        _write_log(out, "AN-20260101-000000", 1, 1.0)
        for sub, name in [("analyses", "AN-20250101-000000.json"), ("plots", "AN-20250101-000000_reliability.png")]:
            (out / sub).mkdir(parents=True, exist_ok=True)
            p = out / sub / name
            p.write_text("x")
            os.utime(p, (old, old))
        (out / "temp_plots").mkdir(parents=True, exist_ok=True)
        stale = out / "temp_plots" / "plot_dead_reliability_plot.png"
        stale.write_text("x")
        os.utime(stale, (time.time() - 7200,) * 2)
        fresh = out / "temp_plots" / "plot_live_reliability_plot.png"
        fresh.write_text("x")

        body = client.post("/logs/prune", params={"retention_days": 90}).json()
        assert body["pruned"] == 4
        assert body["by_directory"] == {"logs": 1, "analyses": 1, "plots": 1, "samples": 0, "temp_plots": 1}
        assert (out / "logs" / "AN-20260101-000000.json").exists()
        assert fresh.exists() and not stale.exists()

    # spec: analysis-history/Too short a period
    def test_prune_default_and_validation(self, client):
        assert client.post("/logs/prune").json()["pruned"] == 0
        _assert_detail(client.post("/logs/prune", params={"retention_days": 3}), 422)
        _assert_detail(client.post("/logs/prune", params={"retention_days": "x"}), 422)

    def test_prune_forgets_cached_analyses(self, api_module, isolated_dirs):
        from web.api import graphql_schema as gql
        gql.store_analysis_data("AN-20250101-000000", [("x", 0.0, "A", "d")])
        path = isolated_dirs["output"] / "analyses" / "AN-20250101-000000.json"
        os.utime(path, (time.time() - 400 * 86400,) * 2)
        api_module.prune_output(90)
        assert gql.get_categorized_data("AN-20250101-000000") is None

    def test_prune_unlink_failure_logged(self, api_module, isolated_dirs, monkeypatch, caplog):
        out = isolated_dirs["output"]
        _write_log(out, "AN-20250101-000000", 1, 1.0, mtime=time.time() - 400 * 86400)

        def deny(self, *a, **k):
            raise PermissionError("read-only")
        monkeypatch.setattr(Path, "unlink", deny)
        result = api_module.prune_output(90)
        assert result["logs"] == []
        assert "Failed to prune" in caplog.text

    # spec: analysis-history/Retention switched off
    def test_retention_disabled_lifespan(self, api_module, monkeypatch, caplog):
        monkeypatch.setattr(api_module, "RETENTION_DAYS", 0)
        with TestClient(api_module.app, headers={"X-API-Key": API_KEY}) as c:
            assert c.get("/health/live").status_code == 200
        assert "retention pruning disabled" in caplog.text


# ── Reports ──────────────────────────────────────────────────────────────────

class TestReport:
    # spec: analysis-history/Attempt to read other files
    @pytest.mark.parametrize("bad", ["not-an-id", "AN-2026", "AN-20260101-000000-XYZ123", "...", "AN-20260101-000000.json"])
    def test_invalid_ids(self, client, bad):
        _assert_detail(client.get(f"/report/{bad}/html"), 400)

    # spec: analysis-history/Attempt to read other files
    @pytest.mark.parametrize("path", ["/report/../../etc/passwd/html", "/report/..%2F..%2Fetc/html",
                                      "/report/%2e%2e/html"])
    def test_traversal_segments_never_reach_files(self, client, path):
        assert client.get(path).status_code in (400, 404)

    def test_not_found(self, client):
        assert "not found" in _assert_detail(client.get("/report/AN-20260101-000000/html"), 404)

    def test_corrupt_record(self, client, isolated_dirs):
        d = isolated_dirs["output"] / "logs"
        d.mkdir(parents=True)
        (d / "AN-20260101-000000.json").write_text("{nope")
        assert "corrupt" in _assert_detail(client.get("/report/AN-20260101-000000/html"), 500)

    def test_legacy_and_new_ids_render(self, client, isolated_dirs):
        out = isolated_dirs["output"]
        for aid in ("AN-20260101-000000", "AN-20260101-000000-a1b2c3"):
            _write_log(out, aid, 12, 24.0)
            html = client.get(f"/report/{aid}/html").json()["html"]
            assert aid in html and "UTC" in html and "2.17.1" in html
            assert "data:image/png" not in html

    # spec: analysis-history/Report
    def test_report_kpis_match_trends_and_na(self, client, isolated_dirs):
        out = isolated_dirs["output"]
        _write_log(out, "AN-20260101-000000", 12, 24.0)
        html = client.get("/report/AN-20260101-000000/html").json()["html"]
        assert ">2.00h<" in html and ">0.5/h<" in html
        _write_log(out, "AN-20260102-000000", 1, 0.0)
        html = client.get("/report/AN-20260102-000000/html").json()["html"]
        assert html.count('class="value">n/a<') == 2 and html.count("<strong>n/a</strong>") == 2


# ── GraphQL ──────────────────────────────────────────────────────────────────

class TestGraphQLEndpoint:
    def _store(self):
        from web.api import graphql_schema as gql
        data = [(f"t{i}", i * 0.25, ["Database", "Network", "Memory"][i % 3], "d") for i in range(30)]
        gql.store_analysis_data("AN-20260101-000000-abcdef", data)
        return "AN-20260101-000000-abcdef"

    def test_query_ok(self, client):
        aid = self._store()
        resp = client.post("/graphql", json={"query": "query Q($id: String!) { keystoneCategories(analysisId: $id) { node } }",
                                             "variables": {"id": aid}, "operationName": "Q"})
        assert resp.status_code == 200
        assert len(resp.json()["data"]["keystoneCategories"]) == 3

    @pytest.mark.parametrize("body,status", [
        (b"not json", 400),
        (b"[1]", 400),
        (b'{"query": ""}', 400),
        (b'{"query": "{ availableAnalyses }", "variables": [1]}', 400),
        (b'{"query": "{ availableAnalyses }", "operationName": 5}', 400),
        (b'{"query": "{ __schema { types { name } } }"}', 400),
        (b'{"query": "{ availableAnalyses "}', 400),
        (b'{"query": "{ nope }"}', 400),
    ])
    def test_bad_requests(self, client, body, status):
        resp = client.post("/graphql", content=body, headers={"Content-Type": "application/json"})
        _assert_detail(resp, status)

    def test_too_large(self, api_module, client, monkeypatch):
        monkeypatch.setattr(api_module, "MAX_GRAPHQL_BYTES", 10)
        _assert_detail(client.post("/graphql", json={"query": "{ availableAnalyses }"}), 413)

    def test_depth_limit(self, client):
        q = "{ failureGraph(analysisId: \"x\") { graphJson { nodes { id } } } }"
        assert client.post("/graphql", json={"query": q}).status_code == 200
        deep = "query { " + "a { " * 12 + "b" + " }" * 12 + " }"
        resp = client.post("/graphql", json={"query": deep})
        assert resp.status_code == 400

    def test_argument_bounds(self, client):
        aid = self._store()
        for q in [
            '{ failureGraph(analysisId: "%s", cascadeWindowHours: 0.5) { graphMetrics { numCategories } } }',
            '{ failureGraph(analysisId: "%s", cascadeWindowHours: 721) { graphMetrics { numCategories } } }',
            '{ failureGraph(analysisId: "%s", minCooccurrence: 0) { graphMetrics { numCategories } } }',
            '{ failureGraph(analysisId: "%s", minCooccurrence: 1001) { graphMetrics { numCategories } } }',
            '{ keystoneCategories(analysisId: "%s", limit: 0) { node } }',
            '{ cascadeChains(analysisId: "%s", limit: 101) { chain } }',
        ]:
            body = client.post("/graphql", json={"query": q % aid}).json()
            assert body["errors"] and "must be between" in body["errors"][0], body
        body = client.post("/graphql", json={"query": "{ keystoneCategoriesAcross(limit: 500) { node } }"}).json()
        assert "must be between" in body["errors"][0]

    def test_resolver_errors_sanitized(self, client, monkeypatch, caplog):
        from web.api import graphql_schema as gql

        def boom(*a, **k):
            raise RuntimeError("secret /var/lib/stuff")
        monkeypatch.setattr(gql, "get_failure_report", boom)
        body = client.post("/graphql", json={"query": '{ cascadeChains(analysisId: "AN-20260101-000000") { chain } }'}).json()
        assert body["errors"] == ["Internal error while resolving field 'cascadeChains'"]
        assert "secret" in caplog.text  # logged server-side only

    def test_timeout(self, api_module, client, monkeypatch):
        from web.api import graphql_schema as gql
        release = threading.Event()

        def slow(*a, **k):
            release.wait(5)
            return {"data": None}, True
        monkeypatch.setattr(gql, "execute_query", slow)
        monkeypatch.setattr(api_module, "ANALYSIS_TIMEOUT_SECONDS", 0.2)
        resp = client.post("/graphql", json={"query": "{ availableAnalyses }"})
        release.set()
        _assert_detail(resp, 504)


# ── Running from a checkout ──────────────────────────────────────────────────

def test_uvicorn_style_import_from_web_api_dir(tmp_path):
    """`cd web/api && uvicorn main:app` must be able to import `modeler`."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update(RELIABILITY_API_KEY="k", CONFIG_DIR=str(tmp_path / "c"), OUTPUT_DIR=str(tmp_path / "o"))
    proc = subprocess.run(
        [sys.executable, "-c", "import main; print(main.app.version)"],
        cwd=REPO_ROOT / "web" / "api", env=env, capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip().endswith("2.17.1")


def test_import_refused_without_key(tmp_path):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "RELIABILITY_API_KEY",
                                                              "ALLOW_INSECURE_NO_AUTH")}
    proc = subprocess.run(
        [sys.executable, "-c", "import main"],
        cwd=REPO_ROOT / "web" / "api", env=env, capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode != 0
    assert "RELIABILITY_API_KEY is not set" in proc.stderr
