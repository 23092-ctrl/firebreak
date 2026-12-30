"""Unit tests for the shared read-only agent tools (no Docker)."""
import subprocess

from firebreak import agents


class _Env:
    def container(self, service):
        return f"fb-test-{service}"


class _Ctx:
    env = _Env()


class _Proc:
    returncode = 0
    stderr = ""

    def __init__(self, stdout):
        self.stdout = stdout


def test_probe_dependency_does_not_interpolate_sku_into_python_code(monkeypatch):
    seen = {}
    payload = '{"latency_ms": 4.2, "body": "{\\"sku\\": \\"x\\"}"}'

    def fake_run(argv, **kwargs):
        seen["argv"] = argv
        return _Proc(payload)

    monkeypatch.setattr(agents.subprocess, "run", fake_run)
    sku = "x'); import os; os.system('touch /tmp/firebreak-probe-injection'); #"
    out = agents.tool_probe_dependency(_Ctx(), sku)
    assert out == dict(ok=True, latency_ms=4.2, body='{"sku": "x"}')
    code = seen["argv"][seen["argv"].index("-c") + 1]
    compile(code, "<probe>", "exec")
    assert sku not in code and seen["argv"][-1] == sku


def test_probe_dependency_timeout_and_bad_output_are_errors(monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("docker", 10)

    monkeypatch.setattr(agents.subprocess, "run", timeout)
    out = agents.tool_probe_dependency(_Ctx())
    assert out["ok"] is False and "timed out" in out["error"]

    monkeypatch.setattr(agents.subprocess, "run", lambda *a, **k: _Proc("not json"))
    out = agents.tool_probe_dependency(_Ctx())
    assert out["ok"] is False and "malformed" in out["error"]
