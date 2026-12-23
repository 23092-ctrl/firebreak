"""ClaudeAgent mechanics against a scripted fake client (no API key, no network). These test OUR loop, schema
handling and fallbacks, not model quality."""
import copy, json
from types import SimpleNamespace as NS
import pytest
from firebreak import llm_agent as L
from firebreak.agents import Context, Diagnosis


class FakeEnv:
    def read_jsonl(self, kind): return [dict(ts=10, error="KeyError", message="'qty'", file="app.py", line=38, function="checkout", release="v1")] if kind == "errors" else []
    def state(self): return {"history": [dict(ts=9, action="deploy", service="inventory", release="v2", previous={"release": "v1"}, actor="other-team", reason="x")], "specs": {}}
    def specs(self): return {}


def text(t): return NS(type="text", text=t)
def use(name, inp=None, i="t1"): return NS(type="tool_use", name=name, input=inp or {}, id=i)
def resp(content, stop): return NS(content=content, stop_reason=stop, usage=NS(input_tokens=100, output_tokens=20))


class FakeClient:
    def __init__(self, script): self.script, self.calls = list(script), []
    @property
    def messages(self): return self
    def create(self, **kw):
        self.calls.append(copy.deepcopy(kw)); item = self.script.pop(0)
        if isinstance(item, Exception): raise item
        return item


DX = dict(outcome="ROOT_CAUSE_IDENTIFIED", hypotheses=[dict(category="dependency_contract_change", service="inventory",
          summary="inventory v2 renamed qty", evidence=["KeyError 'qty' x40"])])
CTX = lambda: Context(FakeEnv(), since=0)


def test_tool_loop_then_structured_diagnosis():
    c = FakeClient([resp([use("get_error_clusters")], "tool_use"), resp([text("looked")], "end_turn"), resp([text(json.dumps(DX))], "end_turn")])
    a = L.ClaudeAgent(client=c); d = a.diagnose(CTX())
    assert d.hypotheses[0].category == "dependency_contract_change" and a.usage["tool_calls"] == 1 and not a.usage["degraded"]
    tr = c.calls[1]["messages"][-1]["content"][0]
    assert tr["type"] == "tool_result" and "KeyError" in tr["content"]            # tool output reached the model as data
    final = c.calls[2]
    assert final["tool_choice"] == {"type": "none"} and final["output_config"]["format"]["type"] == "json_schema"
    assert final["model"] == "claude-opus-5-5" and final["output_config"]["effort"] == "medium"


def test_unknown_tool_and_tool_exception_are_returned_as_errors():
    c = FakeClient([resp([use("drop_database", i="a"), use("get_source", {"service": "nope", "release": "x", "line": 1}, i="b")], "tool_use"),
                    resp([text("ok")], "end_turn"), resp([text(json.dumps(DX))], "end_turn")])
    L.ClaudeAgent(client=c).diagnose(CTX())
    res = c.calls[1]["messages"][-1]["content"]
    assert "unknown tool" in res[0]["content"] and res[1]["is_error"] is True


@pytest.mark.parametrize("failure", [resp([text("no")], "refusal"), resp([text("...")], "max_tokens"), RuntimeError("network down")])
def test_failures_fall_back_to_rule_agent(failure):
    a = L.ClaudeAgent(client=FakeClient([failure])); d = a.diagnose(CTX())
    assert isinstance(d, Diagnosis) and a.usage["degraded"]


def test_malformed_final_json_falls_back():
    a = L.ClaudeAgent(client=FakeClient([resp([text("done")], "end_turn"), resp([text("not json")], "end_turn")]))
    a.diagnose(CTX()); assert a.usage["degraded"]


def test_tool_budget_is_enforced():
    loop = [resp([use("get_slo_status", i=f"t{k}")], "tool_use") for k in range(L.MAX_TOOL_CALLS)]
    c = FakeClient(loop + [resp([text(json.dumps(DX))], "end_turn")])
    a = L.ClaudeAgent(client=c); a.diagnose(CTX())
    assert a.usage["tool_calls"] == L.MAX_TOOL_CALLS and "budget" in json.dumps(c.calls[-1]["messages"][-1]["content"], default=str)


def test_action_mapping():
    base = dict(service="checkout", to_release=None, inv_timeout=None, fallback=None, base_release=None, edits=[], rationale="r")
    assert L.to_proposal(dict(base, kind="none")) is None
    p = L.to_proposal(dict(base, kind="set_config", inv_timeout="0.2", fallback="accept_pending"))
    assert p.action == dict(kind="set_config", service="checkout", changes={"INV_TIMEOUT": "0.2", "FALLBACK": "accept_pending"})
    p = L.to_proposal(dict(base, kind="code_patch", base_release="v1", edits=[dict(old="a", new="b")]))
    assert p.action["edits"] == [dict(old="a", new="b")] and p.action["base_release"] == "v1"
