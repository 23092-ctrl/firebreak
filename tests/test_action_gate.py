"""Local verification of the GitHub Action entry point (no Docker, no network)."""
import json
import os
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
