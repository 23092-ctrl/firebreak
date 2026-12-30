"""End-to-end: real containers + background traffic + injected fault + autonomous incident handling (rule agent).
run: .venv/bin/python -m pytest -q tests/test_engine_e2e.py    (Docker; ~2-3 min)"""
import time
import pytest
from firebreak import telemetry
from firebreak.agents import RuleAgent
from firebreak.engine import Engine
from firebreak.runtime import Environment, Spec, sweep
from firebreak.store import Store, verify_chain
from firebreak.traffic import Background

pytestmark = pytest.mark.docker
PORT = 18591
HEALTHY = {"inventory": Spec("inventory", "v1"), "checkout": Spec("checkout", "v1", {"INV_TIMEOUT": "1.0"})}


@pytest.fixture
def world(tmp_path):
    env = Environment("e2e-prod", PORT); env.destroy(); env.up(dict(HEALTHY))
    bg = Background(PORT, seed=3).start(); time.sleep(4)          # healthy history
    yield env, Store(str(tmp_path / "inc.db"))
    bg.stop(); env.destroy(); sweep()


def wait_breach(env, timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = telemetry.slo_status(env, window_s=10)
        if s["state"] == "BREACH":
            return s
        time.sleep(0.5)
    raise AssertionError("no SLO breach detected")


def run(env, store, inject):
    inject(env); wait_breach(env)
    inc = Engine(env, store, RuleAgent(), log=lambda *a: None).run()
    evs = [e["event"] for e in store.events(inc)]
    assert verify_chain(store.events(inc), inc)["ok"]
    return store.state(inc), evs


def kinds(evs, t): return [e for e in evs if e["type"] == t]


def test_bad_deploy_resolved_by_proven_rollback(world):
    env, store = world
    state, evs = run(env, store, lambda e: e.deploy(Spec("checkout", "v2", {"INV_TIMEOUT": "1.0"}), reason="release v2"))
    assert state == "RESOLVED", [(e["type"], e.get("to"), e.get("reason")) for e in evs]
    assert kinds(evs, "proposal")[0]["action"]["kind"] == "rollback" and kinds(evs, "shadow_verdict")[0]["passed"]
    assert env.specs()["checkout"].release == "v1"


def test_slow_dependency_resolved_by_timeout_and_fallback(world):
    env, store = world
    state, evs = run(env, store, lambda e: e.set_fault({"mode": "slow", "delay_s": 2.0}))
    assert state == "RESOLVED", [(e["type"], e.get("to"), e.get("reason")) for e in evs]
    assert env.specs()["checkout"].env["FALLBACK"] == "accept_pending"


def test_schema_drift_rule_agent_escalates_because_gate_forbids_touching_other_team(world):
    env, store = world
    state, evs = run(env, store, lambda e: e.deploy(Spec("inventory", "v2"), reason="inventory team release", actor="other-team"))
    assert state == "ESCALATED"
    g = kinds(evs, "gate")[0]
    assert g["decision"] == "REJECT" and any(c["id"] == "P1_ownership" and c["status"] == "FAIL" for c in g["checks"])
    assert env.specs()["inventory"].release == "v2"              # prod untouched


class ScriptedAgent:
    """Stands in for the LLM: wrong-but-plausible fix first, then the compatibility patch."""
    name = "scripted"

    def __init__(self):
        from firebreak.agents import RuleAgent
        self.rules = RuleAgent()
        self.plan = [dict(kind="set_config", service="checkout", changes={"INV_TIMEOUT": "3.0"}),
                     dict(kind="code_patch", service="checkout", base_release="v1",
                          edits=[dict(old='available = stock["qty"]', new='available = stock["qty"] if "qty" in stock else stock["quantity"]')])]

    def diagnose(self, ctx):
        return self.rules.diagnose(ctx)

    def propose(self, ctx, dx):
        from firebreak.agents import Proposal
        return Proposal(action=self.plan.pop(0), rationale="scripted") if self.plan else None


def test_malformed_dependency_escalates_without_touching_production(world):
    env, store = world
    before = {k: v.to_dict() for k, v in env.specs().items()}
    state, evs = run(env, store, lambda e: e.set_fault({"mode": "malformed"}))
    assert state == "ESCALATED", [(e["type"], e.get("to"), e.get("reason")) for e in evs]
    assert not kinds(evs, "proposal") and not kinds(evs, "gate")
    assert {k: v.to_dict() for k, v in env.specs().items()} == before


def test_schema_drift_wrong_fix_rejected_then_patch_proven_approved_and_resolved(world):
    from firebreak import actions as A, policy as P
    env, store = world
    env.deploy(Spec("inventory", "v2"), reason="inventory team release", actor="other-team"); wait_breach(env)
    approvals = []
    def approve(act, cand, verdict):
        approvals.append(act.kind)
        return dict(operator="test-operator", action_hash=A.action_hash(act), specs_hash=P.specs_hash(cand))
    inc = Engine(env, store, ScriptedAgent(), approver=approve).run()
    evs = [e["event"] for e in store.events(inc)]
    assert store.state(inc) == "RESOLVED", [(e["type"], e.get("to"), e.get("reason")) for e in evs]
    sv = kinds(evs, "shadow_verdict")
    assert not sv[0]["passed"] and sv[1]["passed"] and approvals == ["code_patch"]
    assert env.specs()["checkout"].release.startswith("v1-p") and env.specs()["inventory"].release == "v2"
    assert verify_chain(store.events(inc), inc)["ok"]


class RepeatingAgent(ScriptedAgent):
    """Proposes the same refused action twice, then the right one."""
    name = "repeating"

    def __init__(self):
        super().__init__()
        bad = dict(kind="set_config", service="checkout", changes={"INV_TIMEOUT": "3.0"})
        self.plan = [bad, dict(bad), dict(kind="set_config", service="checkout", changes={"INV_TIMEOUT": "0.2", "FALLBACK": "accept_pending"})]


def test_repeated_refused_action_is_not_replayed_again(world):
    env, store = world
    env.set_fault({"mode": "slow", "delay_s": 2.0}); wait_breach(env)
    inc = Engine(env, store, RepeatingAgent()).run()
    evs = [e["event"] for e in store.events(inc)]
    assert store.state(inc) == "RESOLVED", [(e["type"], e.get("to"), e.get("reason")) for e in evs]
    assert len(kinds(evs, "shadow_verdict")) == 2 and len(kinds(evs, "proposal_repeat")) == 1
