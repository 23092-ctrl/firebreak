"""Fallback attribution in incident audit events (no Docker)."""
from firebreak import analyze
from firebreak import engine as engine_mod
from firebreak.agents import Context, Diagnosis
from firebreak.engine import Engine
from firebreak.store import Store


class FallbackAgent:
    name = "llm:qwen2.5:3b"

    def __init__(self, bad):
        self.bad = bad
        self.last_diagnosis = dict(agent="rules(fallback)", fallback=True, reason="diagnose: LLMError: timed out")

    def diagnose(self, ctx, feedback=None):
        if self.bad:
            return Diagnosis(outcome="INSUFFICIENT_EVIDENCE")
        return Diagnosis(outcome="ROOT_CAUSE_IDENTIFIED")


def test_internal_rules_fallback_is_not_recorded_as_model_diagnosis(tmp_path, monkeypatch):
    monkeypatch.setattr(engine_mod.digest, "build", lambda ctx: {})
    monkeypatch.setattr(engine_mod.digest, "check_hypothesis", lambda h, dg: None)
    store = Store(str(tmp_path / "attrib.db"))
    inc = store.create("llm:qwen2.5:3b", "fallback")
    Engine(env=None, store=store, agent=FallbackAgent(bad=True))._diagnose_checked(inc, Context(env=None, since=0))
    d = [e["event"] for e in store.events(inc) if e["event"]["type"] == "diagnosis"]
    assert len(d) == 1
    assert d[0]["agent"] == "rules(fallback)" and d[0]["requested_agent"] == "llm:qwen2.5:3b"
    assert d[0]["fallback"] is True and d[0]["fallback_reason"] == "diagnose: LLMError: timed out"


def test_direct_rules_agent_is_not_labelled_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(engine_mod.digest, "build", lambda ctx: {})
    monkeypatch.setattr(engine_mod.digest, "check_hypothesis", lambda h, dg: None)
    store = Store(str(tmp_path / "attrib2.db"))
    inc = store.create("rules", "direct")
    class Direct(FallbackAgent):
        name = "rules"
        def __init__(self): self.bad = True
    Engine(env=None, store=store, agent=Direct())._diagnose_checked(inc, Context(env=None, since=0))
    d = [e["event"] for e in store.events(inc) if e["event"]["type"] == "diagnosis"][0]
    assert d["agent"] == "rules" and d["fallback"] is False and d["requested_agent"] == "rules"


def test_analyze_ignores_fallback_diagnosis_as_model_first_and_flags_fallback(tmp_path):
    from pathlib import Path
    from firebreak.store import Store
    db1 = tmp_path / "mixed.db"
    s1 = Store(str(db1)); inc1 = s1.create("llm:test", "x")
    s1.event(inc1, "diagnosis", agent="llm:test", fallback=False, hypotheses=[dict(category="bad_deploy", service="checkout")], evidence_check=[])
    s1.event(inc1, "proposal", agent="rules(fallback)", fallback=True, action=dict(kind="rollback"), fallback_reason="timeout")
    f1 = analyze.incident_facts(Path(db1))
    assert f1["model_first"] == "bad_deploy" and f1["fallback_used"] is True

    db2 = tmp_path / "fallback.db"
    s2 = Store(str(db2)); inc2 = s2.create("llm:test", "x")
    s2.event(inc2, "diagnosis", agent="rules(fallback)", fallback=True, hypotheses=[dict(category="dependency_latency", service="inventory")], evidence_check=[])
    f2 = analyze.incident_facts(Path(db2))
    assert f2["model_first"] is None and f2["acted_on"] == ["dependency_latency"] and f2["fallback_used"] is True
