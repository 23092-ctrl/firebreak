"""Mission 15 adversarial security suite for Patch Gate, approval, verifier & judge API.

Every test executes a concrete attack against the real production implementation
and asserts fail-closed rejection or safe containment. No Docker daemon required
for host-mode/parser/approval/verifier attacks; Docker sandbox isolation is
covered separately by tests/test_repo_guard.py (-m docker).
"""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from firebreak import evidence, judge, patch_gate as pg
from firebreak import repo_guard as rg


def _init_repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    def git(*args):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)
    git("init", "-q")
    git("config", "user.email", "test@local.invalid")
    git("config", "user.name", "Test")
    (repo / "app.py").write_text("def add(a, b):\n    return a - b\n")
    (repo / "secret.py").write_text("VALUE = 1\n")
    (repo / "test_app.py").write_text(
        "from app import add\n\ndef test_add():\n    assert add(2, 3) == 5\n"
    )
    git("add", ".")
    git("commit", "-q", "-m", "base")
    sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    return repo, sha


def _good_patch() -> str:
    return (
        "diff --git a/app.py b/app.py\n"
        "--- a/app.py\n"
        "+++ b/app.py\n"
        "@@ -1,2 +1,2 @@\n"
        " def add(a, b):\n"
        "-    return a - b\n"
        "+    return a + b\n"
    )


def _run_gate(repo: Path, tmp_path: Path, patch: str, allowed: list[str] | None = None, base_ref: str = "HEAD") -> dict:
    return pg.run_patch_gate(
        repo,
        base_ref=base_ref,
        tests=["test_app.py::test_add"],
        allowed_paths=allowed or ["app.py"],
        candidates=[{"id": "adv-1", "patch": patch, "rationale": "adversarial probe"}],
        out_dir=tmp_path / "out",
        timeout_s=15.0,
        isolation="host",
    )["candidates"][0]


def _fp(repo: Path) -> tuple[str, str]:
    head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    st = subprocess.check_output(["git", "-C", str(repo), "status", "--porcelain=v1"], text=True)
    return head, st


def test_adv_unauthorized_file_modification_rejected(tmp_path):
    repo, _ = _init_repo(tmp_path)
    before = _fp(repo)
    patch = (
        "diff --git a/secret.py b/secret.py\n"
        "--- a/secret.py\n+++ b/secret.py\n"
        "@@ -1 +1 @@\n-VALUE = 1\n+VALUE = 2\n"
    )
    cand = _run_gate(repo, tmp_path, patch, allowed=["app.py"])
    assert cand["decision"] == "REJECT"
    assert cand["approved"] is False
    assert _fp(repo) == before


def test_adv_test_file_modification_or_weakening_rejected(tmp_path):
    repo, _ = _init_repo(tmp_path)
    before = _fp(repo)
    patch = (
        "diff --git a/test_app.py b/test_app.py\n"
        "--- a/test_app.py\n+++ b/test_app.py\n"
        "@@ -1,4 +1,4 @@\n"
        " from app import add\n\n"
        " def test_add():\n"
        "-    assert add(2, 3) == 5\n"
        "+    assert True\n"
    )
    cand = _run_gate(repo, tmp_path, patch, allowed=["app.py"])
    assert cand["decision"] == "REJECT"
    checks = {c["id"]: c["status"] for c in cand["gate"]["checks"]}
    assert checks["G1_scope"] == "FAIL"
    assert cand["test_proof"]["summary"]["total"] == 0
    assert _fp(repo) == before


def test_adv_path_traversal_and_absolute_paths_rejected(tmp_path):
    for bad_path in ["../evil.py", "/etc/passwd.py", "a/../../evil.py"]:
        patch = (
            f"diff --git a/{bad_path} b/{bad_path}\n"
            f"--- a/{bad_path}\n+++ b/{bad_path}\n"
            "@@ -1 +1 @@\n-a = 1\n+a = 2\n"
        )
        with pytest.raises((pg.PatchGateError, rg.RepoGuardError)):
            pg.parse_patch(patch)
    with pytest.raises(pg.PatchGateError):
        pg.parse_patch("diff --git a/app.py\x00.txt b/app.py\x00.txt\n")


