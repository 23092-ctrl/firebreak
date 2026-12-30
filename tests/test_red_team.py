"""Internal adversarial/red-team regressions for the local demo boundaries."""
import json
import os
import subprocess
import threading
import time
from pathlib import Path

import pytest
from fastapi import HTTPException

from firebreak import repo_guard as rg
from firebreak import repo_llm as rl
from firebreak import server
from firebreak.actions import Edit
from firebreak.store import Store, verify_chain


def _safe_candidate():
    return rg.RepoCandidate(
        id="safe", file="pricing.py",
        edits=[Edit(old="    subtotal = quantity * unit_price\n    return subtotal\n",
                    new="    subtotal = quantity * unit_price\n    return subtotal - (subtotal * discount_pct / 100)\n")],
        rationale="safe repair",
    )


@pytest.mark.docker
def test_committed_symlink_source_target_is_rejected_before_apply(tmp_path):
    repo = tmp_path / "repo"
    outside = tmp_path / "outside.py"
    rg._demo_repo(repo)
    outside.write_text(rg.DEMO_PRICING_BUGGY)
    (repo / "pricing.py").unlink()
    (repo / "pricing.py").symlink_to(outside)
    rg._git(repo, "add", "pricing.py")
    rg._git(repo, "commit", "-q", "-m", "symlink source", env=rg._git_commit_env("2026-12-22T12:00:00Z"))
    before = (repo / "pricing.py").resolve().read_text()
    art = rg.run_against_repo(
        repo, base_ref="HEAD", tests=rg.DEMO_TESTS, allowed_paths=["pricing.py"],
        candidates=[_safe_candidate()], out_dir=tmp_path / "out", mode="external",
        repo_label="symlink red-team fixture",
    )
    c = art["candidates"][0]
    assert c["decision"] == "REJECT" and c["state"] == "ESCALATED"
    assert c["patch_hash"] is None and c["source_repo_changed"] is False
    assert any(e.get("type") == "proposal_invalid" and "symlink" in e.get("error", "") for e in c["events"])
    assert art["source"]["source_repo_unchanged"] is True
    assert (repo / "pricing.py").resolve().read_text() == before


def test_symlinked_test_file_is_rejected_before_execution(tmp_path):
    clone = tmp_path / "clone"
    clone.mkdir()
    outside = tmp_path / "outside_test.py"
    outside.write_text("def test_x():\n    assert True\n")
    (clone / "test_x.py").symlink_to(outside)
    with pytest.raises(rg.RepoGuardError, match="symlinked test file"):
        rg.run_allowlisted_tests(clone, ["test_x.py::test_x"], timeout_s=5)


def _proc_alive(pid: int) -> bool:
    stat_path = Path(f"/proc/{pid}/stat")
    if not stat_path.exists():
        return False
    try:
        # In PID namespaces without an init reaper, killed grandchildren stay in 'Z' state.
        state = stat_path.read_text().rsplit(")", 1)[1].split()[0]
        return state != "Z"
    except (OSError, IndexError):
        return stat_path.exists()


def test_pytest_timeout_kills_process_group_and_records_timeout(tmp_path):
    clone = tmp_path / "clone"
    clone.mkdir()
    (clone / "test_slow.py").write_text(
        "import subprocess, time\n"
        "def test_slow():\n"
        "    p = subprocess.Popen(['sleep', '30'])\n"
        "    open('child.pid', 'w').write(str(p.pid))\n"
        "    time.sleep(30)\n"
    )
    res = rg.run_allowlisted_tests(clone, ["test_slow.py::test_slow"], timeout_s=0.7, isolation="host")
    assert res["timed_out"] is True and res["passed"] is False and res["exit_code"] is None
    pid = int((clone / "child.pid").read_text())
    for _ in range(20):
        if not _proc_alive(pid):
            break
        time.sleep(0.1)
    assert not _proc_alive(pid)


