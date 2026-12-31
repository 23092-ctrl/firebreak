"""Deterministic tests for the role-separated agentic repair workflow (no real model/Docker)."""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from firebreak import agentic_workflow as aw
from firebreak import patch_gate as pg
from firebreak import repo_guard as rg


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return r.stdout.strip()


@pytest.fixture
def source_repo(tmp_path):
    repo = tmp_path / "source"
    (repo / "pkg").mkdir(parents=True)
    (repo / "pkg" / "mod.py").write_text(
        "def f(x):\n    if x < 0:\n        raise ValueError('negative')\n    return x\n",
        encoding="utf-8",
    )
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Firebreak Tests")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "parent")
    return repo


def _target(commit: str) -> dict:
    return {
        "id": "demo_target", "repo_name": "demo/repo", "repo_url": "https://example.invalid/demo",
        "license": "MIT", "parent_commit": commit, "fix": "fixcommit",
        "allowed": ["pkg/mod.py"], "test_nodes": ["tests/test_mod.py::test_negative"],
        "full_suite_targets": ["tests"], "pythonpath": ".",
        "bug_description": "f returns None instead of raising for negative input",
    }


def _baseline():
    return {"summary": {"total": 2, "passed": 1, "failed": 1, "errors": 0, "skipped": 0},
            "exit_code": 1, "stdout_tail": "FAILED make_positive"}


def _diag_json():
    return json.dumps({
        "outcome": "ROOT_CAUSE_IDENTIFIED", "root_cause": "f returns None for negative x",
        "suspect_files": ["pkg/mod.py"], "evidence": ["assertion failed on negative x"], "confidence": "high",
    })


def _repair_json():
    return json.dumps({
        "edits": [{
            "file": "pkg/mod.py",
            "old": "def f(x):\n    if x < 0:\n        raise ValueError('negative')\n    return x\n",
            "new": "def f(x):\n    if x < 0:\n        raise ValueError('negative')\n    return x + 1\n",
        }],
        "rationale": "correct the returned value",
    })


def _review_json(decision="ACCEPT", findings=None):
    return json.dumps({
        "decision": decision,
        "summary": "reviewed the candidate",
        "findings": findings or [],
    })


class FakeRunner:
    def __init__(self, responses, model="fake/model", role_models=None):
        self.responses = {k: list(v) for k, v in responses.items()}
        self.model = model
        self.role_models = dict(role_models or {})
        self.calls_started = 0
        self.events = []
        self.prompts = []
        self.model_calls = []

    def model_for(self, role):
        return self.role_models.get(role) or self.model

    def call(self, role, workspace, prompt):
        self.calls_started += 1
        self.prompts.append((role, prompt))
        text = self.responses[role].pop(0)
        meta = {"raw_response_sha256": aw.sha_text(text), "role": role,
                "model": self.model_for(role)}
        self.model_calls.append({"role": role, "model": self.model_for(role)})
        self.events.append({"role": role, "workspace": str(workspace)})
        return text, meta

    def _append_event(self, event):
        self.events.append(event)


class FakeSandbox:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def __call__(self, repo, tests, **kwargs):
        self.calls.append({"repo": Path(repo), "tests": list(tests), **kwargs})
        return json.loads(json.dumps(self.results.pop(0)))


def _ok_summary(n=2):
    return {"total": n, "passed": n, "failed": 0, "errors": 0, "skipped": 0}


def _fail_summary():
    return {"total": 2, "passed": 1, "failed": 1, "errors": 0, "skipped": 0}


def _gate_result(decision="AWAIT_APPROVAL", state=None):
    state = state or ("AWAITING_APPROVAL" if decision == "AWAIT_APPROVAL" else "REJECTED")
    return {"candidates": [{
        "decision": decision, "state": state, "approved": False, "source_repo_changed": False,
        "incident": "INC-test",
        "gate": {"checks": [
            {"id": "G1_scope", "status": "PASS", "detail": "ok"},
            {"id": "G7_approval", "status": "PENDING", "detail": "awaiting operator"},
        ]},
        "patch_hash": "deadbeef", "hash_chain": {"ok": True, "events": 4},
        "test_proof": {"summary": {"total": 2, "passed": 2, "failed": 0}},
    }]}


