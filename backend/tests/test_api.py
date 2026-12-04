import json

import pytest
from fastapi.testclient import TestClient

from app import api
from app.config import settings
from app.main import app
from tests.test_graph import env, set_client  # noqa: F401  (fixtures/helpers)


@pytest.fixture
def client(env):  # noqa: F811
    api._hits.clear()
    with TestClient(app) as c:
        yield c


def start(client, **body):
    r = client.post("/runs", json=body or {"call_id": "call_1"})
    assert r.status_code == 202, r.text
    return r.json()["run_id"]


def test_run_lifecycle_pause_approve_and_inspect(client, env):  # noqa: F811
    run_id = start(client)
    run = client.get(f"/runs/{run_id}").json()
    assert run["status"] == "awaiting_approval"
    assert [a["tool"] for a in run["pending_actions"]] == [
        "flag_call_for_review",
        "schedule_callback",
        "create_task",
    ]
    assert run["result"]["transcript"]["turns"][3]["text"] == "[OTP]"  # PII masked before storage

    pending = client.get("/approvals/pending").json()
    assert [p["run_id"] for p in pending] == [run_id]
    assert len(pending[0]["rejected_by_guardrails"]) == 3

    bad = client.post(
        f"/approvals/{run_id}", json={"decisions": [{"index": 9, "decision": "approve"}]}
    )
    assert bad.status_code == 422
    ok = client.post(
        f"/approvals/{run_id}",
        json={
            "decisions": [
                {"index": 0, "decision": "approve", "decided_by": "asha"},
                {"index": 1, "decision": "reject"},
            ]
        },
    )
    assert ok.json()["status"] == "completed"
    again = client.post(f"/approvals/{run_id}", json={"decisions": []})
    assert again.status_code == 409  # approval conflict: already decided

    writes = client.get(f"/runs/{run_id}/writes").json()
    assert len(writes["review_flags"]) == 1 and writes["callbacks"] == [] and writes["tasks"] == []
    trace = client.get(f"/runs/{run_id}/trace").json()
    assert trace["totals"]["llm_calls"] >= 5 and trace["totals"]["cost_inr"] > 0
    assert [w["approved_by"] for w in trace["write_calls"]] == ["asha"]
    assert client.get("/approvals/pending").json() == []


def test_sse_streams_nodes_then_final_status(client):
    run_id = start(client)
    with client.stream("GET", f"/runs/{run_id}/events") as r:
        events = [json.loads(line[6:]) for line in r.iter_lines() if line.startswith("data: ")]
    nodes = [e["node"] for e in events if e["type"] == "node"]
    assert {"ingest", "triage", "planner", "await_approval"} <= set(nodes)
    assert events[-1] == {"type": "run", "status": "awaiting_approval"}


def test_failed_agent_run_still_reaches_review(client):
    set_client(extractor="not json")
    run_id = start(client)
    run = client.get(f"/runs/{run_id}").json()
    assert run["status"] == "awaiting_approval"
    assert run["result"]["errors"][0].startswith("extractor:")


def test_errors_404_422(client):
    assert client.get("/runs/nope").status_code == 404
    assert client.get("/calls/missing_call").status_code == 404
    assert client.get("/calls/bad id!").status_code in (404, 422)
    assert client.post("/runs", json={}).status_code == 422
    assert client.post("/runs", json={"call_id": "missing_call"}).status_code == 404
    assert client.post("/runs", json={"call_id": "../etc"}).status_code == 422


def test_calls_list_and_detail(client):
    r = client.post("/runs", json={"call_id": "sample_01"})
    assert r.status_code == 202
    calls = {c["call_id"]: c for c in client.get("/calls").json()}
    assert calls["sample_01"]["source"] == "sample" and calls["sample_01"]["run"]["flags"] == 1
    detail = client.get("/calls/sample_01").json()
    assert detail["customer_id"] == "C0001" and "[OTP]" in json.dumps(detail["transcript"])
    assert detail["runs"][0]["run_id"] == calls["sample_01"]["run"]["run_id"]


def test_upload_works_locally_but_not_in_public_demo(client, monkeypatch):
    tr = {
        "call_id": "x",
        "language": "english",
        "turns": [
            {"speaker": "agent", "text": "Hello, ShopKart support.", "start": 0},
            {"speaker": "customer", "text": "Wrong number, sorry.", "start": 4},
        ],
    }
    r = client.post("/runs", json={"transcript": tr, "customer_id": "C1"})
    assert r.status_code == 202 and r.json()["call_id"].startswith("upload_")
    monkeypatch.setattr(settings, "public_demo", True)
    assert client.post("/runs", json={"transcript": tr}).status_code == 403
    assert client.post("/runs", json={"call_id": "call_1"}).status_code == 403  # not a known sample


def test_rate_limit_and_daily_cap(client, monkeypatch):
    monkeypatch.setattr(settings, "run_rate_per_min", 2)
    start(client)
    start(client)
    assert client.post("/runs", json={"call_id": "call_1"}).status_code == 429
    api._hits.clear()
    monkeypatch.setattr(settings, "daily_run_cap", 1)
    assert client.post("/runs", json={"call_id": "call_1"}).status_code == 429


def test_startup_marks_stale_running_runs_failed(env):  # noqa: F811
    from app.graph import runner

    run_id = runner.create_run("call_1")  # left 'running' = server died mid-run
    with TestClient(app) as c:
        run = c.get(f"/runs/{run_id}").json()
    assert run["status"] == "failed" and "restarted" in run["error"]


def test_results_endpoint_reads_files(client):
    r = client.get("/results").json()
    assert isinstance(r["runs"], list)  # empty until real eval runs are committed


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"
