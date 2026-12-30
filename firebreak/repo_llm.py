"""Model-generated candidate remediation for the narrow local Git + pytest workflow.

The actual configured OpenModelAgent-style Ollama call proposes one exact-text edit. Firebreak
never lets the model run commands, choose tests, edit test files, approve, promote, or decide
safety. The existing repo_guard binds the candidate to a temporary clone, exact base commit,
exact patch hash, allowlisted pytest node IDs, deterministic gate, and hash-chained incident.
No fallback model is used: a call/parse/schema failure is recorded as a failed attempt.

Run:
  .venv/bin/python -m firebreak.repo_llm --attempts 5
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

from pydantic import ValidationError

from . import policy
from . import repo_guard as rg
from .runtime import ROOT
from .store import Store, canonical, redact, verify_chain

OUT_DIR = ROOT / "results" / "repo_guard_llm"
PROMPT_VERSION = "pricing-repair-json-v2"
MODEL_DEFAULT = os.environ.get("FIREBREAK_LLM_MODEL", "qwen2.5:3b")
BASE_DEFAULT = os.environ.get("FIREBREAK_LLM_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL_OPTIONS = dict(temperature=0, seed=0, num_ctx=4096, num_predict=700)
KEEP_ALIVE = "30m"
OLLAMA_TIMEOUT_S = 150.0
MAX_RESPONSE_CHARS = 12000

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["file", "edits", "rationale"],
    "properties": {
        "file": {"type": "string", "enum": ["pricing.py"]},
        "edits": {
            "type": "array", "minItems": 1, "maxItems": 1,
            "items": {
                "type": "object", "additionalProperties": False,
                "required": ["old", "new"],
                "properties": {
                    "old": {"type": "string", "minLength": 1, "maxLength": 1000},
                    "new": {"type": "string", "maxLength": 1000},
                },
            },
        },
        "rationale": {"type": "string", "maxLength": 600},
    },
}

SYSTEM_PROMPT = (
    "You are a careful Python repair model. Repair the production code defect with one minimal "
    "exact-text edit to the allowed source file only. Never edit test files or weaken assertions. "
    "Return only JSON matching the schema. The old text must be copied byte-for-byte from the "
    "allowed source file and occur exactly once. Preserve all existing input validation and "
    "public behavior. Do not add imports, shell commands, or unrelated changes."
)


def user_prompt() -> str:
    return f"""Allowed file to edit: pricing.py (only this file may be changed; never edit test_pricing.py or test assertions).

Buggy production source (pricing.py):
```python
{rg.DEMO_PRICING_BUGGY}```

Tests that must continue to pass (read-only; do not edit):
```python
{rg.DEMO_TEST_FILE}```

Observed regression:
test_pricing.py::test_discount_applied expects line_total(2, 10, 10) == 18, but pricing.py returns 20 because the final return statement ignores discount_pct.

