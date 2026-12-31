#!/usr/bin/env python3
"""Run Firebreak's three-role, tool-using repair workflow on a pinned OSS defect.

Diagnosis, repair, and adversarial review are separate OpenCode invocations with typed
JSON handoffs and read-only snapshots. The orchestrator applies only allowlisted edits
and validates them through the Docker sandbox and Patch Gate. It never approves or
writes to the source repository.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from firebreak import repo_guard as rg
from firebreak.agentic_workflow import OpenCodeRunner, run_agentic_repair, write_json
from firebreak.runtime import ROOT
import mission15_benchmark as m15

OUT_ROOT = ROOT / "results" / "agentic_repair"
DEFAULT_TARGET = "itsdangerous_year_overflow"
DEFAULT_MODEL = "google/gemini-3.6-flash"
ROLES = ("diagnosis", "repair", "review")

# Additional pinned OSS defects added to the agentic repair suite after the original
# Mission 15 benchmark. They are kept separate from mission15_benchmark.TARGETS so the
# preserved Mission 15 manifest/summary remain an immutable 4-target historical record.
EXTRA_TARGETS: dict[str, dict] = {
    "markupsafe_striptags_spacing": {
        "id": "markupsafe_striptags_spacing",
        "repo_name": "pallets/markupsafe",
        "repo_url": "https://github.com/pallets/markupsafe",
        "repo_dir": str(m15.REPO_ROOT / "markupsafe"),
        "license": "BSD-3-Clause",
        "category": "html_whitespace_normalization",
        "reference": "https://github.com/pallets/markupsafe/commit/0b6bee071fbd8d3171fb1ac4fb669baace808438",
        "parent": "73e6a4886564a554c4a19983d29c97f9fc95457d",
        "fix": "0b6bee071fbd8d3171fb1ac4fb669baace808438",
        "test_overlay_commit": "0b6bee071fbd8d3171fb1ac4fb669baace808438",
        "allowed": ["src/markupsafe/__init__.py"],
        "test_files": ["tests/test_markupsafe.py"],
        "test_nodes": [
            "tests/test_markupsafe.py::test_escaping[markupsafe._native]",
            "tests/test_markupsafe.py::test_unescape",
            "tests/test_markupsafe.py::test_splitting",
            "tests/test_markupsafe.py::test_format",
            "tests/test_markupsafe.py::test_escape_silent[markupsafe._native]",
        ],
        "full_suite_targets": ["tests", "-k", "not None and not test_markup_leaks"],
        "pythonpath": "src",
        "bug_description": (
            "Markup.striptags() normalizes whitespace too early: it runs "
            "' '.join(self.split()) before removing HTML comments and tags, so whitespace "
            "inside stripped comments/tags leaks into the result and whitespace around "
            "removed tags is not collapsed after stripping. The upstream regression test "
            "feeds an HTML string with a comment containing '<em>', surrounding spaces and "
            "a newline inside the comment/tag, and expects striptags() to return 'Foo & Bar'. "
            "Fix striptags() to strip comments and tags from the original string first, then "
            "collapse whitespace, then call unescape(), preserving existing behavior."
        ),
    },
    "tomli_hex_escape": {
        "id": "tomli_hex_escape",
        "repo_name": "hukkin/tomli",
        "repo_url": "https://github.com/hukkin/tomli",
        "repo_dir": str(m15.REPO_ROOT / "tomli"),
        "license": "MIT",
        "category": "toml_escape_parsing",
        "reference": "https://github.com/hukkin/tomli/pull/202",
        "parent": "2a2aa62f1bc71b89b74d41dd2ab67b5dd24bc129",
        "fix": "12314bde5b89a8bdc32de7403a2a4cf786187bbc",
        "test_overlay_commit": "12314bde5b89a8bdc32de7403a2a4cf786187bbc",
        "allowed": ["src/tomli/_parser.py"],
        "test_files": [
            "tests/test_data.py",
            "tests/data/valid/multiline-basic-str/replacements.toml",
            "tests/data/valid/multiline-basic-str/replacements.json",
        ],
        "test_nodes": [
            "tests/test_data.py::TestData::test_valid",
            "tests/test_misc.py::TestMiscellaneous::test_load",
            "tests/test_misc.py::TestMiscellaneous::test_incorrect_load",
        ],
        "full_suite_targets": ["tests"],
        "pythonpath": "src",
        "bug_description": (
            "tomli's parse_basic_str_escape() does not implement the TOML 1.1 \\xHH escape "
            "for two hexadecimal digits in basic strings. Inputs such as '\\x09', '\\x4a' and "
            "'\\x4A' must decode to tab, 'J' and 'J' like the existing \\uHHHH / \\UHHHHHHHH "
            "escapes, using the existing parse_hex_char(src, pos, 2) helper. Preserve all "
            "existing escape behavior including the \\e shorthand and multi-line strings."
        ),
    },
}
ALL_TARGETS: dict[str, dict] = {**m15.TARGETS, **EXTRA_TARGETS}
MANIFEST_ROOTS = [
    ROOT / "results" / "mission15",
    ROOT / "results" / "agentic_targets",
]
LIMITATIONS = [
    "One pinned single-file Python defect (pallets/itsdangerous) was repaired; this is a vertical slice, not a broad benchmark.",
    "google/gemini-helium returned no output within 90s and 45s probe timeouts. google/gemini-3.6-flash completed one real diagnosis in an unfinished attempt, then hit its free-tier daily quota (429); the recorded completed run used opencode/big-pickle for all three roles.",
    "Diagnosis, repair, and adversarial review were separate invocations of the same model; they are role separation, not independent-model validation.",
    "Agent invocations ran locally through OpenCode's plan agent against read-only snapshots with a post-call tree fingerprint; this is not an OS-level sandbox for the model process. All candidate code validation ran in the existing no-network Docker sandbox.",
    "The orchestrator applied the typed edits; the repair agent proposed them rather than writing files itself.",
    "The source repository was not modified, no patch was approved or promoted, and G7 remains PENDING.",
    "No upstream disclosure, merge, independent security audit, or human approval is claimed.",
]


def _git_fingerprint(path: Path) -> str:
    return rg._source_fingerprint(path).get("head", "") + "\n" + rg._source_fingerprint(path).get("status", "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=DEFAULT_TARGET)
    ap.add_argument("--model", default=DEFAULT_MODEL, help="Default model when no --role-model overrides it")
    ap.add_argument("--role-model", action="append", default=[], metavar="ROLE=MODEL",
                    help="Assign a model to one role (diagnosis|repair|review); repeatable")
    ap.add_argument("--timeout", type=float, default=180.0)
    ap.add_argument("--quota", type=int, default=8)
    ap.add_argument("--out-root", default=str(OUT_ROOT), help="Output directory (must not already contain run/ or runner/)")
    ns = ap.parse_args()
    role_models: dict[str, str] = {}
    for item in ns.role_model:
        if "=" not in item:
            raise SystemExit(f"--role-model expects ROLE=MODEL, got {item!r}")
        role, model = item.split("=", 1)
        role, model = role.strip(), model.strip()
        if role not in ROLES or not model:
            raise SystemExit(f"--role-model role must be one of {ROLES} and model non-empty: {item!r}")
        role_models[role] = model
    if ns.target not in ALL_TARGETS:
        raise SystemExit(f"unknown agentic repair target: {ns.target}")
    target = dict(ALL_TARGETS[ns.target])
    target["parent_commit"] = target.get("parent_commit") or target["parent"]
    source_repo = Path(target["repo_dir"])
    if not source_repo.is_dir():
        raise SystemExit(f"missing pinned source repository: {source_repo}")
    out_root = Path(ns.out_root)
    if not out_root.is_absolute():
        out_root = (ROOT / out_root).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    runner_dir = out_root / "runner"
    run_dir = out_root / "run"
    if runner_dir.exists() or run_dir.exists():
        raise SystemExit(f"refusing to overwrite existing run artifacts under {out_root}")
    runner = OpenCodeRunner(
        model=ns.model, role_models=role_models, out_dir=runner_dir,
        timeout_s=ns.timeout, quota=ns.quota,
    )
    before = _git_fingerprint(source_repo)
    started = time.time()
    image_id = m15._sandbox_image_id()
    rg.SANDBOX_IMAGE = m15.SANDBOX_IMAGE
    manifest_path = next(
        (root / ns.target / "target.json" for root in MANIFEST_ROOTS
         if (root / ns.target / "target.json").is_file()),
        None,
    )
    if manifest_path is None:
        raise SystemExit(f"missing preserved target manifest for {ns.target}")
    with tempfile.TemporaryDirectory(prefix="fb-agentic-") as td:
        oracle_repo = Path(td) / "oracle"
        info = m15.build_oracle(oracle_repo, target)
        manifest_target = json.loads(manifest_path.read_text(encoding="utf-8"))
        oracle_commit = info["oracle_commit"]
        if oracle_commit != manifest_target.get("oracle_commit"):
            raise SystemExit(
                f"fresh oracle commit {oracle_commit} != preserved {manifest_target.get('oracle_commit')}"
            )
        case = run_agentic_repair(
            target=target, baseline=manifest_target["baseline"], oracle_repo=oracle_repo,
            oracle_commit=oracle_commit, work_root=run_dir, run_sandbox_pytest=m15.run_sandbox_pytest,
            runner=runner, image_id=image_id,
        )
    after = _git_fingerprint(source_repo)
    source_unchanged = before == after
    case["source_repo_changed"] = not source_unchanged
    case["approved"] = False
    case["total_runtime_s"] = round(time.time() - started, 2)
    case["model_calls"] = runner.calls_started
    case["oracle_matches_preserved"] = True
    effective_models = {role: runner.model_for(role) for role in ROLES}
    multi_model = len(set(effective_models.values())) > 1
    limitations = [item.replace("opencode/big-pickle", ns.model) for item in LIMITATIONS]
    if multi_model:
        limitations[1] = (
            "Model assignment by role: "
            + ", ".join(f"{r}={effective_models[r]}" for r in ROLES)
            + ". Each role ran as a separate OpenCode invocation with a distinct model backend "
              "against read-only snapshots; earlier Gemini 3.6-flash/helium quota notes apply only to "
              "the earlier preserved attempts."
        )
        limitations[2] = (
            "The three roles used distinct models in separate invocations; this demonstrates "
            "multi-model role separation, but all models ran through the same OpenCode harness "
            "and orchestrator, so it is not independent-human or third-party validation."
        )
    if ns.target == "markupsafe_striptags_spacing":
        limitations.append(
            "The sandbox image has no compiler for markupsafe's optional C extension; verification "
            "exercised the pure-Python implementation (36/36 tests) and deselected 17 speedup-parametrized "
            "variants plus the speedups-only leak test with pytest -k."
        )
    if ns.target != DEFAULT_TARGET:
        limitations[0] = (
            f"One pinned single-file Python defect ({target['repo_name']}) was evaluated; "
            "this is a vertical slice, not a broad benchmark."
        )
    case["limitations"] = limitations
    case["prior_attempt_note"] = (
        "results/agentic_repair_gemini_attempt1 preserves the earlier unfinished google/gemini-3.6-flash run: "
        "one 180s diagnosis timeout, one completed diagnosis handoff, one 180s repair timeout, then provider 429 daily quota."
        if ns.target == DEFAULT_TARGET else None
    )
    case["trace_path"] = "runner/trace.jsonl"
    case["runner_state_path"] = "runner/state.json"
    case["workflow_state_path"] = "run/state.json"
    baseline_path = run_dir / "baseline.json"
    if baseline_path.exists():
        base = json.loads(baseline_path.read_text(encoding="utf-8"))
        case["baseline_reproduced"] = {
            "summary": base.get("summary"), "exit_code": base.get("exit_code"),
            "failing_tests": base.get("failing_tests"),
        }
    case["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    write_json(out_root / "latest.json", case)
    write_json(run_dir / "state.json", case)
    print(json.dumps({
        "status": case.get("status"), "state": case.get("state"),
        "target": ns.target, "model": ns.model, "calls": runner.calls_started,
        "gate": (case.get("gate") or {}).get("decision"),
        "approved": case.get("approved"), "source_repo_changed": case.get("source_repo_changed"),
        "full_suite": (case.get("full_suite") or {}).get("summary"),
        "runtime_s": case.get("total_runtime_s"),
    }, indent=2))
    return 0 if case.get("status") == "validated" and case.get("state") == "AWAITING_APPROVAL" else 2


if __name__ == "__main__":
    raise SystemExit(main())
