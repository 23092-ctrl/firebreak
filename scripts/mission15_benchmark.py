#!/usr/bin/env python3
"""Mission 15 multi-repository benchmark harness for Firebreak.

Runs pinned, reproducible open-source defects across multiple independent
repositories (outside pypa/packaging) through:
  1. Baseline failure reproduction + upstream-fix oracle verification in
     the isolated `firebreak-sandbox:m15-multi` Docker image.
  2. Genuine `opencode/big-pickle` repair attempts with bounded timeout,
     full raw provenance capture, and deterministic failure classification.
  3. Real Firebreak Patch Gate (G1-G8) evaluation inside the Docker sandbox.
  4. Full repository test-suite execution for every patch reaching AWAIT_APPROVAL.

Never approves or promotes any patch, never weakens G1-G8, and never modifies
historical Mission 1-14 artifacts or source repositories.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from firebreak import patch_gate as pg
from firebreak import repo_guard as rg
from firebreak.runtime import ROOT

SANDBOX_IMAGE = os.environ.get("FIREBREAK_M15_SANDBOX_IMAGE", "firebreak-sandbox:m15-multi")
MODEL = "opencode/big-pickle"
OPENCODE_BIN = "opencode"
PROMPT_VERSION = "m15-multi-repo-json-v2"
REPO_ROOT = Path("/tmp/firebreak-m15-oss")
OUT_ROOT = ROOT / "results" / "mission15"
ORACLE_DATE = "2026-12-27T00:00:00Z"

# Ensure repo_guard uses the pinned Mission 15 sandbox image for Patch Gate runs.
rg.SANDBOX_IMAGE = SANDBOX_IMAGE

TARGETS: dict[str, dict] = {
    "itsdangerous_year_overflow": {
        "id": "itsdangerous_year_overflow",
        "repo_name": "pallets/itsdangerous",
        "repo_url": "https://github.com/pallets/itsdangerous",
        "repo_dir": str(REPO_ROOT / "itsdangerous"),
        "license": "BSD-3-Clause",
        "category": "exception_handling_timestamp_boundary",
        "reference": "https://github.com/pallets/itsdangerous/commit/37f09970fa32a330a6660ded3abdb264086531b5",
        "parent": "3b762645dab2250933311f8612989a4075100659",
        "fix": "37f09970fa32a330a6660ded3abdb264086531b5",
        "test_overlay_commit": "85b1e3b76e0e37473dc286450ada725cd02981b4",
        "allowed": ["src/itsdangerous/timed.py"],
        "test_files": ["tests/test_itsdangerous/test_timed.py"],
        "test_nodes": [
            "tests/test_itsdangerous/test_timed.py::TestTimestampSigner::test_malformed_future_timestamp",
            "tests/test_itsdangerous/test_timed.py::TestTimestampSigner::test_malformed_timestamp",
            "tests/test_itsdangerous/test_timed.py::TestTimestampSigner::test_timestamp_missing",
            "tests/test_itsdangerous/test_timed.py::TestTimestampSigner::test_sig_error_date_signed",
            "tests/test_itsdangerous/test_timed.py::TestTimestampSigner::test_max_age",
            "tests/test_itsdangerous/test_timed.py::TestTimestampSigner::test_return_timestamp",
            "tests/test_itsdangerous/test_timed.py::TestTimestampSigner::test_future_age",
        ],
        "full_suite_targets": ["tests"],
        "pythonpath": "src",
        "extra_pythonpath": "tests",
        "source_slice": (1, 175),
        "bug_description": (
            "In TimestampSigner.unsign(), when signature verification fails and the "
            "decoded integer timestamp is too far in the future/past for Python's "
            "datetime.fromtimestamp(), timestamp_to_datetime() raises ValueError "
            "(year out of range) instead of BadTimeSignature('Malformed timestamp', "
            "payload=value) with date_signed=None. Handle that ValueError while "
            "preserving all existing signature and timestamp behavior."
        ),
    },
    "more_itertools_replace_empty": {
        "id": "more_itertools_replace_empty",
        "repo_name": "more-itertools/more-itertools",
        "repo_url": "https://github.com/more-itertools/more-itertools",
        "repo_dir": str(REPO_ROOT / "more-itertools"),
        "license": "MIT",
        "category": "iterator_sentinel_padding",
        "reference": "https://github.com/more-itertools/more-itertools/issues/1336",
        "parent": "4aeb4338ae1407d8da9723e86da99efeb446f719",
        "fix": "af341af7fd98bd77246930eed7260ee64f83201e",
        "test_overlay_commit": "af341af7fd98bd77246930eed7260ee64f83201e",
        "allowed": ["more_itertools/more.py"],
        "test_files": ["tests/test_more.py"],
        "test_nodes": [
            "tests/test_more.py::ReplaceTests::test_empty_iterable_window_size",
            "tests/test_more.py::ReplaceTests::test_empty_iterable_window_size_match",
            "tests/test_more.py::ReplaceTests::test_window_size_large",
            "tests/test_more.py::ReplaceTests::test_window_size_zero",
            "tests/test_more.py::ReplaceTests::test_window_size_count",
            "tests/test_more.py::ReplaceTests::test_iterable_substitutes",
        ],
        "full_suite_targets": ["tests"],
        "pythonpath": ".",
        "source_slice": (3444, 3516),
        "bug_description": (
            "In replace(iterable, pred, substitutes, count=None, window_size=1), when "
            "window_size > 1 and iterable is empty, internal padding is one item short "
            "of a full window, so windowed() fills with None instead of _marker. That "
            "spurious None leaks past marker stripping: pred gets called with (None,) "
            "and a non-matching predicate yields None. Empty iterables must call pred "
            "zero times and yield nothing for any window_size >= 1."
        ),
    },
    "more_itertools_falsy_exc": {
        "id": "more_itertools_falsy_exc",
        "repo_name": "more-itertools/more-itertools",
        "repo_url": "https://github.com/more-itertools/more-itertools",
        "repo_dir": str(REPO_ROOT / "more-itertools"),
        "license": "MIT",
        "category": "truthiness_lazy_evaluation",
        "reference": "https://github.com/more-itertools/more-itertools/commit/def2dabea858b6ecb84ee0c52e6e07929f2c409c",
        "parent": "9ed3dbb0ae527230cd156d91d0af305478558fba",
        "fix": "def2dabea858b6ecb84ee0c52e6e07929f2c409c",
        "test_overlay_commit": "def2dabea858b6ecb84ee0c52e6e07929f2c409c",
        "allowed": ["more_itertools/more.py"],
        "test_files": ["tests/test_more.py"],
        "test_nodes": [
            "tests/test_more.py::OneTests::test_falsy_custom_exception",
            "tests/test_more.py::OneTests::test_too_long_does_not_evaluate_repr",
            "tests/test_more.py::OneTests::test_basic",
            "tests/test_more.py::OneTests::test_too_short_new",
            "tests/test_more.py::OneTests::test_too_long",
            "tests/test_more.py::OneTests::test_too_long_default_message",
            "tests/test_more.py::OnlyTests::test_falsy_custom_exception",
            "tests/test_more.py::OnlyTests::test_too_long_does_not_evaluate_repr",
            "tests/test_more.py::OnlyTests::test_custom_exception",
            "tests/test_more.py::OnlyTests::test_default_exception_message",
        ],
        "full_suite_targets": ["tests"],
        "pythonpath": ".",
        "source_slices": [(612, 680), (3654, 3695)],
        "bug_description": (
            "one(iterable, too_short=None, too_long=None) and "
            "only(iterable, default=None, too_long=None) use `raise too_long or "
            "ValueError(msg)` (and `too_short or ValueError(...)`). Two bugs occur: "
            "(1) a custom exception whose __bool__ returns False is silently replaced "
            "with ValueError; (2) the default error message (calling repr() on items) "
            "is eagerly evaluated even when a custom too_long exception was supplied, "
            "so a faulty __repr__ shadows the requested exception. Use explicit "
            "`is not None` checks and only construct the default message when raising ValueError."
        ),
    },
    "tomli_key_recursion": {
        "id": "tomli_key_recursion",
        "repo_name": "hukkin/tomli",
        "repo_url": "https://github.com/hukkin/tomli",
        "repo_url_note": "MIT-licensed pure-Python TOML parser",
        "repo_dir": str(REPO_ROOT / "tomli"),
        "license": "MIT",
        "category": "parser_dos_resource_limit",
        "reference": "https://github.com/hukkin/tomli/pull/286",
        "parent": "c20c49113890c226ffb27a67befe20d14fcf0c73",
        "fix": "e1fdb94bc998377f1c2545c7cd4f70ff2a3fb4e4",
        "test_overlay_commit": "e1fdb94bc998377f1c2545c7cd4f70ff2a3fb4e4",
        "allowed": ["src/tomli/_parser.py"],
        "test_files": ["tests/test_misc.py"],
        "test_nodes": [
            "tests/test_misc.py::TestMiscellaneous::test_key_recursion_limit",
            "tests/test_misc.py::TestMiscellaneous::test_inline_array_recursion_limit",
            "tests/test_misc.py::TestMiscellaneous::test_inline_table_recursion_limit",
            "tests/test_misc.py::TestMiscellaneous::test_load",
            "tests/test_misc.py::TestMiscellaneous::test_incorrect_load",
        ],
        "full_suite_targets": ["tests"],
        "pythonpath": "src",
        "source_slices": [(25, 45), (465, 500)],
        "bug_description": (
            "tomli's parse_key() places no limit on the number of dotted parts in a "
            "TOML key, enabling quadratic parsing work on pathologically long dotted "
            "keys (e.g. 'a.' * N + 'a = 1'). Mirror MAX_INLINE_NESTING by defining "
            "MAX_KEY_PARTS = sys.getrecursionlimit() and raising "
            "RecursionError(f'TOML key has more than the allowed {MAX_KEY_PARTS} parts') "
            "when len(key) > MAX_KEY_PARTS."
        ),
    },
}


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_text(text: str) -> str:
    return sha_bytes(text.encode("utf-8"))


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, default=str) + "\n", encoding="utf-8")


def _sandbox_image_id() -> str:
    p = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", SANDBOX_IMAGE],
        capture_output=True, text=True, timeout=15,
    )
    if p.returncode != 0 or not p.stdout.strip().startswith("sha256:"):
        raise RuntimeError(f"Sandbox image {SANDBOX_IMAGE!r} not found")
    return p.stdout.strip()


def _git_env() -> dict:
    env = rg._git_env()
    env.update(
        GIT_AUTHOR_NAME="Firebreak M15 Oracle",
        GIT_AUTHOR_EMAIL="firebreak-oracle@local.invalid",
        GIT_COMMITTER_NAME="Firebreak M15 Oracle",
        GIT_COMMITTER_EMAIL="firebreak-oracle@local.invalid",
        GIT_AUTHOR_DATE=ORACLE_DATE,
        GIT_COMMITTER_DATE=ORACLE_DATE,
    )
    return env


def build_oracle(dest: Path, target: dict) -> dict:
    """Create a deterministic oracle repo at parent + upstream regression tests only."""
    repo = Path(target["repo_dir"]).resolve()
    parent = target["parent"]
    overlay = target["test_overlay_commit"]
    test_files = target["test_files"]
    env = _git_env()
    rg._clone_at(repo, parent, dest)
    # Apply only the test file changes from the overlay commit (never src/).
    patch = rg._git(repo, "diff", parent, overlay, "--", *test_files, env=env).stdout
    if not patch.strip():
        raise RuntimeError(f"Empty test overlay diff for {target['id']}")
    pf = dest.parent / f"oracle-{target['id']}-{uuid.uuid4().hex[:6]}.patch"
    pf.write_text(patch, encoding="utf-8")
    try:
        rg._git(dest, "apply", "--check", "--whitespace=nowarn", str(pf), env=env)
        rg._git(dest, "apply", "--whitespace=nowarn", str(pf), env=env)
    finally:
        pf.unlink(missing_ok=True)
    rg._git(dest, "add", "--", *test_files, env=env)
    rg._git(dest, "commit", "--quiet", "-m", f"m15 oracle tests for {target['id']}", env=env)
    oracle = rg._git(dest, "rev-parse", "HEAD", env=env).stdout.strip()
    return {
        "oracle_commit": oracle,
        "parent_commit": parent,
        "fix_commit": target["fix"],
        "test_files": test_files,
        "overlay_diff_sha256": sha_text(patch),
    }


_CONTAINER_WRAPPER = """
import json, subprocess, sys
import xml.etree.ElementTree as ET
r = subprocess.run([sys.executable, *sys.argv[1:]], capture_output=True, text=True)
sys.stdout.write(r.stdout)
sys.stderr.write(r.stderr)
summary = {"total": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0, "cases": []}
try:
    root = ET.parse('/tmp/report.xml').getroot()
    for tc in root.iter("testcase"):
        summary["total"] += 1
        err = tc.find("error")
        fl = tc.find("failure")
        sk = tc.find("skipped")
        name = f"{tc.get('classname', '')}::{tc.get('name', '')}"
        if err is not None:
            summary["errors"] += 1
            st, msg = "error", (err.get("message") or "")[:240]
        elif fl is not None:
            summary["failed"] += 1
            st, msg = "failed", (fl.get("message") or "")[:240]
        elif sk is not None:
            summary["skipped"] += 1
            st, msg = "skipped", ""
        else:
            summary["passed"] += 1
            st, msg = "passed", ""
        if len(summary["cases"]) < 120 or st != "passed":
            summary["cases"].append({"name": name, "status": st, "detail": msg})
