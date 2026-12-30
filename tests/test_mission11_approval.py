"""Mission 11: approval binding and promotion checks for the Patch Gate."""
import hashlib
from pathlib import Path

import pytest

from firebreak import patch_gate as pg
from firebreak import repo_guard as rg


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "app.py").write_text("x = 1\n")
    rg._git(repo, "init", "-q")
    rg._git(repo, "add", "app.py")
    rg._git(repo, "commit", "-q", "-m", "base", env=rg._git_commit_env("2026-12-26T00:00:00Z"))
    return repo, rg._resolve_base(repo, "HEAD")


def _result(base_commit: str) -> dict:
    patch = (
        "diff --git a/app.py b/app.py\n"
        "--- a/app.py\n"
        "+++ b/app.py\n"
        "@@ -1 +1 @@\n"
        "-x = 1\n"
        "+x = 2\n"
    )
    return dict(
        id="ai-attempt-1", decision="AWAIT_APPROVAL", state="AWAITING_APPROVAL",
        source_repo_changed=False, patch_text=patch, patch_hash=_sha(patch)[:16],
        changed_files=["app.py"], changed_file_sha256={"app.py": _sha("x = 2\n")},
        action_hash="a" * 16, test_proof=dict(base_commit=base_commit, passed=True),
    )


def test_approval_binds_and_promotes_only_to_fresh_clone(tmp_path):
    repo, base = _repo(tmp_path)
    result = _result(base)
    approval = pg.approve_candidate(result, "human-operator")
    assert approval["patch_sha256"] == _sha(result["patch_text"])
    dest = tmp_path / "promotion-clone"
    promotion = pg.promote_approved_patch(result, approval, repo, dest)
    assert promotion["promoted"] is True
    assert (dest / "app.py").read_text() == "x = 2\n"
    assert (repo / "app.py").read_text() == "x = 1\n"
    assert promotion["source_repo_changed"] is False


def test_missing_or_mismatched_approval_blocks_promotion(tmp_path):
    repo, base = _repo(tmp_path)
    result = _result(base)
    with pytest.raises(pg.PatchGateError, match="approval"):
        pg.validate_approval(result, None)
    with pytest.raises(pg.PatchGateError, match="approval"):
        pg.promote_approved_patch(result, None, repo, tmp_path / "dest")
    assert not (tmp_path / "dest").exists()


def test_approval_invalidated_when_patch_or_base_changes(tmp_path):
    repo, base = _repo(tmp_path)
    result = _result(base)
    approval = pg.approve_candidate(result, "human-operator")
    changed = dict(result, patch_text=result["patch_text"] + " ")
    with pytest.raises(pg.PatchGateError, match="patch hash|bound"):
        pg.validate_approval(changed, approval)
    other_base = dict(result, test_proof=dict(result["test_proof"], base_commit="b" * 40))
    with pytest.raises(pg.PatchGateError, match="base_commit"):
        pg.validate_approval(other_base, approval)
    dest = tmp_path / "dest"
    with pytest.raises(pg.PatchGateError, match="bound|patch hash"):
        pg.promote_approved_patch(changed, approval, repo, dest)
    assert not dest.exists()


def test_rejection_path_and_operator_required(tmp_path):
    repo, base = _repo(tmp_path)
    result = _result(base)
    rejected = pg.reject_candidate(result, "human-operator", "fails broader tests")
    assert rejected["approved"] is False
    assert rejected["reason"] == "fails broader tests"
    with pytest.raises(pg.PatchGateError, match="operator"):
        pg.approve_candidate(result, " ")
    with pytest.raises(pg.PatchGateError, match="reason"):
        pg.reject_candidate(result, "human-operator", "")
    with pytest.raises(pg.PatchGateError, match="AWAIT_APPROVAL"):
        pg.approve_candidate(dict(result, decision="REJECT", state="ESCALATED"), "human-operator")


def test_approve_and_validate_reject_failed_tests_or_spoofed_gate(tmp_path):
    _, base = _repo(tmp_path)
    result = _result(base)
    with pytest.raises(pg.PatchGateError, match="passing test proof"):
        pg.approve_candidate(dict(result, test_proof=dict(base_commit=base, passed=False)), "human-operator")
    with pytest.raises(pg.PatchGateError, match="already marked approved"):
        pg.approve_candidate(dict(result, approved=True), "human-operator")
    with pytest.raises(pg.PatchGateError, match="gate record"):
        pg.approve_candidate(dict(result, gate=dict(decision="REJECT")), "human-operator")
    with pytest.raises(pg.PatchGateError, match="hash chain"):
        pg.approve_candidate(dict(result, hash_chain=dict(ok=False)), "human-operator")
    approval = pg.approve_candidate(result, "human-operator")
    with pytest.raises(pg.PatchGateError, match="gate record"):
        pg.validate_approval(dict(result, gate=dict(decision="REJECT")), approval)
