"""Local verification of the GitHub Action entry point (no Docker, no network)."""
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys

from pathlib import Path

import pytest

from firebreak import patch_gate as pg
from firebreak import repo_guard as rg
from firebreak.runtime import ROOT
from firebreak.store import Store, verify_chain
from tests.test_patch_gate import MATH_GOOD, PRICING_BUGGY, PRICING_GOOD, TESTS, _make_repo, _patch_for


def _spec(tmp_path, *, reject=False, candidates=None):
    repo = tmp_path / "repo"
    _make_repo(repo)
    if candidates is None:
        good = _patch_for(repo, {"math_utils.py": MATH_GOOD, "pricing.py": PRICING_GOOD})
        partial = _patch_for(repo, {"math_utils.py": MATH_GOOD})
        candidates = [{"id": "good", "patch": good, "source": "scripted fixture"}]
        if reject:
            candidates.append({"id": "partial", "patch": partial, "source": "scripted fixture"})
    spec = dict(repo=str(repo), base_ref="HEAD", tests=TESTS,
                allowed_paths=["math_utils.py", "pricing.py"], candidates=candidates,
                repo_label="action fixture")
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))
    return path, repo


def _run(tmp_path, spec_path):
    out = tmp_path / "github-output.txt"
    summary = tmp_path / "github-summary.md"
    env = dict(os.environ, PYTHONPATH=str(ROOT), GITHUB_OUTPUT=str(out), GITHUB_STEP_SUMMARY=str(summary))
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "action_gate.py"),
                        "--spec", str(spec_path), "--out-dir", str(tmp_path / "gate"),
                        "--isolation", "host"], capture_output=True, text=True, env=env)
    return p, out.read_text(), summary.read_text()


def test_action_entrypoint_passes_verified_candidate_without_approving(tmp_path):
    spec, repo = _spec(tmp_path)
    before = {p.name: p.read_bytes() for p in repo.iterdir() if p.is_file()}
    p, outputs, summary = _run(tmp_path, spec)
    assert p.returncode == 0, p.stderr
    payload = json.loads(p.stdout)
    assert payload["passed"] is True and payload["decisions"] == ["AWAIT_APPROVAL"]
    assert payload["note"] == "AWAIT_APPROVAL is not approval, promotion or merge."
    assert "passed=true" in outputs and "decisions=AWAIT_APPROVAL" in outputs
    assert "AWAIT_APPROVAL" in summary and "not approved or merged" in summary
    assert {f.name: f.read_bytes() for f in repo.iterdir() if f.is_file()} == before


def test_action_entrypoint_fails_on_a_rejected_candidate(tmp_path):
    spec, _ = _spec(tmp_path, reject=True)
    p, outputs, summary = _run(tmp_path, spec)
    assert p.returncode == 1
    payload = json.loads(p.stdout)
    assert payload["passed"] is False and payload["decisions"] == ["AWAIT_APPROVAL", "REJECT"]
    assert "passed=false" in outputs
    assert "Result: failed" in summary


def test_action_preserves_evidence_and_hash_chain_for_valid_patch(tmp_path):
    spec, repo = _spec(tmp_path)
    p, outputs, summary = _run(tmp_path, spec)
    assert p.returncode == 0
    payload = json.loads(p.stdout)
    assert payload["source_repo_unchanged"] is True
    assert payload["base_commit"] and len(payload["base_commit"]) == 40
    cand = payload["candidates"][0]
    assert cand["decision"] == "AWAIT_APPROVAL"
    assert cand["chain_ok"] is True
    assert len(cand["patch_hash"]) == 16
    artifact_path = Path(payload["artifact"])
    if not artifact_path.is_absolute():
        artifact_path = ROOT / artifact_path
    assert artifact_path.is_file()
    art = json.loads(artifact_path.read_text())
    db_path = Path(art["candidates"][0]["incident_db"])
    if not db_path.is_absolute():
        db_path = ROOT / db_path
    assert db_path.is_file()
    inc_id = art["candidates"][0]["incident"]
    store = Store(str(db_path))
    chain = verify_chain(store.events(inc_id), inc_id)
    assert chain["ok"] is True and chain["head"] == art["candidates"][0]["hash_chain"]["head"]


