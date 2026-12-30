"""Shared target, oracle, baseline and preservation helpers for Mission 12."""
from __future__ import annotations

import ast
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
ORACLE_DATE = "2026-12-26T00:00:00Z"
MISSION_DIR = ROOT / "results" / "mission12_ai_oss"

TARGETS = {
    "wheel_name_newline": dict(
        label="Wheel project-name validation accepts newline",
        parent="9c6f09ba6b313a561d6a64d988647ff3115e82ae",
        fix="8af75907bf1140071a6a706874fcf1d73cc39c71",
        fix_pr="https://github.com/pypa/packaging/pull/1341",
        upstream_version_describe="26.2-115-g9c6f09b",
        allowed=["src/packaging/utils.py"],
        test_files=["tests/test_utils.py"],
        regression_tests=["tests/test_utils.py::test_parse_wheel_invalid_filename"],
        existing_tests=[
            "tests/test_utils.py::test_parse_wheel_filename",
            "tests/test_utils.py::test_parse_wheel_unsorted_tags_valid_by_default",
        ],
        bug_description=(
            "parse_wheel_filename() incorrectly accepts a wheel filename whose project "
            "name contains an embedded newline before the version separator "
            "(for example 'foo\\n-1.0-py3-none-any.whl'). It must reject that name with "
            "InvalidWheelFilename, while continuing to accept all valid names and other "
            "existing wheel filename behavior."
        ),
    ),
    "specifier_arbitrary_spaced": dict(
        label="Requirement parsing rejects spaced specifiers next to === versions",
        parent="a00861f4cb12f5705a95e277862cdcd7387abfde",
        fix="5a7d3386d2777180a381eb947f21293124ce8df5",
        fix_pr="https://github.com/pypa/packaging/pull/1531",
        upstream_version_describe="26.3-100-ga00861f",
        allowed=["src/packaging/_parser.py"],
        test_files=["tests/test_requirements.py"],
        regression_tests=[
            "tests/test_requirements.py::TestRequirementParsing::test_nonempty_arbitrary_version",
        ],
        existing_tests=[
            "tests/test_requirements.py::TestRequirementParsing::test_empty_specifier",
            "tests/test_requirements.py::TestRequirementParsing::test_error_when_specifier_set_rejects_parsed_specifier",
            "tests/test_requirements.py::test_requirement_specifier_construction",
        ],
        bug_description=(
            "Parsing a Requirement whose specifier list combines an arbitrary-equality "
            "('===') clause with another spaced specifier, such as "
            "'foo===arbitrarystring,>= 1' or 'foo===arbitrarystring, >=1', raises an "
            "InvalidRequirement error or produces the wrong specifier. It must parse to "
            "the same specifier list as SpecifierSet, including parenthesized and marker "
            "forms, while preserving existing Requirement and SpecifierSet behavior."
        ),
    ),
    "metadata_utf8_charset": dict(
        label="Description-Content-Type rejects case variants of UTF-8",
        parent="58c6cd700bdfd33cb3ebfbb9ad5d8cfde4e82f08",
        fix="abf000549c2ec5b31357046498d6e4f0f9d7d743",
        fix_pr="https://github.com/pypa/packaging/pull/1330",
        upstream_version_describe="26.2-110-g58c6cd7",
        allowed=["src/packaging/metadata.py"],
        test_files=["tests/test_metadata.py"],
        regression_tests=[
            "tests/test_metadata.py::TestMetadata::test_from_email_description_content_type_lowercase_charset",
            "tests/test_metadata.py::TestMetadata::test_valid_description_content_type",
        ],
        existing_tests=[
            "tests/test_metadata.py::TestMetadata::test_invalid_description_content_type",
            "tests/test_metadata.py::TestMetadata::test_invalid_description_content_type_without_defects",
            "tests/test_metadata.py::TestMetadata::test_invalid_charset_error_message",
        ],
        bug_description=(
            "Core metadata validation for Description-Content-Type rejects UTF-8 charset "
            "spellings that differ in letter case, such as 'text/plain; charset=utf-8' or "
            "'text/plain; charset=Utf-8'. The charset comparison must accept UTF-8 "
            "case-insensitively while still rejecting non-UTF-8 charsets and preserving "
            "all existing content-type validation."
        ),
    ),
}

PRESERVE_PATHS = [
    "results/run1", "results/run2", "results/run3", "results/run4", "results/run5",
    "results/run6", "results/run7", "results/run8",
    "results/real_oss_patch_gate", "results/mission9_adversarial",
    "results/mission9_oss_probe", "results/mission11_ai_oss",
    "docs/MISSION9_ADVERSARIAL_RESULTS.md", "docs/MISSION9_COMPETITIVE_ASSESSMENT.md",
    "docs/MISSION9_EXTERNAL_VALIDATION_PACKAGE.md", "docs/MISSION9_FINAL_REPORT.md",
    "docs/MISSION10_PATCH_GATE_REPORT.md", "docs/PATCH_GATE.md",
    "docs/MISSION11_INITIAL_AUDIT.md", "docs/MISSION11_OSS_TARGET.md",
    "docs/MISSION11_FINAL_REPORT.md",
]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, default=str) + "\n")


