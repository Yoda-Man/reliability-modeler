"""Damaged records, exact changes, incomplete rules and bounded inputs."""
import json

import pytest

from modeler import config as rm_config
from modeler.graphs import build_failure_graphs, generate_graph_insights
from web.api import graphql_schema as gql

GOOD, BAD = "AN-20260101-000001", "AN-20260102-000001"


def _record(log_id, total, hours, **fields):
    d = rm_config.logs_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{log_id}.json").write_text(json.dumps({
        "id": log_id, "date": f"{log_id[3:7]}-{log_id[7:9]}-{log_id[9:11]} 00:00", "file": "sentry://o/p (30d)",
        "status": "Completed", "summary": {"total_failures": total, "duration_hours": hours}, **fields}))


# spec: analysis-history/Unusable figures
@pytest.mark.parametrize("damage", [
    {"summary": "gone"}, {"summary": {"total_failures": "ten", "duration_hours": "x"}},
    {"summary": {"total_failures": float("nan"), "duration_hours": float("inf")}},
    {"summary": {"total_failures": -5, "duration_hours": 10}}, {"summary": {"total_failures": 10 ** 400, "duration_hours": 1}},
    {"summary": None, "file": None, "date": None, "id": None}, {"summary": {"total_failures": 5, "duration_hours": 9, "observed_to": []}},
])
def test_damaged_record_does_not_hide_the_others(client, damage):
    _record(GOOD, 10, 100)
    _record(BAD, 1, 1, **damage)
    rm_config.samples_dir().mkdir(parents=True)
    (rm_config.samples_dir() / f"{BAD}.json").write_text(json.dumps({"org": "o", "issues": []}))
    logs = client.get("/logs").json()
    assert logs["total"] == 2 and {e["id"] for e in logs["logs"]} == {GOOD, BAD}
    assert GOOD in [r["id"] for r in client.get("/trends").json()["runs"]]
    assert client.get(f"/analyses/{BAD}/brief").status_code == 200
    report = client.get(f"/report/{BAD}/html")
    assert report.status_code == 200
    assert not any(bad in report.json()["html"] for bad in (">nan", ">inf", ">ten", "None"))


def test_damaged_event_index_is_reported(client):
    rm_config.samples_dir().mkdir(parents=True)
    (rm_config.samples_dir() / f"{BAD}.json").write_text("[]")
    resp = client.get(f"/analyses/{BAD}/issues")
    assert resp.status_code == 500 and "unreadable" in resp.json()["detail"]


# spec: analysis-history/Markup in a record
def test_report_never_contains_archived_markup(client):
    evil = "<script>alert(1)</script>"
    _record(GOOD, evil, evil, file=evil, date=evil)
    assert "<script" not in client.get(f"/report/{GOOD}/html").json()["html"]


# spec: analysis-history/Very reliable system
def test_rate_change_of_a_very_reliable_system(client):
    _record(GOOD, 10, 20000)
    _record(BAD, 10, 40000)
    trends = client.get("/trends").json()
    assert (trends["mtbf_change_pct"], trends["rate_change_pct"]) == (100.0, -50.0)


# spec: analysis-history/Second page
def test_history_pages(client):
    ids = [f"AN-2026010{i}-000000" for i in (1, 2, 3)]
    for log_id in ids:
        _record(log_id, 2, 2)
    first, second = (client.get("/logs", params={"limit": 2, "offset": o}).json() for o in (0, 2))
    assert [e["id"] for e in first["logs"]] == ids[:0:-1]
    assert [e["id"] for e in second["logs"]] == ids[:1] and second["total"] == 3


# spec: analysis-history/Absurdly long period
def test_absurd_retention_period(client):
    _record(GOOD, 2, 2)
    for days in (10 ** 9, 10 ** 400):
        resp = client.post(f"/logs/prune?retention_days={days}")
        assert resp.status_code == 422
    assert "36500" in client.post("/logs/prune?retention_days=1000000000").json()["detail"]
    assert client.get("/logs").json()["total"] == 1


