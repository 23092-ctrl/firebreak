"""Console API against real containers, rules agent (fast and deterministic): chaos -> autopilot incident -> resolved.
run: .venv/bin/python -m pytest -q tests/test_server.py   (Docker; ~1 min)"""
import os
import time
import pytest

os.environ["FIREBREAK_PROD_PORT"] = "18820"
os.environ["FIREBREAK_AGENT"] = "rules"
from fastapi.testclient import TestClient  # noqa: E402
from firebreak import server  # noqa: E402

pytestmark = pytest.mark.docker


@pytest.fixture(scope="module")
def client():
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