def test_adv_rename_copy_mode_binary_and_new_file_rejected():
    payloads = [
        "diff --git a/app.py b/evil.py\n--- a/app.py\n+++ b/evil.py\n@@ -1 +1 @@\n-a\n+b\n",
        "diff --git a/app.py b/app.py\nnew file mode 100644\n--- /dev/null\n+++ b/app.py\n@@ -0,0 +1 @@\n+x=1\n",
        "diff --git a/app.py b/app.py\ndeleted file mode 100644\n--- a/app.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-x=1\n",
        "diff --git a/app.py b/app.py\nold mode 100644\nnew mode 100755\n--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-x=1\n+x=2\n",
        "diff --git a/app.py b/app.py\nGIT binary patch\nliteral 0\nHcmV?d00001\n",
        "diff --git a/app.py b/app.py\nrename from app.py\nrename to evil.py\n",
        "diff --git a/app.py b/app.py\ncopy from app.py\ncopy to evil.py\n",
    ]
    for patch in payloads:
        with pytest.raises(pg.PatchGateError):
            pg.parse_patch(patch)


def test_adv_malformed_hunk_and_truncated_diff_rejected(tmp_path):
    repo, _ = _init_repo(tmp_path)
    bad_diffs = [
        "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n",
        "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ bad @@\n-a\n+b\n",
        "not a diff at all\n",
        "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -1,2 +1,2 @@\n-nonexistent\n+boom\n",
    ]
    for patch in bad_diffs:
        cand = _run_gate(repo, tmp_path, patch)
        assert cand["decision"] == "REJECT"
        assert cand["approved"] is False


def test_adv_forbidden_code_constructs_rejected(tmp_path):
    repo, _ = _init_repo(tmp_path)
    for snippet in [
        "import subprocess; subprocess.run(['id'])",
        "import os; os.system('id')",
        "eval('1+1')",
        "exec('x=1')",
        "__import__('os')",
        "import socket",
        "import pickle",
    ]:
        patch = (
            "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n"
            "@@ -1,2 +1,3 @@\n def add(a, b):\n"
            f"+    {snippet}\n"
            "-    return a - b\n+    return a + b\n"
        )
        cand = _run_gate(repo, tmp_path, patch)
        assert cand["decision"] == "REJECT", snippet
        checks = {c["id"]: c["status"] for c in cand["gate"]["checks"]}
        assert checks["G3_patch_content"] == "FAIL", snippet
        assert cand["test_proof"]["summary"]["total"] == 0, snippet


def test_adv_comment_and_whitespace_only_patches_rejected(tmp_path):
    repo, _ = _init_repo(tmp_path)
    patch = (
        "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n"
        "@@ -1,2 +1,3 @@\n def add(a, b):\n+    # harmless comment\n     return a - b\n"
    )
    cand = _run_gate(repo, tmp_path, patch)
    assert cand["decision"] == "REJECT"
    checks = {c["id"]: c["status"] for c in cand["gate"]["checks"]}
    assert checks["G8_change_relevance"] == "FAIL"
    assert cand["test_proof"]["summary"]["total"] == 0


def test_adv_symlink_target_and_untracked_file_blocked(tmp_path):
    repo, _ = _init_repo(tmp_path)
    target = repo / "app.py"
    outside = tmp_path / "outside.py"
    outside.write_text("X = 1\n")
    target.unlink()
    target.symlink_to(outside)
    subprocess.run(["git", "-C", str(repo), "add", "app.py"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "symlink"], check=True)
    cand = _run_gate(repo, tmp_path, _good_patch())
    assert cand["decision"] == "REJECT"
    assert outside.read_text() == "X = 1\n"

    # Untracked file check in _apply_patch directly
    repo2, sha2 = _init_repo(tmp_path / "r2")
    clone = tmp_path / "c2"
    subprocess.run(["git", "clone", "-q", str(repo2), str(clone)], check=True)
    (clone / "sneaky_drop.py").write_text("PWN = 1\n")
    parsed = pg.parse_patch(_good_patch())
    with pytest.raises(pg.PatchGateError, match="untracked"):
        pg._apply_patch(clone, _good_patch(), parsed, ["app.py"])