def test_action_rejects_modified_patch_and_invalidates_approval(tmp_path):
    repo = tmp_path / "repo"
    _make_repo(repo)
    good = _patch_for(repo, {"math_utils.py": MATH_GOOD, "pricing.py": PRICING_GOOD})
    # Modified patch injects a forbidden construct or comment-only change
    modified_forbidden = good + "\n# extra\n"
    spec_path = tmp_path / "spec_mod.json"
    spec_path.write_text(json.dumps(dict(
        repo=str(repo), base_ref="HEAD", tests=TESTS,
        allowed_paths=["math_utils.py", "pricing.py"],
        candidates=[{"id": "modified", "patch": _patch_for(repo, {"pricing.py": PRICING_BUGGY + "\n# no-op comment\n"})}],
        repo_label="modified patch fixture",
    )))
    p, outputs, summary = _run(tmp_path, spec_path)
    assert p.returncode == 1
    payload = json.loads(p.stdout)
    assert payload["passed"] is False and payload["decisions"] == ["REJECT"]
    assert "passed=false" in outputs and "Result: failed" in summary

    # Also verify a valid gated result cannot be approved if patch text is later modified
    spec_ok, _ = _spec(tmp_path / "valid")
    p_ok, _, _ = _run(tmp_path / "valid", spec_ok)
    assert p_ok.returncode == 0
    art = json.loads((tmp_path / "valid" / "gate" / "latest.json").read_text())
    cand = art["candidates"][0]
    approval = pg.approve_candidate(cand, "ci-reviewer")
    tampered = dict(cand, patch_text=modified_forbidden)
    with pytest.raises(pg.PatchGateError):
        pg.validate_approval(tampered, approval)


def test_action_rejects_stale_base_revision_when_head_moves(tmp_path):
    # Case 1: repo HEAD advances with conflicting context so old patch no longer applies cleanly
    repo1 = tmp_path / "repo_conflict"
    _make_repo(repo1)
    old_patch = _patch_for(repo1, {"math_utils.py": MATH_GOOD, "pricing.py": PRICING_GOOD})
    (repo1 / "pricing.py").write_text(PRICING_BUGGY.replace("subtotal = quantity * unit_price", "total_base = quantity * unit_price\n    subtotal = total_base"))
    rg._git(repo1, "add", "pricing.py")
    rg._git(repo1, "commit", "-qm", "advance head conflict", env=rg._git_commit_env("2026-12-23T00:00:00Z"))
    spec1 = tmp_path / "spec_conflict.json"
    spec1.write_text(json.dumps(dict(
        repo=str(repo1), base_ref="HEAD", tests=TESTS,
        allowed_paths=["math_utils.py", "pricing.py"],
        candidates=[{"id": "stale-conflict", "patch": old_patch}],
        repo_label="stale conflict fixture",
    )))
    p1, outputs1, _ = _run(tmp_path / "out1", spec1)
    assert p1.returncode == 1
    payload1 = json.loads(p1.stdout)
    assert payload1["passed"] is False and payload1["decisions"] == ["REJECT"]
    assert "passed=false" in outputs1

    # Case 2: repo HEAD already fixed the bug so baseline passes -> gate refuses stale run
    repo2 = tmp_path / "repo_fixed"
    _make_repo(repo2)
    stale_patch = _patch_for(repo2, {"math_utils.py": MATH_GOOD, "pricing.py": PRICING_GOOD})
    (repo2 / "math_utils.py").write_text(MATH_GOOD)
    (repo2 / "pricing.py").write_text(PRICING_GOOD)
    rg._git(repo2, "add", "math_utils.py", "pricing.py")
    rg._git(repo2, "commit", "-qm", "already fixed upstream", env=rg._git_commit_env("2026-12-23T01:00:00Z"))
    spec2 = tmp_path / "spec_fixed.json"
    spec2.write_text(json.dumps(dict(
        repo=str(repo2), base_ref="HEAD", tests=TESTS,
        allowed_paths=["math_utils.py", "pricing.py"],
        candidates=[{"id": "stale-fixed", "patch": stale_patch}],
        repo_label="stale fixed fixture",
    )))
    p2, outputs2, summary2 = _run(tmp_path / "out2", spec2)
    assert p2.returncode == 1
    payload2 = json.loads(p2.stdout)
    assert payload2["passed"] is False
    assert "already pass" in payload2["error"]
    assert "passed=false" in outputs2 and "Result: failed" in summary2


