#!/usr/bin/env python3
"""Build the deterministic fixture repo + spec used to exercise action.yml in CI.

Creates a small temporary Git repository with a failing pricing test and a
candidate unified diff that fixes it. The Patch Gate must hold the candidate at
AWAIT_APPROVAL without modifying the fixture repository.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

MATH_BUGGY = '''def discounted(subtotal: float, discount_pct: float) -> float:
    return subtotal - (subtotal * discount_pct)
'''

MATH_GOOD = '''def discounted(subtotal: float, discount_pct: float) -> float:
    return subtotal - (subtotal * discount_pct / 100)
'''

TEST_FILE = '''import pytest

from pricing import line_total


def test_no_discount():
    assert line_total(2, 10) == 20


def test_discount_applied():
    assert line_total(2, 10, 10) == pytest.approx(18)
'''

TESTS = [
    "test_pricing.py::test_no_discount",
    "test_pricing.py::test_discount_applied",
]


def _git(repo: Path, *args: str) -> str:
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": str(repo.parent),
           "GIT_AUTHOR_NAME": "Firebreak CI", "GIT_AUTHOR_EMAIL": "ci@firebreak.invalid",
           "GIT_COMMITTER_NAME": "Firebreak CI", "GIT_COMMITTER_EMAIL": "ci@firebreak.invalid",
           "GIT_AUTHOR_DATE": "2026-12-22T12:00:00Z", "GIT_COMMITTER_DATE": "2026-12-22T12:00:00Z"}
    return subprocess.run(["git", *args], cwd=repo, env=env, check=True,
                          capture_output=True, text=True).stdout


def build_fixture(root: Path) -> Path:
    root = root.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "math_utils.py").write_text(MATH_BUGGY, encoding="utf-8")
    (repo / "pricing.py").write_text("from math_utils import discounted\n\n\n"
                                     "def line_total(quantity, unit_price, discount_pct=0):\n"
                                     "    return discounted(quantity * unit_price, discount_pct)\n",
                                     encoding="utf-8")
    (repo / "test_pricing.py").write_text(TEST_FILE, encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "add", "math_utils.py", "pricing.py", "test_pricing.py")
    _git(repo, "commit", "-q", "-m", "CI action fixture baseline")
    (repo / "math_utils.py").write_text(MATH_GOOD, encoding="utf-8")
    patch = _git(repo, "diff", "--no-ext-diff", "--no-color")
    _git(repo, "checkout", "--", "math_utils.py")
    spec = dict(
        repo=str(repo), base_ref="HEAD", tests=TESTS,
        allowed_paths=["math_utils.py"],
        candidates=[{"id": "ci-good-fix", "patch": patch, "source": "CI action fixture"}],
        repo_label="CI action fixture",
    )
    spec_path = root / "spec.json"
    spec_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    return spec_path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="Directory to create the fixture repo and spec in")
    ns = ap.parse_args()
    print(build_fixture(Path(ns.root)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