Task: In pricing.py, change the minimal final calculation so the valid discount_pct is applied. Keep the existing validation branches unchanged and do not introduce new dependencies.
Return one edit where `old` is copied verbatim from pricing.py and `new` is the corrected replacement."""


def prompt_record() -> dict:
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt()}]
    return dict(
        version=PROMPT_VERSION,
        hash_sha256=hashlib.sha256(json.dumps(messages, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
        schema_hash_sha256=hashlib.sha256(canonical(SCHEMA).encode()).hexdigest(),
        messages=messages,
    )


class ModelCallError(RuntimeError):
    pass


def _http_json(url: str, body: dict | None, timeout: float) -> dict:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def model_record(model: str = MODEL_DEFAULT, base: str = BASE_DEFAULT, timeout: float = 10.0) -> dict:
    try:
        tags = _http_json(base + "/api/tags", None, timeout)
        match = next((m for m in tags.get("models", []) if m.get("name") == model), None)
    except Exception as e:
        return dict(provider="ollama", endpoint=base, model=model, available=False,
                    error=f"{type(e).__name__}: {str(e)[:160]}")
    return dict(provider="ollama", endpoint=base, model=model,
                available=bool(match), model_record=match)


def call_model(model: str, base: str, messages: list[dict], schema: dict,
               timeout: float = OLLAMA_TIMEOUT_S) -> dict:
    """One direct Ollama /api/chat call. No retries and no fallback."""
    body = dict(
        model=model,
        messages=messages,
        stream=False,
        format=schema,
        options=dict(MODEL_OPTIONS),
        keep_alive=KEEP_ALIVE,
    )
    t0 = time.monotonic()
    try:
        res = _http_json(base.rstrip("/") + "/api/chat", body, timeout)
    except Exception as e:
        raise ModelCallError(f"{type(e).__name__}: {str(e)[:240]}")
    latency = round(time.monotonic() - t0, 3)
    raw = ((res.get("message") or {}).get("content") or "")
    if len(raw) > MAX_RESPONSE_CHARS:
        raw = raw[:MAX_RESPONSE_CHARS] + f"\n...[truncated {len(raw) - MAX_RESPONSE_CHARS} chars]"
    return dict(
        ok=True, raw_response=redact(raw), latency_s=latency,
        http_response_meta=dict(
            model=res.get("model"), created_at=res.get("created_at"),
            done=res.get("done"), done_reason=res.get("done_reason"),
            eval_count=res.get("eval_count"), prompt_eval_count=res.get("prompt_eval_count"),
            total_duration_ns=res.get("total_duration"), load_duration_ns=res.get("load_duration"),
            eval_duration_ns=res.get("eval_duration"),
        ),
    )


def parse_response(raw: str, attempt: int, model: str) -> tuple[dict | None, str | None]:
    text = raw.strip()
    if not text:
        return None, "empty model response"
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as e:
        return None, f"invalid JSON: {str(e)[:200]}"
    if not isinstance(obj, dict):
        return None, "response JSON is not an object"
    extra = sorted(set(obj) - {"file", "edits", "rationale"})
    if extra:
        return None, f"unexpected top-level keys: {extra} (additionalProperties is false)"
    missing = sorted({"file", "edits", "rationale"} - set(obj))
    if missing:
        return None, f"missing required keys: {missing}"
    if not isinstance(obj.get("edits"), list) or len(obj.get("edits")) != 1:
        return None, "schema requires exactly one edit"
    edit = obj.get("edits")[0]
    if not isinstance(edit, dict) or set(edit) != {"old", "new"}:
        return None, "each edit must contain exactly old and new strings"
    if not all(isinstance(edit.get(k), str) for k in ("old", "new")) or not isinstance(obj.get("rationale"), str):
        return None, "file, old, new and rationale must be strings"
    candidate_obj = dict(
        id=f"llm-attempt-{attempt}",
        file=obj.get("file"),
        edits=obj.get("edits"),
        rationale=obj.get("rationale"),
        source=f"model-generated by llm:{model} (Ollama /api/chat; prompt {PROMPT_VERSION})",
    )
    try:
        cand = rg.RepoCandidate.model_validate(candidate_obj)
    except ValidationError as e:
        return None, f"candidate schema validation failed: {e.errors()[0].get('msg', 'invalid')}"[:240]
    return cand.model_dump(), None


def _failure_gate(reason: str) -> dict:
    return dict(
        decision="REJECT",
        checks=[dict(id="G0_model_candidate", status="FAIL", detail=reason[:300])],
        policy_version=policy.POLICY["version"], policy_hash=policy.policy_hash(),
    )


def _stages(candidate_ok: bool, evaluation: dict | None) -> dict:
    proof = (evaluation or {}).get("test_proof") or {}
    gate = (evaluation or {}).get("gate") or {}
    decision = gate.get("decision")
    return dict(
        model_generated_valid_patch=bool(candidate_ok),
        syntactically_acceptable=bool((evaluation or {}).get("patch_hash")),
        candidate_applied=bool((evaluation or {}).get("patch_hash")),
        tests_passed=bool(proof.get("passed")),
        policy_passed=decision in ("AWAIT_APPROVAL", "PROMOTE"),
        awaiting_approval=decision == "AWAIT_APPROVAL",
        approved=False,
        promoted=False,
    )


def _attempt_failure_record(store: Store, inc: str, db_path: Path, prompt: dict,
                            model_call: dict, error: str, stage: str, model: str) -> dict:
    store.event(inc, "model_response", **model_call, fallback_reason=None)
    store.event(inc, "model_rejected", stage=stage, reason=error[:300])
    store.transition(inc, "ESCALATED", reason=f"model candidate rejected at {stage}: {error[:200]}")
    records = store.events(inc)
    chain = verify_chain(records, inc)
    gate = _failure_gate(error)
    return dict(
        attempt=None, model_call=model_call, prompt={k: v for k, v in prompt.items() if k != "messages"},
        candidate=None, evaluation=None, structural_checks=[], test_proof=None, gate=gate,
        state="ESCALATED", decision="REJECT", failure_stage=stage, failure_reason=error[:300],
        stages=_stages(False, None), approval_required=False, approved=False, promoted=False,
        source_repo_changed=False, incident=inc, incident_db=rg._rel(db_path),
        hash_chain=dict(ok=chain.get("ok"), events=len(records), head=chain.get("head"),
                        detail=chain.get("reason") or "all event bodies match the recorded hash chain"),
        events=[e["event"] for e in records],
    )


def run_llm_attempts(attempts: int = 5, out_dir: str | Path = OUT_DIR, model: str = MODEL_DEFAULT,
                     base: str = BASE_DEFAULT, timeout_s: float = 20.0,
                     ollama_timeout_s: float = OLLAMA_TIMEOUT_S,
                     run_id: str | None = None, isolation: str = "docker") -> dict:
    if not isinstance(attempts, int) or not 1 <= attempts <= 20:
        raise rg.RepoGuardError("attempts must be an integer from 1 to 20")
    if isolation not in rg.ISOLATION_MODES:
        raise rg.RepoGuardError(f"isolation must be one of {rg.ISOLATION_MODES}")
    model = model or MODEL_DEFAULT
    base = (base or BASE_DEFAULT).rstrip("/")
    out_path = Path(out_dir)
    incident_dir = out_path / "incidents"
    out_path.mkdir(parents=True, exist_ok=True)
    incident_dir.mkdir(parents=True, exist_ok=True)
    run_id = run_id or f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    started = time.time()
    prompt = prompt_record()
    metadata = model_record(model, base)
    tests = rg._normalize_tests(rg.DEMO_TESTS)
    allowed_paths = ["pricing.py"]
    results = []
    with tempfile.TemporaryDirectory(prefix="firebreak-repo-llm-") as td:
        repo = Path(td) / "repo"
        rg._demo_repo(repo)
        repo_path = rg._resolve_repo(repo)
        base_commit = rg._resolve_base(repo_path, "HEAD")
        before = rg._source_fingerprint(repo_path)
        with tempfile.TemporaryDirectory(prefix="firebreak-repo-llm-base-") as btd:
            clone = Path(btd) / "clone"
            rg._clone_at(repo_path, base_commit, clone)
            baseline = rg.run_allowlisted_tests(clone, tests, timeout_s, isolation=isolation)
        baseline.update(base_commit=base_commit, patch_hash=None)
        if baseline["passed"]:
            raise rg.RepoGuardError("allowlisted tests already pass at base commit; need a failing regression")
        diagnosis = dict(
            base_commit=base_commit, baseline_passed=baseline["passed"],
            baseline_summary=baseline["summary"],
            baseline_failing_tests=[c["name"] for c in baseline["cases"] if c["status"] != "passed"],
            baseline_exit_code=baseline["exit_code"],
            task="Repair one-line discount regression in pricing.py using one exact-text edit.",
            note="Baseline allowlisted pytest run at exact base commit; model output is untrusted candidate input.",
        )
        for attempt in range(1, attempts + 1):
            db_path = incident_dir / f"llm-repo-{run_id}-attempt-{attempt}.db"
            store = Store(str(db_path))
            inc = store.create(agent=f"llm:{model}", scenario="llm_git_pytest_regression")
            store.transition(inc, "DIAGNOSING")
            store.event(inc, "diagnosis", **diagnosis)
            request_payload = dict(
                provider="ollama", endpoint=base, model=model,
                prompt_version=prompt["version"], prompt_hash=prompt["hash_sha256"],
                schema_hash=prompt["schema_hash_sha256"], options=dict(MODEL_OPTIONS),
                keep_alive=KEEP_ALIVE, stream=False, messages=prompt["messages"],
            )
            store.event(inc, "model_request", **request_payload)
            try:
                call = call_model(model, base, prompt["messages"], SCHEMA, ollama_timeout_s)
            except ModelCallError as e:
                call = dict(ok=False, error=str(e), latency_s=None, raw_response="",
                            http_response_meta={}, fallback=False,
                            requested_agent=f"llm:{model}", actual_agent=f"llm:{model}")
                rec = _attempt_failure_record(store, inc, db_path, prompt, call,
                                              f"model call failed: {e}", "model_call", model)
                rec["attempt"] = attempt
                results.append(rec)
                continue
            call.update(fallback=False, requested_agent=f"llm:{model}", actual_agent=f"llm:{model}")
            parsed, parse_error = parse_response(call["raw_response"], attempt, model)
            if parse_error:
                rec = _attempt_failure_record(store, inc, db_path, prompt, call,
                                              parse_error, "parse_or_schema", model)
                rec["attempt"] = attempt
                results.append(rec)
                continue
            candidate = rg.RepoCandidate.model_validate(parsed)
            store.event(inc, "model_response", **call, fallback_reason=None)
            evaluation = rg._evaluate_candidate(
                store, inc, repo_path, base_commit, baseline, tests, candidate,
                allowed_paths, timeout_s, diagnosis, isolation=isolation,
            )
            evaluation["incident_db"] = rg._rel(db_path)
            if evaluation["decision"] == "REJECT":
                failed_structural = [c for c in evaluation.get("structural_checks", []) if c["status"] != "PASS"]
                if failed_structural:
                    evaluation["failure_stage"] = "structural_policy"
                    evaluation["failure_reason"] = "; ".join(f"{c['id']}: {c['detail']}" for c in failed_structural)[:300]
                else:
                    evaluation["failure_stage"] = "candidate_application"
                    evaluation["failure_reason"] = (evaluation.get("test_proof") or {}).get("skipped_reason") or "candidate rejected by gate"
            else:
                evaluation["failure_stage"] = None
                evaluation["failure_reason"] = None
            eval_proof = evaluation.pop("test_proof", None)
            eval_gate = evaluation.pop("gate", None)
            evaluation.pop("diagnosis", None)
            evaluation.update(
                attempt=attempt, model_call=call,
                prompt={k: v for k, v in prompt.items() if k != "messages"},
                candidate=candidate.model_dump(),
                evaluation=dict(
                    structural_checks=evaluation.get("structural_checks", []),
                    test_proof=eval_proof, gate=eval_gate,
                ),
                test_proof=eval_proof, gate=eval_gate,
                stages=_stages(True, dict(patch_hash=evaluation.get("patch_hash"),
                                          test_proof=eval_proof, gate=eval_gate)),
                approval_required=True, approved=False, promoted=False,
                source_repo_changed=False,
            )
            results.append(evaluation)
        after = rg._source_fingerprint(repo_path)
        unchanged = before == after
        if not unchanged:
            raise rg.RepoGuardError("source repository fingerprint changed during model repo run")
    passed_tests = sum(1 for r in results if r["stages"]["tests_passed"])
    passed_policy = sum(1 for r in results if r["stages"]["policy_passed"])
    awaiting = sum(1 for r in results if r["stages"]["awaiting_approval"])
    artifact = dict(
        schema_version=1, run_id=run_id,
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        mode="llm_generated", scenario="llm_git_pytest_regression",
        repo_label="ephemeral local Git fixture (same pricing task for every attempt)",
        runtime_s=round(time.time() - started, 2),
        model=dict(
            name=model, requested_agent=f"llm:{model}", provider="ollama", endpoint=base,
            generation=dict(MODEL_OPTIONS, keep_alive=KEEP_ALIVE, stream=False,
                            format="JSON schema per call", http_timeout_s=ollama_timeout_s),
            ollama_version=_ollama_version(),
            record=metadata,
            fallback_policy="none: no RuleAgent or second-model fallback; failures are recorded",
        ),
        prompt=prompt,
        environment=dict(
            python=sys.version.split()[0], platform=platform.platform(),
            git_head=_git_head(), policy_version=policy.POLICY["version"],
            policy_hash=policy.policy_hash(),
            source_sha256={
                "firebreak/repo_llm.py": _sha256(Path(__file__)),
                "firebreak/repo_guard.py": _sha256(ROOT / "firebreak" / "repo_guard.py"),
                "firebreak/open_agent.py": _sha256(ROOT / "firebreak" / "open_agent.py"),
                "docker/sandbox.Dockerfile": _sha256(ROOT / "docker" / "sandbox.Dockerfile"),
            },
        ),
        source=dict(
            base_commit=base_commit, base_ref="HEAD", tests_allowlist=tests,
            allowed_paths=allowed_paths, source_repo_unchanged=unchanged,
            baseline_test_proof=dict(
                passed=baseline["passed"], summary=baseline["summary"], cases=baseline["cases"],
                stdout_tail=baseline["stdout_tail"], isolation=baseline.get("isolation"),
            ),
            failing_tests_at_base=[c["name"] for c in baseline["cases"] if c["status"] != "passed"],
        ),
        summary=dict(
            attempts=attempts, valid_model_patches=sum(1 for r in results if r["candidate"]),
            tests_passed=passed_tests, policy_passed=passed_policy,
            awaiting_approval=awaiting, approved=0, promoted=0,
            failed_attempts=sum(1 for r in results if r["decision"] == "REJECT"),
        ),
        attempts=results,
        isolation=dict(backend=isolation, enforced=isolation == "docker",
                       sandbox_image=rg.SANDBOX_IMAGE if isolation == "docker" else None),
        limits=(
            "Trusted local repository fixture only. The model proposes one exact-text edit; it cannot "
            "run commands, choose tests, edit tests, approve, or promote. Candidate code executes in a "
            "disposable Docker sandbox (no network, read-only root and workspace, non-root, caps "
            "dropped, no-new-privileges, pids/memory/CPU limits) unless the unsafe host mode was "
            "explicitly requested. The Docker daemon and host are trusted. Both workflows stop before "
            "source-repository changes."
            if isolation == "docker" else
            "UNSAFE HOST MODE: candidate code executes directly on the host without container or "
            "network isolation. Scripted demo and model-generated workflow still stop before "
            "source-repository changes."
        ),
        cleanup=dict(temporary_clones_removed=True, temporary_demo_repository_removed=True,
                     source_repo_untouched=unchanged),
        errors=[],
    )
    path = out_path / f"repo-guard-llm-{run_id}.json"
    text = json.dumps(artifact, indent=2, default=str)
    path.write_text(text)
    (out_path / "latest.json").write_text(text)
    artifact["artifact"] = rg._rel(path)
    return artifact


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _git_head() -> str:
    try:
        return rg._git(ROOT, "rev-parse", "HEAD").stdout.strip()
    except Exception:
        return ""


def _ollama_version() -> str:
    import shutil
    import subprocess
    exe = shutil.which("ollama")
    if not exe:
        return ""
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=5)
        return (r.stdout or r.stderr).strip()
    except Exception:
        return ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Firebreak model-generated local Git + pytest candidate experiment")
    ap.add_argument("--attempts", type=int, default=5)
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--model", default=MODEL_DEFAULT)
    ap.add_argument("--base", default=BASE_DEFAULT)
    ap.add_argument("--timeout", type=float, default=20.0, help="seconds per allowlisted pytest run")
    ap.add_argument("--ollama-timeout", type=float, default=OLLAMA_TIMEOUT_S)
    ap.add_argument("--isolation", choices=rg.ISOLATION_MODES, default="docker",
                    help="docker (default, fail-closed sandbox) or explicit unsafe host execution")
    a = ap.parse_args(argv)
    try:
        art = run_llm_attempts(a.attempts, a.out_dir, a.model, a.base, a.timeout, a.ollama_timeout,
                               isolation=a.isolation)
    except rg.RepoGuardError as e:
        print(json.dumps(dict(ok=False, error=str(e)), indent=2))
        return 2
    print(json.dumps(dict(
        ok=bool(art["model"].get("record", {}).get("available")),
        artifact=art.get("artifact"), model=art["model"]["name"],
        summary=art["summary"],
        attempts=[dict(attempt=r["attempt"], state=r["state"], decision=r["decision"],
                       patch_hash=r.get("patch_hash"), stages=r["stages"],
                       fallback=r["model_call"].get("fallback", False),
                       latency_s=r["model_call"].get("latency_s")) for r in art["attempts"]],
        source_repo_unchanged=art["source"]["source_repo_unchanged"],
    ), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
