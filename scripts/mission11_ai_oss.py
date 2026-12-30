#!/usr/bin/env python3
"""Mission 11: AI-generated real OSS multi-file remediation experiment.

Uses the existing local Ollama model configuration (qwen2.5:3b), preserves the
raw model response and parsed edits per immutable attempt, derives a unified
diff from those edits without manually rewriting them, and sends the diff
through Firebreak's real multi-file Patch Gate and Docker sandbox.

Usage:
  .venv/bin/python scripts/mission11_ai_oss.py baseline --repo /tmp/firebreak-m9-oss/packaging
  .venv/bin/python scripts/mission11_ai_oss.py attempt 1 --repo /tmp/firebreak-m9-oss/packaging
  .venv/bin/python scripts/mission11_ai_oss.py approval 1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from firebreak import patch_gate as pg
from firebreak import repo_guard as rg
from firebreak import repo_llm as rl
from firebreak.runtime import ROOT
import mission11_common as c

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["edits", "rationale"],
    "properties": {
        "edits": {
            "type": "array", "minItems": 1, "maxItems": 6,
            "items": {
                "type": "object", "additionalProperties": False,
                "required": ["file", "old", "new"],
                "properties": {
                    "file": {"type": "string", "enum": c.ALLOWED},
                    "old": {"type": "string", "minLength": 1, "maxLength": 4000},
                    "new": {"type": "string", "maxLength": 4000},
                },
            },
        },
        "rationale": {"type": "string", "minLength": 1, "maxLength": 1200},
    },
}
SYSTEM_PROMPT = (
    "You are a careful Python library repair model. Diagnose a real regression at a fixed commit "
    "and return a minimal repair as exact text edits. Modify only the allowed production source "
    "files. Never edit tests, weaken assertions, add network/subprocess/credential behavior, or make "
    "unrelated changes. Return only JSON matching the schema. Each `old` string must be copied "
    "byte-for-byte from the current allowed source file and occur exactly once; `new` is the exact "
    "replacement. Both source files may need coordinated changes. Preserve public behavior, custom "
    "message= handling, source/span metadata, pickling, and existing tests."
)


def _model_record() -> dict:
    rec = rl.model_record(rl.MODEL_DEFAULT, rl.BASE_DEFAULT)
    return dict(
        provider="ollama", model=rl.MODEL_DEFAULT, endpoint=rl.BASE_DEFAULT,
        options=dict(rl.MODEL_OPTIONS), keep_alive=rl.KEEP_ALIVE,
        timeout_s=rl.OLLAMA_TIMEOUT_S, fallback="none", available=rec.get("available"),
        tags_record=rec.get("model_record"), tags_error=rec.get("error"),
    )


def _prompt_messages(work: Path, parent: str, baseline: dict, feedback: dict | None = None) -> list[dict]:
    ctx = c.source_context(work, parent)
    failing = "\n\n".join(f"```python\n{t}\n```" for t in ctx["failing_tests"])
    existing = "\n\n".join(f"```python\n{t}\n```" for t in ctx["existing_tests"])
    source = "\n\n".join(
        f"`{path}` (allowed):\n```python\n{text}\n```" for path, text in ctx["classes"].items()
    )
    feedback_text = ""
    if feedback:
        feedback_text = (
            "\nThe previous attempt failed validation. Use only this failure feedback to try a "
            "different repair; do not repeat the same invalid edit blindly.\n"
            f"Previous error: {feedback.get('error')}\n"
            f"Previous test summary: {json.dumps(feedback.get('test_summary'), sort_keys=True)}\n"
            f"Previous failing tests: {json.dumps(feedback.get('failing_tests'), sort_keys=True)}\n"
            f"Previous output tail:\n```text\n{str(feedback.get('stdout_tail', ''))[-1800:]}\n```\n"
        )
    user = f"""Repository: {c.REPO_URL}
Regression commit: {parent}
This is a real upstream regression at this exact commit. The test oracle contains the upstream regression tests below and no production fix. Do not edit any test file.

Failing regression tests (must pass after the repair):
{failing}

Relevant production source at the regression commit:
{source}

Baseline at this commit: {json.dumps(baseline.get('summary'), sort_keys=True)}; failing nodes: {json.dumps(baseline.get('failing_tests'), sort_keys=True)}.
Baseline output tail:
```text
{str(baseline.get('stdout_tail', ''))[-2500:]}
```

