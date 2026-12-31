"""Tests for the bounded live agent run (stub model, no network)."""
from __future__ import annotations

import io
import json
import os
import time
import urllib.error
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from firebreak import judge, live_run
from firebreak.agentic_workflow import AgentCallFailed, QuotaExceeded
from firebreak.live_run import LiveConfig, LiveManager
from firebreak.model_http import GeminiClient, GeminiRunner, ReadOnlyWorkspace

TARGET = "itsdangerous_year_overflow"
OLD = (
    "        if sig_error is not None:\n"
    "            if ts_int is not None:\n"
    "                ts_dt = self.timestamp_to_datetime(ts_int)\n"
    "\n"
    "            raise BadTimeSignature(str(sig_error), payload=value, date_signed=ts_dt)"
)
NEW = (
    "        if sig_error is not None:\n"
    "            if ts_int is not None:\n"
    "                try:\n"
    "                    ts_dt = self.timestamp_to_datetime(ts_int)\n"
    "                except ValueError as exc:\n"
    "                    raise BadTimeSignature(\n"
    "                        \"Malformed timestamp\", payload=value\n"
    "                    ) from exc\n"
    "\n"
    "            raise BadTimeSignature(str(sig_error), payload=value, date_signed=ts_dt)"
)


class StubRunner:
    """Deterministic three-role runner: valid diagnosis, patch, and ACCEPT review."""

    is_stub = True
    runner_kind = "stub-deterministic"

    def __init__(self, work_dir: Path, target: dict, config: LiveConfig, on_event):
        self.model = config.role_models["diagnosis"]
        self.role_models = dict(config.role_models)
        self.quota = config.quota
        self.calls_started = 0
        self.out_dir = Path(work_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.trace_path = self.out_dir / "trace.jsonl"
        self.state_path = self.out_dir / "state.json"
        self.on_event = on_event
        self.events: list[dict] = []

    def model_for(self, role: str) -> str:
        return self.role_models.get(role) or self.model

    def _append_event(self, event: dict) -> None:
        self.events.append(event)
        with self.trace_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, default=str) + "\n")
        if callable(self.on_event):
            self.on_event(event)

    def call(self, role: str, workspace: Path, prompt: str):
        self.calls_started += 1
        payload = {
            "diagnosis": json.dumps({
                "outcome": "ROOT_CAUSE_IDENTIFIED",
                "root_cause": "timestamp_to_datetime raises ValueError for out-of-range timestamps",
                "suspect_files": ["src/itsdangerous/timed.py"],
                "evidence": ["timestamp_to_datetime raises ValueError", "unsign calls it on sig_error"],
                "confidence": "high",
            }),
            "repair": json.dumps({
                "edits": [{"file": "src/itsdangerous/timed.py", "old": OLD, "new": NEW}],
                "rationale": "convert the year-overflow ValueError into BadTimeSignature('Malformed timestamp')",
            }),
            "review": json.dumps({
                "decision": "ACCEPT", "summary": "minimal fix; no high-severity flaw", "findings": [],
            }),
        }[role]
        call_id = f"{self.calls_started:02d}-{role}-t1"
        meta = {
            "call_id": call_id, "role": role, "model": self.model_for(role),
            "elapsed_s": 0.01, "tool_rounds": 1, "tool_calls": 1,
            "usage": {"input_tokens": 10, "output_tokens": 5},
            "workspace_unchanged": True, "raw_response_sha256": "a" * 64, "transport_attempt": 1,
        }
        self._append_event({
            "event": "model_call", "call_id": call_id, "role": role, "model": self.model_for(role),
            "exit_code": 0, "timed_out": False, "elapsed_s": 0.01, "tool_rounds": 1,
            "tool_calls": 1, "workspace_unchanged": True, "response_sha256": "a" * 64,
            "usage": meta["usage"],
        })
        return payload, meta


def _config(**overrides) -> LiveConfig:
    defaults = dict(
        enabled=True, api_key="stub", target=TARGET,
        role_models={"diagnosis": "diag-model", "repair": "repair-model", "review": "review-model"},
        quota=8, role_timeout_s=20.0, tool_timeout_s=20.0, runs_per_ip_hour=2,
        daily_runs=24, max_tool_rounds=4, archive_dir="",
    )
    defaults.update(overrides)
    return LiveConfig(**defaults)