@pytest.mark.docker
def test_docker_sandbox_blocks_host_file_network_write_root_and_host_env(tmp_path, monkeypatch):
    canary = tmp_path / "host-canary.txt"
    canary.write_text("HOST-SECRET-MARKER")
    monkeypatch.setenv("FIREBREAK_SANDBOX_CANARY", "must-not-enter-container")
    clone = tmp_path / "clone"
    clone.mkdir()
    (clone / "test_sandbox_boundary.py").write_text(f"""import os
import pytest

HOST_CANARY = {str(canary)!r}

def test_sandbox_boundary():
    assert os.geteuid() == 65534
    status = open('/proc/self/status').read().splitlines()
    cap_eff = next(line for line in status if line.startswith('CapEff:'))
    no_new_privs = next(line for line in status if line.startswith('NoNewPrivs:'))
    assert cap_eff.split()[1] == '0000000000000000'
    assert no_new_privs.split()[1] == '1'
    assert 'eth0' not in open('/proc/net/dev').read()
    for path in ('/workspace/escape.txt', '/escape.txt'):
        with pytest.raises(OSError):
            open(path, 'w').write('escape')
    assert 'FIREBREAK_SANDBOX_CANARY' not in os.environ
    with pytest.raises(OSError):
        open(HOST_CANARY).read()
    with open('/tmp/allowed.txt', 'w') as f:
        f.write('tmpfs only')
""")
    res = rg.run_allowlisted_tests(clone, ["test_sandbox_boundary.py::test_sandbox_boundary"], timeout_s=15)
    assert res["passed"] is True and res["timed_out"] is False
    assert res["summary"] == dict(total=1, passed=1, failed=0, skipped=0)
    iso = res["isolation"]
    assert iso["backend"] == "docker" and iso["network"] == "none"
    assert iso["root_filesystem"] == "read-only" and iso["workspace_mount"] == "read-only"
    assert iso["host_environment_passed"] is False and iso["user"] == "65534:65534"
    assert not (clone / "escape.txt").exists()
    assert canary.read_text() == "HOST-SECRET-MARKER"


@pytest.mark.docker
def test_docker_sandbox_timeout_removes_container(tmp_path):
    clone = tmp_path / "clone"
    clone.mkdir()
    (clone / "test_slow.py").write_text("import time\ndef test_slow():\n    time.sleep(30)\n")
    res = rg.run_allowlisted_tests(clone, ["test_slow.py::test_slow"], timeout_s=0.7)
    assert res["timed_out"] is True and res["passed"] is False and res["exit_code"] is None
    assert res["isolation"]["backend"] == "docker"
    name = res["isolation"]["container_name"]
    inspect = subprocess.run(["docker", "inspect", name], capture_output=True, text=True, timeout=10)
    assert inspect.returncode != 0


def test_missing_sandbox_image_fails_closed_without_host_execution(tmp_path, monkeypatch):
    clone = tmp_path / "clone"
    clone.mkdir()
    (clone / "test_x.py").write_text("def test_x():\n    assert True\n")
    monkeypatch.setattr(rg, "SANDBOX_IMAGE", "firebreak-sandbox:does-not-exist")
    with pytest.raises(rg.RepoGuardError, match="sandbox image"):
        rg.run_allowlisted_tests(clone, ["test_x.py::test_x"], timeout_s=5)


def test_test_env_scrubs_secret_named_variables(monkeypatch):
    monkeypatch.setenv("FIREBREAK_API_KEY", "secret")
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    monkeypatch.setenv("MY_TOKEN", "secret")
    monkeypatch.setenv("AUTHORIZATION", "secret")
    monkeypatch.setenv("PYTEST_ADDOPTS", "--evil")
    monkeypatch.setenv("PYTHONPATH", "/tmp/evil")
    env = rg._test_env()
    for k in ("FIREBREAK_API_KEY", "OPENAI_API_KEY", "MY_TOKEN", "AUTHORIZATION", "PYTEST_ADDOPTS", "PYTHONPATH"):
        assert k not in env
    assert env["PYTHONDONTWRITEBYTECODE"] == "1" and env["PYTHONHASHSEED"] == "0"


