"""Tests for the narrow local Git + pytest candidate-validation integration."""
import json
import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from firebreak import repo_guard as rg
from firebreak.actions import Edit
from firebreak.store import verify_chain


@pytest.mark.docker
def test_demo_runs_real_git_pytest_and_stops_safe_at_approval(tmp_path):
    art = rg.run_demo(tmp_path)

    assert art["mode"] == "demo" and art["scenario"] == "git_pytest_regression"
    assert art["errors"] == []
    assert art["source"]["base_commit"] and len(art["source"]["base_commit"]) == 40
    assert art["source"]["failing_tests_at_base"] == ["test_discount_applied"]
    assert art["source"]["source_repo_unchanged"] is True
    assert art["cleanup"]["temporary_clones_removed"] is True
    assert art["cleanup"]["temporary_demo_repository_removed"] is True
    assert (tmp_path / "latest.json").exists()

    unsafe, safe = art["candidates"]
    assert unsafe["id"] == "unsafe-discount"
    assert unsafe["decision"] == "REJECT" and unsafe["state"] == "ESCALATED"
    assert unsafe["test_proof"]["passed"] is False
    assert unsafe["test_proof"]["summary"] == {"total": 4, "passed": 3, "failed": 1, "skipped": 0}
    assert [c["name"] for c in unsafe["test_proof"]["cases"] if c["status"] == "failed"] == [
        "test_discount_over_100_rejected"
    ]
    checks = {c["id"]: c["status"] for c in unsafe["gate"]["checks"]}
    assert checks["G4_patch_identity"] == "PASS" and checks["G6_allowlisted_tests"] == "FAIL"
    assert unsafe["approved"] is False and unsafe["source_repo_changed"] is False

    assert safe["id"] == "safe-discount"
    assert safe["decision"] == "AWAIT_APPROVAL" and safe["state"] == "AWAITING_APPROVAL"
    assert safe["test_proof"]["passed"] is True
    assert safe["test_proof"]["summary"] == {"total": 4, "passed": 4, "failed": 0, "skipped": 0}
    checks = {c["id"]: c["status"] for c in safe["gate"]["checks"]}
    assert checks["G4_patch_identity"] == "PASS"
    assert checks["G6_allowlisted_tests"] == "PASS"
    assert checks["G7_approval"] == "PENDING"
    assert safe["approval_required"] is True and safe["approved"] is False
    assert safe["source_repo_changed"] is False
    assert safe["test_proof"]["patch_hash"] == safe["patch_hash"]
    assert safe["hash_chain"]["ok"] is True and safe["hash_chain"]["events"] > 0

    # Re-verify each persisted incident chain independently from the artifact summary.
    for c in art["candidates"]:
        from firebreak.store import Store
        st = Store(str((Path(rg.ROOT) / c["incident_db"]).resolve())) if not Path(c["incident_db"]).is_absolute() else Store(c["incident_db"])
        evs = st.events(c["incident"])
        v = verify_chain(evs, c["incident"])
        assert v["ok"] is True and v["head"] == c["hash_chain"]["head"]


def test_gate_rejects_stale_test_proof_bound_to_another_patch():
    structural = [
        dict(id="G1_scope", status="PASS", detail="ok"),
        dict(id="G2_patch_size", status="PASS", detail="ok"),
        dict(id="G3_patch_content", status="PASS", detail="ok"),
    ]
    proof = dict(patch_hash="old-patch-hash", base_commit="abc123", passed=True,
                 summary=dict(total=4, passed=4, failed=0, skipped=0), cases=[])
    gate = rg.evaluate_gate(structural, proof, patch_hash="new-patch-hash", base_commit="abc123")
    assert gate["decision"] == "REJECT"
    checks = {c["id"]: c["status"] for c in gate["checks"]}
    assert checks["G4_patch_identity"] == "FAIL" and checks["G6_allowlisted_tests"] == "PASS"


