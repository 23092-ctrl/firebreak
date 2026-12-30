"""Role-separated council with a stubbed model layer (no model server, no Docker)."""
import json

import pytest

from firebreak import open_agent as O
from firebreak.agents import Context, Diagnosis, Hypothesis
from firebreak.council import CouncilAgent

DG = dict(error_clusters=[dict(error="KeyError", file="app.py", share=1.0, count=30, line=38,
                               function="checkout", release="v1", sample="'qty'")],
          checkout_deploys_in_window=[],
          dependency_deploys_in_window=[dict(service="inventory", release="v2", previous="v1", actor="other-team")],
          running={"checkout": dict(release="v1", env={}), "inventory": dict(release="v2", env={})},
          dependency_probe=dict(ok=True, latency_ms=3.0, error=None),
          contract=dict(checkout_reads_keys=["qty"], dependency_returns_keys=["quantity", "schema", "sku"], missing_keys=["qty"]),
          latency=dict(checkout_timeout_s=1.0, probe_exceeds_timeout=False, latency_objective_p95_ms=300))


def ctx():
    c = Context(env=None, since=0)
    c.digest = dict(DG)
    return c


def dx():
    return Diagnosis(outcome="ROOT_CAUSE_IDENTIFIED",
                     hypotheses=[Hypothesis(category="dependency_latency", service="inventory", summary="slow")])


def stub(monkeypatch, answers, seen):
    def post(url, body, headers, timeout=150):
        seen.append(body)
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return {"message": {"content": json.dumps(a) if not isinstance(a, str) else a}, "eval_count": 10}
    monkeypatch.setattr(O, "_post", post)


def action(timeout="0.2"):
    return dict(kind="set_config", service="checkout", to_release="", inv_timeout=timeout,
                fallback="accept_pending", rationale="lower timeout and accept pending")


def review(decision, findings):
    return dict(decision=decision, summary="review summary", findings=findings)


def test_reviewer_forces_one_revision_then_accepts(monkeypatch):
    seen = []
    stub(monkeypatch, [
        dict(outcome="ROOT_CAUSE_IDENTIFIED", hypotheses=[dict(category="dependency_latency", service="inventory", summary="slow", evidence=[])]),
        action("0.2"),
        review("REVISE", [dict(severity="high", code="compatibility", detail="0.2s still fails the latency objective")]),
        action("0.1"),
        review("ACCEPT", []),
    ], seen)
    c = CouncilAgent(model="test")
    d = c.diagnose(ctx())
    assert len(seen) == 1 and c.last_diagnosis["role"] == "triage"
    p = c.propose(ctx(), d)
    assert p.action["changes"]["INV_TIMEOUT"] == "0.1"
    assert len(seen) == 5
    assert "reviewer summary" in seen[3]["messages"][1]["content"]
    assert "0.2s still fails" in seen[3]["messages"][1]["content"]
    trace = c.drain_trace()
    assert [t.get("event") for t in trace if t.get("action") == "REVISED"] == ["agent_revised"]
    assert [t.get("role") for t in trace if "model" in t] == [
        "triage", "remediation", "reviewer", "remediation", "reviewer"]
    reviews = [t for t in trace if t.get("action") in ("REVISE", "ACCEPT", "UNAVAILABLE", "EXHAUSTED")]
    assert [r["action"] for r in reviews] == ["REVISE", "ACCEPT"]
    assert reviews[0]["blocking"] is True and reviews[1]["blocking"] is False
    assert c.last_proposal["role"] == "remediation"
    assert c.last_proposal["review"]["rounds"] == 2
    assert c.usage["calls"] == 5 and c.usage["out_tokens"] == 50
    assert c.usage["roles"]["reviewer"]["calls"] == 2
    assert c.usage["roles"]["triage"]["calls"] == 1
    assert c.drain_trace() == []