Existing tests that must keep passing (do not regress):
{existing}

Allowed production files (only these may change):
- {c.ALLOWED[0]}
- {c.ALLOWED[1]}
{feedback_text}
Task: analyze the defect and generate the minimal coordinated repair across the allowed production files. Keep all existing behavior and tests passing. Do not modify tests, metadata, dependencies, or any file outside the allowed list.

Return JSON with:
- `edits`: one or more exact replacements, each with `file`, `old`, and `new`; `old` must be a byte-for-byte substring occurring exactly once in the current allowed source file.
- `rationale`: concise explanation of the root cause and repair.
Do not return a unified diff and do not wrap the JSON in markdown."""
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def _ollama_chat(messages: list[dict], schema: dict) -> tuple[dict, bytes, dict]:
    body = dict(
        model=rl.MODEL_DEFAULT, messages=messages, stream=False, format=schema,
        options=dict(rl.MODEL_OPTIONS), keep_alive=rl.KEEP_ALIVE,
    )
    raw_body = json.dumps(body).encode()
    req = urllib.request.Request(
        rl.BASE_DEFAULT.rstrip("/") + "/api/chat", data=raw_body,
        headers={"Content-Type": "application/json"},
    )
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=rl.OLLAMA_TIMEOUT_S) as resp:
        raw = resp.read()
    elapsed = round(time.monotonic() - t0, 3)
    return body, raw, dict(latency_s=elapsed, http_status=200, endpoint=rl.BASE_DEFAULT + "/api/chat")


def _parse_model_edits(raw: str) -> dict:
    if not isinstance(raw, str) or not raw.strip():
        raise pg.PatchGateError("empty model response")
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as e:
        raise pg.PatchGateError(f"model response is not JSON: {str(e)[:200]}")
    if not isinstance(obj, dict):
        raise pg.PatchGateError("model response JSON is not an object")
    if set(obj) != {"edits", "rationale"}:
        raise pg.PatchGateError(f"unexpected model response keys: {sorted(obj)}")
    if not isinstance(obj["rationale"], str) or not obj["rationale"].strip() or len(obj["rationale"]) > 1200:
        raise pg.PatchGateError("rationale must be a non-empty string within 1200 chars")
    edits = obj["edits"]
    if not isinstance(edits, list) or not 1 <= len(edits) <= 6:
        raise pg.PatchGateError("edits must contain 1..6 objects")
    out = []
    for i, edit in enumerate(edits):
        if not isinstance(edit, dict) or set(edit) != {"file", "old", "new"}:
            raise pg.PatchGateError(f"edit {i} must contain exactly file, old, new")
        if not all(isinstance(edit[k], str) for k in ("file", "old", "new")):
            raise pg.PatchGateError(f"edit {i} fields must be strings")
        rel = rg._normalize_rel_path(edit["file"])
        if rel not in c.ALLOWED:
            raise pg.PatchGateError(f"edit {i} targets disallowed file: {rel}")
        if not edit["old"] or len(edit["old"]) > 4000 or len(edit["new"]) > 4000:
            raise pg.PatchGateError(f"edit {i} old/new size is outside bounds")
        if "\x00" in edit["old"] or "\x00" in edit["new"]:
            raise pg.PatchGateError(f"edit {i} contains NUL")
        out.append({"file": rel, "old": edit["old"], "new": edit["new"]})
    return {"edits": out, "rationale": obj["rationale"].strip()}


def _build_diff_from_edits(oracle_repo: Path, oracle_commit: str, parsed: dict) -> dict:
    """Apply the model's exact edits in a disposable clone and record the resulting git diff."""
    with tempfile.TemporaryDirectory(prefix="firebreak-m11-diff-") as td:
        clone = Path(td) / "clone"
        rg._clone_at(oracle_repo, oracle_commit, clone)
        touched: list[str] = []
        for i, edit in enumerate(parsed["edits"]):
            rel = edit["file"]
            target = rg._assert_safe_target(clone, rel, c.ALLOWED)
            text = target.read_text()
            count = text.count(edit["old"])
            if count != 1:
                raise pg.PatchGateError(
                    f"model edit {i} for {rel} old text occurs {count} times, expected exactly once"
                )
            new_text = text.replace(edit["old"], edit["new"], 1)
            if new_text == text:
                raise pg.PatchGateError(f"model edit {i} for {rel} made no change")
            try:
                compile(new_text, rel, "exec")
            except SyntaxError as e:
                raise pg.PatchGateError(f"model edit {i} makes {rel} not compile: {e.msg} line {e.lineno}")
            target.write_text(new_text)
            if rel not in touched:
                touched.append(rel)
        actual = sorted(rg._git(clone, "diff", "--name-only", "--").stdout.splitlines())
        if actual != sorted(touched):
            raise pg.PatchGateError(f"model edits changed unexpected files: {actual}")
        diff = rg._git(clone, "diff", "--no-ext-diff", "--no-color", "--", *sorted(actual)).stdout
        if not diff.strip():
            raise pg.PatchGateError("model edits produced an empty diff")
        return dict(
            patch=diff, changed_files=sorted(actual),
            patch_sha256=c.sha256_text(diff),
            file_sha256={rel: c.sha256_text((clone / rel).read_text()) for rel in sorted(actual)},
        )


