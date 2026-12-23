"""OpenModelAgent with default configuration and a stubbed HTTP layer (no model server needed)."""
import json
import pytest
from firebreak import open_agent as O
from firebreak.agents import Context, Diagnosis, Hypothesis

DG = dict(error_clusters=[dict(error="KeyError", share=1.0, count=30, line=38, function="checkout", release="v1", sample="'qty'")],
          checkout_deploys_in_window=[], dependency_deploys_in_window=[dict(service="inventory", release="v2", previous="v1", actor="other-team")],
          running={"checkout": dict(release="v1", env={}), "inventory": dict(release="v2", env={})},
          dependency_probe=dict(ok=True, latency_ms=3.0, error=None),
          contract=dict(checkout_reads_keys=["qty"], dependency_returns_keys=["quantity", "schema", "sku"], missing_keys=["qty"]),
          latency=dict(checkout_timeout_s=1.0, probe_exceeds_timeout=False))


def ctx():
    c = Context(env=None, since=0); c.digest = dict(DG); return c


def stub(monkeypatch, answers, seen):
    def post(url, body, headers, timeout=150):
        seen.append(body); a = answers.pop(0)
        if isinstance(a, Exception): raise a
        return {"message": {"content": json.dumps(a) if not isinstance(a, str) else a}, "eval_count": 10}
    monkeypatch.setattr(O, "_post", post)


def test_defaults_construct():
    a = O.OpenModelAgent()
    assert a.provider == "ollama" and a.base.startswith("http") and a.model == O.MODEL and a.name == f"llm:{O.MODEL}"


def test_diagnosis_uses_digest_and_caps_output(monkeypatch):
    seen = []; stub(monkeypatch, [dict(outcome="ROOT_CAUSE_IDENTIFIED", hypotheses=[dict(category="dependency_contract_change", service="inventory", summary="x", evidence=[])])], seen)
    d = O.OpenModelAgent().diagnose(ctx())
    assert d.hypotheses[0].category == "dependency_contract_change"
    assert seen[0]["options"]["num_predict"] == O.MAX_OUT_TOKENS and "missing_keys" in seen[0]["messages"][1]["content"]


def test_two_step_patch_targets_stack_trace_line(monkeypatch):
    seen = []
    stub(monkeypatch, [dict(kind="code_patch", service="checkout", to_release="", inv_timeout="", fallback="", rationale="r"),
                       dict(new_line="available = stock['quantity'] if 'quantity' in stock else stock['qty']")], seen)
    dx = Diagnosis(outcome="ROOT_CAUSE_IDENTIFIED", hypotheses=[Hypothesis(category="dependency_contract_change", service="inventory", summary="x")])
    p = O.OpenModelAgent().propose(ctx(), dx)
    assert p.action["kind"] == "code_patch" and p.action["line_edits"][0]["line"] == 38
    assert "raised at line 38" in seen[1]["messages"][1]["content"]


@pytest.mark.parametrize("bad", ["not json", O.LLMError("TimeoutError: timed out")])
def test_model_failure_degrades_to_rules(monkeypatch, bad):
    seen = []; stub(monkeypatch, [bad], seen)
    class Env:   # minimal env for the rule-agent fallback
        def read_jsonl(self, k): return []
        def state(self): return {"history": [], "specs": {}}
    c = ctx(); c.env = Env()
    a = O.OpenModelAgent(); d = a.diagnose(c)
    assert isinstance(d, Diagnosis) and a.usage["degraded"]