def _stub_manager(**overrides) -> LiveManager:
    config = _config(**overrides)
    return LiveManager(
        config,
        runner_factory=lambda work_dir, target, cfg, on_event: StubRunner(
            work_dir, target, cfg, on_event),
    )


def _wait(manager: LiveManager, run_id: str, timeout: float = 90.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        run = manager.get(run_id)
        if run["status"] in ("completed", "failed"):
            return run
        time.sleep(0.3)
    raise AssertionError("live stub run did not finish in time")


def test_live_stub_run_reaches_await_approval_and_never_approves():
    manager = _stub_manager()
    submitted = manager.submit("127.0.0.1")
    assert submitted["status"] == "queued"
    run = _wait(manager, submitted["run_id"])
    assert run["status"] == "completed", run.get("error")
    result = run["result"]
    assert result["state"] == "AWAITING_APPROVAL"
    assert result["gate"]["decision"] == "AWAIT_APPROVAL"
    assert result["approved"] is False and result["live"] is False
    assert result["stub"] is True
    assert result["execution"]["mode"] == "stub-deterministic"
    assert result["execution"]["real_model_calls"] is False
    assert result["models"]["effective_models"] == {}
    assert result["source_repo_changed"] is False
    checks = {c["id"]: c["status"] for c in result["gate"]["checks"]}
    assert checks["G6_allowlisted_tests"] == "PASS"
    assert checks["G7_approval"] == "PENDING"
    assert checks["G4_patch_identity"] == "PASS"
    assert result["full_suite"]["summary"]["passed"] == 297
    assert result["full_suite"]["summary"]["failed"] == 0
    assert result["model_calls"] == 3
    assert set(result["models"]["role_models"]) == {"diagnosis", "repair", "review"}
    assert len(result["models"]["distinct_models"]) == 3
    assert result["accepted"]["patch"].startswith("diff --git a/src/itsdangerous/timed.py")
    assert "Malformed timestamp" in result["accepted"]["patch"]
    # public output must not leak local host paths
    blob = json.dumps(result)
    assert "/tmp/" not in blob and "fb-live-" not in blob


def test_live_single_active_run_and_quotas():
    manager = _stub_manager(runs_per_ip_hour=1, daily_runs=1)
    submitted = manager.submit("10.0.0.1")
    with pytest.raises(live_run.LiveError) as busy:
        manager.submit("10.0.0.2")
    assert busy.value.status_code == 409
    _wait(manager, submitted["run_id"])
    with pytest.raises(live_run.LiveError) as quota:
        manager.submit("10.0.0.1")
    assert quota.value.status_code in (429, 409)
    with pytest.raises(live_run.LiveError) as daily:
        manager.submit("10.0.0.3")
    assert daily.value.status_code == 429


def test_live_disabled_by_default():
    assert judge._is_live_post("POST", "/api/live/run") is False
    client = TestClient(judge.app)
    info = client.get("/api/live")
    assert info.status_code == 200 and info.json()["enabled"] is False
    assert client.get("/live").status_code == 200
    resp = client.post("/api/live/run", json={})
    assert resp.status_code == 405
    assert client.get("/api/live/run/abcdef123456").status_code == 404


def test_live_endpoints_enabled_with_stub_manager(monkeypatch):
    stale = getattr(judge, "_live_manager", None)
    manager = _stub_manager()
    monkeypatch.setenv("FIREBREAK_LIVE_ENABLED", "1")
    judge._live_manager = manager
    try:
        client = TestClient(judge.app)
        info = client.get("/api/live")
        assert info.status_code == 200
        body = info.json()
        assert body["enabled"] is True
        assert body["limits"]["max_model_calls"] == 8
        assert "api_key" not in json.dumps(body).lower()
        assert "stub" not in json.dumps(body.get("target") or {}).lower()
        assert "stub" not in json.dumps(body.get("limits") or {}).lower()
        cached = body.get("last_success")
        if cached:
            assert len(cached["run_id"]) == 12
            assert cached["result"]["stub"] is False
            assert cached["result"]["execution"]["real_model_calls"] is True
        # JSON content type required and same-origin enforced
        assert client.post("/api/live/run", content="{}", headers={"Content-Type": "text/plain"}).status_code == 415
        assert client.post("/api/live/run", json={}, headers={"Origin": "https://evil.example"}).status_code == 403
        started = client.post("/api/live/run", json={})
        assert started.status_code == 202, started.text
        run_id = started.json()["run_id"]
        assert client.get(f"/api/live/run/{run_id}").status_code == 200
        assert client.post("/api/live/run", json={}).status_code == 409
        deadline = time.time() + 90
        final = None
        while time.time() < deadline:
            final = client.get(f"/api/live/run/{run_id}").json()
            if final["status"] in ("completed", "failed"):
                break
            time.sleep(0.3)
        assert final and final["status"] == "completed", final
        assert final["result"]["state"] == "AWAITING_APPROVAL"
        assert final["result"]["approved"] is False
    finally:
        judge._live_manager = stale


def test_readonly_workspace_blocks_escape_and_limits(tmp_path):
    ws = tmp_path / "ws"
    (ws / "pkg").mkdir(parents=True)
    (ws / "pkg" / "a.py").write_text("line1\ndef target():\n    return 1\n", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("outside", encoding="utf-8")
    (ws / "link").symlink_to(tmp_path / "secret.txt")
    tools = ReadOnlyWorkspace(ws)
    assert "return 1" in tools.read_file("pkg/a.py")
    assert "ERROR" in tools.read_file("../secret.txt")
    assert "ERROR" in tools.read_file("/etc/passwd")
    assert "ERROR" in tools.read_file("link")
    out = tools.grep("target", "pkg")
    assert "pkg/a.py:2:" in out
    assert "pkg/a.py" in tools.list_files("")
    assert "ERROR" in tools.call("rm_rf", {"path": "pkg/a.py"})["result"]


class _FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def test_gemini_runner_tool_loop_preserves_thought_signature(monkeypatch):
    requests = []

    def fake_opener(req, timeout=0):
        body = json.loads(req.data.decode("utf-8"))
        requests.append(body)
        assert req.get_header("X-goog-api-key") == "test-key"
        assert "key=" not in req.full_url
        with_tools = "tools" in body
        contents = body["contents"]
        if with_tools and len(contents) == 1:
            data = {"candidates": [{"content": {"parts": [
                {"functionCall": {"name": "read_file", "args": {"path": "pkg/a.py"}},
                 "thoughtSignature": "sig-123"},
            ]}}], "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 4}}
        else:
            assert any(p.get("thoughtSignature") == "sig-123" for p in contents[-2]["parts"])
            assert contents[-1]["parts"][0]["functionResponse"]["response"]["result"]
            data = {"candidates": [{"content": {"parts": [
                {"text": "{\"ok\": true, \"saw\": true}"},
            ]}}], "usageMetadata": {"promptTokenCount": 20, "candidatesTokenCount": 6}}
        return _FakeResponse(json.dumps(data).encode("utf-8"))

    client = GeminiClient("test-key", opener=fake_opener)
    ws = Path(_mk_ws())
    out_dir = Path(_mk_out_dir())
    try:
        runner = GeminiRunner(model="diag-model", out_dir=out_dir / "runner", api_key="x",
                              client=client, timeout_s=10, quota=2)
        text, meta = runner.call("diagnosis", ws, "inspect pkg/a.py")
        assert json.loads(text) == {"ok": True, "saw": True}
        assert meta["tool_rounds"] == 1
        assert meta["tool_calls"][0]["tool"] == "read_file"
        assert runner.calls_started == 1
        assert "test-key" not in json.dumps(meta)
        trace = (out_dir / "runner" / "trace.jsonl").read_text(encoding="utf-8")
        assert "thoughtSignature" not in trace
    finally:
        import shutil

        shutil.rmtree(ws, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)
    # request must not carry the key in the URL or body
    assert all("test-key" not in json.dumps(r) for r in requests)


_WS_DIR = None


def _mk_ws() -> str:
    import tempfile

    global _WS_DIR
    root = Path(tempfile.mkdtemp(prefix="fb-test-ws-"))
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "a.py").write_text("def target():\n    return 1\n", encoding="utf-8")
    _WS_DIR = str(root)
    return str(root)


def _mk_out_dir() -> str:
    import tempfile

    return tempfile.mkdtemp(prefix="fb-test-out-")


def test_gemini_runner_quota_and_error_mapping():
    def quota_opener(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {},
                                     io.BytesIO(b'{"error":{"message":"RESOURCE_EXHAUSTED quota"}}'))

    ws = Path(_mk_ws())
    out_dir = Path(_mk_out_dir())
    try:
        runner = GeminiRunner(model="diag-model", out_dir=out_dir / "r2", api_key="x",
                              client=GeminiClient("x", opener=quota_opener), timeout_s=5, quota=1)
        with pytest.raises(AgentCallFailed) as exc:
            runner.call("diagnosis", ws, "hello")
        assert "quota" in str(exc.value).lower()
        assert runner.calls_started == 1
        with pytest.raises((AgentCallFailed, QuotaExceeded)):
            runner.call("diagnosis", ws, "hello again")
        assert runner.calls_started == 1
    finally:
        import shutil

        shutil.rmtree(ws, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)


def test_gemini_runner_falls_back_across_models_on_quota():
    calls = []

    def opener(req, timeout=0):
        model = req.full_url.split("/models/", 1)[1].split(":", 1)[0]
        calls.append(model)
        if model == "primary":
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {},
                                         io.BytesIO(b'{"error":{"message":"RESOURCE_EXHAUSTED"}}'))
        body = {"candidates": [{"content": {"parts": [{"text": "{\"ok\": true}"}]}}],
                "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 2}}
        return _FakeResponse(json.dumps(body).encode("utf-8"))

    ws = Path(_mk_ws())
    out_dir = Path(_mk_out_dir())
    try:
        runner = GeminiRunner(
            model="diag", out_dir=out_dir / "r", api_key="x",
            client=GeminiClient("x", opener=opener), role_models={"diagnosis": "primary"},
            fallback_models=["fb1", "fb2"], timeout_s=5, quota=4,
        )
        text, meta = runner.call("diagnosis", ws, "hello")
        assert json.loads(text) == {"ok": True}
        assert calls[:2] == ["primary", "fb1"]
        assert runner.calls_started == 2
        assert runner.model_for("diagnosis") == "fb1"
        events = [json.loads(line) for line in
                  (out_dir / "r" / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
        assert any(e["event"] == "model_fallback" and e["from"] == "primary" and e["to"] == "fb1"
                   for e in events)
    finally:
        import shutil

        shutil.rmtree(ws, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)


def test_live_last_success_is_cached_from_archive(tmp_path):
    # A deterministic stub run must never be cached as a real live success.
    manager = _stub_manager(archive_dir=str(tmp_path))
    assert manager.info()["last_success"] is None
    submitted = manager.submit("10.0.0.9")
    run = _wait(manager, submitted["run_id"])
    assert run["status"] == "completed", run.get("error")
    assert run["result"]["stub"] is True
    assert manager.info()["last_success"] is None
    assert live_run.read_last_success(tmp_path) is None
    # A real-model public result in the archive is cached as the last success.
    public = dict(run["result"])
    public["stub"] = False
    public["live"] = True
    public["execution"] = {"mode": "hosted-model", "runner": "gemini-http-live",
                          "real_model_calls": True}
    public["started_at"] = "2026-12-31T04:34:52Z"
    public["finished_at"] = "2026-12-31T04:36:01Z"
    public["total_runtime_s"] = 69.17
    (tmp_path / submitted["run_id"] / "public.json").write_text(
        json.dumps(public), encoding="utf-8")
    fresh = _stub_manager(archive_dir=str(tmp_path))
    cached = fresh.info()["last_success"]
    assert cached["run_id"] == submitted["run_id"]
    assert cached["source"] == "archive"
    assert cached["finished_at"] == "2026-12-31T04:36:01Z"
    assert cached["started_at"] == "2026-12-31T04:34:52Z"
    assert cached["result"]["state"] == "AWAITING_APPROVAL"
    assert cached["result"]["approved"] is False
    # Fresh checkouts have equal file mtimes; newest finished_at must still win.
    older = tmp_path / "aaaaaaaaaaaa"
    older.mkdir()
    older_public = dict(public, started_at="2026-12-31T03:00:00Z",
                        finished_at="2026-12-31T03:01:00Z", total_runtime_s=60.0)
    (older / "public.json").write_text(json.dumps(older_public), encoding="utf-8")
    os.utime(older / "public.json", (1000000000, 1000000000))
    os.utime(tmp_path / submitted["run_id"] / "public.json", (1000000000, 1000000000))
    assert live_run.read_last_success(tmp_path)["run_id"] == submitted["run_id"]


def test_live_failed_run_does_not_replace_last_success(tmp_path):
    bad = tmp_path / "aaaaaaaaaaaa"
    bad.mkdir()
    (bad / "public.json").write_text(json.dumps({"state": "FAILED"}), encoding="utf-8")
    assert live_run.read_last_success(tmp_path) is None

    class FailingRunner(StubRunner):
        def call(self, role, workspace, prompt):
            raise AgentCallFailed("provider quota/rate limit")

    manager = LiveManager(
        _config(archive_dir=str(tmp_path)),
        runner_factory=lambda work_dir, target, cfg, on_event: FailingRunner(
            work_dir, target, cfg, on_event),
    )
    submitted = manager.submit("10.0.0.10")
    run = _wait(manager, submitted["run_id"])
    assert run["status"] == "failed"
    assert manager.info()["last_success"] is None


def test_live_page_has_paid_key_note_and_cached_run_container():
    client = TestClient(judge.app)
    html = client.get("/live").text
    assert "FIREBREAK_LIVE_API_KEY" in html
    assert "Low quota" in html
    assert 'id="last-success"' in html
    assert "Last successful run" in html
    assert "archived history" in html
    assert "models_used_by_role" in html
    info = client.get("/api/live").json()
    assert info["enabled"] is False
    assert "last_success" in info


def _fake_json_response(text: str):
    body = {"candidates": [{"content": {"parts": [{"text": text}]}}],
            "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 2}}
    return _FakeResponse(json.dumps(body).encode("utf-8"))


def _http_error(url: str, code: int, detail: dict | str, headers: dict | None = None):
    body = detail if isinstance(detail, str) else json.dumps(detail)
    return urllib.error.HTTPError(url, code, "error", headers or {},
                                  io.BytesIO(body.encode("utf-8")))


def test_quota_resilience_rate_limit_retries_same_model_with_retry_after():
    calls, slept = [], []
    rate_limit = {"error": {"status": "RESOURCE_EXHAUSTED", "message": "Rate limit exceeded. Retry in 3s",
                           "details": [{"violations": [
                               {"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]}]}}

    def opener(req, timeout=0):
        calls.append(req.full_url.split("/models/", 1)[1].split(":", 1)[0])
        if len(calls) == 1:
            raise _http_error(req.full_url, 429, rate_limit, {"Retry-After": "3"})
        return _fake_json_response('{"ok": true}')

    ws = Path(_mk_ws())
    out_dir = Path(_mk_out_dir())
    try:
        runner = GeminiRunner(
            model="primary", out_dir=out_dir / "r", api_key="x",
            client=GeminiClient("x", opener=opener), role_models={"diagnosis": "primary"},
            fallback_models=["fb1"], timeout_s=5, quota=4, sleep_fn=slept.append,
        )
        text, meta = runner.call("diagnosis", ws, "hello")
        assert json.loads(text) == {"ok": True}
        assert calls == ["primary", "primary"]
        assert slept == [3.0]
        assert runner.model_for("diagnosis") == "primary"
        events = [json.loads(line) for line in
                  (out_dir / "r" / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
        assert any(e["event"] == "model_call" and e["failure_kind"] == "rate_limited" for e in events)
        assert any(e["event"] == "model_retry" and e["delay_s"] == 3.0
                   and e["retry_after_s"] == 3.0 for e in events)
        assert not any(e["event"] == "model_fallback" for e in events)
    finally:
        import shutil

        shutil.rmtree(ws, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)


def test_quota_resilience_503_and_timeout_retry_with_backoff():
    calls, slept = [], []

    def opener(req, timeout=0):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise _http_error(req.full_url, 503, {"error": {"message": "high demand"}})
        if len(calls) == 2:
            raise TimeoutError("The read operation timed out")
        return _fake_json_response('{"ok": true}')

    ws = Path(_mk_ws())
    out_dir = Path(_mk_out_dir())
    try:
        runner = GeminiRunner(
            model="primary", out_dir=out_dir / "r", api_key="x",
            client=GeminiClient("x", opener=opener), role_models={"diagnosis": "primary"},
            fallback_models=["fb1"], timeout_s=5, quota=6, max_retries_per_model=2,
            backoff_base_s=1.0, sleep_fn=slept.append,
        )
        text, _meta = runner.call("diagnosis", ws, "hello")
        assert json.loads(text) == {"ok": True}
        assert len(calls) == 3
        assert slept == [1.0, 2.0]
        assert runner.model_for("diagnosis") == "primary"
        events = [json.loads(line) for line in
                  (out_dir / "r" / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
        kinds = [e.get("failure_kind") for e in events if e["event"] == "model_call"]
        assert kinds == ["overloaded", "timeout", None]
        assert [e["delay_s"] for e in events if e["event"] == "model_retry"] == [1.0, 2.0]
    finally:
        import shutil

        shutil.rmtree(ws, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)


def test_quota_resilience_long_retry_after_skips_wait_and_falls_back():
    calls, slept = [], []
    rate_limit = {"error": {"status": "RESOURCE_EXHAUSTED", "message": "Rate limit exceeded"}}

    def opener(req, timeout=0):
        model = req.full_url.split("/models/", 1)[1].split(":", 1)[0]
        calls.append(model)
        if model == "primary":
            raise _http_error(req.full_url, 429, rate_limit, {"Retry-After": "60"})
        return _fake_json_response('{"ok": true}')

    ws = Path(_mk_ws())
    out_dir = Path(_mk_out_dir())
    try:
        runner = GeminiRunner(
            model="primary", out_dir=out_dir / "r", api_key="x",
            client=GeminiClient("x", opener=opener), role_models={"diagnosis": "primary"},
            fallback_models=["fb1"], timeout_s=5, quota=4, max_retry_wait_s=15.0,
            sleep_fn=slept.append,
        )
        text, _meta = runner.call("diagnosis", ws, "hello")
        assert json.loads(text) == {"ok": True}
        assert calls == ["primary", "fb1"]
        assert slept == []
        assert runner.model_for("diagnosis") == "fb1"
        events = [json.loads(line) for line in
                  (out_dir / "r" / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
        fb = [e for e in events if e["event"] == "model_fallback"][0]
        assert fb["kind"] == "rate_limited" and fb["retry_after_s"] == 60.0
    finally:
        import shutil

        shutil.rmtree(ws, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)


def test_quota_resilience_retry_storm_is_bounded_when_all_models_rate_limited():
    calls, slept = [], []
    rate_limit = {"error": {"status": "RESOURCE_EXHAUSTED", "message": "Rate limit exceeded"}}

    def opener(req, timeout=0):
        calls.append(req.full_url.split("/models/", 1)[1].split(":", 1)[0])
        raise _http_error(req.full_url, 429, rate_limit)

    ws = Path(_mk_ws())
    out_dir = Path(_mk_out_dir())
    try:
        runner = GeminiRunner(
            model="primary", out_dir=out_dir / "r", api_key="x",
            client=GeminiClient("x", opener=opener), role_models={"diagnosis": "primary"},
            fallback_models=["fb1"], timeout_s=5, quota=8, max_retries_per_model=1,
            backoff_base_s=0.1, sleep_fn=slept.append,
        )
        with pytest.raises(AgentCallFailed) as exc:
            runner.call("diagnosis", ws, "hello")
        assert "rate limited" in str(exc.value).lower()
        assert calls == ["primary", "primary", "fb1", "fb1"]
        assert runner.calls_started == 4
        assert len(slept) == 2
        assert len(slept) <= 8
    finally:
        import shutil

        shutil.rmtree(ws, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)


def test_quota_exhausted_moves_to_next_model_without_sleeping():
    calls, slept = [], []
    exhausted = {"error": {"status": "RESOURCE_EXHAUSTED",
                           "message": "You exceeded your current quota, please check your plan and billing details.",
                           "details": [{"violations": [
                               {"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}}

    def opener(req, timeout=0):
        model = req.full_url.split("/models/", 1)[1].split(":", 1)[0]
        calls.append(model)
        if model == "primary":
            raise _http_error(req.full_url, 429, exhausted)
        return _fake_json_response('{"ok": true}')

    ws = Path(_mk_ws())
    out_dir = Path(_mk_out_dir())
    try:
        runner = GeminiRunner(
            model="primary", out_dir=out_dir / "r", api_key="x",
            client=GeminiClient("x", opener=opener), role_models={"diagnosis": "primary"},
            fallback_models=["fb1"], timeout_s=5, quota=4, sleep_fn=slept.append,
        )
        text, _meta = runner.call("diagnosis", ws, "hello")
        assert json.loads(text) == {"ok": True}
        assert calls == ["primary", "fb1"]
        assert slept == []
        events = [json.loads(line) for line in
                  (out_dir / "r" / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
        fb = [e for e in events if e["event"] == "model_fallback"][0]
        assert fb["kind"] == "quota_exhausted"
        assert not any(e["event"] == "model_retry" for e in events)
    finally:
        import shutil

        shutil.rmtree(ws, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)


def _role_from_request(req) -> str:
    body = json.loads(req.data.decode("utf-8"))
    prompt = body["contents"][0]["parts"][0]["text"]
    if "diagnosis agent" in prompt:
        return "diagnosis"
    if "repair agent" in prompt:
        return "repair"
    if "adversarial review agent" in prompt:
        return "review"
    raise AssertionError("unknown role prompt")


def _role_payload(role: str) -> str:
    return {
        "diagnosis": json.dumps({
            "outcome": "ROOT_CAUSE_IDENTIFIED",
            "root_cause": "timestamp_to_datetime raises ValueError for out-of-range timestamps",
            "suspect_files": ["src/itsdangerous/timed.py"],
            "evidence": ["timestamp_to_datetime raises ValueError", "unsign calls it on sig_error"],
            "confidence": "high",
        }),
        "repair": json.dumps({
            "edits": [{"file": "src/itsdangerous/timed.py", "old": OLD, "new": NEW}],
            "rationale": "convert the year-overflow ValueError into BadTimeSignature('Malformed timestamp')",
        }),
        "review": json.dumps({
            "decision": "ACCEPT", "summary": "minimal fix; no high-severity flaw", "findings": [],
        }),
    }[role]


def _real_runner_manager(tmp_path, opener, **overrides):
    config = _config(archive_dir=str(tmp_path), fallback_models=("fb-any",), **overrides)

    def factory(work_dir, target, cfg, on_event):
        return GeminiRunner(
            model=cfg.role_models["diagnosis"], out_dir=Path(work_dir) / "runner",
            api_key="x", role_models=dict(cfg.role_models), quota=cfg.quota,
            timeout_s=cfg.role_timeout_s, fallback_models=list(cfg.fallback_models),
            runner_kind="gemini-http", client=GeminiClient("x", opener=opener),
            sleep_fn=lambda _s: None, on_event=on_event,
        )

    return LiveManager(config, runner_factory=factory)


def test_real_runner_live_run_provenance_and_quota_recovery(tmp_path):
    calls: list[tuple[str, str]] = []

    def opener(req, timeout=0):
        role = _role_from_request(req)
        model = req.full_url.split("/models/", 1)[1].split(":", 1)[0]
        calls.append((role, model))
        if role == "repair" and model == "repair-model":
            exhausted = {"error": {"status": "RESOURCE_EXHAUSTED", "message": "You exceeded your current quota",
                                   "details": [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}}
            raise _http_error(req.full_url, 429, exhausted)
        if role == "review" and model == "review-model" and sum(1 for r, _ in calls if r == "review") == 1:
            raise _http_error(req.full_url, 503, {"error": {"message": "high demand"}})
        return _fake_json_response(_role_payload(role))

    manager = _real_runner_manager(tmp_path, opener)
    submitted = manager.submit("10.0.0.20")
    run = _wait(manager, submitted["run_id"])
    assert run["status"] == "completed", run.get("error")
    result = run["result"]
    assert result["stub"] is False and result["live"] is True
    assert result["execution"]["mode"] == "hosted-model"
    assert result["state"] == "AWAITING_APPROVAL" and result["approved"] is False
    models = result["models"]
    assert models["models_used_by_role"]["repair"] == ["repair-model", "fb-any"]
    assert models["effective_models"]["repair"] == "fb-any"
    assert models["models_used_by_role"]["review"] == ["review-model"]
    assert models["fallbacks_used"] == 1
    assert models["retry_events"] == 1
    assert (result["full_suite"].get("isolation") or {}).get("backend") == "process"
    assert result["finished_at"] and result["started_at"]
    cached = manager.info()["last_success"]
    assert cached["run_id"] == submitted["run_id"]
    assert cached["finished_at"] == result["finished_at"]


def test_all_models_unavailable_fails_safely_and_preserves_previous_archive(tmp_path):
    previous = tmp_path / "aaaaaaaaaaaa"
    previous.mkdir()
    prior_public = {
        "live": True, "stub": False, "state": "AWAITING_APPROVAL", "approved": False,
        "source_repo_changed": False, "started_at": "2026-12-31T04:00:00Z",
        "finished_at": "2026-12-31T04:01:00Z", "total_runtime_s": 60.0,
        "execution": {"mode": "hosted-model", "runner": "gemini-http-live", "real_model_calls": True},
        "gate": {"decision": "AWAIT_APPROVAL", "checks": []},
        "models": {"role_models": {}, "effective_models": {}},
    }
    (previous / "public.json").write_text(json.dumps(prior_public), encoding="utf-8")

    calls: list[str] = []
    exhausted = {"error": {"status": "RESOURCE_EXHAUSTED", "message": "You exceeded your current quota",
                           "details": [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}}

    def opener(req, timeout=0):
        calls.append(req.full_url.split("/models/", 1)[1].split(":", 1)[0])
        raise _http_error(req.full_url, 429, exhausted)

    manager = _real_runner_manager(tmp_path, opener)
    submitted = manager.submit("10.0.0.21")
    run = _wait(manager, submitted["run_id"])
    assert run["status"] == "failed"
    assert "quota exhausted" in (run["error"] or "").lower()
    assert run["result"] is None
    # All configured role models plus the one fallback were tried, then it stopped.
    assert len(calls) <= 2
    assert (previous / "public.json").is_file()
    cached = manager.info()["last_success"]
    assert cached["run_id"] == "aaaaaaaaaaaa"
    assert cached["result"]["approved"] is False
    failure_dir = tmp_path / submitted["run_id"]
    assert failure_dir.is_dir()
    assert not (failure_dir / "public.json").exists()


def test_live_config_defaults_and_keys(monkeypatch):
    monkeypatch.delenv("FIREBREAK_LIVE_ENABLED", raising=False)
    monkeypatch.delenv("FIREBREAK_LIVE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    cfg = LiveConfig.from_env()
    assert cfg.enabled is False
    monkeypatch.setenv("FIREBREAK_LIVE_ENABLED", "1")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    cfg = LiveConfig.from_env()
    assert cfg.enabled is True
    assert set(cfg.role_models) == {"diagnosis", "repair", "review"}
    assert len(set(cfg.role_models.values())) == 3
    assert cfg.quota >= 3 and cfg.quota <= 10
    assert "api_key" not in json.dumps(cfg.limits())
    assert cfg.test_isolation == "process"
    assert cfg.sandbox_image == "firebreak-sandbox:m15-multi"
    monkeypatch.setenv("FIREBREAK_LIVE_TEST_ISOLATION", "docker")
    cfg = LiveConfig.from_env()
    assert cfg.test_isolation == "docker"
    assert cfg.limits()["test_isolation"] == "docker"
    monkeypatch.setenv("FIREBREAK_LIVE_TEST_ISOLATION", "bogus")
    assert LiveConfig.from_env().test_isolation == "process"