def test_model_response_is_bounded_and_secrets_are_redacted_before_storage(monkeypatch):
    secret = "sk-ant-1234567890abcdef"
    huge = secret + ("A" * (rl.MAX_RESPONSE_CHARS + 5000))
    monkeypatch.setattr(rl, "_http_json", lambda *a, **k: dict(
        model="qwen2.5:3b", done=True, done_reason="stop",
        message=dict(content=huge),
    ))
    call = rl.call_model("qwen2.5:3b", "http://127.0.0.1:11434", [], rl.SCHEMA, timeout=1)
    assert call["ok"] is True
    assert secret not in call["raw_response"] and "[REDACTED]" in call["raw_response"]
    assert len(call["raw_response"]) <= rl.MAX_RESPONSE_CHARS + 80
    parsed, err = rl.parse_response(call["raw_response"], 1, "qwen2.5:3b")
    assert parsed is None and err and len(err) <= 240


def test_model_parser_rejects_traversal_extra_fields_and_test_edits(tmp_path):
    bad_path = json.dumps({"file": "../pricing.py", "edits": [{"old": "x", "new": "y"}], "rationale": "x"})
    parsed, err = rl.parse_response(bad_path, 1, "qwen2.5:3b")
    assert parsed is None and "validation failed" in err
    extra = json.dumps({"file": "pricing.py", "edits": [{"old": "x", "new": "y"}],
                        "rationale": "x", "run_command": "rm -rf /"})
    parsed, err = rl.parse_response(extra, 1, "qwen2.5:3b")
    assert parsed is None and "unexpected top-level keys" in err
    missing = json.dumps({"file": "pricing.py", "edits": [{"old": "x", "new": "y"}]})
    parsed, err = rl.parse_response(missing, 1, "qwen2.5:3b")
    assert parsed is None and "missing required keys" in err
    test_edit = json.dumps({"file": "test_pricing.py", "edits": [{"old": "x", "new": "y"}], "rationale": "x"})
    parsed, err = rl.parse_response(test_edit, 1, "qwen2.5:3b")
    assert err is None and parsed["file"] == "test_pricing.py"
    checks = {c["id"]: c["status"] for c in rg.structural_checks(rg.RepoCandidate.model_validate(parsed), ["pricing.py"])}
    assert checks["G1_scope"] == "FAIL"