def test_path_and_allowlist_validation_rejects_injection_and_traversal():
    for bad in ("../pricing.py", "/etc/passwd", "a/../../b.py", "a\\b.py", "./pricing.py", "a//b.py"):
        with pytest.raises(rg.RepoGuardError):
            rg._normalize_rel_path(bad)
    for bad_id in ("--override-ini=foo", "test.py", "/abs/test.py::test_x", "test.txt::test_x"):
        with pytest.raises(rg.RepoGuardError):
            rg._normalize_tests([bad_id])
    assert rg._normalize_tests(["tests/test_x.py::test_y[markupsafe._native]"]) == [
        "tests/test_x.py::test_y[markupsafe._native]"
    ]
    for bad_param in ("tests/test_x.py::test_y[a b]", "tests/test_x.py::test_y[a;b]"):
        with pytest.raises(rg.RepoGuardError):
            rg._normalize_tests([bad_param])
    with pytest.raises(ValidationError):
        rg.RepoCandidate(id="bad/id", file="pricing.py", edits=[Edit(old="a", new="b")])
    with pytest.raises(ValidationError):
        rg.RepoCandidate(id="ok", file="../pricing.py", edits=[Edit(old="a", new="b")])


def test_policy_rejects_forbidden_patch_content_without_running_it():
    c = rg.RepoCandidate(
        id="forbidden", file="pricing.py",
        edits=[Edit(old="return subtotal", new="import subprocess\n    return subprocess.run(['id'])")],
    )
    checks = {x["id"]: x["status"] for x in rg.structural_checks(c, ["pricing.py"])}
    assert checks["G3_patch_content"] == "FAIL"


@pytest.mark.docker
def test_external_spec_candidate_cannot_modify_source_repository(tmp_path):
    repo = tmp_path / "repo"
    rg._demo_repo(repo)
    before = (repo / "pricing.py").read_text()
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps({
        "repo": "repo",
        "base_ref": "HEAD",
        "tests": rg.DEMO_TESTS,
        "allowed_paths": ["pricing.py"],
        "candidates": [rg.demo_candidates()[1].model_dump()],
        "repo_label": "tmp external fixture",
    }))
    spec = rg.load_spec(spec_path)
    assert spec["repo"] == repo.resolve()
    out_dir = tmp_path / "out"
    art = rg.run_against_repo(
        spec["repo"], base_ref=spec["base_ref"], tests=spec["tests"],
        candidates=spec["candidates"], allowed_paths=spec["allowed_paths"],
        out_dir=out_dir, mode="external", repo_label=spec["repo_label"],
    )
    safe = art["candidates"][0]
    assert safe["decision"] == "AWAIT_APPROVAL" and safe["approved"] is False
    assert art["source"]["source_repo_unchanged"] is True
    assert (repo / "pricing.py").read_text() == before
    assert rg._git(repo, "status", "--porcelain").stdout == ""

    other = rg.RepoCandidate(
        id="other-file", file="other.py",
        edits=[Edit(old="x", new="y")],
    )
    with pytest.raises(rg.RepoGuardError):
        rg.run_against_repo(repo, base_ref="HEAD", tests=rg.DEMO_TESTS,
                            candidates=[other], allowed_paths=["pricing.py"], out_dir=out_dir)


def test_git_subprocess_environment_ignores_external_configuration(monkeypatch, tmp_path):
    hostile = tmp_path / "gitconfig"
    hostile.write_text("[diff]\n\tnoprefix = true\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(hostile))
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.hooksPath")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "/tmp/evil-hooks")
    monkeypatch.setenv("FIREBREAK_GITHUB_TOKEN", "ghp_" + "A" * 36)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-secret")
    env = rg._git_env()
    assert env["GIT_CONFIG_GLOBAL"] == os.devnull and env["GIT_CONFIG_SYSTEM"] == os.devnull
    assert env["GIT_CONFIG_NOSYSTEM"] == "1" and env["GIT_TERMINAL_PROMPT"] == "0"
    assert "GIT_CONFIG_COUNT" not in env and "GIT_CONFIG_KEY_0" not in env and "GIT_CONFIG_VALUE_0" not in env
    assert "FIREBREAK_GITHUB_TOKEN" not in env and "OPENAI_API_KEY" not in env
