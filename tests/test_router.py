"""Evidence-based router tests with stubbed specialists (no model server, no Docker)."""
from firebreak import router as R
from firebreak.agents import Context, Diagnosis, Hypothesis, Proposal

COUNCIL_DG = dict(
    error_clusters=[dict(error="KeyError", file="app.py", share=1.0, count=24, line=38,
                         function="checkout", release="v1", sample="'qty'")],
    checkout_deploys_in_window=[],
    dependency_deploys_in_window=[dict(service="inventory", release="v2", previous="v1", actor="other-team")],
    dependency_probe=dict(ok=True, latency_ms=3.0, error=None),
    contract=dict(checkout_reads_keys=["qty"], dependency_returns_keys=["quantity", "schema", "sku"], missing_keys=["qty"]),
    latency=dict(checkout_timeout_s=1.0, probe_exceeds_timeout=False, latency_objective_p95_ms=300))


def rollback_dg():
    return dict(COUNCIL_DG,
                error_clusters=[dict(error="KeyError", file="app.py", share=1.0, count=23, line=34,
                                     function="checkout", release="v2", sample="'coupon'")],
                checkout_deploys_in_window=[dict(previous="v1", release="v2")],
                dependency_deploys_in_window=[],
                contract=dict(checkout_reads_keys=["qty"], dependency_returns_keys=["qty", "sku"], missing_keys=[]))


def latency_dg():
    return dict(COUNCIL_DG,
                error_clusters=[dict(error="InventoryTimeout", file="-", share=1.0, count=18, line="-",
                                     function="-", release="v1", sample="timed out")],
                dependency_deploys_in_window=[],
                contract=dict(checkout_reads_keys=["qty"], dependency_returns_keys=["qty", "sku"], missing_keys=[]),
                dependency_probe=dict(ok=True, latency_ms=2456.4, error=None),
                latency=dict(checkout_timeout_s=1.0, probe_exceeds_timeout=True, latency_objective_p95_ms=300))


def ctx(dg):
    c = Context(env=None, since=0)
    c.digest = dg
    return c


def dx(outcome="ROOT_CAUSE_IDENTIFIED"):
    return Diagnosis(outcome=outcome,
                     hypotheses=[Hypothesis(category="dependency_latency", service="inventory", summary="slow")])


def prop():
    return Proposal(action=dict(kind="set_config", service="checkout", to_release="", inv_timeout="0.2",
                                fallback="accept_pending", rationale="lower timeout"), rationale="test")


class Rule:
    def __init__(self, diagnosis=None, proposal=None):
        self.diagnosis = diagnosis or dx()
        self.proposal = proposal if proposal is not None else prop()
        self.calls = 0

    def diagnose(self, ctx, feedback=None):
        self.calls += 1
        return self.diagnosis

    def propose(self, ctx, dx):
        self.calls += 1
        return self.proposal


class Council:
    def __init__(self, *a, **k):
        self.usage = dict(calls=0, seconds=0.0, out_tokens=0, degraded=[], roles={})
        self.last_diagnosis = dict(agent="council", role="triage")
        self.last_proposal = dict(agent="council", role="remediation")
        self.calls = 0

    def diagnose(self, ctx, feedback=None):
        self.calls += 1
        return dx()

    def propose(self, ctx, dx):
        self.calls += 1
        return prop()

    def drain_trace(self):
        return [dict(event="agent_call", model="stub", role="triage")]


def test_choose_route_uses_only_digest_signatures():
    assert R.choose_route(rollback_dg())["route"] == "fast_rollback"
    assert R.choose_route(latency_dg())["route"] == "fast_latency"
    assert R.choose_route(COUNCIL_DG)["route"] == "council"
    decision = R.choose_route(COUNCIL_DG)
    assert "contract keys missing" in decision["reason"] and decision["evidence"]["missing_keys"] == ["qty"]


def test_fast_rollback_uses_no_model_and_traces_route():
    rule = Rule()
    agent = R.RoutedAgent(model="test", rule_agent=rule)
    c = ctx(rollback_dg())
    assert agent.diagnose(c).outcome == "ROOT_CAUSE_IDENTIFIED"
    assert agent.propose(c, dx()) is not None
    trace = agent.drain_trace()
    assert trace == [dict(event="agent_route", router="deterministic-evidence-router",
                          route="fast_rollback", specialist="rules",
                          reason="checkout release v2 matches the dominant error cluster and has a prior release",
                          evidence=dict(release="v2", previous="v1", error_share=1.0))]
    assert agent.usage["calls"] == 0 and agent.last_route["route"] == "fast_rollback"
    assert agent.last_diagnosis["agent"] == "router(fast_rollback)->rules"
    assert rule.calls == 2


def test_fast_latency_uses_no_model():
    rule = Rule()
    agent = R.RoutedAgent(model="test", rule_agent=rule)
    c = ctx(latency_dg())
    agent.diagnose(c)
    agent.propose(c, dx())
    trace = agent.drain_trace()
    assert trace[0]["route"] == "fast_latency"
    assert trace[0]["evidence"]["probe_latency_ms"] == 2456.4
    assert agent.usage["calls"] == 0


def test_schema_drift_goes_to_council(monkeypatch):
    made = []
    def fake_council(*a, **k):
        ob = Council(); made.append(ob); return ob
    monkeypatch.setattr(R, "CouncilAgent", fake_council)
    rule = Rule()
    agent = R.RoutedAgent(model="test", rule_agent=rule)
    c = ctx(COUNCIL_DG)
    assert agent.diagnose(c).outcome == "ROOT_CAUSE_IDENTIFIED"
    assert agent.propose(c, dx()) is not None
    trace = agent.drain_trace()
    assert made and made[0].calls == 2 and rule.calls == 0
    assert trace[0]["route"] == "council" and "contract keys missing" in trace[0]["reason"]
    assert trace[0]["evidence"]["missing_keys"] == ["qty"]
    assert agent.last_route["specialist"] == "council"
    assert agent.usage["calls"] == 0  # fake council did not update usage


def test_empty_fast_diagnosis_escalates_to_council(monkeypatch):
    made = []
    def fake_council(*a, **k):
        ob = Council(); made.append(ob); return ob
    monkeypatch.setattr(R, "CouncilAgent", fake_council)
    agent = R.RoutedAgent(model="test", rule_agent=Rule(diagnosis=dx("INSUFFICIENT_EVIDENCE")))
    c = ctx(rollback_dg())
    agent.diagnose(c)
    trace = agent.drain_trace()
    assert made and made[0].calls == 1
    assert [e.get("action") for e in trace if e["event"] == "agent_route"] == [None, "escalated"]
    assert agent.last_diagnosis["route"] == "council"


def test_evidence_feedback_escalates_fast_route(monkeypatch):
    made = []
    def fake_council(*a, **k):
        ob = Council(); made.append(ob); return ob
    monkeypatch.setattr(R, "CouncilAgent", fake_council)
    agent = R.RoutedAgent(model="test", rule_agent=Rule())
    c = ctx(rollback_dg())
    agent.diagnose(c)
    agent.drain_trace()
    agent.diagnose(c, feedback="hypothesis contradicts errors")
    trace = agent.drain_trace()
    assert made and made[0].calls == 1
    assert trace[0]["event"] == "agent_route" and trace[0]["action"] == "escalated"
    assert trace[0]["previous"] == "fast_rollback" and trace[0]["route"] == "council"
    assert agent.last_route["route"] == "council"