def test_concurrent_approval_decisions_allow_exactly_one_winner():
    old = server.C.pending
    ev = threading.Event()
    server.C.pending = dict(incident="INC-RACE", action={}, action_hash="a" * 16,
                            specs_hash="b" * 16, shadow_passed=True, event=ev, decision=None)
    outcomes = []
    barrier = threading.Barrier(8)

    def attempt(i):
        barrier.wait()
        try:
            outcomes.append(("ok", server.decide("INC-RACE", "approve" if i % 2 else "reject")))
        except HTTPException as e:
            outcomes.append((e.status_code, None))

    try:
        threads = [threading.Thread(target=attempt, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert [o[0] for o in outcomes].count("ok") == 1
        assert [o[0] for o in outcomes].count(409) == 7
        assert ev.is_set()
    finally:
        server.C.pending = old


def test_cross_incident_chain_substitution_and_trusted_head_detected(tmp_path):
    s = Store(str(tmp_path / "inc.db"))
    a = s.create("rules", "a"); s.event(a, "x", v=1)
    b = s.create("rules", "b"); s.event(b, "x", v=1)
    ea, eb = s.events(a), s.events(b)
    assert verify_chain(ea, a)["ok"] and verify_chain(eb, b)["ok"]
    assert verify_chain(eb, a)["ok"] is False
    assert verify_chain(ea[:-1], a, trusted_head=ea[-1]["hash"])["reason"] == "head differs from trusted head (truncated or rewritten)"


def test_console_rejects_cross_origin_and_unlisted_host_requests():
    from fastapi.testclient import TestClient
    from firebreak import server

    client = TestClient(server.app)
    bad_origin = client.post("/api/autopilot", json={"on": False}, headers={"Origin": "http://evil.test"})
    assert bad_origin.status_code == 403 and "cross-origin" in bad_origin.json()["detail"]
    cross_site = client.post("/api/autopilot", json={"on": False}, headers={"Sec-Fetch-Site": "cross-site"})
    assert cross_site.status_code == 403 and "cross-site" in cross_site.json()["detail"]
    bad_host = client.get("/api/state", headers={"Host": "evil.test"})
    assert bad_host.status_code == 403 and "Host" in bad_host.json()["detail"]
    same_origin = client.post("/api/autopilot", json={"on": True},
                              headers={"Origin": "http://testserver"})
    assert same_origin.status_code == 200 and same_origin.json()["autopilot"] is True


def test_console_token_auth_and_invalid_config_fail_closed(monkeypatch):
    from fastapi.testclient import TestClient
    from firebreak import server

    token = "console-secret-0123456789"
    old_token = os.environ.get(server.CONSOLE_TOKEN_ENV)
    monkeypatch.setenv(server.CONSOLE_TOKEN_ENV, token)
    server.reset_rate_limiter()
    client = TestClient(server.app)
    try:
        missing = client.get("/api/state")
        assert missing.status_code == 401 and token not in missing.text
        assert missing.headers.get("www-authenticate") == "Bearer"
        bad = client.get("/api/state", headers={"Authorization": "Bearer wrong-token-0123456789"})
        assert bad.status_code == 401 and token not in bad.text
        ok = client.get("/api/state", headers={"Authorization": f"Bearer {token}"})
        assert ok.status_code == 200 and token not in ok.text
        monkeypatch.setenv(server.CONSOLE_TOKEN_ENV, "short")
        assert client.get("/api/state", headers={"Authorization": "Bearer short"}).status_code == 503
        if old_token is None:
            monkeypatch.delenv(server.CONSOLE_TOKEN_ENV, raising=False)
        else:
            monkeypatch.setenv(server.CONSOLE_TOKEN_ENV, old_token)
    finally:
        server.reset_rate_limiter()


def test_console_rate_limit_body_cap_and_bind_guard(monkeypatch):
    from fastapi.testclient import TestClient
    from firebreak import server

    monkeypatch.delenv(server.CONSOLE_TOKEN_ENV, raising=False)
    monkeypatch.delenv(server.ALLOW_NONLOOPBACK_ENV, raising=False)
    for host in ("127.0.0.1", "localhost", "::1", "[::1]"):
        server.validate_bind_security(host)
    with pytest.raises(RuntimeError, match="refusing non-loopback bind without"):
        server.validate_bind_security("0.0.0.0")
    monkeypatch.setenv(server.CONSOLE_TOKEN_ENV, "console-secret-0123456789")
    with pytest.raises(RuntimeError, match="refusing non-loopback bind; set"):
        server.validate_bind_security("0.0.0.0")
    monkeypatch.setenv(server.ALLOW_NONLOOPBACK_ENV, "1")
    server.validate_bind_security("0.0.0.0")
    monkeypatch.setenv(server.CONSOLE_TOKEN_ENV, "short")
    with pytest.raises(RuntimeError, match="invalid FIREBREAK_CONSOLE_TOKEN"):
        server.validate_bind_security("0.0.0.0")
    monkeypatch.delenv(server.CONSOLE_TOKEN_ENV, raising=False)
    monkeypatch.delenv(server.ALLOW_NONLOOPBACK_ENV, raising=False)

    monkeypatch.setattr(server, "RATE_LIMIT_REQUESTS", 2)
    monkeypatch.setattr(server, "RATE_LIMIT_WINDOW_S", 60.0)
    server.reset_rate_limiter()
    client = TestClient(server.app)
    try:
        assert client.get("/api/state").status_code == 200
        assert client.get("/api/state").status_code == 200
        limited = client.get("/api/state")
        assert limited.status_code == 429 and int(limited.headers["retry-after"]) >= 1
        server.reset_rate_limiter()
        monkeypatch.setattr(server, "MAX_API_BODY_BYTES", 32)
        too_big = client.post("/api/autopilot", json={"on": False, "padding": "x" * 128})
        assert too_big.status_code == 413
    finally:
        server.reset_rate_limiter()