def test_github_workflows_and_action_least_privilege_permissions():
    checks_yml = (ROOT / ".github" / "workflows" / "firebreak-checks.yml").read_text()
    assert "permissions:\n  contents: read" in checks_yml
    assert "contents: write" not in checks_yml

    action_yml = (ROOT / "action.yml").read_text()
    assert "default: docker" in action_yml
    assert "secrets." not in action_yml
    assert 'python "$GITHUB_ACTION_PATH/scripts/action_gate.py"' in action_yml
    assert "certificate:" in action_yml and "certificate_sha256:" in action_yml
    assert "bundle:" in action_yml and "bundle_sha256:" in action_yml
    assert "gate_result.json" not in checks_yml
    assert "steps.gate.outputs.artifact" in checks_yml
    assert "steps.gate.outputs.certificate" in checks_yml
    assert "steps.gate.outputs.bundle" in checks_yml
    assert "scripts/verify_gate.py" in checks_yml
    assert "replay_checked" in checks_yml
    assert "freezegun==1.5.5" in checks_yml


def test_ci_action_fixture_runs_through_action_gate(tmp_path, monkeypatch):
    # Mirror the CI workflow: the fixture root and spec path are relative, while
    # the repo path inside the spec must resolve correctly for the gate.
    monkeypatch.chdir(tmp_path)
    fixture = Path("fixture")
    build = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "action_fixture.py"), "--root", str(fixture)],
        cwd=tmp_path, capture_output=True, text=True, check=True,
    )
    spec_path = Path(build.stdout.strip())
    assert spec_path.is_absolute() and spec_path.is_file()
    spec = json.loads((tmp_path / "fixture" / "spec.json").read_text())
    assert Path(spec["repo"]).is_absolute()
    fixture_abs = tmp_path / "fixture"
    assert (fixture_abs / "repo" / "test_pricing.py").is_file()
    before = subprocess.run(["git", "-C", str(fixture_abs / "repo"), "status", "--porcelain"],
                            capture_output=True, text=True, check=True).stdout
    out = tmp_path / "github-output.txt"
    summary = tmp_path / "github-summary.md"
    env = dict(os.environ, PYTHONPATH=str(ROOT), GITHUB_OUTPUT=str(out),
               GITHUB_STEP_SUMMARY=str(summary))
    p = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "action_gate.py"),
         "--spec", str(Path("fixture") / "spec.json"), "--out-dir", "gate",
         "--isolation", "host", "--timeout", "20"],
        cwd=tmp_path, capture_output=True, text=True, env=env,
    )
    assert p.returncode == 0, p.stderr + p.stdout
    payload = json.loads(p.stdout)
    assert payload["passed"] is True
    assert payload["decisions"] == ["AWAIT_APPROVAL"]
    assert payload["source_repo_unchanged"] is True
    assert "passed=true" in out.read_text()
    assert "AWAIT_APPROVAL" in summary.read_text()
    assert "not approved or merged" in summary.read_text()
    after = subprocess.run(["git", "-C", str(fixture_abs / "repo"), "status", "--porcelain"],
                           capture_output=True, text=True, check=True).stdout
    assert after == before == ""
    workflow = (ROOT / ".github" / "workflows" / "firebreak-checks.yml").read_text()
    assert "uses: ./" in workflow and "scripts/action_fixture.py" in workflow


def _verify_cert(path):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "verify_gate.py"), str(path)],
        capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=str(ROOT)),
    )


def _copy_certificate_bundle(payload, cert_path, dest):
    dest.mkdir(parents=True, exist_ok=True)
    artifact = Path(payload["artifact"])
    if not artifact.is_absolute():
        artifact = ROOT / artifact
    shutil.copy2(artifact, dest / artifact.name)
    shutil.copy2(cert_path, dest / "gate_certificate.json")
    shutil.copytree(artifact.parent / "incidents", dest / "incidents")
    return artifact, dest / artifact.name, dest / "gate_certificate.json"


