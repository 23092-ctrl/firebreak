"""Console API against real containers, rules agent (fast and deterministic): chaos -> autopilot incident -> resolved.
run: .venv/bin/python -m pytest -q tests/test_server.py   (Docker; ~1 min)"""
import os
import threading
import time
import pytest

os.environ["FIREBREAK_PROD_PORT"] = "18820"
os.environ["FIREBREAK_AGENT"] = "rules"
from fastapi.testclient import TestClient  # noqa: E402
from firebreak import server  # noqa: E402

pytestmark = pytest.mark.docker


@pytest.fixture(scope="module")
def client():
    server.C.agent_name = "rules"
    with TestClient(server.app) as c:
        yield c
    server.C.bg.stop(); server.C.env.destroy()


def wait(pred, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = pred()
        if v:
            return v
        time.sleep(1)
    raise AssertionError("timed out")


def test_state_and_static(client):
    s = client.get("/api/state").json()
    assert s["specs"]["checkout"]["release"] == "v1" and s["agent"] == "rules" and s["autopilot"] is True
    assert client.get("/").status_code == 200 and client.get("/static/app.js").status_code == 200
    assert client.get("/compare").status_code == 200
    assert client.get("/repo-guard").status_code == 200
    assert client.get("/api/repo-guard").json()["scenario"] == "git_pytest_regression"
    assert client.get("/ai-repair").status_code == 200
    assert client.get("/api/ai-repair").json()["verdict"] == "AI_REPAIR_SUCCESS"
    rows = client.get("/api/benchmark").json()
    assert len(rows) == 45 and all("arm" in r and "state" in r for r in rows)


def test_bad_input_rejected(client):
    assert client.post("/api/chaos/rm_rf").status_code == 400
    assert client.post("/api/agent", json={"agent": "gpt"}).status_code == 400
    assert client.post("/api/incidents/INC-x/approve").status_code == 404


def test_chaos_triggers_autonomous_incident_that_resolves(client):
    time.sleep(5)
    assert client.post("/api/chaos/bad_deploy").json()["ok"]
    inc = wait(lambda: client.get("/api/state").json()["active"])
    d = wait(lambda: (lambda x: x if x["state"] in ("RESOLVED", "ESCALATED", "FAILED") else None)(client.get(f"/api/incidents/{inc}").json()))
    assert d["state"] == "RESOLVED" and d["verify"]["ok"]
    assert client.get("/api/state").json()["specs"]["checkout"]["release"] == "v1"
    assert len(client.get("/api/timeseries").json()) > 5


def test_autopilot_waits_for_fault_injection_to_finish(client, monkeypatch):
    assert client.post("/api/reset").status_code == 200
    server.C.autopilot = True
    env = server.C.env
    original_save = env._save
    reached = threading.Event()
    release = threading.Event()

    def slow_save(state):
        if state.get("specs", {}).get("inventory", {}).get("release") == "v2" and not reached.is_set():
            reached.set()
            assert release.wait(10)
        original_save(state)

    monkeypatch.setattr(env, "_save", slow_save)
    errors = []

    def inject():
        try:
            server.C.chaos("schema_drift")
        except Exception as e:
            errors.append(e)

    worker = threading.Thread(target=inject)
    worker.start()
    assert reached.wait(15)
    time.sleep(4)
    state = client.get("/api/state").json()
    assert state["active"] is None and state["busy"] is False
    release.set()
    worker.join(10)
    assert not worker.is_alive() and not errors

    inc = wait(lambda: client.get("/api/state").json()["active"])
    detail = wait(lambda: (lambda x: x if x["state"] in ("RESOLVED", "ESCALATED", "FAILED") else None)(
        client.get(f"/api/incidents/{inc}").json()))
    assert detail["verify"]["ok"]
    digest = next(e for e in detail["events"] if e["type"] == "digest")
    assert digest["dependency_deploys_in_window"][0]["release"] == "v2"
    assert digest["running"]["inventory"]["release"] == "v2"
    wait(lambda: not client.get("/api/state").json()["busy"])
    assert client.post("/api/reset").status_code == 200