def cmd_baseline(args) -> int:
    repo = rg._resolve_repo(args.repo)
    parent = rg._resolve_base(repo, c.PARENT_COMMIT)
    fix = rg._resolve_base(repo, c.FIX_COMMIT)
    c.MISSION_DIR.mkdir(parents=True, exist_ok=True)
    snap_path = c.MISSION_DIR / "preservation_before.json"
    if snap_path.exists():
        raise SystemExit(f"refusing to overwrite {snap_path}")
    firebreak_before = rg._source_fingerprint(ROOT)
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="firebreak-m11-oracle-") as td:
        work = Path(td) / "packaging-oracle"
        info = c.build_oracle(work, repo, parent, fix)
        oracle = info["oracle_commit"]
        target_before = rg._source_fingerprint(work)
        baseline = rg.run_allowlisted_tests(work, c.TEST_NODES, timeout_s=args.timeout,
                                            isolation="docker", pythonpath="src")
        baseline["base_commit"] = oracle
        baseline["failing_tests"] = [x["name"] for x in baseline["cases"] if x["status"] != "passed"]
        target_after = rg._source_fingerprint(work)
    target = dict(
        schema_version=1, generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        repository=c.REPO_URL, license=c.LICENSE,
        upstream_parent_commit=parent, upstream_fix_commit=fix,
        upstream_fix_pr="https://github.com/pypa/packaging/pull/1554",
        oracle_commit=oracle,
        oracle_description="Parent commit plus only the two upstream regression test files from the fix commit.",
        source_files=c.ALLOWED, test_files=c.TEST_FILES, regression_tests=c.REGRESSION_TESTS,
        existing_tests=c.EXISTING_TESTS, test_nodes=c.TEST_NODES,
        target_source_unchanged_before=target_before,
        target_source_unchanged_after=target_after,
        firebreak_source_before=firebreak_before,
        firebreak_source_after=rg._source_fingerprint(ROOT),
        oracle_overlay_patch_sha256=c.sha256_text(info["overlay_patch"]),
        oracle_overlay_patch=info["overlay_patch"],
        candidate_origin_policy="AI model output is generated in separate attempt directories; upstream fix is never provided to the model.",
        baseline=baseline, baseline_script_runtime_s=round(time.time() - started, 2),
    )
    if oracle != "70dd0a1cb72caeea96063b3fe22bcf619bccc0e3":
        target["oracle_commit_note"] = "Oracle commit differs from Mission 10 due to local Git/environment; recorded verbatim."
    c.write_json(c.MISSION_DIR / "target.json", target)
    c.write_json(c.MISSION_DIR / "baseline_proof.json", baseline)
    c.write_json(snap_path, c.snapshot_preserved())
    (c.MISSION_DIR / "oracle_overlay.patch").write_text(info["overlay_patch"])
    print(json.dumps(dict(ok=not baseline["passed"], oracle=oracle,
                          baseline=baseline["summary"], failing_tests=baseline["failing_tests"]), indent=2))
    return 0 if not baseline["passed"] else 2