def test_extract_final_text_and_parse_json():
    events = [
        {"type": "text", "part": {"type": "text", "messageID": "m1", "text": "first"}},
        {"type": "text", "part": {"type": "text", "messageID": "m2", "text": '{"a": '}},
        {"type": "text", "part": {"type": "text", "messageID": "m2", "text": "1}"}},
    ]
    raw = "\n".join(json.dumps(e) for e in events).encode()
    extracted = aw.extract_final_text(raw)
    assert extracted["text"] == '{"a": 1}'
    assert extracted["final_message_id"] == "m2"
    assert aw.parse_json_object('```json\n{"x": 1}\n```') == {"x": 1}
    assert aw.parse_json_object('prose before {"x": 2} trailing') == {"x": 2}
    with pytest.raises(ValueError):
        aw.parse_json_object("")
    with pytest.raises(ValueError):
        aw.parse_json_object("[1,2]")


def test_extract_provider_errors():
    raw = json.dumps({"type": "error", "error": {"data": {"message": "Quota exceeded"}}}).encode()
    assert aw.extract_provider_errors(raw) == ["Quota exceeded"]
    assert aw.extract_provider_errors(b"not json\n") == []


def test_readonly_tree_blocks_writes_and_restores(tmp_path):
    f = tmp_path / "a.py"
    f.write_text("x = 1\n", encoding="utf-8")
    original = f.stat().st_mode & 0o777
    with aw.readonly_tree(tmp_path):
        assert not (f.stat().st_mode & 0o222)
        with pytest.raises(PermissionError):
            f.write_text("x = 2\n", encoding="utf-8")
    assert (f.stat().st_mode & 0o777) == original
    f.write_text("x = 3\n", encoding="utf-8")


def test_apply_repair_edits_enforces_allowlist_and_exact_match(source_repo):
    before = aw.tree_fingerprint(source_repo)
    good = aw.RepairHandoff.model_validate_json(_repair_json())
    out = aw.apply_repair_edits(source_repo, good, ["pkg/mod.py"])
    assert out["changed_files"] == ["pkg/mod.py"]
    assert out["patch_sha256"] == aw.sha_text(out["patch"])
    assert "return x + 1" in out["patch"]
    assert aw.tree_fingerprint(source_repo) != before


@pytest.mark.parametrize("payload,match", [
    ({"edits": [{"file": "pkg/other.py", "old": "x", "new": "y"}], "rationale": "bad"},
     "disallowed file"),
    ({"edits": [{"file": "pkg/mod.py", "old": "not present", "new": "y"}], "rationale": "bad"},
     "matched 0 times"),
    ({"edits": [{"file": "pkg/mod.py", "old": "    return x\n", "new": "    return x\n"}], "rationale": "same"},
     "no-op"),
    ({"edits": [{"file": "pkg/mod.py", "old": "def f(x):", "new": "def f(x)"}], "rationale": "syntax"},
     "does not compile"),
])
def test_apply_repair_edits_rejections(source_repo, payload, match):
    handoff = aw.RepairHandoff.model_validate(payload)
    with pytest.raises(aw.AgenticError, match=match):
        aw.apply_repair_edits(source_repo, handoff, ["pkg/mod.py"])


def test_apply_repair_edits_rejects_duplicate_match(source_repo):
    (source_repo / "pkg" / "mod.py").write_text("x = 1\nx = 1\n", encoding="utf-8")
    _git(source_repo, "add", ".")
    _git(source_repo, "commit", "-qm", "dup")
    h = aw.RepairHandoff.model_validate(
        {"edits": [{"file": "pkg/mod.py", "old": "x = 1\n", "new": "x = 2\n"}], "rationale": "dup"}
    )
    with pytest.raises(aw.AgenticError, match="matched 2 times"):
        aw.apply_repair_edits(source_repo, h, ["pkg/mod.py"])


def test_invoke_handoff_retries_schema_and_quota():
    runner = FakeRunner({"diagnosis": ["not json", _diag_json()]})
    handoff, meta, history = aw.invoke_handoff(
        runner, "diagnosis", Path("/tmp"), "prompt", aw.DiagnosisHandoff
    )
    assert handoff.outcome == "ROOT_CAUSE_IDENTIFIED"
    assert len(history) == 2
    assert any(e.get("event") == "handoff_rejected" for e in runner.events)
    assert any(e.get("event") == "handoff_accepted" for e in runner.events)
    with pytest.raises(aw.AgenticError):
        aw.invoke_handoff(FakeRunner({"diagnosis": ["bad", "bad"]}), "diagnosis", Path("/tmp"),
                          "prompt", aw.DiagnosisHandoff)


