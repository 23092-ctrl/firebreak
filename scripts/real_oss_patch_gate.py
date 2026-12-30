#!/usr/bin/env python3
"""Real-OSS regression demo for Firebreak's multi-file Patch Gate.

Uses pypa/packaging's actual two-file bug fix (commit f91ea793, PR #1554) as a
non-model, upstream source candidate. The test oracle is the upstream regression
tests overlaid onto the parent commit; candidate source fixes are then applied by
the normal Patch Gate. This is external-candidate validation, not a claim that a
model produced the fix or that a third party audited the result.

Usage:
  .venv/bin/python scripts/real_oss_patch_gate.py --repo /tmp/firebreak-m9-oss/packaging
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from firebreak import patch_gate as pg
from firebreak import repo_guard as rg
from firebreak.runtime import ROOT

FIX_COMMIT = "f91ea793"
ALLOWED = ["src/packaging/markers.py", "src/packaging/requirements.py"]
TEST_FILES = ["tests/test_markers.py", "tests/test_requirements.py"]
TEST_NODES = [
    "tests/test_markers.py::TestMarker::test_invalid_marker_defers_argument_formatting",
    "tests/test_requirements.py::TestRequirementParsing::test_error_subclass_can_initialize_context",
]
ORACLE_DATE = "2026-12-26T00:00:00Z"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def build_oracle(work: Path, repo: Path, parent: str, fix: str) -> dict:
    rg._clone_at(repo, parent, work)
    overlay_texts = {}
    for rel in TEST_FILES:
        text = rg._git(repo, "show", f"{fix}:{rel}").stdout
        (work / rel).write_text(text)
        overlay_texts[rel] = text
    rg._git(work, "add", *TEST_FILES)
    rg._git(work, "-c", "commit.gpgsign=false", "commit", "-q", "-m",
            f"Test oracle only: regression tests from upstream fix {fix}",
            env=rg._git_commit_env(ORACLE_DATE))
    oracle = rg._resolve_base(work, "HEAD")
    overlay = rg._git(work, "diff", "--no-ext-diff", "--no-color", parent, oracle,
                      "--", *TEST_FILES).stdout
    source_diff = rg._git(repo, "diff", "--no-ext-diff", "--no-color", parent, fix,
                          "--", *ALLOWED).stdout
    partial_diff = rg._git(repo, "diff", "--no-ext-diff", "--no-color", parent, fix,
                           "--", ALLOWED[0]).stdout
    return dict(oracle_commit=oracle, overlay_patch=overlay, source_diff=source_diff,
                partial_diff=partial_diff, overlay_texts=overlay_texts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="/tmp/firebreak-m9-oss/packaging")
    ap.add_argument("--fix", default=FIX_COMMIT)
    ap.add_argument("--out-dir", default=str(ROOT / "results" / "real_oss_patch_gate"))
    ap.add_argument("--timeout", type=float, default=30.0)
    a = ap.parse_args(argv)
    repo = rg._resolve_repo(a.repo)
    parent = rg._resolve_base(repo, a.fix + "^")
    fix = rg._resolve_base(repo, a.fix)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="firebreak-real-oss-") as td:
        work = Path(td) / "packaging-oracle"
        info = build_oracle(work, repo, parent, fix)
        oracle = info["oracle_commit"]
        (out / "test_oracle.patch").write_text(info["overlay_patch"])
        (out / "upstream_source_fix.patch").write_text(info["source_diff"])
        artifact = pg.run_patch_gate(
            work, base_ref=oracle, tests=TEST_NODES,
            allowed_paths=ALLOWED, pythonpath="src",
            candidates=[
                dict(id="upstream-complete",
                     patch=info["source_diff"],
                     rationale="Actual upstream two-file source fix without the test-file changes.",
                     source=f"pypa/packaging upstream fix {fix}; not model output"),
                dict(id="upstream-partial",
                     patch=info["partial_diff"],
                     rationale="Partial upstream fix: markers.py only, omitting requirements.py.",
                     source=f"one-file subset of pypa/packaging fix {fix}; not model output"),
            ],
            out_dir=out, timeout_s=a.timeout, repo_label="pypa/packaging regression at f91ea793",
            isolation="docker",
        )
    artifact["provenance"] = dict(
        repository="https://github.com/pypa/packaging",
        license="BSD-2-Clause AND Apache-2.0",
        upstream_parent_commit=parent,
        upstream_fix_commit=fix,
        upstream_fix_pr="https://github.com/pypa/packaging/pull/1554",
        fix_title="fix: defer formatting parse exception messages",
        oracle_commit=oracle,
        oracle_description="Parent commit plus only the regression test files from the fix commit.",
        oracle_overlay_patch_sha256=_sha(info["overlay_patch"]),
        upstream_source_fix_patch_sha256=_sha(info["source_diff"]),
        upstream_source_fix_patch=info["source_diff"],
        oracle_overlay_patch=info["overlay_patch"],
        candidate_origin="upstream human-authored fix; not generated by an AI model",
        independent_validation=False,
    )
    artifact["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    artifact["script_runtime_s"] = round(time.time() - started, 2)
    path = Path(rg.ROOT) / artifact["artifact"] if not Path(artifact["artifact"]).is_absolute() else Path(artifact["artifact"])
    path.write_text(json.dumps(artifact, indent=2, default=str))
    (out / "latest.json").write_text(json.dumps(artifact, indent=2, default=str))
    summary = dict(
        ok=not artifact["errors"], artifact=str(path),
        base_commit=artifact["source"]["base_commit"],
        oracle_commit=oracle, upstream_fix_commit=fix,
        failing_tests_at_base=artifact["source"]["failing_tests_at_base"],
        candidates=[dict(id=c["id"], decision=c["decision"], state=c["state"],
                         changed_files=c["changed_files"], patch_hash=c["patch_hash"],
                         tests=c["test_proof"]["summary"], chain_ok=c["hash_chain"]["ok"])
                    for c in artifact["candidates"]],
        source_repo_unchanged=artifact["source"]["source_repo_unchanged"],
        runtime_s=artifact["script_runtime_s"],
    )
    print(json.dumps(summary, indent=2))
    return 0 if not artifact["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