def cmd_attempt(args) -> int:
    repo = rg._resolve_repo(args.repo)
    parent = rg._resolve_base(repo, c.PARENT_COMMIT)
    fix = rg._resolve_base(repo, c.FIX_COMMIT)
    attempt_dir = c.MISSION_DIR / f"attempt-{args.number}"
    if attempt_dir.exists():
        raise SystemExit(f"refusing to overwrite immutable attempt directory {attempt_dir}")
    attempt_dir.mkdir(parents=True)
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="firebreak-m11-oracle-") as td:
        work = Path(td) / "packaging-oracle"
        info = c.build_oracle(work, repo, parent, fix)
        oracle = info["oracle_commit"]
        baseline = rg.run_allowlisted_tests(work, c.TEST_NODES, timeout_s=args.timeout,
                                            isolation="docker", pythonpath="src")
        baseline["failing_tests"] = [x["name"] for x in baseline["cases"] if x["status"] != "passed"]
        feedback = None
        if args.feedback_from:
            prev = c.MISSION_DIR / f"attempt-{args.feedback_from}" / "attempt_result.json"
            if not prev.exists():
                raise SystemExit(f"feedback attempt not found: {prev}")
            pdata = json.loads(prev.read_text())
            cand = pdata.get("candidate") or {}
            proof = cand.get("test_proof") or {}
            feedback = dict(
                error=pdata.get("error") or cand.get("skipped_reason") or "previous attempt did not pass",
                test_summary=proof.get("summary"), stdout_tail=proof.get("stdout_tail"),
                failing_tests=[x["name"] for x in proof.get("cases", []) if x.get("status") != "passed"],
            )
        messages = _prompt_messages(work, parent, baseline, feedback=feedback)
        prompt_version = args.prompt_version
        request_record = dict(
            attempt=args.number, prompt_version=prompt_version,
            generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            messages=messages, messages_sha256=c.sha256_text(json.dumps(messages, sort_keys=True)),
            schema=SCHEMA, schema_sha256=c.sha256_text(json.dumps(SCHEMA, sort_keys=True)),
            model=_model_record(), baseline_summary=baseline["summary"],
            baseline_failing_tests=baseline["failing_tests"], feedback_used=bool(feedback),
            feedback_from=args.feedback_from,
        )
        c.write_json(attempt_dir / "request.json", request_record)
        try:
            body, raw_http, call_meta = _ollama_chat(messages, SCHEMA)
        except Exception as e:
            error = f"model call failed: {type(e).__name__}: {str(e)[:400]}"
            result = dict(status="model_call_failed", error=error, attempt=args.number,
                          target=dict(repository=c.REPO_URL, commit=parent, oracle_commit=oracle))
            c.write_json(attempt_dir / "attempt_result.json", result)
            print(json.dumps(result, indent=2))
            return 1
        (attempt_dir / "response.http.json").write_bytes(raw_http)
        http_obj = json.loads(raw_http)
        content = ((http_obj.get("message") or {}).get("content"))
        if not isinstance(content, str):
            content = ""
        (attempt_dir / "raw_response.txt").write_text(content)
        response_meta = dict(
            completed_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            http_response_sha256=hashlib.sha256(raw_http).hexdigest(),
            raw_response_sha256=c.sha256_text(content), raw_response_chars=len(content),
            request_body_sha256=hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest(),
            call=call_meta,
            response_meta={k: http_obj.get(k) for k in
                           ("model", "created_at", "done", "done_reason", "eval_count",
                            "prompt_eval_count", "total_duration", "load_duration", "eval_duration")},
        )
        c.write_json(attempt_dir / "response_metadata.json", response_meta)
        try:
            parsed = _parse_model_edits(content)
        except pg.PatchGateError as e:
            error = f"model response rejected before diff generation: {e}"
            result = dict(status="invalid_model_response", error=error, attempt=args.number,
                          raw_response_sha256=response_meta["raw_response_sha256"],
                          target=dict(repository=c.REPO_URL, commit=parent, oracle_commit=oracle))
            c.write_json(attempt_dir / "attempt_result.json", result)
            print(json.dumps(result, indent=2))
            return 1
        c.write_json(attempt_dir / "model_edits.json", parsed)
        try:
            generated = _build_diff_from_edits(work, oracle, parsed)
        except pg.PatchGateError as e:
            error = f"model edits could not be serialized into a safe diff: {e}"
            result = dict(status="edits_not_applicable", error=error, attempt=args.number,
                          model_edits=parsed, target=dict(repository=c.REPO_URL, commit=parent,
                                                           oracle_commit=oracle))
            c.write_json(attempt_dir / "attempt_result.json", result)
            print(json.dumps(result, indent=2))
            return 1
        (attempt_dir / "generated.patch").write_text(generated["patch"])
        generation = dict(
            generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            origin="AI model output from Ollama qwen2.5:3b; Firebreak serialized the model's exact edits into a git unified diff without manual rewriting",
            model=request_record["model"], prompt_version=prompt_version,
            raw_response_sha256=response_meta["raw_response_sha256"],
            generated_patch_sha256=generated["patch_sha256"],
            changed_files=generated["changed_files"], changed_file_sha256=generated["file_sha256"],
            model_edits_sha256=c.sha256_text(json.dumps(parsed, sort_keys=True)),
            manual_rewrite=False,
        )
        c.write_json(attempt_dir / "generation.json", generation)
        gate_artifact = pg.run_patch_gate(
            work, base_ref=oracle, tests=c.TEST_NODES, allowed_paths=c.ALLOWED,
            pythonpath="src", candidates=[dict(
                id=f"ai-attempt-{args.number}", patch=generated["patch"],
                rationale=parsed["rationale"],
                source=f"AI model {rl.MODEL_DEFAULT} via Ollama; Mission 11 attempt {args.number}",
            )], out_dir=attempt_dir / "gate", timeout_s=args.timeout, isolation="docker",
            repo_label="pypa/packaging real OSS regression at f91ea793 (AI attempt)",
            run_id=f"m11-attempt-{args.number}",
        )
        c.write_json(attempt_dir / "gate_result.json", gate_artifact)
        candidate = gate_artifact["candidates"][0]
        result = dict(
            status="validated", attempt=args.number, error=candidate.get("skipped_reason"),
            candidate=candidate, baseline_summary=baseline["summary"],
            baseline_failing_tests=baseline["failing_tests"], generated_patch_sha256=generated["patch_sha256"],
            target=dict(repository=c.REPO_URL, commit=parent, oracle_commit=oracle),
            script_runtime_s=round(time.time() - started, 2),
        )
        if candidate["decision"] == "AWAIT_APPROVAL":
            broader = _run_broader_tests(work, oracle, generated["patch"], attempt_dir, args.timeout)
            result["broader_tests"] = broader
        c.write_json(attempt_dir / "attempt_result.json", result)
        print(json.dumps(dict(status=result["status"], decision=candidate["decision"],
                              tests=candidate["test_proof"]["summary"],
                              changed_files=candidate["changed_files"],
                              patch_hash=candidate["patch_hash"],
                              broader_tests=(result.get("broader_tests") or {}).get("summary")),
                         indent=2))
        return 0 if candidate["decision"] == "AWAIT_APPROVAL" else 3