def test_action_emits_portable_certificate_that_verifies_offline(tmp_path):
    spec, repo = _spec(tmp_path)
    p, outputs, summary = _run(tmp_path, spec)
    assert p.returncode == 0, p.stderr
    payload = json.loads(p.stdout)
    cert_path = Path(payload["certificate"])
    assert cert_path.is_file() and cert_path.name == "gate_certificate.json"
    cert = json.loads(cert_path.read_text())
    assert cert["schema"] == "firebreak.gate_certificate.v1"
    assert cert["source_repo_unchanged"] is True
    assert cert["errors"] == []
    cand = cert["candidates"][0]
    assert cand["decision"] == "AWAIT_APPROVAL" and cand["approved"] is False
    assert cand["test_summary"] == payload["candidates"][0]["summary"]
    assert cand["test_summary"]["total"] >= 2
    assert cand["test_summary"]["passed"] == cand["test_summary"]["total"]
    assert cand["test_summary"]["failed"] == 0
    assert len(cand["patch_sha256"]) == 64
    assert cand["patch_sha256"].startswith(cand["patch_hash"])
    assert cand["hash_chain"]["ok"] is True and cand["hash_chain"]["events"] == 10
    assert "certificate=" in outputs
    assert payload["certificate_sha256"] == hashlib.sha256(cert_path.read_bytes()).hexdigest()
    assert f"certificate_sha256={payload['certificate_sha256']}" in outputs
    assert "bundle=" in outputs and "bundle_sha256=" in outputs
    assert Path(payload["bundle"]).is_file()
    assert "Gate certificate:" in summary and "Gate bundle:" in summary

    verified = _verify_cert(cert_path)
    assert verified.returncode == 0, verified.stderr + verified.stdout
    result = json.loads(verified.stdout)
    assert result["ok"] is True and result["source_repo_unchanged"] is True
    assert result["candidates"][0]["decision"] == "AWAIT_APPROVAL"
    assert result["candidates"][0]["approved"] is False
    assert result["candidates"][0]["chain_events"] == 10
    assert result["candidates"][0]["chain_head"] == cand["hash_chain"]["head"]


def test_certificate_verifier_rejects_tampered_artifact_and_incident_db(tmp_path):
    spec, _ = _spec(tmp_path)
    p, _, _ = _run(tmp_path, spec)
    assert p.returncode == 0, p.stderr
    payload = json.loads(p.stdout)
    cert_path = Path(payload["certificate"])

    artifact_dir, artifact_copy, cert_copy = _copy_certificate_bundle(
        payload, cert_path, tmp_path / "tampered_artifact"
    )
    tampered = json.loads(artifact_copy.read_text())
    tampered["candidates"][0]["decision"] = "PROMOTE"
    artifact_copy.write_text(json.dumps(tampered))
    result = _verify_cert(cert_copy)
    assert result.returncode == 1
    assert json.loads(result.stdout)["ok"] is False
    assert "artifact digest" in json.loads(result.stdout)["error"]

    artifact_dir, artifact_copy, cert_copy = _copy_certificate_bundle(
        payload, cert_path, tmp_path / "tampered_db"
    )
    cert = json.loads(cert_copy.read_text())
    db_path = artifact_copy.parent / cert["candidates"][0]["incident_db_file"]
    con = sqlite3.connect(db_path)
    con.execute("UPDATE event SET body = replace(body, 'AWAIT_APPROVAL', 'PROMOTE')")
    con.commit()
    con.close()
    result = _verify_cert(cert_copy)
    assert result.returncode == 1
    assert json.loads(result.stdout)["ok"] is False
    assert "incident database digest" in json.loads(result.stdout)["error"]


def test_certificate_verifier_rejects_tampered_certificate_and_reject_without_failed_check(tmp_path):
    spec, _ = _spec(tmp_path)
    p, _, _ = _run(tmp_path, spec)
    assert p.returncode == 0, p.stderr
    payload = json.loads(p.stdout)
    cert_path = Path(payload["certificate"])
    artifact_dir, artifact_copy, cert_copy = _copy_certificate_bundle(
        payload, cert_path, tmp_path / "tampered_cert"
    )
    cert = json.loads(cert_copy.read_text())
    cert["candidates"][0]["decision"] = "REJECT"
    cert_copy.write_text(json.dumps(cert))
    result = _verify_cert(cert_copy)
    assert result.returncode == 1
    assert json.loads(result.stdout)["ok"] is False