# spec: failure-categorization/Rule without keywords
# spec: failure-categorization/Rule without a name
@pytest.mark.parametrize("content,line", [("Network [dns]\nDatabase []", 2), ("Network [dns]\nDatabase [ , ]", 2),
                                          ("[timeout, refused]\nNetwork [dns]", 1)])
def test_incomplete_rules_are_refused(client, content, line):
    before = client.get("/config").json()["content"]
    resp = client.post("/config", json={"content": content})
    assert resp.status_code == 422 and f"line {line}" in resp.json()["detail"]
    assert client.get("/config").json()["content"] == before


# spec: analysis-settings/Unknown solver
def test_unknown_solver_keeps_the_old_settings(client):
    before = client.get("/config").json()["settings"]
    assert client.post("/config", json={"settings": {"optimization_method": "magic"}}).status_code == 422
    assert client.get("/config").json()["settings"] == before


# spec: service-health/Invented request methods
def test_invented_methods_share_one_label(client):
    for i in range(5):
        client.request(f"FOO{i}", "/health/live")
    text = client.get("/metrics").text
    assert 'method="OTHER"' in text and "FOO" not in text


# spec: service-health/Number expected
def test_invalid_number_stops_the_start(api_module, monkeypatch):
    monkeypatch.setenv("RETENTION_DAYS", "ninety")
    with pytest.raises(RuntimeError, match="RETENTION_DAYS must be an integer"):
        api_module._env_int("RETENTION_DAYS", 90)


def _hub():
    pairs = [("Hub, X", 30), ("Hub, Y", 30), ("X, Y", 3)]
    return [("", h / 4, cats, "") for h, cats in enumerate(c for c, n in pairs for _ in range(n))]


# spec: failure-network/Plain-language summary
def test_summary_does_not_claim_causes():
    report = build_failure_graphs(_hub())
    assert report.cascade_chains and any(c.is_keystone for c in report.centrality)
    text = "\n".join(generate_graph_insights(report)).lower()
    assert "connected to 2 other categories" in text and "followed by" in text
    assert not [w for w in ("trigger", "ripple", "prevent", "impact", "root cause") if w in text]


# spec: failure-network/Single category
def test_single_category_has_no_network():
    assert build_failure_graphs([("", float(i), "Database", "") for i in range(10)]) is None


# spec: failure-network/Network query with marks
def test_network_query_returns_the_same_marks():
    gql.store_analysis_data(GOOD, _hub())
    body, ok = gql.execute_query('{ failureGraph(analysisId: "%s") { centralityScores { node isKeystone isBridge } '
                                 'graphJson { nodes { id isKeystone isBridge } } } }' % GOOD)
    assert ok, body
    graph = body["data"]["failureGraph"]
    marks = {n["id"]: (n["isKeystone"], n["isBridge"]) for n in graph["graphJson"]["nodes"]}
    assert marks == {c["node"]: (c["isKeystone"], c["isBridge"]) for c in graph["centralityScores"]}
    assert marks["Hub"][0] is True


# spec: failure-network/Damaged analysis
@pytest.mark.parametrize("rows", [[["only one field"]] * 6, [["", "soon", "Database", ""]] * 6, [None] * 6, [["", 1, None, ""]] * 6])
def test_damaged_analysis_is_left_out(rows):
    gql.store_analysis_data(GOOD, _hub())
    gql.clear_caches()
    (rm_config.analyses_dir() / f"{BAD}.json").write_text(json.dumps(rows))
    body, ok = gql.execute_query("{ keystoneCategoriesAcross { node keystoneCount totalAnalyses } }")
    assert ok and "errors" not in body, body
    assert body["data"]["keystoneCategoriesAcross"][0] == {"node": "Hub", "keystoneCount": 1, "totalAnalyses": 1}