def _run_broader_tests(oracle_repo: Path, oracle_commit: str, patch: str, attempt_dir: Path,
                       timeout_s: float) -> dict:
    with tempfile.TemporaryDirectory(prefix="firebreak-m11-broader-") as td:
        base = Path(td)
        clone = base / "clone"
        rg._clone_at(oracle_repo, oracle_commit, clone)
        pf = base / "candidate.patch"
        pf.write_text(patch)
        rg._git(clone, "apply", "--check", "--whitespace=nowarn", str(pf))
        rg._git(clone, "apply", "--whitespace=nowarn", str(pf))
        xml = base / "report.xml"
        run = rg._run_docker_tests(clone, c.TEST_FILES, timeout_s, xml, pythonpath="src")
        cases = rg._parse_junit(xml)
        failed = [x["name"] for x in cases if x["status"] != "passed"]
        summary = dict(total=len(cases), passed=sum(x["status"] == "passed" for x in cases),
                       failed=sum(x["status"] == "failed" for x in cases),
                       skipped=sum(x["status"] == "skipped" for x in cases))
        (attempt_dir / "broader_tests.stdout.log").write_text(run.get("stdout") or "")
        (attempt_dir / "broader_tests.stderr.log").write_text(run.get("stderr") or "")
        return dict(cases=cases, summary=summary, exit_code=run["exit_code"],
                    timed_out=run["timed_out"], failed=failed,
                    stdout_tail=(run.get("stdout") or "")[-2500:],
                    stderr_tail=(run.get("stderr") or "")[-1500:],
                    isolation=run["isolation"])