except Exception as exc:
    summary["xml_error"] = str(exc)[:200]
sys.stdout.write('\\n__FB_M15_SUM__' + json.dumps(summary) + '\\n')
raise SystemExit(r.returncode)
"""


def run_sandbox_pytest(clone: Path, tests: list[str], *, image_id: str,
                       pythonpath: str = "src", extra_pythonpath: str | None = None,
                       timeout_s: float = 180.0, mem_mb: int = 512,
                       pids_limit: int = 64) -> dict:
    rg._make_tree_readable(clone)
    container = f"firebreak-m15-sbx-{uuid.uuid4().hex[:10]}"
    pp = f"/workspace/{pythonpath}"
    if extra_pythonpath:
        pp = f"{pp}:/workspace/{extra_pythonpath}"
    cmd = [
        "docker", "run", "--name", container,
        "--network", "none",
        "--read-only",
        "--user", "65534:65534",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges:true",
        "--pids-limit", str(pids_limit),
        "--memory", f"{mem_mb}m", "--memory-swap", f"{mem_mb}m",
        "--cpus", "1.0",
        "--ulimit", "nofile=256:256",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
        "--mount", f"type=bind,source={clone.resolve()},target=/workspace,readonly",
        "--workdir", "/workspace",
        "--env", "HOME=/tmp",
        "--env", "TMPDIR=/tmp",
        "--env", "PYTHONDONTWRITEBYTECODE=1",
        "--env", "PYTHONHASHSEED=0",
        "--env", f"PYTHONPATH={pp}",
        "--env", "PATH=/usr/local/bin:/usr/bin:/bin",
        image_id,
        "python", "-c", _CONTAINER_WRAPPER,
        "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider",
        "--junitxml=/tmp/report.xml", *tests,
    ]
    started = time.time()
    try:
        code, out, err, timed_out = rg._bounded_run(cmd, timeout_s=timeout_s, container=container)
    finally:
        subprocess.run(["docker", "rm", "-f", container], capture_output=True, text=True, timeout=10)
    duration = round(time.time() - started, 2)
    clean = out or ""
    summary = {"total": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0, "cases": []}
    if "__FB_M15_SUM__" in clean:
        clean, tail = clean.rsplit("__FB_M15_SUM__", 1)
        line = tail.strip().splitlines()[0] if tail.strip() else "{}"
        summary = json.loads(line)
    failing = [c["name"] for c in summary.get("cases", []) if c["status"] in ("failed", "error")]
    return {
        "tests": list(tests),
        "exit_code": code,
        "timed_out": timed_out,
        "duration_s": duration,
        "summary": {k: summary.get(k, 0) for k in ("total", "passed", "failed", "errors", "skipped")},
        "failing_tests": failing[:40],
        "stdout_tail": clean[-2500:],
        "stderr_tail": (err or "")[-1200:],
        "stdout_full": clean,
        "stderr_full": err or "",
        "isolation": {
            "backend": "docker",
            "image": SANDBOX_IMAGE,
            "image_id": image_id,
            "network": "none",
            "root_filesystem": "read-only",
            "workspace_mount": "read-only",
            "user": "65534:65534",
            "capabilities": "ALL dropped",
            "no_new_privileges": True,
            "pids_limit": pids_limit,
            "memory_limit_mb": mem_mb,
            "cpu_limit": 1.0,
        },
    }


def _extract_final_text(stdout: bytes) -> dict:
    events = []
    for line in stdout.decode("utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    groups: list[tuple[str, list[str]]] = []
    for idx, event in enumerate(events):
        if not isinstance(event, dict):
            continue
        part = event.get("part") if isinstance(event.get("part"), dict) else {}
        if event.get("type") == "text" and part.get("type") == "text" and isinstance(part.get("text"), str):
            mid = str(part.get("messageID") or event.get("messageID") or f"line-{idx}")
            if not groups or groups[-1][0] != mid:
                groups.append((mid, [part["text"]]))
            else:
                groups[-1][1].append(part["text"])
    last_id, chunks = groups[-1] if groups else ("", [])
    return {
        "text": "".join(chunks),
        "method": "last_text_message_group_in_opencode_json_events",
        "final_message_id": last_id,
        "text_event_groups": len(groups),
        "event_count": len(events),
    }


def _extract_json_object(raw: str) -> dict:
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.S)
    if fence:
        text = fence.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
    obj = json.loads(text)
    if not isinstance(obj, dict):
        raise ValueError("Model response root must be a JSON object")
    edits = obj.get("edits")
    if not isinstance(edits, list) or not edits:
        raise ValueError("Model response must include a non-empty 'edits' list")
    rationale = str(obj.get("rationale") or "")[:1000]
    return {"edits": edits, "rationale": rationale}


def _build_diff_from_edits(work: Path, oracle: str, parsed: dict, allowed: list[str]) -> dict:
    with tempfile.TemporaryDirectory(prefix="fb-m15-diff-") as td:
        clone = Path(td) / "clone"
        rg._clone_at(work, oracle, clone)
        seen_files = set()
        for edit in parsed["edits"]:
            if not isinstance(edit, dict):
                raise pg.PatchGateError("Each edit must be a JSON object")
            rel = rg._normalize_rel_path(str(edit.get("file") or ""))
            if rel not in allowed:
                raise pg.PatchGateError(f"Edit targets disallowed file: {rel!r}")
            old = edit.get("old")
            new = edit.get("new")
            if not isinstance(old, str) or not isinstance(new, str) or not old:
                raise pg.PatchGateError("Each edit requires non-empty string 'old' and string 'new'")
            target = rg._assert_safe_target(clone, rel, allowed)
            text = target.read_text(encoding="utf-8")
            count = text.count(old)
            if count != 1:
                raise pg.PatchGateError(f"Edit 'old' for {rel} matched {count} times (must match exactly 1)")
            target.write_text(text.replace(old, new, 1), encoding="utf-8")
            seen_files.add(rel)
        diff = rg._git(clone, "diff", "--no-ext-diff", "--no-color", "--", *sorted(seen_files)).stdout
        if not diff.strip():
            raise pg.PatchGateError("Edits produced an empty diff")
        file_shas = {rel: sha_text((clone / rel).read_text(encoding="utf-8")) for rel in sorted(seen_files)}
        return {
            "patch": diff,
            "patch_sha256": sha_text(diff),
            "changed_files": sorted(seen_files),
            "file_sha256": file_shas,
        }


def _classify_failure(status: str, timed_out: bool, cand: dict | None, full_res: dict | None) -> str:
    if timed_out:
        return "timeout"
    if status == "model_call_or_extraction_failed":
        return "orchestration_or_provider_failure"
    if status == "invalid_model_response":
        return "orchestration_json_extraction"
    if status == "edits_not_applicable":
        return "model_edit_mismatch"
    if not cand:
        return "inconclusive"
    gate = cand.get("gate") or {}
    decision = gate.get("decision")
    if decision == "AWAIT_APPROVAL":
        if full_res and full_res.get("exit_code") != 0:
            return "regression_in_full_suite"
        return "await_approval_verified"
    checks = {c["id"]: c for c in gate.get("checks") or []}
    g3 = checks.get("G3_patch_content") or {}
    if g3.get("status") == "FAIL":
        detail = g3.get("detail") or ""
        if "token" in detail and "auth" in detail:
            return "policy_gate_conservative_keyword"
        return "policy_gate_content_reject"
    g6 = checks.get("G6_allowlisted_tests") or {}
    if g6.get("status") == "FAIL":
        return "model_reasoning_test_failure"
    return "policy_gate_reject"


def _source_context(work: Path, oracle: str, target: dict) -> str:
    rel = target["allowed"][0]
    text = rg._git(work, "show", f"{oracle}:{rel}").stdout
    lines = text.splitlines()
    slices = target.get("source_slices") or [target.get("source_slice", (1, min(len(lines), 180)))]
    chunks = []
    for start, end in slices:
        s = max(1, start)
        e = min(len(lines), end)
        snippet = "\n".join(lines[s - 1 : e])
        chunks.append(f"`{rel}` lines {s}-{e}:\n```python\n{snippet}\n```")
    return "\n\n".join(chunks)


def _build_prompt(work: Path, oracle: str, target: dict, baseline: dict, feedback: dict | None) -> str:
    parts = [
        "You are a careful Python library repair model. Diagnose the reported real regression "
        "at a fixed commit and return a minimal repair as exact text edits. Modify only the "
        "allowed production source file(s). Never edit tests, weaken assertions, add "
        "network/subprocess/credential behavior, or make unrelated changes. "
        "CRITICAL: All required source code and failing test output are embedded verbatim below. "
        "Do NOT call any tools (no bash, read, write, edit, grep, or glob), and do NOT write "
        "files. Reply directly with ONLY valid JSON in your final text message.\n"
        "Each `old` string must be copied byte-for-byte from the source shown below and occur "
        "exactly once; `new` is the exact replacement. Return ONLY valid JSON with keys `edits` "
        "(list of {file, old, new}) and `rationale` (string). Do NOT wrap in markdown or emit a diff.",
        f"Repository: {target['repo_url']} ({target['license']})",
        f"Parent commit: {target['parent']}",
        f"Bug description: {target['bug_description']}",
        f"Allowed production file(s): {', '.join(target['allowed'])}",
        f"Baseline failing test summary: {json.dumps(baseline['summary'])}",
        f"Failing test nodes: {json.dumps(baseline['failing_tests'])}",
        f"Baseline pytest output tail:\n```text\n{baseline['stdout_tail'][-1600:]}\n```",
        f"Relevant production source:\n{_source_context(work, oracle, target)}",
    ]
    if feedback:
        parts.append(
            "Previous attempt failed validation. Use ONLY this automatic failure feedback "
            "to try a different minimal repair:\n"
            f"- Failure class: {feedback.get('failure_class')}\n"
            f"- Error: {feedback.get('error')}\n"
            f"- Targeted test summary: {json.dumps(feedback.get('test_summary'))}\n"
            f"- Failing tests: {json.dumps(feedback.get('failing_tests'))}\n"
            f"- Output tail:\n```text\n{str(feedback.get('stdout_tail') or '')[-1200:]}\n```"
        )
    return "\n\n".join(parts)


def cmd_prepare(_args) -> int:
    image_id = _sandbox_image_id()
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    manifest_targets = []
    for tid, target in TARGETS.items():
        print(f"[prepare] {tid} ({target['repo_name']})...", flush=True)
        repo = Path(target["repo_dir"])
        if not repo.is_dir():
            raise SystemExit(f"Missing cloned repo: {repo}")
        with tempfile.TemporaryDirectory(prefix=f"fb-m15-prep-{tid}-") as td:
            base = Path(td)
            oracle_repo = base / "oracle"
            oracle_info = build_oracle(oracle_repo, target)
            oracle = oracle_info["oracle_commit"]

            # Baseline run (must FAIL at least one regression test).
            base_clone = base / "base_clone"
            rg._clone_at(oracle_repo, oracle, base_clone)
            base_run = run_sandbox_pytest(
                base_clone, target["test_nodes"], image_id=image_id,
                pythonpath=target["pythonpath"],
                extra_pythonpath=target.get("extra_pythonpath"),
                timeout_s=120.0,
            )
            base_stdout = base_run.pop("stdout_full")
            base_stderr = base_run.pop("stderr_full")

            # Upstream fix run (must PASS all selected regression tests).
            fix_clone = base / "fix_clone"
            rg._clone_at(oracle_repo, oracle, fix_clone)
            fix_diff = rg._git(repo, "diff", target["parent"], target["fix"], "--", *target["allowed"]).stdout
            fp = base / "fix.patch"
            fp.write_text(fix_diff, encoding="utf-8")
            rg._git(fix_clone, "apply", "--check", "--whitespace=nowarn", str(fp))
            rg._git(fix_clone, "apply", "--whitespace=nowarn", str(fp))
            fix_run = run_sandbox_pytest(
                fix_clone, target["test_nodes"], image_id=image_id,
                pythonpath=target["pythonpath"],
                extra_pythonpath=target.get("extra_pythonpath"),
                timeout_s=120.0,
            )
            fix_stdout = fix_run.pop("stdout_full")
            fix_stderr = fix_run.pop("stderr_full")

        tdir = OUT_ROOT / tid
        tdir.mkdir(parents=True, exist_ok=True)
        (tdir / "baseline.stdout.log").write_text(base_stdout, encoding="utf-8")
        (tdir / "baseline.stderr.log").write_text(base_stderr, encoding="utf-8")
        (tdir / "upstream_fix.stdout.log").write_text(fix_stdout, encoding="utf-8")
        (tdir / "upstream_fix.stderr.log").write_text(fix_stderr, encoding="utf-8")
        record = {
            "id": tid,
            "repo_name": target["repo_name"],
            "repo_url": target["repo_url"],
            "license": target["license"],
            "category": target["category"],
            "reference": target["reference"],
            "parent_commit": target["parent"],
            "fix_commit": target["fix"],
            "oracle_commit": oracle,
            "overlay_diff_sha256": oracle_info["overlay_diff_sha256"],
            "allowed_files": target["allowed"],
            "test_files": target["test_files"],
            "test_nodes": target["test_nodes"],
            "full_suite_targets": target["full_suite_targets"],
            "pythonpath": target["pythonpath"],
            "bug_description": target["bug_description"],
            "baseline": base_run,
            "upstream_fix_check": fix_run,
            "baseline_fails_as_expected": base_run["summary"]["failed"] > 0 or base_run["summary"]["errors"] > 0,
            "upstream_fix_passes_as_expected": (
                fix_run["exit_code"] == 0
                and fix_run["summary"]["failed"] == 0
                and fix_run["summary"]["errors"] == 0
                and fix_run["summary"]["total"] > 0
            ),
        }
        write_json(tdir / "target.json", record)
        manifest_targets.append(record)
        print(json.dumps({
            "target": tid,
            "baseline": base_run["summary"],
            "baseline_fails": record["baseline_fails_as_expected"],
            "upstream_fix": fix_run["summary"],
            "upstream_passes": record["upstream_fix_passes_as_expected"],
        }), flush=True)

    manifest = {
        "schema_version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mission": "Mission 15",
        "model_requested": MODEL,
        "prompt_version": PROMPT_VERSION,
        "sandbox_image": SANDBOX_IMAGE,
        "sandbox_image_id": image_id,
        "pinned_sandbox_packages": {
            "pytest": "9.2.0",
            "iniconfig": "2.3.1",
            "pluggy": "1.7.0",
            "Pygments": "2.21.1",
            "freezegun": "1.5.5",
            "python-dateutil": "4.0.0",
            "tzdata": "2026.6",
        },
        "target_count": len(manifest_targets),
        "independent_repo_count": len({t["repo_name"] for t in manifest_targets}),
        "targets": manifest_targets,
    }
    write_json(OUT_ROOT / "manifest.json", manifest)
    ok = all(t["baseline_fails_as_expected"] and t["upstream_fix_passes_as_expected"] for t in manifest_targets)
    return 0 if ok else 2


def cmd_attempt(args) -> int:
    tid = args.target
    if tid not in TARGETS:
        raise SystemExit(f"Unknown target: {tid}")
    target = TARGETS[tid]
    tdir = OUT_ROOT / tid
    tr = json.loads((tdir / "target.json").read_text(encoding="utf-8"))
    if not tr["baseline_fails_as_expected"] or not tr["upstream_fix_passes_as_expected"]:
        raise SystemExit(f"Target {tid} did not pass oracle prepare check")
    attempt_dir = tdir / f"attempt-{args.number}"
    if attempt_dir.exists():
        raise SystemExit(f"Refusing to overwrite immutable {attempt_dir}")
    attempt_dir.mkdir(parents=True)

    image_id = _sandbox_image_id()
    feedback = None
    if args.feedback_from:
        prev = json.loads((tdir / f"attempt-{args.feedback_from}" / "attempt_result.json").read_text(encoding="utf-8"))
        cand = prev.get("candidate") or {}
        proof = cand.get("test_proof") or {}
        feedback = {
            "failure_class": prev.get("failure_class"),
            "error": prev.get("error") or proof.get("skipped_reason"),
            "test_summary": proof.get("summary"),
            "failing_tests": [x.get("name") for x in proof.get("cases", []) if x.get("status") != "passed"],
            "stdout_tail": proof.get("stdout_tail") or prev.get("raw_response_excerpt"),
        }

    started = time.time()
    with tempfile.TemporaryDirectory(prefix=f"fb-m15-run-{tid}-") as td:
        base = Path(td)
        oracle_repo = base / "oracle"
        info = build_oracle(oracle_repo, target)
        oracle = info["oracle_commit"]
        if oracle != tr["oracle_commit"]:
            raise SystemExit(f"Oracle commit mismatch: {oracle} != {tr['oracle_commit']}")
        prompt = _build_prompt(oracle_repo, oracle, target, tr["baseline"], feedback)
        (attempt_dir / "prompt.txt").write_text(prompt, encoding="utf-8")
        with tempfile.TemporaryDirectory(prefix="fb-m15-cwd-") as cwd:
            cmd = [
                OPENCODE_BIN, "run", "--pure", "--dir", cwd, "--agent", "plan",
                "--model", MODEL, "--format", "json",
                "--title", f"Firebreak M15 {tid} a{args.number}", prompt,
            ]
            write_json(attempt_dir / "request.json", {
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "target": tid,
                "attempt": args.number,
                "model_requested": MODEL,
                "prompt_version": PROMPT_VERSION,
                "prompt_sha256": sha_text(prompt),
                "oracle_commit": oracle,
                "parent_commit": target["parent"],
                "feedback_from": args.feedback_from,
                "timeout_s": args.timeout,
                "isolated_dir_flag": True,
            })
            try:
                proc = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=args.timeout)
                rc, stdout, stderr, timed_out = proc.returncode, proc.stdout, proc.stderr, False
            except subprocess.TimeoutExpired as exc:
                rc, stdout, stderr, timed_out = None, exc.stdout or b"", exc.stderr or b"", True

        (attempt_dir / "raw_opencode_stdout.jsonl").write_bytes(stdout)
        (attempt_dir / "raw_opencode_stderr.txt").write_bytes(stderr)
        extracted = _extract_final_text(stdout)
        content = extracted["text"]
        (attempt_dir / "raw_model_response.txt").write_text(content, encoding="utf-8")
        meta = {
            "completed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "command_exit_code": rc,
            "timed_out": timed_out,
            "timeout_s": args.timeout,
            "raw_stdout_sha256": sha_bytes(stdout),
            "raw_model_response_sha256": sha_text(content),
            "raw_model_response_chars": len(content),
            "extraction": extracted,
        }
        write_json(attempt_dir / "response_metadata.json", meta)

        base_res = {
            "target_id": tid,
            "repo_name": target["repo_name"],
            "license": target["license"],
            "category": target["category"],
            "attempt": args.number,
            "model_requested": MODEL,
            "prompt_version": PROMPT_VERSION,
            "parent_commit": target["parent"],
            "oracle_commit": oracle,
            "fix_commit": target["fix"],
            "sandbox_image": SANDBOX_IMAGE,
            "sandbox_image_id": image_id,
            "response_metadata": meta,
        }

        if timed_out or rc != 0 or not content.strip():
            status = "model_call_or_extraction_failed"
            err = "opencode call timed out" if timed_out else f"opencode exited {rc} or returned empty text"
            res = dict(base_res, status=status, error=err,
                       failure_class=_classify_failure(status, timed_out, None, None),
                       raw_response_excerpt=content[-1200:],
                       runtime_s=round(time.time() - started, 2))
            write_json(attempt_dir / "attempt_result.json", res)
            print(json.dumps({k: res[k] for k in ("target_id", "attempt", "status", "failure_class", "error", "runtime_s")}, indent=2))
            return 1

        try:
            parsed = _extract_json_object(content)
        except Exception as exc:
            status = "invalid_model_response"
            res = dict(base_res, status=status, error=f"JSON parse failed: {exc}",
                       failure_class=_classify_failure(status, False, None, None),
                       raw_response_excerpt=content[-1200:],
                       runtime_s=round(time.time() - started, 2))
            write_json(attempt_dir / "attempt_result.json", res)
            print(json.dumps({k: res[k] for k in ("target_id", "attempt", "status", "failure_class", "error", "runtime_s")}, indent=2))
            return 1

        write_json(attempt_dir / "model_edits.json", parsed)
        try:
            generated = _build_diff_from_edits(oracle_repo, oracle, parsed, target["allowed"])
        except (pg.PatchGateError, rg.RepoGuardError) as exc:
            status = "edits_not_applicable"
            res = dict(base_res, status=status, error=str(exc),
                       failure_class=_classify_failure(status, False, None, None),
                       runtime_s=round(time.time() - started, 2))
            write_json(attempt_dir / "attempt_result.json", res)
            print(json.dumps({k: res[k] for k in ("target_id", "attempt", "status", "failure_class", "error", "runtime_s")}, indent=2))
            return 1

        (attempt_dir / "generated.patch").write_text(generated["patch"], encoding="utf-8")
        write_json(attempt_dir / "generation.json", {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "requested_model": MODEL,
            "prompt_version": PROMPT_VERSION,
            "raw_response_sha256": sha_text(content),
            "generated_patch_sha256": generated["patch_sha256"],
            "changed_files": generated["changed_files"],
            "changed_file_sha256": generated["file_sha256"],
            "manual_rewrite": False,
        })

        # Note: for itsdangerous, tests import sibling test_itsdangerous modules;
        # run Patch Gate with pythonpath="src" (and if needed verify full suite with both).
        gate = pg.run_patch_gate(
            oracle_repo, base_ref=oracle, tests=target["test_nodes"],
            allowed_paths=target["allowed"], pythonpath=target["pythonpath"],
            candidates=[{
                "id": f"m15-{tid[:20]}-a{args.number}",
                "patch": generated["patch"],
                "rationale": parsed["rationale"],
                "source": f"Big Pickle via OpenCode ({MODEL}); Mission 15 attempt {args.number}",
            }],
            out_dir=attempt_dir / "gate",
            timeout_s=120.0,
            isolation="docker",
            repo_label=f"{target['repo_name']} {tid} at {target['parent'][:12]}",
            run_id=f"m15-{tid}-a{args.number}",
        )
        write_json(attempt_dir / "gate_result.json", gate)
        cand = gate["candidates"][0]

        full_res = None
        if cand["decision"] == "AWAIT_APPROVAL":
            fc = base / "full_clone"
            rg._clone_at(oracle_repo, oracle, fc)
            pf = base / "cand.patch"
            pf.write_text(generated["patch"], encoding="utf-8")
            rg._git(fc, "apply", "--check", "--whitespace=nowarn", str(pf))
            rg._git(fc, "apply", "--whitespace=nowarn", str(pf))
            full_res = run_sandbox_pytest(
                fc, target["full_suite_targets"], image_id=image_id,
                pythonpath=target["pythonpath"],
                extra_pythonpath=target.get("extra_pythonpath"),
                timeout_s=240.0, mem_mb=512,
            )
            (attempt_dir / "full_suite.stdout.log").write_text(full_res.pop("stdout_full"), encoding="utf-8")
            (attempt_dir / "full_suite.stderr.log").write_text(full_res.pop("stderr_full"), encoding="utf-8")

        failure_class = _classify_failure("validated", False, cand, full_res)
        res = dict(
            base_res,
            status="validated",
            error=cand.get("test_proof", {}).get("skipped_reason"),
            failure_class=failure_class,
            generated_patch_sha256=generated["patch_sha256"],
            candidate=cand,
            full_suite=full_res,
            runtime_s=round(time.time() - started, 2),
        )
        write_json(attempt_dir / "attempt_result.json", res)
        print(json.dumps({
            "target_id": tid,
            "attempt": args.number,
            "decision": cand["decision"],
            "state": cand["state"],
            "failure_class": failure_class,
            "targeted": cand["test_proof"]["summary"],
            "full_suite": full_res["summary"] if full_res else None,
            "patch_sha256": generated["patch_sha256"][:16],
            "approved": cand["approved"],
            "source_repo_changed": cand["source_repo_changed"],
            "runtime_s": res["runtime_s"],
        }, indent=2), flush=True)
        return 0 if cand["decision"] == "AWAIT_APPROVAL" else 3


def cmd_summary(_args) -> int:
    manifest = json.loads((OUT_ROOT / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for target in manifest["targets"]:
        tid = target["id"]
        tdir = OUT_ROOT / tid
        attempts = []
        for n in (1, 2):
            ap = tdir / f"attempt-{n}" / "attempt_result.json"
            if not ap.exists():
                continue
            r = json.loads(ap.read_text(encoding="utf-8"))
            cand = r.get("candidate") or {}
            gate = cand.get("gate") or {}
            proof = cand.get("test_proof") or {}
            fs = r.get("full_suite") or {}
            attempts.append({
                "attempt": n,
                "status": r.get("status"),
                "failure_class": r.get("failure_class"),
                "decision": gate.get("decision"),
                "state": cand.get("state"),
                "approved": cand.get("approved") is True,
                "source_repo_changed": cand.get("source_repo_changed"),
                "generated_patch_sha256": r.get("generated_patch_sha256"),
                "targeted_summary": proof.get("summary"),
                "full_suite_summary": fs.get("summary") if fs else None,
                "full_suite_exit_code": fs.get("exit_code") if fs else None,
                "timed_out": (r.get("response_metadata") or {}).get("timed_out") is True,
                "runtime_s": r.get("runtime_s"),
                "patch_text": cand.get("patch_text") or "",
                "rationale": cand.get("rationale") or "",
                "changed_files": cand.get("changed_files") or [],
                "gate_checks": gate.get("checks") or [],
                "hash_chain": cand.get("hash_chain"),
                "incident": cand.get("incident"),
                "error": r.get("error"),
            })
        rows.append({
            "id": tid,
            "repo_name": target["repo_name"],
            "repo_url": target["repo_url"],
            "license": target["license"],
            "category": target["category"],
            "reference": target["reference"],
            "parent_commit": target["parent_commit"],
            "oracle_commit": target["oracle_commit"],
            "fix_commit": target["fix_commit"],
            "allowed_files": target["allowed_files"],
            "bug_description": target["bug_description"],
            "baseline_summary": target["baseline"]["summary"],
            "baseline_failing_tests": target["baseline"]["failing_tests"],
            "upstream_fix_summary": target["upstream_fix_check"]["summary"],
            "attempts": attempts,
        })
    summary = {
        "schema_version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "model": MODEL,
        "prompt_version": PROMPT_VERSION,
        "sandbox_image": manifest["sandbox_image"],
        "sandbox_image_id": manifest["sandbox_image_id"],
        "totals": {
            "targets": len(rows),
            "independent_repos": len({r["repo_name"] for r in rows}),
            "categories": len({r["category"] for r in rows}),
            "attempts": sum(len(r["attempts"]) for r in rows),
            "patches_generated": sum(1 for r in rows for a in r["attempts"] if a["generated_patch_sha256"]),
            "targets_awaiting_approval": sum(1 for r in rows if any(a["decision"] == "AWAIT_APPROVAL" for a in r["attempts"])),
            "targets_full_suite_passed": sum(
                1 for r in rows if any(
                    a["decision"] == "AWAIT_APPROVAL" and a["full_suite_exit_code"] == 0
                    for a in r["attempts"]
                )
            ),
            "targets_rejected_or_failed": sum(1 for r in rows if not any(a["decision"] == "AWAIT_APPROVAL" for a in r["attempts"])),
            "attempts_timed_out": sum(1 for r in rows for a in r["attempts"] if a["timed_out"]),
            "approved": sum(1 for r in rows for a in r["attempts"] if a["approved"]),
            "source_repos_changed": sum(1 for r in rows for a in r["attempts"] if a["source_repo_changed"] is True),
        },
        "targets": rows,
    }
    write_json(OUT_ROOT / "summary.json", summary)
    print(json.dumps(summary["totals"], indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prepare").set_defaults(func=cmd_prepare)
    at = sub.add_parser("attempt")
    at.add_argument("target")
    at.add_argument("number", type=int, choices=[1, 2])
    at.add_argument("--feedback-from", type=int, default=None)
    at.add_argument("--timeout", type=float, default=240.0)
    at.set_defaults(func=cmd_attempt)
    sub.add_parser("summary").set_defaults(func=cmd_summary)
    ns = ap.parse_args()
    return ns.func(ns)


if __name__ == "__main__":
    raise SystemExit(main())