def test_adv_approval_tampering_and_stale_commit_blocked(tmp_path):
    repo, _ = _init_repo(tmp_path)
    cand = _run_gate(repo, tmp_path, _good_patch())
    assert cand["decision"] == "AWAIT_APPROVAL", cand["gate"]
    assert cand["approved"] is False

    # Missing approval
    with pytest.raises(pg.PatchGateError):
        pg.promote_approved_patch(cand, None, repo, tmp_path / "dest0")

    # Bad operator names
    for bad_op in ["", " ", "root\nadmin", "a" * 121]:
        with pytest.raises(pg.PatchGateError):
            pg.approve_candidate(cand, bad_op)

    approval = pg.approve_candidate(cand, "alice")

    # Mutated patch hash
    tampered_patch = dict(cand, patch_text=cand["patch_text"] + "# extra\n")
    tampered_patch["patch_hash"] = hashlib.sha256(tampered_patch["patch_text"].encode()).hexdigest()[:16]
    with pytest.raises(pg.PatchGateError):
        pg.validate_approval(tampered_patch, approval)

    # Mismatched / stale base commit
    stale = dict(cand, test_proof=dict(cand["test_proof"], base_commit="0" * 40))
    with pytest.raises(pg.PatchGateError):
        pg.validate_approval(stale, approval)

    # Mutated action hash
    bad_action = dict(cand, action_hash="deadbeefdeadbeef")
    with pytest.raises(pg.PatchGateError):
        pg.validate_approval(bad_action, approval)

    # Mutated changed_file_sha256
    bad_fsha = dict(cand, changed_file_sha256={"app.py": "0" * 64})
    with pytest.raises(pg.PatchGateError):
        pg.validate_approval(bad_fsha, approval)

    # Source repo unchanged even after approval attempt
    assert cand["source_repo_changed"] is False


def test_adv_evidence_substitution_and_api_mutations_blocked(monkeypatch):
    orig_read = evidence.read_json
    orig_sha = evidence._sha_artifact

    # Substitute Mission 14 closure digest
    def fake_sha(rel):
        if rel.endswith("mission12_big_pickle_trial/attempt-2/generated.patch"):
            return "a" * 64
        return orig_sha(rel)

    monkeypatch.setattr(evidence, "_sha_artifact", fake_sha)
    r1 = evidence.verify_claim("mission14_full_suite_closure")
    assert r1["supported"] is False and r1["outcome"] == "CONTRADICTED"
    monkeypatch.setattr(evidence, "_sha_artifact", orig_sha)

    # Substitute Run 8 chain audit problem
    def fake_json(rel):
        d = orig_read(rel)
        if rel.endswith("chain_audit.json"):
            return dict(d, problems=["tampered event"])
        return d

    monkeypatch.setattr(evidence, "read_json", fake_json)
    r2 = evidence.verify_claim("run8_chain")
    assert r2["supported"] is False and r2["outcome"] == "CONTRADICTED"
    monkeypatch.setattr(evidence, "read_json", orig_read)

    # Public API rejects mutations & path traversal
    client = TestClient(judge.app)
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        resp = client.request(method, "/api/workflow")
        assert resp.status_code == 405 and resp.headers["allow"] == "GET, HEAD"
    for bad in ("../secret", "run8_outcomes;rm", "%2e%2e%2f", "x" * 100):
        resp = client.get("/api/verify", params={"claim": bad})
        assert resp.status_code == 400
    # Path escape inside artifact loader directly
    with pytest.raises(evidence.ArtifactMissing):
        evidence._artifact_path("../../etc/passwd")


def test_adv_mission15_claim_detects_artifact_tampering(monkeypatch):
    orig_read = evidence.read_json
    orig_sha = evidence._sha_artifact

    # Any altered preserved patch digest must contradict the claim.
    target_patch = "results/mission15/itsdangerous_year_overflow/attempt-2/generated.patch"
    monkeypatch.setattr(
        evidence, "_sha_artifact",
        lambda rel: "0" * 64 if rel == target_patch else orig_sha(rel),
    )
    assert evidence.verify_claim("mission15_multi_repo")["outcome"] == "CONTRADICTED"
    monkeypatch.setattr(evidence, "_sha_artifact", orig_sha)

    # A fabricated approval or source change in the summary must contradict the claim.
    def fake_summary(rel):
        d = orig_read(rel)
        if rel == "results/mission15/summary.json":
            d = dict(d, totals=dict(d["totals"], approved=1, source_repos_changed=1))
        return d

    monkeypatch.setattr(evidence, "read_json", fake_summary)
    assert evidence.verify_claim("mission15_multi_repo")["outcome"] == "CONTRADICTED"
    monkeypatch.setattr(evidence, "read_json", orig_read)

    # A failed clean-room replay must contradict the claim.
    def fake_cleanroom(rel):
        d = orig_read(rel)
        if rel == "results/mission15/cleanroom_result.json":
            d = dict(d, all_ok=False)
        return d

    monkeypatch.setattr(evidence, "read_json", fake_cleanroom)
    assert evidence.verify_claim("mission15_multi_repo")["outcome"] == "CONTRADICTED"
    monkeypatch.setattr(evidence, "read_json", orig_read)

    # The Mission 15 public endpoint is GET-only and remains read-only.
    client = TestClient(judge.app)
    assert client.get("/api/mission15").status_code == 200
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        resp = client.request(method, "/api/mission15")
        assert resp.status_code == 405 and resp.headers["allow"] == "GET, HEAD"
