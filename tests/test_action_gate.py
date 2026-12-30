"""Local verification of the GitHub Action entry point (no Docker, no network)."""
import json
import os
import subprocess
import sys

from firebreak.runtime import ROOT
from tests.test_patch_gate import MATH_GOOD, PRICING_GOOD, TESTS, _make_repo, _patch_for


def _spec(tmp_path, *, reject=False):
    repo = tmp_path / "repo"
    _make_repo(repo)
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