def test_repeated_high_findings_exhaust_and_escalate(monkeypatch):
    seen = []
    stub(monkeypatch, [
        action("0.2"),
        review("REVISE", [dict(severity="high", code="unsafe_code", detail="still wrong")]),
        action("0.2"),
        review("REVISE", [dict(severity="high", code="unsafe_code", detail="still wrong")]),
    ], seen)
    c = CouncilAgent(model="test")
    assert c.propose(ctx(), dx()) is None
    assert len(seen) == 4
    trace = c.drain_trace()
    assert [r["action"] for r in trace if r.get("action") in ("REVISE", "EXHAUSTED")] == ["REVISE", "REVISE", "EXHAUSTED"]
    assert "rejected proposal" in seen[2]["messages"][1]["content"]
    assert c.last_proposal["review"]["action"] == "EXHAUSTED"


def test_medium_finding_does_not_block(monkeypatch):
    seen = []
    stub(monkeypatch, [
        action(),
        review("REVISE", [dict(severity="medium", code="scope", detail="could be simpler")]),
    ], seen)
    c = CouncilAgent(model="test")
    p = c.propose(ctx(), dx())
    assert p is not None and len(seen) == 2
    reviews = [t for t in c.drain_trace() if t.get("action") in ("REVISE", "ACCEPT")]
    assert len(reviews) == 1 and reviews[0]["action"] == "ACCEPT" and reviews[0]["decision"] == "REVISE"
    assert reviews[0]["blocking"] is False


def test_unavailable_reviewer_is_visible_but_does_not_block_shadow(monkeypatch):
    seen = []
    stub(monkeypatch, [action(), O.LLMError("TimeoutError: timed out")], seen)
    c = CouncilAgent(model="test")
    p = c.propose(ctx(), dx())
    assert p is not None
    trace = c.drain_trace()
    unavailable = [t for t in trace if t.get("action") == "UNAVAILABLE"]
    assert len(unavailable) == 1 and unavailable[0]["blocking"] is False
    assert "TimeoutError" in unavailable[0]["reason"]
    assert c.last_proposal["review"]["action"] == "UNAVAILABLE"
    assert any("reviewer unavailable" in d for d in c.usage["degraded"])


def test_no_proposal_skips_reviewer(monkeypatch):
    seen = []
    stub(monkeypatch, [dict(kind="none", service="", to_release="", inv_timeout="", fallback="", rationale="no safe action")], seen)
    c = CouncilAgent(model="test")
    assert c.propose(ctx(), dx()) is None
    assert len(seen) == 1
    assert c.usage["roles"]["reviewer"]["calls"] == 0
    assert c.last_proposal["role"] == "remediation"


def test_council_rejects_bad_round_limit_and_exposes_roles():
    with pytest.raises(ValueError):
        CouncilAgent(model="test", max_review_rounds=0)
    c = CouncilAgent(model="test")
    assert c.name == "council:test"
    assert c.roles == dict(diagnosis="triage", remediation="remediation", review="reviewer")
    assert c.triage.name == "triage:test" and c.reviewer.role == "reviewer"


def test_engine_preserves_review_event_type(tmp_path):
    from firebreak.engine import Engine
    from firebreak.store import Store

    class TraceAgent:
        name = "trace-test"

        def drain_trace(self):
            return [dict(event="agent_review", role="reviewer", action="ACCEPT", blocking=False),
                    dict(role="remediation", model="m", seconds=1.0, out_tokens=2, answer={})]

    store = Store(str(tmp_path / "trace.db"))
    inc = store.create("trace-test", "test")
    Engine(None, store, TraceAgent())._trace(inc, "propose")
    events = [e["event"] for e in store.events(inc)]
    assert [e["type"] for e in events] == ["state", "agent_review", "agent_call"]
    assert events[1]["action"] == "ACCEPT" and events[2]["role"] == "remediation"


def test_accept_with_high_severity_finding_still_blocks(monkeypatch):
    seen = []
    stub(monkeypatch, [
        action("0.2"),
        review("ACCEPT", [dict(severity="high", code="compatibility", detail="breaks old client")]),
        action("0.1"),
        review("ACCEPT", []),
    ], seen)
    c = CouncilAgent(model="test")
    p = c.propose(ctx(), dx())
    assert p.action["changes"]["INV_TIMEOUT"] == "0.1"
    assert len(seen) == 4