def target_dir(target_id: str) -> Path:
    if target_id not in TARGETS:
        raise KeyError(target_id)
    return MISSION_DIR / "targets" / target_id


def target_with_nodes(target_id: str) -> dict:
    base = dict(TARGETS[target_id])
    base["id"] = target_id
    base["test_nodes"] = base["regression_tests"] + base["existing_tests"]
    return base


def build_oracle(work: Path, repo: Path, parent: str, fix: str,
                 test_files: list[str]) -> dict:
    """Clone parent and overlay ONLY upstream test files from the fix commit."""
    rg._clone_at(repo, parent, work)
    overlay_texts = {}
    for rel in test_files:
        text = rg._git(repo, "show", f"{fix}:{rel}").stdout
        (work / rel).write_text(text)
        overlay_texts[rel] = text
    rg._git(work, "add", *test_files)
    rg._git(work, "-c", "commit.gpgsign=false", "commit", "-q", "-m",
            f"Test oracle only: regression tests from upstream fix {fix}",
            env=rg._git_commit_env(ORACLE_DATE))
    oracle = rg._resolve_base(work, "HEAD")
    overlay = rg._git(work, "diff", "--no-ext-diff", "--no-color", parent, oracle,
                      "--", *test_files).stdout
    return dict(oracle_commit=oracle, overlay_patch=overlay, overlay_texts=overlay_texts)


def _node_segment(text: str, name: str, class_name: str | None = None) -> str:
    tree = ast.parse(text)
    candidates = []
    if class_name:
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == class_name:
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name == name:
                        candidates.append(child)
    else:
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == name:
                candidates.append(node)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
                candidates.append(node)
    if not candidates:
        raise KeyError(f"{class_name}.{name}" if class_name else name)
    node = candidates[0]
    start = min([node.lineno] + [d.lineno for d in node.decorator_list])
    lines = text.splitlines()
    return "\n".join(lines[start - 1:node.end_lineno])


def _method_segment(text: str, class_name: str, method_name: str) -> str:
    return _node_segment(text, method_name, class_name=class_name)


def source_context(work: Path, target: dict) -> dict:
    """Extract bounded production and test context without revealing upstream fixes."""
    tid = target["id"]
    sources: dict[str, str] = {}
    if tid == "wheel_name_newline":
        text = (work / target["allowed"][0]).read_text()
        lines = text.splitlines()
        start = next(i for i, l in enumerate(lines) if l.startswith("# Core metadata spec"))
        end = next(i for i, l in enumerate(lines) if l.startswith("def canonicalize_name"))
        regex_part = "\n".join(lines[start:end])
        fn = _node_segment(text, "parse_wheel_filename")
        sources[target["allowed"][0]] = regex_part + "\n\n" + fn
    elif tid == "version_hash_cache":
        text = (work / target["allowed"][0]).read_text()
        tree = ast.parse(text)
        version_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Version")
        lines = text.splitlines()
        slots_part = "\n".join(lines[version_cls.lineno - 1:min(version_cls.lineno + 55, len(lines))])
        trimmed = _node_segment(text, "_TrimmedRelease")
        hash_method = _method_segment(text, "Version", "__hash__")
        sources[target["allowed"][0]] = (
            slots_part + "\n\n# ...\n\n" + hash_method + "\n\n# ...\n\n" + trimmed
        )
    elif tid == "metadata_utf8_charset":
        text = (work / target["allowed"][0]).read_text()
        sources[target["allowed"][0]] = _method_segment(
            text, "_Validator", "_process_description_content_type"
        )
    elif tid == "specifier_arbitrary_spaced":
        text = (work / target["allowed"][0]).read_text()
        sources[target["allowed"][0]] = "\n\n".join([
            _node_segment(text, "_parse_specifier"),
            _node_segment(text, "_parse_version_many"),
            _node_segment(text, "_try_parse_specifier_set"),
        ])
    else:
        raise KeyError(tid)

    failing = []
    for node in target["regression_tests"]:
        parts = node.split("::")
        rel = parts[0]
        test_text = (work / rel).read_text()
        if len(parts) == 2:
            failing.append(_node_segment(test_text, parts[1]))
        else:
            failing.append(_node_segment(test_text, parts[2], class_name=parts[1]))
    existing = []
    for node in target["existing_tests"]:
        parts = node.split("::")
        rel = parts[0]
        test_text = (work / rel).read_text()
        try:
            if len(parts) == 2:
                snippet = _node_segment(test_text, parts[1])
            else:
                snippet = _node_segment(test_text, parts[2], class_name=parts[1])
        except KeyError:
            snippet = f"# node {node}"
        existing.append(snippet[:1600])
    return dict(sources=sources, failing_tests=failing, existing_tests=existing)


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