def cmd_approval(args) -> int:
    attempt_dir = c.MISSION_DIR / f"attempt-{args.attempt}"
    res_path = attempt_dir / "attempt_result.json"
    if not res_path.exists():
        raise SystemExit(f"missing {res_path}")
    data = json.loads(res_path.read_text())
    candidate = data.get("candidate")
    if not candidate or candidate.get("decision") != "AWAIT_APPROVAL":
        raise SystemExit("attempt is not in AWAIT_APPROVAL; cannot demonstrate approval")
    repo = rg._resolve_repo(args.repo)
    out_dir = c.MISSION_DIR / "approval_demo"
    if out_dir.exists():
        raise SystemExit(f"refusing to overwrite {out_dir}")
    out_dir.mkdir(parents=True)
    operator = args.operator
    # 1. Missing approval must block promotion.
    dest0 = Path(tempfile.mkdtemp(prefix="firebreak-m11-promote-")) / "clone"
    shutil.rmtree(dest0.parent)
    missing = None
    try:
        pg.promote_approved_patch(candidate, None, repo, dest0)
    except Exception as e:
        missing = f"{type(e).__name__}: {e}"
        assert not dest0.exists()
    # 2. Explicit rejection path.
    rejected = pg.reject_candidate(candidate, operator, "Mission 11 rejection-path demonstration; patch not promoted")
    # 3. Valid approval bound to exact patch + baseline, then local promotion clone.
    approval = pg.approve_candidate(candidate, operator)
    c.write_json(out_dir / "approval_record.json", approval)
    c.write_json(out_dir / "rejection_record.json", rejected)
    tampered = json.loads(json.dumps(candidate))
    tampered["patch_text"] = tampered["patch_text"] + " \n"
    tampered["patch_hash"] = hashlib.sha256(tampered["patch_text"].encode()).hexdigest()[:16]
    tampered_error = None
    try:
        pg.validate_approval(tampered, approval)
    except Exception as e:
        tampered_error = f"{type(e).__name__}: {e}"
    tmp_parent = Path(tempfile.mkdtemp(prefix="firebreak-m11-promote-"))
    promote_dest = tmp_parent / "approved-clone"
    promotion = None
    promote_error = None
    try:
        promotion = pg.promote_approved_patch(candidate, approval, repo, promote_dest)
        promotion = dict(promotion, cleaned_up=True)
        promotion_path = promote_dest
    except Exception as e:
        promote_error = f"{type(e).__name__}: {e}"
    finally:
        shutil.rmtree(tmp_parent, ignore_errors=True)
    demo = dict(
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        operator=operator,
        operator_note="local stand-in operator for demonstrating the approval gate; not an independent reviewer",
        attempt=args.attempt, candidate_patch_hash=candidate["patch_hash"],
        baseline=candidate["test_proof"]["base_commit"],
        without_approval=dict(blocked=True, error=missing, destination_created=dest0.exists()),
        rejection=rejected,
        valid_approval=approval,
        tampered_after_approval=dict(blocked=tampered_error is not None, error=tampered_error),
        promotion=promotion, promotion_error=promote_error,
        source_repo_changed=bool(candidate.get("source_repo_changed")),
    )
    c.write_json(out_dir / "approval_demo.json", demo)
    print(json.dumps(dict(without_approval_blocked=missing is not None,
                          rejected=rejected["approved"] is False,
                          tampered_blocked=tampered_error is not None,
                          promoted=bool(promotion), promotion_error=promote_error,
                          operator=operator), indent=2))
    return 0 if (missing and tampered_error and promotion and not promote_error) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Mission 11 AI-generated real OSS remediation")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("baseline")
    b.add_argument("--repo", default="/tmp/firebreak-m9-oss/packaging")
    b.add_argument("--timeout", type=float, default=60.0)
    b.set_defaults(func=cmd_baseline)
    a = sub.add_parser("attempt")
    a.add_argument("number", type=int, choices=[1, 2, 3])
    a.add_argument("--repo", default="/tmp/firebreak-m9-oss/packaging")
    a.add_argument("--timeout", type=float, default=60.0)
    a.add_argument("--prompt-version", default="mission11-packaging-repair-json-v1")
    a.add_argument("--feedback-from", type=int, choices=[1, 2, 3])
    a.set_defaults(func=cmd_attempt)
    p = sub.add_parser("approval")
    p.add_argument("attempt", type=int, choices=[1, 2, 3])
    p.add_argument("--repo", default="/tmp/firebreak-m9-oss/packaging")
    p.add_argument("--operator", default="mission11-standin-operator")
    p.set_defaults(func=cmd_approval)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
