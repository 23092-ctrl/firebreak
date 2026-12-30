#!/usr/bin/env python3
"""Controlled two-attempt Big Pickle trial through OpenCode on one pinned OSS regression."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from firebreak import patch_gate as pg
from firebreak import repo_guard as rg
from firebreak.runtime import ROOT
import mission12_common as c
import mission12_ai_oss as m12

OUT = ROOT / "results" / "mission12_big_pickle_trial"
TARGET = "wheel_name_newline"
MODEL = "opencode/big-pickle"
OPENCODE_BIN = "opencode"


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _opencode_inventory() -> dict:
    models = subprocess.run([OPENCODE_BIN, "models"], capture_output=True, text=True, timeout=30)
    version = subprocess.run([OPENCODE_BIN, "--version"], capture_output=True, text=True, timeout=30)
    names = [x.strip() for x in models.stdout.splitlines() if x.strip()]
    return dict(
        command=f"{OPENCODE_BIN} models",
        exit_code=models.returncode,
        available_models=names,
        big_pickle_available=MODEL in names,
        version=version.stdout.strip(),
    )


def _prompt_text(target: dict, baseline: dict, work: Path, feedback: dict | None) -> tuple[str, list[dict]]:
    messages = m12._prompt_messages(work, target, baseline, feedback=feedback)
    system = messages[0]["content"]
    user = messages[1]["content"]
    return system + "\n\n" + user, messages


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
    text = "".join(chunks)
    return dict(text=text, method="last_text_message_group_in_opencode_json_events",
                final_message_id=last_id, text_event_groups=len(groups),
                event_count=len(events))


def _collect_ids(value, found: dict) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            if k in ("modelID", "providerID", "model") and isinstance(v, str) and len(v) < 200:
                found.setdefault(k, set()).add(v)
            _collect_ids(v, found)
    elif isinstance(value, list):
        for v in value:
            _collect_ids(v, found)


def _observed_ids(stdout: bytes) -> dict:
    found: dict[str, set[str]] = {}
    events = []
    for line in stdout.decode("utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        events.append(obj)
        _collect_ids(obj, found)
    return dict(event_types=sorted({str(e.get("type")) for e in events if isinstance(e, dict)}),
                model_identifiers={k: sorted(v) for k, v in found.items()})


def _out(args) -> Path:
    return Path(args.out) if getattr(args, "out", None) else OUT


def cmd_inventory(args) -> int:
    out = _out(args)
    out.mkdir(parents=True, exist_ok=True)
    if (out / "inventory.json").exists():
        raise SystemExit("inventory.json already exists; refusing to overwrite")
    inv = _opencode_inventory()
    inv["captured_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    c.write_json(out / "inventory.json", inv)
    print(json.dumps(inv, indent=2))
    return 0 if inv["big_pickle_available"] else 2


def cmd_attempt(args) -> int:
    if args.number not in (1, 2):
        raise SystemExit("only two genuine attempts are allowed")
    if args.number == 2 and not args.feedback_from:
        raise SystemExit("attempt 2 requires --feedback-from 1")
    inv = _opencode_inventory()
    if not inv["big_pickle_available"]:
        raise SystemExit(f"{MODEL} is not available through OpenCode: {inv}")
    m12._check_preservation()
    out = _out(args)
    target_id = args.target
    out.mkdir(parents=True, exist_ok=True)
    target = c.target_with_nodes(target_id)
    out_dir = c.target_dir(target_id)
    tr = json.loads((out_dir / "target.json").read_text())
    baseline = json.loads((out_dir / "baseline_proof.json").read_text())
    if not tr.get("baseline_fails_selected_regression_tests") or not tr.get("upstream_fix_passes_selected_tests"):
        raise SystemExit("target baseline or upstream-fix validation did not pass")
    attempt_dir = out / f"attempt-{args.number}"
    if attempt_dir.exists():
        raise SystemExit(f"refusing to overwrite immutable {attempt_dir}")
    attempt_dir.mkdir(parents=True)
    started = time.time()
    repo = Path("/tmp/firebreak-m9-oss/packaging")
    parent = rg._resolve_base(repo, target["parent"])
    fix = rg._resolve_base(repo, target["fix"])
    feedback = None
    if args.feedback_from:
        prev = out / f"attempt-{args.feedback_from}" / "attempt_result.json"
        if not prev.exists():
            raise SystemExit(f"missing previous result: {prev}")
        p = json.loads(prev.read_text())
        cand = p.get("candidate") or {}
        proof = cand.get("test_proof") or {}
        feedback = dict(
            error=p.get("error") or cand.get("skipped_reason") or "previous attempt did not pass",
            test_summary=proof.get("summary"),
            stdout_tail=proof.get("stdout_tail") or p.get("raw_response_excerpt"),
            failing_tests=[x.get("name") for x in proof.get("cases", []) if x.get("status") != "passed"],
        )
    with tempfile.TemporaryDirectory(prefix="firebreak-m12-bp-oracle-") as td:
        work = Path(td) / "packaging-oracle"
        info = c.build_oracle(work, repo, parent, fix, target["test_files"])
        oracle = info["oracle_commit"]
        if oracle != tr["oracle_commit"]:
            raise SystemExit(f"oracle mismatch: {oracle} != {tr['oracle_commit']}")
        prompt, messages = _prompt_text(target, baseline, work, feedback)
        title = f"Firebreak Mission 12 Big Pickle attempt {args.number}"
        cmd = [
            OPENCODE_BIN, "run", "--pure", "--agent", "plan", "--model", MODEL,
            "--format", "json", "--title", title, prompt,
        ]
        request = dict(
            generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            attempt=args.number, target=target_id, model_requested=MODEL,
            command=cmd[:9], prompt_argument_sha256=_sha_bytes(prompt.encode()),
            prompt_argument_chars=len(prompt), messages=messages,
            messages_sha256=c.sha256_text(json.dumps(messages, sort_keys=True)),
            target_context=dict(parent=parent, fix=fix, oracle_commit=oracle,
                                allowed=target["allowed"], bug_description=target["bug_description"]),
            baseline_summary=baseline["summary"], baseline_failing_tests=baseline["failing_tests"],
            feedback_used=bool(feedback), feedback_from=args.feedback_from,
            opencode_inventory=inv,
        )
        c.write_json(attempt_dir / "request.json", request)
        (attempt_dir / "prompt.txt").write_text(prompt)
        with tempfile.TemporaryDirectory(prefix="firebreak-m12-bp-cwd-") as cwd:
            try:
                proc = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=args.timeout)
                rc, stdout, stderr, timed_out = proc.returncode, proc.stdout, proc.stderr, False
            except subprocess.TimeoutExpired as e:
                rc = None
                stdout = e.stdout or b""
                stderr = e.stderr or b""
                timed_out = True
        (attempt_dir / "raw_opencode_stdout.jsonl").write_bytes(stdout)
        (attempt_dir / "raw_opencode_stderr.txt").write_bytes(stderr)
        extracted = _extract_final_text(stdout)
        content = extracted["text"]
        (attempt_dir / "raw_model_response.txt").write_text(content)
        meta = dict(
            completed_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            command_exit_code=rc, timed_out=timed_out, timeout_s=args.timeout,
            raw_stdout_sha256=_sha_bytes(stdout), raw_stderr_sha256=_sha_bytes(stderr),
            raw_model_response_sha256=c.sha256_text(content),
            raw_model_response_chars=len(content), extraction=extracted,
            observed=_observed_ids(stdout),
        )
        c.write_json(attempt_dir / "response_metadata.json", meta)
        base_result = dict(attempt=args.number, target=target_id, model_requested=MODEL,
                           oracle_commit=oracle, response_metadata=meta)
        if timed_out or rc != 0 or not content.strip():
            err = ("opencode call timed out" if timed_out else
                   f"opencode exited {rc} or returned no final text")
            result = dict(base_result, status="model_call_or_extraction_failed", error=err,
                          raw_response_excerpt=content[-1200:])
            c.write_json(attempt_dir / "attempt_result.json", result)
            print(json.dumps(result, indent=2))
            return 1
        try:
            parsed = m12._parse_model_edits(content, target["allowed"])
        except pg.PatchGateError as e:
            result = dict(base_result, status="invalid_model_response",
                          error=f"model response rejected before diff generation: {e}",
                          raw_response_excerpt=content[-1200:])
            c.write_json(attempt_dir / "attempt_result.json", result)
            print(json.dumps(result, indent=2))
            return 1
        c.write_json(attempt_dir / "model_edits.json", parsed)
        try:
            generated = m12._build_diff_from_edits(work, oracle, parsed, target["allowed"])
        except pg.PatchGateError as e:
            result = dict(base_result, status="edits_not_applicable",
                          error=f"model edits could not be serialized into a safe diff: {e}",
                          model_edits=parsed)
            c.write_json(attempt_dir / "attempt_result.json", result)
            print(json.dumps(result, indent=2))
            return 1
        (attempt_dir / "generated.patch").write_text(generated["patch"])
        generation = dict(
            generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            origin="Big Pickle via OpenCode; exact parsed model edits serialized by deterministic Firebreak git diff",
            requested_model=MODEL, raw_response_sha256=c.sha256_text(content),
            generated_patch_sha256=generated["patch_sha256"],
            changed_files=generated["changed_files"], changed_file_sha256=generated["file_sha256"],
            model_edits_sha256=c.sha256_text(json.dumps(parsed, sort_keys=True)),
            manual_rewrite=False,
        )
        c.write_json(attempt_dir / "generation.json", generation)
        gate = pg.run_patch_gate(
            work, base_ref=oracle, tests=target["test_nodes"], allowed_paths=target["allowed"],
            pythonpath="src", candidates=[dict(
                id=f"bp-{target_id[:24]}-a{args.number}",
                patch=generated["patch"], rationale=parsed["rationale"],
                source=f"Big Pickle via OpenCode ({MODEL}); Mission 12 trial attempt {args.number}",
            )], out_dir=attempt_dir / "gate", timeout_s=args.timeout,
            isolation="docker", repo_label=f"pypa/packaging {target_id} at {parent} (Big Pickle attempt)",
            run_id=f"m12-big-pickle-{target_id}-attempt-{args.number}",
        )
        c.write_json(attempt_dir / "gate_result.json", gate)
        cand = gate["candidates"][0]
        result = dict(
            status="validated", error=cand.get("skipped_reason"), candidate=cand,
            baseline_summary=baseline["summary"], baseline_failing_tests=baseline["failing_tests"],
            generated_patch_sha256=generated["patch_sha256"],
            target=dict(id=target_id, repository=c.REPO_URL, parent=parent, fix=fix, oracle_commit=oracle),
            script_runtime_s=round(time.time() - started, 2),
        )
        if cand["decision"] == "AWAIT_APPROVAL":
            result["broader_tests"] = m12._run_broader_tests(
                work, oracle, generated["patch"], attempt_dir, target["test_files"], args.timeout)
            result["full_suite"] = m12._run_broader_tests(
                work, oracle, generated["patch"], attempt_dir, ["tests"], max(args.timeout, 180.0),
                prefix="full_suite")
        c.write_json(attempt_dir / "attempt_result.json", result)
        print(json.dumps(dict(
            status=result["status"], decision=cand["decision"],
            tests=cand["test_proof"]["summary"], changed_files=cand["changed_files"],
            patch_hash=cand["patch_hash"],
            relevance=[x for x in cand["structural_checks"] if x["id"] == "G8_change_relevance"],
            broader_tests=(result.get("broader_tests") or {}).get("summary"),
            full_suite=(result.get("full_suite") or {}).get("summary"),
        ), indent=2))
        return 0 if cand["decision"] == "AWAIT_APPROVAL" else 3


def cmd_resume_gate(args) -> int:
    if args.number not in (1, 2):
        raise SystemExit("attempt number must be 1 or 2")
    out = _out(args)
    target_id = args.target
    target = c.target_with_nodes(target_id)
    out_dir = c.target_dir(target_id)
    tr = json.loads((out_dir / "target.json").read_text())
    baseline = json.loads((out_dir / "baseline_proof.json").read_text())
    attempt_dir = out / f"attempt-{args.number}"
    if (attempt_dir / "attempt_result.json").exists() or (attempt_dir / "gate_result.json").exists():
        raise SystemExit("attempt result or gate result already exists; refusing to overwrite")
    generation_path = attempt_dir / "generation.json"
    patch_path = attempt_dir / "generated.patch"
    if not generation_path.exists() or not patch_path.exists():
        raise SystemExit("saved model generation artifacts are missing")
    generation = json.loads(generation_path.read_text())
    patch = patch_path.read_text()
    parsed = json.loads((attempt_dir / "model_edits.json").read_text())
    if _sha_bytes(patch.encode()) != generation.get("generated_patch_sha256"):
        raise SystemExit("saved patch does not match generation digest")
    m12._check_preservation()
    started = time.time()
    repo = Path("/tmp/firebreak-m9-oss/packaging")
    parent = rg._resolve_base(repo, target["parent"])
    fix = rg._resolve_base(repo, target["fix"])
    with tempfile.TemporaryDirectory(prefix="firebreak-m12-bp-resume-") as td:
        work = Path(td) / "packaging-oracle"
        info = c.build_oracle(work, repo, parent, fix, target["test_files"])
        oracle = info["oracle_commit"]
        if oracle != tr["oracle_commit"]:
            raise SystemExit(f"oracle mismatch: {oracle} != {tr['oracle_commit']}")
        gate = pg.run_patch_gate(
            work, base_ref=oracle, tests=target["test_nodes"], allowed_paths=target["allowed"],
            pythonpath="src", candidates=[dict(
                id=f"bp-{target_id[:24]}-a{args.number}",
                patch=patch, rationale=parsed["rationale"],
                source=f"Big Pickle via OpenCode ({MODEL}); Mission 12 trial attempt {args.number}",
            )], out_dir=attempt_dir / "gate", timeout_s=args.timeout,
            isolation="docker", repo_label=f"pypa/packaging {target_id} at {parent} (Big Pickle attempt)",
            run_id=f"m12-big-pickle-{target_id}-attempt-{args.number}",
        )
        c.write_json(attempt_dir / "gate_result.json", gate)
        cand = gate["candidates"][0]
        result = dict(
            status="validated", error=cand.get("skipped_reason"), candidate=cand,
            baseline_summary=baseline["summary"], baseline_failing_tests=baseline["failing_tests"],
            generated_patch_sha256=generation["generated_patch_sha256"],
            target=dict(id=target_id, repository=c.REPO_URL, parent=parent, fix=fix, oracle_commit=oracle),
            script_runtime_s=round(time.time() - started, 2),
            resumed_deterministic_validation=True,
        )
        if cand["decision"] == "AWAIT_APPROVAL":
            result["broader_tests"] = m12._run_broader_tests(
                work, oracle, patch, attempt_dir, target["test_files"], args.timeout)
            result["full_suite"] = m12._run_broader_tests(
                work, oracle, patch, attempt_dir, ["tests"], max(args.timeout, 180.0),
                prefix="full_suite")
        c.write_json(attempt_dir / "attempt_result.json", result)
        print(json.dumps(dict(
            status=result["status"], decision=cand["decision"],
            tests=cand["test_proof"]["summary"], changed_files=cand["changed_files"],
            patch_hash=cand["patch_hash"],
            relevance=[x for x in cand["structural_checks"] if x["id"] == "G8_change_relevance"],
            broader_tests=(result.get("broader_tests") or {}).get("summary"),
            full_suite=(result.get("full_suite") or {}).get("summary"),
        ), indent=2))
        return 0 if cand["decision"] == "AWAIT_APPROVAL" else 3


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    inv = sub.add_parser("inventory")
    inv.add_argument("--out", default="")
    inv.set_defaults(func=cmd_inventory)
    a = sub.add_parser("attempt")
    a.add_argument("--target", default=TARGET)
    a.add_argument("--out", default="")
    a.add_argument("number", type=int, choices=[1, 2])
    a.add_argument("--feedback-from", type=int, default=None)
    a.add_argument("--timeout", type=float, default=300.0)
    a.set_defaults(func=cmd_attempt)
    r = sub.add_parser("resume-gate")
    r.add_argument("number", type=int, choices=[1, 2])
    r.add_argument("--target", default=TARGET)
    r.add_argument("--out", default="")
    r.add_argument("--timeout", type=float, default=300.0)
    r.set_defaults(func=cmd_resume_gate)
    ns = ap.parse_args()
    return ns.func(ns)


if __name__ == "__main__":
    raise SystemExit(main())
