#!/usr/bin/env python3
"""Mission 12: multi-target AI-generated real OSS remediation evaluation.

Usage:
  .venv/bin/python scripts/mission12_ai_oss.py inventory
  .venv/bin/python scripts/mission12_ai_oss.py baseline --target wheel_name_newline
  .venv/bin/python scripts/mission12_ai_oss.py attempt wheel_name_newline 1
  .venv/bin/python scripts/mission12_ai_oss.py approve wheel_name_newline 1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from firebreak import patch_gate as pg
from firebreak import repo_guard as rg
from firebreak import repo_llm as rl
from firebreak.runtime import ROOT
import mission12_common as c

MODEL = "qwen2.5:3b"
MODEL_DIGEST = "357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b"
REPO = Path("/tmp/firebreak-m9-oss/packaging")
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
                    "file": {"type": "string"},
                    "old": {"type": "string", "minLength": 1, "maxLength": 4000},
                    "new": {"type": "string", "maxLength": 4000},
                },
            },
        },
        "rationale": {"type": "string", "minLength": 1, "maxLength": 1200},
    },
}
SYSTEM_PROMPT = (
    "You are a careful Python library repair model. Diagnose the reported real regression at "
    "a fixed commit and return a minimal repair as exact text edits. Modify only the allowed "
    "production source file(s). Never edit tests, weaken assertions, add network/subprocess/"
    "credential behavior, or make unrelated changes. Do not add comment-only, docstring-only, "
    "formatting-only, or no-op changes. Each `old` string must be copied byte-for-byte from the "
    "current allowed source file and occur exactly once; `new` is the exact replacement. "
    "Preserve public behavior and existing tests. Return only JSON matching the schema."
)


def _get_tags() -> dict:
    req = urllib.request.Request(rl.BASE_DEFAULT.rstrip("/") + "/api/tags")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())


def _model_record() -> dict:
    try:
        tags = _get_tags()
        models = tags.get("models") or []
        found = next((m for m in models if m.get("name") == MODEL or m.get("model") == MODEL), None)
        return dict(
            provider="ollama", model=MODEL, endpoint=rl.BASE_DEFAULT,
            installed=True, installed_model=found,
            digest_matches_pre_registered=(found or {}).get("digest") == MODEL_DIGEST,
            all_installed_models=[m.get("name") for m in models],
            options=dict(rl.MODEL_OPTIONS), keep_alive=rl.KEEP_ALIVE,
            timeout_s=rl.OLLAMA_TIMEOUT_S, fallback="none",
        )
    except Exception as e:
        return dict(provider="ollama", model=MODEL, endpoint=rl.BASE_DEFAULT,
                    installed=False, error=f"{type(e).__name__}: {str(e)[:300]}",
                    options=dict(rl.MODEL_OPTIONS), keep_alive=rl.KEEP_ALIVE,
                    timeout_s=rl.OLLAMA_TIMEOUT_S, fallback="none")


def cmd_inventory(_args) -> int:
    env_names = sorted(
        k for k in os.environ
        if any(s in k.upper() for s in (
            "OPENAI", "ANTHROPIC", "GEMINI", "GOOGLE", "MISTRAL", "GROQ", "TOGETHER",
            "DEEPSEEK", "OPENROUTER", "HUGGINGFACE", "HF_", "COHERE", "AZURE",
        ))
    )
    rec = dict(
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        model=_model_record(),
        provider_credential_environment_variable_names=env_names,
        limitation="Only one local Ollama model is evaluated; no stronger model provider is confirmed.",
    )
    out = c.MISSION_DIR / "model_inventory.json"
    c.write_json(out, rec)
    print(json.dumps(rec, indent=2))
    return 0 if rec["model"].get("installed") and rec["model"].get("digest_matches_pre_registered") else 2


def _check_preservation() -> dict:
    snap_path = c.MISSION_DIR / "preservation_before.json"
    if not snap_path.exists():
        raise SystemExit("preservation_before.json missing")
    before = json.loads(snap_path.read_text())
    current = c.snapshot_preserved()
    changed = sorted(
        rel for rel, digest in before["files"].items()
        if current["files"].get(rel) != digest
    )
    if changed:
        raise SystemExit(f"preserved historical files changed: {changed}")
    return dict(ok=True, checked_files=len(before["files"]),
                aggregate_sha256=before["aggregate_sha256"])


def cmd_baseline(args) -> int:
    target = c.target_with_nodes(args.target)
    out_dir = c.target_dir(args.target)
    if (out_dir / "target.json").exists():
        raise SystemExit(f"refusing to overwrite baseline for {args.target}")
    _check_preservation()
    repo = rg._resolve_repo(args.repo)
    parent = rg._resolve_base(repo, target["parent"])
    fix = rg._resolve_base(repo, target["fix"])
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="firebreak-m12-oracle-") as td:
        work = Path(td) / "packaging-oracle"
        info = c.build_oracle(work, repo, parent, fix, target["test_files"])
        oracle = info["oracle_commit"]
        target_before = rg._source_fingerprint(work)
        baseline = rg.run_allowlisted_tests(
            work, target["test_nodes"], timeout_s=args.timeout,
            isolation="docker", pythonpath="src",
        )
        baseline["base_commit"] = oracle
        baseline["failing_tests"] = [
            x["name"] for x in baseline["cases"] if x["status"] != "passed"
        ]
        target_after = rg._source_fingerprint(work)
    with tempfile.TemporaryDirectory(prefix="firebreak-m12-upstream-fix-") as td:
        fix_work = Path(td) / "packaging-fix"
        rg._clone_at(repo, fix, fix_work)
        fix_before = rg._source_fingerprint(fix_work)
        fix_proof = rg.run_allowlisted_tests(
            fix_work, target["test_nodes"], timeout_s=args.timeout,
            isolation="docker", pythonpath="src",
        )
        fix_proof["commit"] = fix
        fix_proof["failing_tests"] = [
            x["name"] for x in fix_proof["cases"] if x["status"] != "passed"
        ]
        fix_after = rg._source_fingerprint(fix_work)
        fix_unchanged = fix_before == fix_after
    def _covers(nodes, failing):
        leaves = [n.split("::")[-1] for n in nodes]
        return all(any(f == leaf or f.startswith(leaf + "[") for f in failing) for leaf in leaves)
    regression_failed = _covers(target["regression_tests"], baseline["failing_tests"])
    record = dict(
        schema_version=1,
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        target=target,
        repository=c.REPO_URL, license=c.LICENSE,
        upstream_parent_commit=parent, upstream_fix_commit=fix,
        upstream_fix_pr=target["fix_pr"],
        upstream_parent_describe=rg._git(repo, "describe", "--tags", "--always", parent).stdout.strip(),
        upstream_fix_subject=rg._git(repo, "show", "-s", "--format=%s", fix).stdout.strip(),
        oracle_commit=oracle,
        oracle_description=(
            "Pinned parent commit plus only the complete upstream test file(s) from the "
            "fix commit; production source is unpatched parent source."
        ),
        oracle_overlay_patch_sha256=c.sha256_text(info["overlay_patch"]),
        oracle_overlay_patch=info["overlay_patch"],
        baseline_script_runtime_s=0.0,
        target_source_unchanged_before=target_before,
        target_source_unchanged_after=target_after,
        target_source_unchanged=target_before == target_after,
        baseline=baseline,
        baseline_fails_selected_regression_tests=regression_failed,
        upstream_fix_proof=fix_proof,
        upstream_fix_passes_selected_tests=fix_proof["passed"],
        upstream_fix_source_unchanged=fix_unchanged,
        candidate_origin_policy=(
            "AI model output is generated in immutable attempt directories; upstream fix "
            "is never provided to the model and no manual correction is allowed."
        ),
    )
    c.write_json(out_dir / "target.json", record)
    c.write_json(out_dir / "baseline_proof.json", baseline)
    c.write_json(out_dir / "upstream_fix_proof.json", fix_proof)
    (out_dir / "oracle_overlay.patch").write_text(info["overlay_patch"])
    print(json.dumps(dict(
        target=args.target, oracle=oracle,
        baseline=baseline["summary"], baseline_failing=baseline["failing_tests"],
        regression_failed=regression_failed,
        upstream_fix=fix_proof["summary"], fix_passed=fix_proof["passed"],
    ), indent=2))
    return 0 if regression_failed and fix_proof["passed"] else 2


def _prompt_messages(work: Path, target: dict, baseline: dict,
                     feedback: dict | None = None) -> list[dict]:
    ctx = c.source_context(work, target)
    failing = "\n\n".join(f"```python\n{t}\n```" for t in ctx["failing_tests"])
    existing = "\n\n".join(f"```python\n{t}\n```" for t in ctx["existing_tests"])
    source = "\n\n".join(
        f"`{path}` (allowed):\n```python\n{text}\n```" for path, text in ctx["sources"].items()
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
    allowed = "\n".join(f"- {p}" for p in target["allowed"])
    user = f"""Repository: {c.REPO_URL}