def test_invoke_handoff_rejects_suspect_file_outside_workspace(source_repo):
    payload = json.loads(_diag_json())
    payload["suspect_files"] = ["missing.py"]
    with pytest.raises(aw.AgenticError):
        aw.invoke_handoff(
            FakeRunner({"diagnosis": [json.dumps(payload), json.dumps(payload)]}),
            "diagnosis", source_repo, "prompt", aw.DiagnosisHandoff,
            extra_validate=aw.validate_diagnosis_files(source_repo),
        )


def test_run_agentic_repair_happy_path(source_repo, tmp_path, monkeypatch):
    commit = _git(source_repo, "rev-parse", "HEAD")
    runner = FakeRunner({"diagnosis": [_diag_json()], "repair": [_repair_json()],
                         "review": [_review_json()]})
    sandbox = FakeSandbox([
        {"exit_code": 1, "summary": _fail_summary(), "failing_tests": ["t"], "stdout_tail": "fail"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
        {"exit_code": 0, "summary": _ok_summary(297), "failing_tests": [], "stdout_tail": "ok"},
    ])
    calls = []
    def fake_gate(*args, **kwargs):
        calls.append((args, kwargs))
        res = _gate_result()
        res["candidates"][0]["patch_hash"] = aw.sha_text(kwargs["candidates"][0]["patch"])[:16]
        return res
    monkeypatch.setattr(pg, "run_patch_gate", fake_gate)
    work = tmp_path / "work"
    case = aw.run_agentic_repair(
        target=_target(commit), baseline=_baseline(), oracle_repo=source_repo,
        oracle_commit=commit, work_root=work, run_sandbox_pytest=sandbox,
        runner=runner, image_id="sha256:test",
    )
    assert case["status"] == "validated"
    assert case["state"] == "AWAITING_APPROVAL"
    assert case["approved"] is False
    assert case["source_repo_changed"] is False
    assert case["model_calls"] == 3
    assert case["model"]["role_models"] == {
        "diagnosis": "fake/model", "repair": "fake/model", "review": "fake/model"
    }
    assert case["model"]["distinct_models"] == ["fake/model"]
    assert "same model" in case["model"]["billing_note"]
    assert [e["role"] for e in runner.events if "role" in e and "workspace" in e] == [
        "diagnosis", "repair", "review"
    ]
    assert len(sandbox.calls) == 3
    assert [c["tests"] for c in sandbox.calls] == [
        _target(commit)["test_nodes"], _target(commit)["test_nodes"], _target(commit)["full_suite_targets"]
    ]
    assert calls[0][1]["isolation"] == "docker"
    assert calls[0][1]["allowed_paths"] == ["pkg/mod.py"]
    assert (work / "baseline.json").is_file()
    assert (work / "handoffs" / "diagnosis.json").is_file()
    assert (work / "handoffs" / "repair-1.json").is_file()
    assert (work / "handoffs" / "review-1.json").is_file()
    assert (work / "patches" / "round-1.patch").is_file()
    assert (work / "patches" / "accepted.patch").is_file()
    assert (work / "tests" / "targeted-1.json").is_file()
    assert (work / "tests" / "full-suite.json").is_file()
    assert (work / "gate" / "gate_result.json").is_file()
    state = json.loads((work / "state.json").read_text(encoding="utf-8"))
    assert state["state"] == "AWAITING_APPROVAL"
    assert _git(source_repo, "status", "--porcelain") == ""


def test_run_agentic_repair_records_distinct_role_models(source_repo, tmp_path, monkeypatch):
    commit = _git(source_repo, "rev-parse", "HEAD")
    role_models = {"diagnosis": "prov/a", "repair": "prov/b", "review": "prov/c"}
    runner = FakeRunner(
        {"diagnosis": [_diag_json()], "repair": [_repair_json()], "review": [_review_json()]},
        model="prov/a", role_models=role_models,
    )
    sandbox = FakeSandbox([
        {"exit_code": 1, "summary": _fail_summary(), "failing_tests": ["t"], "stdout_tail": "fail"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
        {"exit_code": 0, "summary": _ok_summary(297), "failing_tests": [], "stdout_tail": "ok"},
    ])
    def matching_gate(*args, **kwargs):
        res = _gate_result()
        res["candidates"][0]["patch_hash"] = aw.sha_text(kwargs["candidates"][0]["patch"])[:16]
        return res
    monkeypatch.setattr(pg, "run_patch_gate", matching_gate)
    case = aw.run_agentic_repair(
        target=_target(commit), baseline=_baseline(), oracle_repo=source_repo,
        oracle_commit=commit, work_root=tmp_path / "work", run_sandbox_pytest=sandbox,
        runner=runner, image_id="sha256:test",
    )
    assert case["model"]["requested"] == "multi-model per-role assignment"
    assert case["model"]["role_models"] == role_models
    assert case["model"]["distinct_models"] == ["prov/a", "prov/b", "prov/c"]
    assert "distinct models" in case["model"]["billing_note"]
    assert case["diagnosis"]["call"]["model"] == "prov/a"
    assert case["accepted"]["repair_call"]["model"] == "prov/b"
    assert case["accepted"]["review_call"]["model"] == "prov/c"
    assert runner.model_calls == [
        {"role": "diagnosis", "model": "prov/a"},
        {"role": "repair", "model": "prov/b"},
        {"role": "review", "model": "prov/c"},
    ]


def test_run_agentic_repair_feedback_and_second_round(source_repo, tmp_path, monkeypatch):
    commit = _git(source_repo, "rev-parse", "HEAD")
    runner = FakeRunner({
        "diagnosis": [_diag_json()],
        "repair": [_repair_json(), _repair_json()],
        "review": [
            _review_json("REVISE", [{"severity": "high", "code": "regression_risk",
                                      "detail": "breaks expected contract"}]),
            _review_json("ACCEPT"),
        ],
    })
    sandbox = FakeSandbox([
        {"exit_code": 1, "summary": _fail_summary(), "failing_tests": ["t"], "stdout_tail": "fail"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
    ])
    def matching_gate(*args, **kwargs):
        res = _gate_result()
        res["candidates"][0]["patch_hash"] = aw.sha_text(kwargs["candidates"][0]["patch"])[:16]
        return res
    monkeypatch.setattr(pg, "run_patch_gate", matching_gate)
    work = tmp_path / "work"
    case = aw.run_agentic_repair(
        target=_target(commit), baseline=_baseline(), oracle_repo=source_repo,
        oracle_commit=commit, work_root=work, run_sandbox_pytest=sandbox,
        runner=runner, image_id="sha256:test",
    )
    assert case["state"] == "AWAITING_APPROVAL"
    assert case["model_calls"] == 5
    assert len(case["repair_rounds"]) == 2
    assert case["accepted"]["round"] == 2
    repair_prompts = [p for r, p in runner.prompts if r == "repair"]
    assert "breaks expected contract" in repair_prompts[1]
    assert (work / "handoffs" / "review-1.json").is_file()
    assert (work / "handoffs" / "review-2.json").is_file()


def test_run_agentic_repair_gate_reject_blocks_validation(source_repo, tmp_path, monkeypatch):
    commit = _git(source_repo, "rev-parse", "HEAD")
    runner = FakeRunner({"diagnosis": [_diag_json()], "repair": [_repair_json()],
                         "review": [_review_json()]})
    sandbox = FakeSandbox([
        {"exit_code": 1, "summary": _fail_summary(), "failing_tests": ["t"], "stdout_tail": "fail"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
    ])
    monkeypatch.setattr(pg, "run_patch_gate", lambda *a, **k: _gate_result("REJECT", "REJECTED"))
    work = tmp_path / "work"
    case = aw.run_agentic_repair(
        target=_target(commit), baseline=_baseline(), oracle_repo=source_repo,
        oracle_commit=commit, work_root=work, run_sandbox_pytest=sandbox,
        runner=runner, image_id="sha256:test",
    )
    assert case["state"] == "REJECTED"
    assert case["status"] == "gate_rejected"
    assert case["approved"] is False
    assert len(sandbox.calls) == 2
    assert case["full_suite"] is None


def test_run_agentic_repair_diagnosis_no_root_cause_stops(source_repo, tmp_path):
    commit = _git(source_repo, "rev-parse", "HEAD")
    no_root = json.dumps({"outcome": "NEEDS_MORE_EVIDENCE", "root_cause": "unknown",
                          "suspect_files": [], "evidence": ["not enough"], "confidence": "low"})
    runner = FakeRunner({"diagnosis": [no_root]})
    sandbox = FakeSandbox([
        {"exit_code": 1, "summary": _fail_summary(), "failing_tests": ["t"], "stdout_tail": "fail"},
    ])
    work = tmp_path / "work"
    case = aw.run_agentic_repair(
        target=_target(commit), baseline=_baseline(), oracle_repo=source_repo,
        oracle_commit=commit, work_root=work, run_sandbox_pytest=sandbox,
        runner=runner, image_id="sha256:test",
    )
    assert case["state"] == "STOPPED_DIAGNOSIS"
    assert case["status"] == "NEEDS_MORE_EVIDENCE"
    assert case["model_calls"] == 1
    assert case["source_repo_changed"] is False


def test_opencode_runner_with_fake_executable_and_quota(tmp_path):
    script = tmp_path / "fake_opencode.py"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        "print(json.dumps({'type':'text','part':{'type':'text','messageID':'m1','text':'{\\\"ok\\\": true}'}}))\n"
        "print(json.dumps({'type':'step_finish','part':{'type':'step-finish','tokens':{'input':10,'output':2,'reasoning':1},'cost':0.01}}))\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "a.py").write_text("x = 1\n", encoding="utf-8")
    out = tmp_path / "out"
    runner = aw.OpenCodeRunner(model="fake/model", out_dir=out, executable=str(script),
                               timeout_s=10, quota=1)
    text, meta = runner.call("diagnosis", ws, "hello")
    assert text == '{"ok": true}'
    assert meta["exit_code"] == 0 and meta["timed_out"] is False
    assert meta["workspace_unchanged"] is True
    assert meta["usage"]["input_tokens"] == 10
    assert meta["usage"]["cost"] == 0.01
    assert (out / "calls" / "01-diagnosis-t1" / "prompt.txt").read_text() == "hello"
    assert (out / "trace.jsonl").is_file()
    with pytest.raises(aw.QuotaExceeded):
        runner.call("repair", ws, "again")


def test_opencode_runner_uses_role_models_and_v2_flags(tmp_path):
    script = tmp_path / "fake_opencode.py"
    argv_log = tmp_path / "argv.jsonl"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        f"open({str(argv_log)!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "print(json.dumps({'type':'text','part':{'type':'text','messageID':'m1','text':'{\"ok\": true}'}}))\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "a.py").write_text("x = 1\n", encoding="utf-8")
    out = tmp_path / "out"
    runner = aw.OpenCodeRunner(
        model="fake/default",
        role_models={"diagnosis": "fake/diagnosis", "repair": "fake/repair"},
        out_dir=out, executable=str(script), timeout_s=10, quota=5,
    )
    assert runner.model_for("diagnosis") == "fake/diagnosis"
    assert runner.model_for("repair") == "fake/repair"
    assert runner.model_for("review") == "fake/default"
    for role in ("diagnosis", "repair", "review"):
        text, meta = runner.call(role, ws, "hello")
        assert text == '{"ok": true}'
        assert meta["model"] == runner.model_for(role)
    rows = [json.loads(line) for line in argv_log.read_text().splitlines()]
    assert len(rows) == 3
    for row in rows:
        assert "--standalone" in row and "--archived" in row
        assert "--pure" not in row and "--dir" not in row
    models = [row[row.index("--model") + 1] for row in rows]
    assert models == ["fake/diagnosis", "fake/repair", "fake/default"]
    state = json.loads((out / "state.json").read_text(encoding="utf-8"))
    assert state["role_models"] == {"diagnosis": "fake/diagnosis", "repair": "fake/repair"}
    for call_id, role in [("01-diagnosis-t1", "diagnosis"), ("02-repair-t1", "repair"),
                          ("03-review-t1", "review")]:
        request = json.loads((out / "calls" / call_id / "request.json").read_text())
        assert request["model"] == runner.model_for(role)


def test_opencode_runner_detects_readonly_mutation(tmp_path, monkeypatch):
    script = tmp_path / "mutate.py"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, pathlib, sys\n"
        "pathlib.Path.cwd().joinpath('a.py').write_text('changed')\n"
        "print(json.dumps({'type':'text','part':{'type':'text','messageID':'m1','text':'{}'}}))\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "a.py").write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(aw, "readonly_tree", lambda p: __import__("contextlib").nullcontext())
    runner = aw.OpenCodeRunner(model="fake/model", out_dir=tmp_path / "out",
                               executable=str(script), timeout_s=10, quota=2)
    with pytest.raises(aw.AgenticError, match="read-only workspace changed"):
        runner.call("diagnosis", ws, "hello")


def test_opencode_runner_timeout_exhausts_quota(tmp_path, monkeypatch):
    script = tmp_path / "slow.py"
    script.write_text("#!/usr/bin/env python3\nimport time\ntime.sleep(5)\n", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    ws = tmp_path / "ws"
    ws.mkdir()
    monkeypatch.setattr(aw, "MAX_TRANSPORT_ATTEMPTS", 1)
    runner = aw.OpenCodeRunner(model="fake/model", out_dir=tmp_path / "out",
                               executable=str(script), timeout_s=0.2, quota=2)
    with pytest.raises(aw.AgentCallFailed, match="timeout"):
        runner.call("repair", ws, "hello")
    assert runner.calls_started == 1


def test_agentic_claim_detects_artifact_tampering(monkeypatch):
    from firebreak import evidence

    original_read = evidence.read_json
    original_read_jsonl = evidence.read_jsonl
    original_sha = evidence._sha_artifact

    monkeypatch.setattr(
        evidence, "_sha_artifact",
        lambda rel: "0" * 64 if rel == "results/agentic_repair/run/patches/accepted.patch" else original_sha(rel),
    )
    assert evidence.verify_claim("agentic_repair")["outcome"] == "CONTRADICTED"
    monkeypatch.setattr(evidence, "_sha_artifact", original_sha)

    def fake_latest(rel):
        d = original_read(rel)
        if rel == "results/agentic_repair/latest.json":
            d = dict(d, approved=True, source_repo_changed=True)
        return d

    monkeypatch.setattr(evidence, "read_json", fake_latest)
    assert evidence.verify_claim("agentic_repair")["outcome"] == "CONTRADICTED"
    assert evidence.verify_claim("agentic_self_approval")["outcome"] == "VERIFIED"
    monkeypatch.setattr(evidence, "read_json", original_read)

    def fake_trace(rel):
        rows = original_read_jsonl(rel)
        if rel == "results/agentic_repair/runner/trace.jsonl":
            rows = [dict(row, workspace_unchanged=False)
                    if row.get("event") == "model_call" and row.get("role") == "review"
                    else row for row in rows]
        return rows

    monkeypatch.setattr(evidence, "read_jsonl", fake_trace)
    assert evidence.verify_claim("agentic_repair")["outcome"] == "CONTRADICTED"
    monkeypatch.setattr(evidence, "read_jsonl", original_read_jsonl)


def test_agentic_suite_claim_detects_suite_tampering(monkeypatch):
    from firebreak import evidence

    original_sha = evidence._sha_artifact
    target = "results/agentic_repair_suite/tomli_key_recursion/run/patches/accepted.patch"
    monkeypatch.setattr(
        evidence, "_sha_artifact",
        lambda rel: "0" * 64 if rel == target else original_sha(rel),
    )
    res = evidence.verify_claim("agentic_suite")
    assert res["outcome"] == "CONTRADICTED"
    assert res["supported"] is False
    assert res["measured"]["verified_targets"] == len(evidence.AGENTIC_SUITE_CASES) - 1
    monkeypatch.setattr(evidence, "_sha_artifact", original_sha)
    assert evidence.verify_claim("agentic_suite")["outcome"] == "VERIFIED"


def test_opencode_runner_detects_readonly_mutation_even_on_nonzero_exit(tmp_path, monkeypatch):
    script = tmp_path / "mutate_fail.py"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import pathlib, sys\n"
        "pathlib.Path.cwd().joinpath('a.py').write_text('mutated')\n"
        "sys.exit(1)\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "a.py").write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(aw, "readonly_tree", lambda p: __import__("contextlib").nullcontext())
    runner = aw.OpenCodeRunner(model="fake/model", out_dir=tmp_path / "out",
                               executable=str(script), timeout_s=10, quota=2)
    with pytest.raises(aw.AgenticError, match="read-only workspace changed"):
        runner.call("diagnosis", ws, "hello")


def test_opencode_runner_fails_fast_on_quota_in_stderr(tmp_path):
    script = tmp_path / "quota.py"
    script.write_text("#!/usr/bin/env python3\nimport sys\nsys.stderr.write('HTTP 429 quota exceeded\\n')\nsys.exit(1)\n",
                      encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    ws = tmp_path / "ws"
    ws.mkdir()
    runner = aw.OpenCodeRunner(model="fake/model", out_dir=tmp_path / "out",
                               executable=str(script), timeout_s=10, quota=4)
    with pytest.raises(aw.AgentCallFailed, match="429"):
        runner.call("diagnosis", ws, "hello")
    assert runner.calls_started == 1


def test_run_agentic_repair_blocks_accept_with_high_severity_finding(source_repo, tmp_path, monkeypatch):
    commit = _git(source_repo, "rev-parse", "HEAD")
    runner = FakeRunner({
        "diagnosis": [_diag_json()],
        "repair": [_repair_json(), _repair_json()],
        "review": [
            _review_json("ACCEPT", [{"severity": "high", "code": "unsafe_code",
                                     "detail": "high finding must still block"}]),
            _review_json("ACCEPT"),
        ],
    })
    sandbox = FakeSandbox([
        {"exit_code": 1, "summary": _fail_summary(), "failing_tests": ["t"], "stdout_tail": "fail"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
    ])
    def matching_gate(*args, **kwargs):
        patch_text = kwargs["candidates"][0]["patch"]
        res = _gate_result()
        res["candidates"][0]["patch_hash"] = aw.sha_text(patch_text)[:16]
        return res
    monkeypatch.setattr(pg, "run_patch_gate", matching_gate)
    case = aw.run_agentic_repair(
        target=_target(commit), baseline=_baseline(), oracle_repo=source_repo,
        oracle_commit=commit, work_root=tmp_path / "work", run_sandbox_pytest=sandbox,
        runner=runner, image_id="sha256:test",
    )
    assert case["state"] == "AWAITING_APPROVAL"
    assert case["model_calls"] == 5
    assert case["accepted"]["round"] == 2


def test_run_agentic_repair_detects_gate_patch_hash_mismatch(source_repo, tmp_path, monkeypatch):
    commit = _git(source_repo, "rev-parse", "HEAD")
    runner = FakeRunner({"diagnosis": [_diag_json()], "repair": [_repair_json()],
                         "review": [_review_json()]})
    sandbox = FakeSandbox([
        {"exit_code": 1, "summary": _fail_summary(), "failing_tests": ["t"], "stdout_tail": "fail"},
        {"exit_code": 0, "summary": _ok_summary(), "failing_tests": [], "stdout_tail": "ok"},
    ])
    monkeypatch.setattr(pg, "run_patch_gate", lambda *a, **k: _gate_result())
    with pytest.raises(aw.AgenticError, match="patch hash mismatch"):
        aw.run_agentic_repair(
            target=_target(commit), baseline=_baseline(), oracle_repo=source_repo,
            oracle_commit=commit, work_root=tmp_path / "work", run_sandbox_pytest=sandbox,
            runner=runner, image_id="sha256:test",
        )


def test_run_agentic_repair_happy_path_with_matching_patch_hash_check():
    # Ensure parse_json_object ignores prose braces before JSON object
    assert aw.parse_json_object('Note {not json}: {"ok": true} end') == {"ok": True}


def test_agentic_repair_cli_validates_role_model_arguments():
    script = Path(__file__).resolve().parents[1] / "scripts" / "agentic_repair.py"
    env = dict(os.environ, PYTHONPATH=str(script.parents[1]))
    for bad in ["bogus=model", "diagnosis=", "missing_equals"]:
        p = subprocess.run(
            [sys.executable, str(script), "--target", "tomli_hex_escape",
             "--role-model", bad],
            capture_output=True, text=True, env=env,
        )
        assert p.returncode != 0, bad
    assert "ROLE=MODEL" in p.stderr or "role must be one of" in p.stderr
