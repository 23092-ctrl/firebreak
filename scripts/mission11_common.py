"""Shared target, oracle, baseline and preservation helpers for Mission 11."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from firebreak import repo_guard as rg
from firebreak.runtime import ROOT

REPO_URL = "https://github.com/pypa/packaging"
LICENSE = "BSD-2-Clause AND Apache-2.0"
FIX_COMMIT = "f91ea7931fa551eb498ca2cdf5644dbbf20bcbc6"
PARENT_COMMIT = "dec6213e562b69ffb680d5b9a82a899fafe4dc02"
ALLOWED = ["src/packaging/markers.py", "src/packaging/requirements.py"]
TEST_FILES = ["tests/test_markers.py", "tests/test_requirements.py"]
REGRESSION_TESTS = [
    "tests/test_markers.py::TestMarker::test_invalid_marker_defers_argument_formatting",
    "tests/test_requirements.py::TestRequirementParsing::test_error_subclass_can_initialize_context",
]
EXISTING_TESTS = [
    "tests/test_markers.py::TestMarker::test_invalid_marker_manual_construction",
    "tests/test_markers.py::TestMarker::test_invalid_marker_syntax_details",
    "tests/test_requirements.py::TestRequirementParsing::test_error_manual_construction",
    "tests/test_requirements.py::TestRequirementParsing::test_error_details_absent_for_non_syntax_error",
    "tests/test_requirements.py::TestRequirementParsing::test_error_details_pickle",
]
TEST_NODES = REGRESSION_TESTS + EXISTING_TESTS
ORACLE_DATE = "2026-12-26T00:00:00Z"
MISSION_DIR = ROOT / "results" / "mission11_ai_oss"
PRESERVE_PATHS = [
    "results/run6", "results/run7", "results/run8",
    "results/real_oss_patch_gate", "results/mission9_adversarial", "results/mission9_oss_probe",
    "docs/MISSION9_ADVERSARIAL_RESULTS.md", "docs/MISSION9_COMPETITIVE_ASSESSMENT.md",
    "docs/MISSION9_EXTERNAL_VALIDATION_PACKAGE.md", "docs/MISSION9_FINAL_REPORT.md",
    "docs/MISSION10_PATCH_GATE_REPORT.md", "docs/PATCH_GATE.md",
]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, default=str) + "\n")


def build_oracle(work: Path, repo: Path, parent: str, fix: str) -> dict:
    """Clone parent and overlay ONLY the upstream regression tests."""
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
    return dict(oracle_commit=oracle, overlay_patch=overlay, overlay_texts=overlay_texts)


def source_context(work: Path, parent: str) -> dict:
    """Read only the relevant existing source classes and regression/existing tests."""
    import ast

    def segment(text: str, name: str, kind: str) -> str:
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if kind == "class" and isinstance(node, ast.ClassDef) and node.name == name:
                pass
            elif kind == "function" and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
                pass
            else:
                continue
            lines = text.splitlines()
            return "\n".join(lines[node.lineno - 1:node.end_lineno])
        raise KeyError(name)

    markers = (work / ALLOWED[0]).read_text()
    requirements = (work / ALLOWED[1]).read_text()
    test_markers = (work / TEST_FILES[0]).read_text()
    test_requirements = (work / TEST_FILES[1]).read_text()
    return dict(
        classes={
            ALLOWED[0]: segment(markers, "InvalidMarker", "class"),
            ALLOWED[1]: segment(requirements, "InvalidRequirement", "class"),
        },
        failing_tests=[
            segment(test_markers, "test_invalid_marker_defers_argument_formatting", "function"),
            segment(test_requirements, "test_error_subclass_can_initialize_context", "function"),
        ],
        existing_tests=[
            segment(test_markers, "test_invalid_marker_manual_construction", "function"),
            segment(test_markers, "test_invalid_marker_syntax_details", "function"),
            segment(test_requirements, "test_error_manual_construction", "function"),
            segment(test_requirements, "test_error_details_absent_for_non_syntax_error", "function"),
            segment(test_requirements, "test_error_details_pickle", "function"),
        ],
    )


def snapshot_preserved() -> dict:
    files = {}
    for rel in PRESERVE_PATHS:
        path = ROOT / rel
        if path.is_file():
            files[rel] = sha256_file(path)
        elif path.is_dir():
            for child in sorted(path.rglob("*")):
                if child.is_file():
                    files[child.relative_to(ROOT).as_posix()] = sha256_file(child)
        else:
            raise FileNotFoundError(rel)
    digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    return dict(created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                files=files, aggregate_sha256=digest)