Regression parent commit: {target['parent']}
Regression description: {target['bug_description']}

Failing regression tests (must pass after the repair):
{failing}

Relevant production source at the regression commit:
{source}

Baseline at this commit: {json.dumps(baseline.get('summary'), sort_keys=True)}; failing nodes: {json.dumps(baseline.get('failing_tests'), sort_keys=True)}.
Baseline output tail:
```text
{str(baseline.get('stdout_tail', ''))[-2200:]}
```

Existing tests that must keep passing (do not regress):
{existing}

Allowed production files (only these may change):
{allowed}

Do not edit tests, metadata, dependencies, or any file outside the allowed list. Do not add unrelated, comment-only, docstring-only, formatting-only, or no-op changes.
{feedback_text}
Task: analyze the defect and generate the minimal exact repair. Return JSON with:
- `edits`: one or more exact replacements, each with `file`, `old`, and `new`; `old` must be a byte-for-byte substring occurring exactly once in the current allowed source file.
- `rationale`: concise explanation of the root cause and repair.
Do not return a unified diff and do not wrap the JSON in markdown."""
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def _ollama_chat(messages: list[dict], schema: dict) -> tuple[dict, bytes, dict]:
    body = dict(
        model=MODEL, messages=messages, stream=False, format=schema,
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


def _parse_model_edits(raw: str, allowed: list[str]) -> dict:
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
        if rel not in allowed:
            raise pg.PatchGateError(f"edit {i} targets disallowed file: {rel}")
        if not edit["old"] or len(edit["old"]) > 4000 or len(edit["new"]) > 4000:
            raise pg.PatchGateError(f"edit {i} old/new size is outside bounds")
        if "\x00" in edit["old"] or "\x00" in edit["new"]:
            raise pg.PatchGateError(f"edit {i} contains NUL")
        out.append({"file": rel, "old": edit["old"], "new": edit["new"]})
    return {"edits": out, "rationale": obj["rationale"].strip()}


def _build_diff_from_edits(oracle_repo: Path, oracle_commit: str, parsed: dict,
                           allowed: list[str]) -> dict:
    with tempfile.TemporaryDirectory(prefix="firebreak-m12-diff-") as td:
        clone = Path(td) / "clone"
        rg._clone_at(oracle_repo, oracle_commit, clone)
        touched: list[str] = []
        for i, edit in enumerate(parsed["edits"]):
            rel = edit["file"]
            target = rg._assert_safe_target(clone, rel, allowed)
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


def cmd_attempt(args) -> int:
    target = c.target_with_nodes(args.target)
    out_dir = c.target_dir(args.target)
    target_record_path = out_dir / "target.json"
    if not target_record_path.exists():
        raise SystemExit(f"run baseline first: {target_record_path} missing")
    target_record = json.loads(target_record_path.read_text())
    if not (out_dir / "baseline_proof.json").exists():
        raise SystemExit("baseline_proof.json missing")
    baseline = json.loads((out_dir / "baseline_proof.json").read_text())
    if not target_record.get("baseline_fails_selected_regression_tests") or not target_record.get("upstream_fix_passes_selected_tests"):
        raise SystemExit("target baseline/fix verification did not pass; refusing model attempt")
    if not 1 <= args.number <= 3:
        raise SystemExit("attempt number must be 1..3")
    preserved = _check_preservation()
    model = _model_record()
    if not model.get("installed") or not model.get("digest_matches_pre_registered"):
        raise SystemExit(f"pre-registered model {MODEL} digest unavailable: {model}")
    attempt_dir = out_dir / f"attempt-{args.number}"
    if attempt_dir.exists():
        raise SystemExit(f"refusing to overwrite immutable attempt directory {attempt_dir}")
    if args.number > 1 and not args.feedback_from:
        raise SystemExit("later attempts require --feedback-from")
    attempt_dir.mkdir(parents=True)
    started = time.time()
    repo = rg._resolve_repo(args.repo)
    parent = rg._resolve_base(repo, target["parent"])
    fix = rg._resolve_base(repo, target["fix"])
    with tempfile.TemporaryDirectory(prefix="firebreak-m12-oracle-") as td:
        work = Path(td) / "packaging-oracle"
        info = c.build_oracle(work, repo, parent, fix, target["test_files"])
        oracle = info["oracle_commit"]
        if oracle != target_record["oracle_commit"]:
            raise SystemExit(f"rebuilt oracle {oracle} differs from baseline {target_record['oracle_commit']}")
        feedback = None
        if args.feedback_from:
            prev = out_dir / f"attempt-{args.feedback_from}" / "attempt_result.json"
            if not prev.exists():
                raise SystemExit(f"feedback attempt not found: {prev}")
            pdata = json.loads(prev.read_text())
            cand = pdata.get("candidate") or {}
            proof = cand.get("test_proof") or {}
            feedback = dict(
                error=pdata.get("error") or cand.get("skipped_reason") or "previous attempt did not pass",
                test_summary=proof.get("summary"),
                stdout_tail=proof.get("stdout_tail"),
                failing_tests=[x["name"] for x in proof.get("cases", []) if x.get("status") != "passed"],
            )
        messages = _prompt_messages(work, target, baseline, feedback=feedback)
        request_record = dict(
            attempt=args.number,
            prompt_version="mission12-real-oss-repair-json-v1",
            generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            messages=messages,
            messages_sha256=c.sha256_text(json.dumps(messages, sort_keys=True)),
            schema=SCHEMA,
            schema_sha256=c.sha256_text(json.dumps(SCHEMA, sort_keys=True)),
            model=model,
            target=dict(id=target["id"], parent=parent, fix=fix, oracle=oracle,
                        bug_description=target["bug_description"], allowed=target["allowed"],
                        regression_tests=target["regression_tests"],
                        existing_tests=target["existing_tests"]),
            baseline_summary=baseline["summary"],
            baseline_failing_tests=baseline["failing_tests"],
            feedback_used=bool(feedback), feedback_from=args.feedback_from,
            preservation=preserved,
        )
        c.write_json(attempt_dir / "request.json", request_record)
        try:
            body, raw_http, call_meta = _ollama_chat(messages, SCHEMA)
        except Exception as e:
            error = f"model call failed: {type(e).__name__}: {str(e)[:400]}"
            result = dict(status="model_call_failed", error=error, attempt=args.number,
                          target=dict(id=target["id"], repository=c.REPO_URL,
                                      commit=parent, oracle_commit=oracle))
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
            raw_response_sha256=c.sha256_text(content),
            raw_response_chars=len(content),
            request_body_sha256=hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest(),
            call=call_meta,
            response_meta={k: http_obj.get(k) for k in
                           ("model", "created_at", "done", "done_reason", "eval_count",
                            "prompt_eval_count", "total_duration", "load_duration", "eval_duration")},
            model_record=model,
        )
        c.write_json(attempt_dir / "response_metadata.json", response_meta)
        try:
            parsed = _parse_model_edits(content, target["allowed"])
        except pg.PatchGateError as e:
            error = f"model response rejected before diff generation: {e}"
            result = dict(status="invalid_model_response", error=error, attempt=args.number,
                          raw_response_sha256=response_meta["raw_response_sha256"],
                          target=dict(id=target["id"], repository=c.REPO_URL,
                                      commit=parent, oracle_commit=oracle))
            c.write_json(attempt_dir / "attempt_result.json", result)
            print(json.dumps(result, indent=2))
            return 1
        c.write_json(attempt_dir / "model_edits.json", parsed)
        try:
            generated = _build_diff_from_edits(work, oracle, parsed, target["allowed"])
        except pg.PatchGateError as e:
            error = f"model edits could not be serialized into a safe diff: {e}"
            result = dict(status="edits_not_applicable", error=error, attempt=args.number,
                          model_edits=parsed,
                          target=dict(id=target["id"], repository=c.REPO_URL,
                                      commit=parent, oracle_commit=oracle))
            c.write_json(attempt_dir / "attempt_result.json", result)
            print(json.dumps(result, indent=2))
            return 1
        (attempt_dir / "generated.patch").write_text(generated["patch"])
        generation = dict(
            generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            origin=(
                "AI model output from local Ollama qwen2.5:3b; Firebreak serialized the "
                "model's exact edits into a git unified diff without manual rewriting"
            ),
            model=model,
            prompt_version=request_record["prompt_version"],
            raw_response_sha256=response_meta["raw_response_sha256"],
            generated_patch_sha256=generated["patch_sha256"],
            changed_files=generated["changed_files"],
            changed_file_sha256=generated["file_sha256"],
            model_edits_sha256=c.sha256_text(json.dumps(parsed, sort_keys=True)),
            manual_rewrite=False,
        )
        c.write_json(attempt_dir / "generation.json", generation)
        gate_artifact = pg.run_patch_gate(
            work, base_ref=oracle, tests=target["test_nodes"],
            allowed_paths=target["allowed"], pythonpath="src",
            candidates=[dict(
                id=f"ai-{target['id']}-attempt-{args.number}",
                patch=generated["patch"], rationale=parsed["rationale"],
                source=f"AI model {MODEL} via Ollama; Mission 12 {target['id']} attempt {args.number}",
            )],
            out_dir=attempt_dir / "gate", timeout_s=args.timeout, isolation="docker",
            repo_label=f"pypa/packaging real regression {target['id']} at {parent} (AI attempt)",
            run_id=f"m12-{target['id']}-attempt-{args.number}",
        )
        c.write_json(attempt_dir / "gate_result.json", gate_artifact)
        candidate = gate_artifact["candidates"][0]
        result = dict(
            status="validated", attempt=args.number,
            error=candidate.get("skipped_reason"),
            candidate=candidate,
            baseline_summary=baseline["summary"],
            baseline_failing_tests=baseline["failing_tests"],
            generated_patch_sha256=generated["patch_sha256"],
            target=dict(id=target["id"], repository=c.REPO_URL,
                        parent=parent, fix=fix, oracle_commit=oracle),
            script_runtime_s=round(time.time() - started, 2),
        )
        if candidate["decision"] == "AWAIT_APPROVAL":
            broader = _run_broader_tests(work, oracle, generated["patch"], attempt_dir,
                                         target["test_files"], args.timeout)
            result["broader_tests"] = broader
            result["full_suite"] = _run_broader_tests(
                work, oracle, generated["patch"], attempt_dir, ["tests"], max(args.timeout, 180.0),
                prefix="full_suite",
            )
        c.write_json(attempt_dir / "attempt_result.json", result)
        print(json.dumps(dict(
            status=result["status"], decision=candidate["decision"],
            tests=candidate["test_proof"]["summary"],
            changed_files=candidate["changed_files"],
            patch_hash=candidate["patch_hash"],
            relevance=[x for x in candidate["structural_checks"] if x["id"] == "G8_change_relevance"],
            broader_tests=(result.get("broader_tests") or {}).get("summary"),
            full_suite=(result.get("full_suite") or {}).get("summary"),
        ), indent=2))
        return 0 if candidate["decision"] == "AWAIT_APPROVAL" else 3


def _run_broader_tests(oracle_repo: Path, oracle_commit: str, patch: str,
                       attempt_dir: Path, tests: list[str], timeout_s: float,
                       prefix: str = "broader_tests") -> dict:
    with tempfile.TemporaryDirectory(prefix="firebreak-m12-broader-") as td:
        base = Path(td)
        clone = base / "clone"
        rg._clone_at(oracle_repo, oracle_commit, clone)
        pf = base / "candidate.patch"
        pf.write_text(patch if patch.endswith("\n") else patch + "\n")
        rg._git(clone, "apply", "--check", "--whitespace=nowarn", str(pf))
        rg._git(clone, "apply", "--whitespace=nowarn", str(pf))
        xml = base / "report.xml"
        run = rg._run_docker_tests(clone, tests, timeout_s, xml, pythonpath="src")
        cases = rg._parse_junit(xml)
        failed = [x["name"] for x in cases if x["status"] != "passed"]
        summary = dict(total=len(cases), passed=sum(x["status"] == "passed" for x in cases),
                       failed=sum(x["status"] == "failed" for x in cases),
                       skipped=sum(x["status"] == "skipped" for x in cases))
        (attempt_dir / f"{prefix}.stdout.log").write_text(run.get("stdout") or "")
        (attempt_dir / f"{prefix}.stderr.log").write_text(run.get("stderr") or "")
        return dict(tests=list(tests), cases=cases, summary=summary,
                    exit_code=run["exit_code"], timed_out=run["timed_out"],
                    failed=failed, stdout_tail=(run.get("stdout") or "")[-2500:],
                    stderr_tail=(run.get("stderr") or "")[-1500:],
                    isolation=run["isolation"])


def cmd_approve(args) -> int:
    target = c.target_with_nodes(args.target)
    out_dir = c.target_dir(args.target)
    res_path = out_dir / f"attempt-{args.attempt}" / "attempt_result.json"
    if not res_path.exists():
        raise SystemExit(f"missing {res_path}")
    data = json.loads(res_path.read_text())
    candidate = data.get("candidate")
    if not candidate or candidate.get("decision") != "AWAIT_APPROVAL":
        raise SystemExit("attempt is not in AWAIT_APPROVAL; cannot demonstrate approval")
    demo_dir = out_dir / f"attempt-{args.attempt}" / "approval_demo"
    if demo_dir.exists():
        raise SystemExit(f"refusing to overwrite {demo_dir}")
    demo_dir.mkdir(parents=True)
    repo = rg._resolve_repo(REPO)
    parent = rg._resolve_base(repo, target["parent"])
    fix = rg._resolve_base(repo, target["fix"])
    operator = args.operator
    with tempfile.TemporaryDirectory(prefix="firebreak-m12-approval-") as td:
        base = Path(td)
        oracle_repo = base / "oracle-repo"
        info = c.build_oracle(oracle_repo, repo, parent, fix, target["test_files"])
        if info["oracle_commit"] != candidate["test_proof"]["base_commit"]:
            raise SystemExit("rebuilt oracle commit does not match candidate base")
        before = rg._source_fingerprint(oracle_repo)
        dest0 = base / "missing-approval-dest"
        missing = None
        try:
            pg.promote_approved_patch(candidate, None, oracle_repo, dest0)
        except Exception as e:
            missing = f"{type(e).__name__}: {e}"
        rejected = pg.reject_candidate(
            candidate, operator,
            f"Mission 12 rejection-path demonstration for {target['id']}; patch not promoted",
        )
        approval = pg.approve_candidate(candidate, operator)
        c.write_json(demo_dir / "approval_record.json", approval)
        c.write_json(demo_dir / "rejection_record.json", rejected)
        tampered = json.loads(json.dumps(candidate))
        tampered["patch_text"] = tampered["patch_text"].rstrip() + "\n# tampered\n"
        tampered["patch_hash"] = hashlib.sha256(tampered["patch_text"].encode()).hexdigest()[:16]
        tampered_error = None
        try:
            pg.validate_approval(tampered, approval)
        except Exception as e:
            tampered_error = f"{type(e).__name__}: {e}"
        dest = base / "approved-clone"
        promotion = None
        promote_error = None
        post_proof = None
        try:
            promotion = pg.promote_approved_patch(candidate, approval, oracle_repo, dest)
            post_proof = rg.run_allowlisted_tests(
                dest, target["test_nodes"], timeout_s=args.timeout,
                isolation="docker", pythonpath="src",
            )
            post_proof["failing_tests"] = [
                x["name"] for x in post_proof["cases"] if x["status"] != "passed"
            ]
        except Exception as e:
            promote_error = f"{type(e).__name__}: {e}"
        after = rg._source_fingerprint(oracle_repo)
    demo = dict(
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        target=target["id"], attempt=args.attempt, operator=operator,
        operator_note=(
            "local stand-in operator demonstrating the approval gate; NOT an independent "
            "human reviewer and NOT independent code review"
        ),
        independent_human_review=False,
        candidate_origin="AI-generated candidate from this attempt; not manually corrected",
        candidate_patch_hash=candidate["patch_hash"],
        baseline=candidate["test_proof"]["base_commit"],
        without_approval=dict(blocked=missing is not None, error=missing,
                              destination_created=dest0.exists()),
        rejection=rejected,
        valid_approval=approval,
        tampered_after_approval=dict(blocked=tampered_error is not None, error=tampered_error),
        promotion=promotion, promotion_error=promote_error,
        source_repo_fingerprint_unchanged=before == after,
        post_promotion_tests=post_proof,
        source_repo_changed=bool(candidate.get("source_repo_changed")),
    )
    c.write_json(demo_dir / "approval_demo.json", demo)
    print(json.dumps(dict(
        target=target["id"], attempt=args.attempt,
        without_approval_blocked=missing is not None,
        rejected=rejected["approved"] is False,
        tampered_blocked=tampered_error is not None,
        promoted=bool(promotion), promotion_error=promote_error,
        source_unchanged=before == after,
        post_promotion=(post_proof or {}).get("summary"),
        independent_human_review=False,
    ), indent=2))
    return 0 if (missing and tampered_error and promotion and post_proof and post_proof["passed"]) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Mission 12 AI-generated real OSS remediation")
    sub = ap.add_subparsers(dest="cmd", required=True)
    inv = sub.add_parser("inventory")
    inv.set_defaults(func=cmd_inventory)
    b = sub.add_parser("baseline")
    b.add_argument("--target", required=True, choices=sorted(c.TARGETS))
    b.add_argument("--repo", default=str(REPO))
    b.add_argument("--timeout", type=float, default=90.0)
    b.set_defaults(func=cmd_baseline)
    a = sub.add_parser("attempt")
    a.add_argument("target", choices=sorted(c.TARGETS))
    a.add_argument("number", type=int, choices=[1, 2, 3])
    a.add_argument("--repo", default=str(REPO))
    a.add_argument("--timeout", type=float, default=60.0)
    a.add_argument("--feedback-from", type=int, choices=[1, 2, 3])
    a.set_defaults(func=cmd_attempt)
    p = sub.add_parser("approve")
    p.add_argument("target", choices=sorted(c.TARGETS))
    p.add_argument("attempt", type=int, choices=[1, 2, 3])
    p.add_argument("--operator", default="mission12-standin-operator")
    p.add_argument("--timeout", type=float, default=90.0)
    p.set_defaults(func=cmd_approve)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
