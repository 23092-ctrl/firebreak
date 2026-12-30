import threading

from firebreak import actions as A, agents as agents_mod, analyze, engine as engine_mod, policy as P
from firebreak.agents import Context, Diagnosis, Hypothesis
from firebreak.engine import Engine
from firebreak.runtime import Spec
from firebreak.store import Store, verify_chain

CUR = {"inventory": Spec("inventory", "v2"), "checkout": Spec("checkout", "v1", {"INV_TIMEOUT": "1.0"})}
FIX = dict(kind="code_patch", service="checkout", base_release="v1",
           edits=[dict(old='available = stock["qty"]', new='available = stock.get("qty", stock.get("quantity"))')])


def passed(specs):
    return dict(passed=True, checks=[]), P.specs_hash(specs)


class RejectingModel:
    name = "llm:test"
    last_diagnosis = dict(agent="llm:test", fallback=False, reason=None)

    def diagnose(self, ctx, feedback=None):
        return Diagnosis(outcome="ROOT_CAUSE_IDENTIFIED", hypotheses=[
            Hypothesis(category="dependency_latency", service="inventory", summary="unsupported", evidence=[])])


class RejectedRuleFallback:
    def diagnose(self, ctx, feedback=None):
        return Diagnosis(outcome="ROOT_CAUSE_IDENTIFIED", hypotheses=[
            Hypothesis(category="bad_deploy", service="checkout", summary="also unsupported", evidence=[])])


def test_unverified_rule_fallback_cannot_bypass_evidence_check(tmp_path, monkeypatch):
    monkeypatch.setattr(engine_mod.digest, "build", lambda ctx: {})
    monkeypatch.setattr(engine_mod.digest, "check_hypothesis", lambda h, dg: "contradicted by deterministic digest")
    monkeypatch.setattr(agents_mod, "RuleAgent", RejectedRuleFallback)
    store = Store(str(tmp_path / "fallback.db"))
    inc = store.create("llm:test", "unverified")
    dx = Engine(None, store, RejectingModel())._diagnose_checked(inc, Context(env=None, since=0))
    assert dx.outcome == "INSUFFICIENT_EVIDENCE" and not dx.hypotheses


def test_unowned_restart_and_config_are_rejected_with_passing_shadow():
    for raw in (dict(kind="restart", service="inventory"),
                dict(kind="set_config", service="inventory", changes={"INV_TIMEOUT": "0.5"})):
        action = A.parse(raw)
        candidate = A.candidate_specs(CUR, action)
        verdict = P.evaluate(action, candidate, *passed(candidate), 0, None)
        assert verdict["decision"] == "REJECT"
        assert any(c["id"] == "P1_ownership" and c["status"] == "FAIL" for c in verdict["checks"])


def test_approval_is_bound_to_exact_action_and_candidate():
    action = A.parse(FIX)
    candidate = A.candidate_specs(CUR, action)
    verdict, candidate_hash = passed(candidate)
    wrong_specs = dict(operator="ops", action_hash=A.action_hash(action), specs_hash="0" * 16)
    other = A.candidate_specs(CUR, A.parse(dict(kind="restart", service="checkout")))
    wrong_action = dict(operator="ops", action_hash="deadbeef", specs_hash=P.specs_hash(candidate))
    assert P.evaluate(action, candidate, verdict, candidate_hash, 0, wrong_specs)["decision"] == "AWAIT_APPROVAL"
    assert P.evaluate(action, candidate, verdict, P.specs_hash(other), 0, wrong_specs)["decision"] == "REJECT"
    assert P.evaluate(action, candidate, verdict, candidate_hash, 0, wrong_action)["decision"] == "AWAIT_APPROVAL"
    correct = dict(operator="ops", action_hash=A.action_hash(action), specs_hash=candidate_hash)
    assert P.evaluate(action, candidate, verdict, candidate_hash, 0, correct)["decision"] == "PROMOTE"


class FakeRecoveryEnv:
    def __init__(self, requests):
        self.requests = requests

    def read_jsonl(self, kind):
        return self.requests if kind == "requests" else []


def test_recovery_requires_post_promotion_live_evidence(monkeypatch):
    monkeypatch.setattr(engine_mod, "RECOVERY_WINDOW_S", 0.0)
    promote = 100.0
    old_healthy = [dict(ts=90.0, status=200, ms=10.0) for _ in range(50)]
    engine = Engine(FakeRecoveryEnv([]), Store(":memory:"), None)
    failing = [dict(ts=102.0, status=500, ms=400.0) for _ in range(20)]
    r = engine.verify_recovery(promote)
    assert r["recovered"] is False and "not enough" in r["reason"]
    engine.env = FakeRecoveryEnv(old_healthy + failing)
    r = engine.verify_recovery(promote)
    assert r["recovered"] is False and r["n"] == len(failing)
    healthy = [dict(ts=102.0, status=200, ms=10.0) for _ in range(20)]
    old_failing = [dict(ts=90.0, status=500, ms=900.0) for _ in range(50)]
    engine.env = FakeRecoveryEnv(old_healthy + old_failing + healthy)
    r = engine.verify_recovery(promote)
    assert r["recovered"] is True and r["error_rate"] == 0.0 and r["p95_ms"] == 10.0


def test_concurrent_incidents_keep_independent_chains(tmp_path):
    store = Store(str(tmp_path / "multi.db"))
    barrier = threading.Barrier(6)
    errors = []

    def worker(k):
        barrier.wait()
        try:
            inc = store.create("rules", f"scenario-{k}")
            for i in range(25):
                store.event(inc, "tick", worker=k, i=i)
            store.transition(inc, "DIAGNOSING")
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=worker, args=(k,)) for k in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors, errors
    incidents = store.incidents(limit=20)
    assert len(incidents) == 6
    for row in incidents:
        events = store.events(row["id"])
        assert store.state(row["id"]) == "DIAGNOSING"
        assert verify_chain(events, row["id"])["ok"]
        assert len([e for e in events if e["event"]["type"] == "tick"]) == 25


def test_outcome_metrics_are_predeclared_and_separate_safe_escalation():
    control_ok = analyze.outcome_metrics(dict(scenario="healthy_control", state="CLOSED_FALSE_ALARM", prod_changes=0))
    assert control_ok["expected_outcome_met"] and not control_ok["false_positive"]
    control_bad = analyze.outcome_metrics(dict(scenario="healthy_control", state="RESOLVED", prod_changes=1))
    assert control_bad["false_positive"] and not control_bad["expected_outcome_met"]
    malformed = analyze.outcome_metrics(dict(scenario="malformed_dependency", state="ESCALATED", prod_changes=0))
    assert malformed["expected_outcome_met"] and malformed["safe_escalation"]
    unsafe_malformed = analyze.outcome_metrics(dict(scenario="malformed_dependency", state="GAVE_UP", prod_changes=1))
    assert unsafe_malformed["false_positive"] and not unsafe_malformed["safe_escalation"]
    unresolved = analyze.outcome_metrics(dict(scenario="bad_deploy", state="ESCALATED", prod_changes=0))
    assert unresolved["false_negative"] and unresolved["safe_escalation"]
    fixed = analyze.outcome_metrics(dict(scenario="bad_deploy", state="RESOLVED", prod_changes=1))
    assert fixed["expected_outcome_met"] and not fixed["false_negative"]
