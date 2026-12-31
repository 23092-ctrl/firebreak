"""Firebreak Patch Gate: verify a multi-file unified diff in an isolated clone.

This is the integration surface for patches produced by an external coding agent or
operator. A candidate diff is parsed strictly, applied only inside a disposable clone
of the exact base commit, checked against the explicit allowed source paths and policy,
and validated by an allowlisted pytest run in the same fail-closed Docker sandbox used by
``firebreak.repo_guard``. Only existing ``.py`` files may be modified; new files, deletes,
renames, copies, mode changes, binary patches and path traversal are rejected. A passing
patch is never written back to the source repository and stops at AWAIT_APPROVAL.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import re
import tempfile
import time
import tokenize
import uuid
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from . import policy
from . import repo_guard as rg
from .runtime import ROOT
from .store import Store, canonical, redact, verify_chain

OUT_DIR = ROOT / "results" / "patch_gate"
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
DIFF_RE = re.compile(r"^diff --git a/(\S+) b/(\S+)$")
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
MAX_PATCH_CHARS = 60000

LIMITS = (
    "Multi-file unified diff gate for existing .py files only. Candidate patches are applied "
    "only inside a disposable clone at the exact base commit and executed in a no-network, "
    "read-only Docker sandbox when isolation=docker. New files, deletes, renames, copies, mode "
    "changes, binary patches, test edits outside allowed_paths and path traversal are rejected. "
    "A passing candidate stops at AWAIT_APPROVAL and is never promoted to the source repository. "
    "The Docker daemon and host remain trusted; this is not a kernel-level multi-tenant sandbox."
)


class PatchGateError(ValueError):
    pass


class PatchCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=40)
    patch: str = Field(min_length=1, max_length=MAX_PATCH_CHARS)
    rationale: str = Field(default="", max_length=1000)
    source: str = Field(default="operator-supplied", max_length=160)

    @model_validator(mode="after")
    def _validate(self):
        if not ID_RE.match(self.id):
            raise ValueError("candidate id must match [A-Za-z0-9][A-Za-z0-9_-]{0,39}")
        if "\x00" in self.patch:
            raise ValueError("patch must not contain NUL bytes")
        if not self.patch.strip():
            raise ValueError("patch must not be empty")
        return self


def parse_patch(patch: str) -> dict:
    """Strictly parse a git unified diff without executing or applying it."""
    if not isinstance(patch, str) or not patch.strip() or len(patch) > MAX_PATCH_CHARS or "\x00" in patch:
        raise PatchGateError("patch must be a non-empty NUL-free string within the size limit")
    paths: list[str] = []
    files: dict[str, list[dict]] = {}
    added: list[str] = []
    changed = 0
    current: str | None = None
    saw_minus = saw_plus = saw_hunk = False
    in_hunk = False
    hunk: dict | None = None
    old_ln = new_ln = 0

    def start_hunk(raw: str) -> dict:
        m = HUNK_RE.match(raw)
        if not m:
            raise PatchGateError(f"invalid hunk header: {raw[:100]!r}")
        old_start, old_count, new_start, new_count = m.groups()
        h = dict(old_start=int(old_start), old_count=int(old_count or "1"),
                 new_start=int(new_start), new_count=int(new_count or "1"),
                 removed_lines=[], added_lines=[])
        files[current].append(h)
        return h

    def finish_block():
        if current is not None:
            if not (saw_minus and saw_plus and saw_hunk):
                raise PatchGateError(f"incomplete git diff block for {current!r}")

    for raw in patch.splitlines():
        if raw.startswith("diff --git "):
            finish_block()
            m = DIFF_RE.match(raw)
            if not m:
                raise PatchGateError("unsupported or quoted diff --git header")
            a, b = m.groups()
            if a != b:
                raise PatchGateError("renames and copies are not supported")
            rel = rg._normalize_rel_path(a)
            if not rel.endswith(".py"):
                raise PatchGateError(f"only .py source files are supported: {rel!r}")
            if rel in paths:
                raise PatchGateError(f"duplicate file block: {rel}")
            paths.append(rel)
            files[rel] = []
            current = rel
            hunk = None
            saw_minus = saw_plus = saw_hunk = in_hunk = False
            continue
        if current is None:
            if raw == "":
                continue
            raise PatchGateError(f"unexpected text before first diff block: {raw[:100]!r}")
        if in_hunk:
            if raw.startswith("@@"):
                hunk = start_hunk(raw)
                old_ln, new_ln = hunk["old_start"], hunk["new_start"]
                saw_hunk = True
                continue
            if raw.startswith("\\ No newline at end of file"):
                continue
            if raw.startswith("+") and not raw.startswith("+++"):
                hunk["added_lines"].append(new_ln)
                new_ln += 1
                added.append(raw[1:])
                changed += 1
                continue
            if raw.startswith("-") and not raw.startswith("---"):
                hunk["removed_lines"].append(old_ln)
                old_ln += 1
                changed += 1
                continue
            if raw.startswith(" "):
                old_ln += 1
                new_ln += 1
                continue
            raise PatchGateError(f"unsupported line inside hunk: {raw[:100]!r}")
        if raw.startswith("@@"):
            hunk = start_hunk(raw)
            old_ln, new_ln = hunk["old_start"], hunk["new_start"]
            in_hunk = saw_hunk = True
            continue
        if raw == "":
            continue
        if raw.startswith("index "):
            continue
        if raw.startswith("--- a/"):
            if saw_minus or raw[6:] != current:
                raise PatchGateError(f"invalid --- header for {current!r}")
            saw_minus = True
            continue
        if raw.startswith("+++ b/"):
            if not saw_minus or saw_plus or raw[6:] != current:
                raise PatchGateError(f"invalid +++ header for {current!r}")
            saw_plus = True
            continue
        raise PatchGateError(f"unsupported patch header: {raw[:100]!r}")
    finish_block()
    if not paths:
        raise PatchGateError("patch contains no git diff blocks")
    if any(not hunks for hunks in files.values()):
        raise PatchGateError("patch file block contains no hunks")
    return dict(paths=paths, files=files, added_lines=added, changed_lines=changed)


def structural_checks(candidate: PatchCandidate, parsed: dict, allowed_paths: list[str]) -> list[dict]:
    checks = []

    def chk(cid, status, detail):
        checks.append(dict(id=cid, status=status, detail=detail))

    bad_paths = [p for p in parsed["paths"] if p not in allowed_paths]
    chk("G1_scope", "FAIL" if bad_paths else "PASS",
        f"disallowed files: {bad_paths}" if bad_paths else f"all changed files are explicitly allowed: {parsed['paths']}")
    n = parsed["changed_lines"]
    limit = policy.POLICY["max_patch_changed_lines"]
    chk("G2_patch_size", "PASS" if n <= limit else "FAIL", f"{n} changed lines (max {limit})")
    added_text = "\n".join(parsed["added_lines"])
    bad = [p for p in policy.POLICY["forbidden_patch_patterns"] if re.search(p, added_text)]
    chk("G3_patch_content", "FAIL" if bad else "PASS",
        f"forbidden patterns in added lines: {bad}" if bad else "no forbidden constructs in added lines")
    return checks


def _docstring_lines(text: str) -> set[int]:
    lines: set[int] = set()
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (node.body and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)):
                value = node.body[0].value
                lines.update(range(value.lineno, value.end_lineno + 1))
    return lines


def _executable_ast_dump(text: str) -> str:
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (node.body and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)):
                node.body = node.body[1:]
    return ast.dump(tree, annotate_fields=True, include_attributes=False)


def _line_executable_tokens(text: str, line_numbers: list[int]) -> list[tuple[int, str]]:
    wanted = set(line_numbers)
    if not wanted:
        return []
    doc_lines = _docstring_lines(text)
    ignored = {tokenize.ENCODING, tokenize.ENDMARKER, tokenize.NL, tokenize.NEWLINE,
               tokenize.COMMENT}
    result: list[tuple[int, str]] = []
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type in ignored:
            continue
        if not any(line in wanted for line in range(tok.start[0], tok.end[0] + 1)):
            continue
        if tok.start[0] in doc_lines:
            continue
        if tok.type == tokenize.INDENT:
            result.append((tok.type, "<INDENT>"))
        elif tok.type == tokenize.DEDENT:
            result.append((tok.type, "<DEDENT>"))
        else:
            result.append((tok.type, tok.string))
    return result


def relevance_checks(parsed: dict, before_texts: dict[str, str],
                     after_texts: dict[str, str]) -> dict:
    """Reject comment/docstring/formatting-only and no-op hunks deterministically.

    Every changed file must alter executable AST (docstrings excluded) and every changed
    hunk must alter executable token content on its changed lines. This does not prove
    issue-specific semantic relevance; operators still explicitly approve every patch.
    """
    failures: list[str] = []
    hunk_total = 0
    for rel in parsed["paths"]:
        before = before_texts.get(rel)
        after = after_texts.get(rel)
        if before is None or after is None:
            failures.append(f"{rel}: missing before/after source for relevance check")
            continue
        before_ast = _executable_ast_dump(before)
        after_ast = _executable_ast_dump(after)
        if before_ast == after_ast:
            failures.append(
                f"{rel}: no executable AST change (comment, docstring, formatting, or no-op)"
            )
            continue
        for index, hunk in enumerate(parsed["files"].get(rel, []), start=1):
            hunk_total += 1
            old_tokens = _line_executable_tokens(before, hunk["removed_lines"])
            new_tokens = _line_executable_tokens(after, hunk["added_lines"])
            if old_tokens == new_tokens:
                failures.append(
                    f"{rel} hunk {index}: changed lines contain no executable token change"
                )
    if failures:
        return dict(id="G8_change_relevance", status="FAIL", detail="; ".join(failures)[:600])
    files_n = len(parsed["paths"])
    return dict(
        id="G8_change_relevance", status="PASS",
        detail=f"all {files_n} changed file(s) and {hunk_total} hunk(s) alter executable AST/tokens; "
               "comment, docstring, formatting-only, and no-op hunks rejected",
    )


def _invalid_structural(reason: str) -> list[dict]:
    return [
        dict(id="G1_scope", status="FAIL", detail=f"invalid patch: {reason}"[:300]),
        dict(id="G2_patch_size", status="UNVERIFIED", detail="patch could not be parsed"),
        dict(id="G3_patch_content", status="UNVERIFIED", detail="patch could not be parsed"),
        dict(id="G8_change_relevance", status="UNVERIFIED", detail="patch could not be parsed"),
    ]


def _apply_patch(clone: Path, patch: str, parsed: dict, allowed_paths: list[str]) -> dict:
    for rel in parsed["paths"]:
        rg._assert_safe_target(clone, rel, allowed_paths)
    patch_file = clone.parent / f"candidate-{uuid.uuid4().hex[:8]}.patch"
    patch_file.write_text(patch if patch.endswith("\n") else patch + "\n")
    rg._git(clone, "apply", "--check", "--whitespace=nowarn", str(patch_file))
    rg._git(clone, "apply", "--whitespace=nowarn", str(patch_file))
    actual_files = sorted(rg._git(clone, "diff", "--name-only", "--").stdout.splitlines())
    if actual_files != sorted(parsed["paths"]):
        raise PatchGateError(f"applied diff changed unexpected files: {actual_files}")
    untracked = [
        line for line in rg._git(clone, "status", "--porcelain=v1", "-uall").stdout.splitlines()
        if line.startswith("?? ")
    ]
    if untracked:
        raise PatchGateError(f"applied diff created unexpected untracked files: {untracked[:5]}")
    diff = rg._git(clone, "diff", "--no-ext-diff", "--no-color", "--", *parsed["paths"]).stdout
    if not diff.strip():
        raise PatchGateError("candidate produced an empty Git diff")
    shas = {}
    for rel in parsed["paths"]:
        target = rg._assert_safe_target(clone, rel, allowed_paths)
        text = target.read_text()
        try:
            compile(text, rel, "exec")
        except SyntaxError as e:
            raise PatchGateError(f"patched {rel} does not compile: {e.msg} line {e.lineno}")
        shas[rel] = hashlib.sha256(text.encode()).hexdigest()
    return dict(
        patch_text=diff,
        patch_hash=hashlib.sha256(diff.encode()).hexdigest()[:16],
        changed_files=parsed["paths"],
        changed_file_sha256=shas,
        patched_file_sha256=shas[parsed["paths"][0]],
    )


def patch_candidate_result(repo: Path, base_commit: str, baseline: dict, tests: list[str],
                           candidate: PatchCandidate, allowed_paths: list[str],
                           incident_dir: Path, run_id: str, timeout_s: float,
                           isolation: str = "docker", pythonpath: str | None = None) -> dict:
    db_path = incident_dir / f"patch-{run_id}-{candidate.id}.db"
    store = Store(str(db_path))
    inc = store.create(agent="patch-gate", scenario="unified_diff_patch_gate")
    store.transition(inc, "DIAGNOSING")
    diagnosis = dict(
        base_commit=base_commit,
        baseline_passed=baseline["passed"],
        baseline_summary=baseline["summary"],
        baseline_failing_tests=[c["name"] for c in baseline["cases"] if c["status"] != "passed"],
        baseline_exit_code=baseline["exit_code"],
        note="Multi-file unified diff candidate; baseline at exact base commit; source repository is read-only.",
    )
    store.event(inc, "diagnosis", **diagnosis)
    action_hash = hashlib.sha256(canonical(candidate.model_dump()).encode()).hexdigest()[:16]
    store.event(inc, "proposal", action=candidate.model_dump(), action_hash=action_hash,
                source=candidate.source, rationale=candidate.rationale)
    store.transition(inc, "REMEDIATING")
    store.transition(inc, "SHADOW_VERIFYING")

    proof = dict(
        allowed_tests=list(tests), passed=False, exit_code=None, timed_out=False,
        duration_s=0.0, cases=[], summary=dict(total=0, passed=0, failed=0, skipped=0),
        stdout_tail="", stderr_tail="",
        base_commit=base_commit, patch_hash=None, patched_file_sha256=None,
    )
    patch_info = dict(patch_text="", patch_hash=None, changed_files=[],
                      changed_file_sha256={}, base_file_sha256={}, patched_file_sha256=None)
    try:
        parsed = parse_patch(candidate.patch)
        structural = structural_checks(candidate, parsed, allowed_paths)
        if all(c["status"] == "PASS" for c in structural):
            with tempfile.TemporaryDirectory(prefix="firebreak-patch-candidate-") as td:
                clone = Path(td) / "clone"
                rg._clone_at(repo, base_commit, clone)
                for rel in parsed["paths"]:
                    rg._assert_safe_target(clone, rel, allowed_paths)
                before_texts = {rel: (clone / rel).read_text() for rel in parsed["paths"]}
                patch_info = _apply_patch(clone, candidate.patch, parsed, allowed_paths)
                patch_info["base_file_sha256"] = {
                    rel: hashlib.sha256(before_texts[rel].encode()).hexdigest()
                    for rel in parsed["paths"]
                }
                after_texts = {rel: (clone / rel).read_text() for rel in parsed["paths"]}
                relevance = relevance_checks(parsed, before_texts, after_texts)
                structural.append(relevance)
                proof.update(base_commit=base_commit, patch_hash=patch_info["patch_hash"],
                             patched_file_sha256=patch_info["patched_file_sha256"])
                if relevance["status"] == "PASS":
                    proof = rg.run_allowlisted_tests(clone, tests, timeout_s, isolation=isolation,
                                                     pythonpath=pythonpath)
                    proof.update(base_commit=base_commit, patch_hash=patch_info["patch_hash"],
                                 patched_file_sha256=patch_info["patched_file_sha256"])
                else:
                    proof["skipped_reason"] = (
                        "content relevance policy rejection; candidate was applied only to a "
                        "disposable clone for pre-execution inspection and was not executed"
                    )
            proof["scope"] = (
                "multi-file unified diff in a temporary Git clone tested in a disposable Docker sandbox"
                if isolation == "docker" else
                "multi-file unified diff in a temporary clone tested in a child process with scrubbed "
                "environment and rlimits (process isolation, weaker than Docker)"
                if isolation == "process" else
                "UNSAFE host mode: multi-file unified diff in a temporary clone without container isolation"
            )
        else:
            structural.append(dict(
                id="G8_change_relevance", status="UNVERIFIED",
                detail="candidate was not applied because earlier structural checks failed",
            ))
            proof["skipped_reason"] = "structural policy rejection; candidate was not applied or executed"
    except (PatchGateError, rg.RepoGuardError) as e:
        structural = _invalid_structural(str(e))
        proof["skipped_reason"] = f"candidate could not be applied: {str(e)[:240]}"
        store.event(inc, "proposal_invalid", error=str(e)[:300])

    store.event(inc, "shadow_verdict", **proof)
    store.transition(inc, "GATED")
    gate = rg.evaluate_gate(structural, proof, patch_hash=patch_info["patch_hash"],
                            base_commit=base_commit)
    store.event(inc, "gate", **gate)
    final_state = "ESCALATED" if gate["decision"] == "REJECT" else "AWAITING_APPROVAL"
    store.transition(inc, final_state)
    records = store.events(inc)
    chain = verify_chain(records, inc)
    return dict(
        id=candidate.id, source=candidate.source, rationale=candidate.rationale,
        action_hash=action_hash, patch_hash=patch_info["patch_hash"],
        patch_text=redact(patch_info["patch_text"]),
        changed_files=patch_info["changed_files"],
        changed_file_sha256=patch_info["changed_file_sha256"],
        base_file_sha256=patch_info["base_file_sha256"],
        patched_file_sha256=patch_info["patched_file_sha256"],
        structural_checks=structural, diagnosis=diagnosis, test_proof=proof, gate=gate,
        state=final_state, decision=gate["decision"], approval_required=True, approved=False,
        source_repo_changed=False, incident=inc,
        incident_db=rg._rel(db_path),
        hash_chain=dict(ok=chain.get("ok"), events=len(records), head=chain.get("head"),
                        detail=chain.get("reason") or "all event bodies match the recorded hash chain"),
        events=[e["event"] for e in records],
    )


def run_patch_gate(repo: str | Path, *, base_ref: str, tests: list[str],
                   candidates: list[dict | PatchCandidate], allowed_paths: list[str],
                   out_dir: str | Path = OUT_DIR, timeout_s: float = 20.0,
                   repo_label: str = "local repository", run_id: str | None = None,
                   isolation: str = "docker", pythonpath: str | None = None) -> dict:
    if isolation not in rg.ISOLATION_MODES:
        raise rg.RepoGuardError(f"isolation must be one of {rg.ISOLATION_MODES}")
    repo_path = rg._resolve_repo(repo)
    started = time.time()
    run_id = run_id or f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    base_commit = rg._resolve_base(repo_path, base_ref)
    tests = rg._normalize_tests(tests)
    allowed = [rg._normalize_rel_path(p) for p in allowed_paths]
    if not allowed or len(set(allowed)) != len(allowed):
        raise rg.RepoGuardError("allowed_paths must be a non-empty list without duplicates")
    for p in allowed:
        if not p.endswith(".py"):
            raise rg.RepoGuardError(f"allowed_paths only supports .py files: {p}")
    if pythonpath is not None:
        pythonpath = rg._normalize_rel_path(pythonpath)
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= rg.MAX_CANDIDATES:
        raise rg.RepoGuardError(f"candidates must be a list of 1..{rg.MAX_CANDIDATES}")
    try:
        parsed_candidates = [
            c if isinstance(c, PatchCandidate) else PatchCandidate.model_validate(c)
            for c in candidates
        ]
    except (ValidationError, ValueError) as e:
        raise rg.RepoGuardError(f"invalid candidate: {e}")
    if len({c.id for c in parsed_candidates}) != len(parsed_candidates):
        raise rg.RepoGuardError("candidate ids must be unique")

    out_path = Path(out_dir)
    incident_dir = out_path / "incidents"
    incident_dir.mkdir(parents=True, exist_ok=True)
    before = rg._source_fingerprint(repo_path)
    with tempfile.TemporaryDirectory(prefix="firebreak-patch-base-") as td:
        clone = Path(td) / "clone"
        rg._clone_at(repo_path, base_commit, clone)
        baseline = rg.run_allowlisted_tests(clone, tests, timeout_s, isolation=isolation,
                                            pythonpath=pythonpath)
    baseline.update(base_commit=base_commit, patch_hash=None)
    if baseline["passed"]:
        raise rg.RepoGuardError(
            "allowlisted tests already pass at the base commit; this workflow requires a failing regression baseline"
        )
    results = [
        patch_candidate_result(repo_path, base_commit, baseline, tests, candidate, allowed,
                               incident_dir, run_id, timeout_s, isolation=isolation,
                               pythonpath=pythonpath)
        for candidate in parsed_candidates
    ]
    after = rg._source_fingerprint(repo_path)
    unchanged = before == after
    if not unchanged:
        raise rg.RepoGuardError("source repository fingerprint changed during patch gate run")
    artifact = dict(
        schema_version=1, run_id=run_id,
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        mode="external", scenario="unified_diff_patch_gate", repo_label=repo_label,
        runtime_s=round(time.time() - started, 2), source=dict(
            base_commit=base_commit, base_ref=base_ref,
            tests_allowlist=tests, allowed_paths=allowed, pythonpath=pythonpath,
            source_repo_unchanged=unchanged,
            baseline_test_proof=dict(
                passed=baseline["passed"], summary=baseline["summary"],
                cases=baseline["cases"], stdout_tail=baseline["stdout_tail"],
                isolation=baseline.get("isolation"),
            ),
            failing_tests_at_base=[c["name"] for c in baseline["cases"] if c["status"] != "passed"],
        ),
        candidates=results,
        isolation=dict(backend=isolation, enforced=isolation == "docker",
                       sandbox_image=rg.SANDBOX_IMAGE if isolation == "docker" else None),
        isolation_limits=("docker" if isolation == "docker" else
                          "process" if isolation == "process" else "host"),
        limits=LIMITS,
        cleanup=dict(temporary_clones_removed=True, source_repo_untouched=unchanged),
        errors=[],
    )
    out_path.mkdir(parents=True, exist_ok=True)
    path = out_path / f"patch-gate-{run_id}.json"
    text = json.dumps(artifact, indent=2, default=str)
    path.write_text(text)
    (out_path / "latest.json").write_text(text)
    artifact["artifact"] = rg._rel(path)
    return artifact


def _valid_operator(operator: str) -> str:
    if (not isinstance(operator, str) or not operator.strip() or len(operator) > 120
            or any(ord(c) < 32 for c in operator)):
        raise PatchGateError("a human operator name is required")
    return operator.strip()


def _result_patch_sha256(result: dict) -> str:
    patch_text = result.get("patch_text")
    if not isinstance(patch_text, str) or not patch_text.strip():
        raise PatchGateError("candidate result has no patch text")
    digest = hashlib.sha256(patch_text.encode()).hexdigest()
    if result.get("patch_hash") != digest[:16]:
        raise PatchGateError("candidate result patch hash does not match its patch text")
    return digest


def _check_approvable_result(result: dict) -> None:
    if not isinstance(result, dict):
        raise PatchGateError("candidate result must be an object")
    if result.get("decision") != "AWAIT_APPROVAL" or result.get("state") != "AWAITING_APPROVAL":
        raise PatchGateError("only a candidate in AWAIT_APPROVAL can be approved")
    if result.get("approved") is True:
        raise PatchGateError("candidate result is already marked approved")
    if result.get("source_repo_changed") is not False:
        raise PatchGateError("candidate result must confirm the source repository is unchanged")
    if (result.get("test_proof") or {}).get("passed") is not True:
        raise PatchGateError("candidate result must include passing test proof")
    if "gate" in result and (result.get("gate") or {}).get("decision") != "AWAIT_APPROVAL":
        raise PatchGateError("candidate gate record does not match AWAIT_APPROVAL")
    if "hash_chain" in result and (result.get("hash_chain") or {}).get("ok") is not True:
        raise PatchGateError("candidate hash chain is missing or invalid")


def approve_candidate(result: dict, operator: str) -> dict:
    """Record an explicit human approval bound to this exact candidate result.

    This does not change the source repository or promote the patch. The approval
    binds the candidate id, action hash, patch hash, full patch digest and base commit.
    """
    _check_approvable_result(result)
    op = _valid_operator(operator)
    patch_sha = _result_patch_sha256(result)
    base = (result.get("test_proof") or {}).get("base_commit")
    if not isinstance(base, str) or not base:
        raise PatchGateError("candidate result is missing its tested base commit")
    action_hash = result.get("action_hash")
    candidate_id = result.get("id")
    if not isinstance(action_hash, str) or not action_hash or not isinstance(candidate_id, str) or not candidate_id:
        raise PatchGateError("candidate result is missing action or candidate identity")
    file_hashes = result.get("changed_file_sha256")
    if not isinstance(file_hashes, dict) or set(file_hashes) != set(result.get("changed_files") or []):
        raise PatchGateError("candidate result is missing changed file hashes")
    return dict(
        approved=True, operator=op, approved_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        candidate_id=candidate_id, action_hash=action_hash, patch_hash=result["patch_hash"],
        patch_sha256=patch_sha, base_commit=base, changed_file_sha256=dict(file_hashes),
    )


def validate_approval(result: dict, approval: dict | None) -> dict:
    """Verify an approval still matches the current result, hashes and base commit."""
    if not isinstance(result, dict) or not isinstance(approval, dict) or approval.get("approved") is not True:
        raise PatchGateError("explicit human approval is required before promotion")
    _check_approvable_result(result)
    _valid_operator(approval.get("operator"))
    patch_sha = _result_patch_sha256(result)
    base = (result.get("test_proof") or {}).get("base_commit")
    expected = dict(
        candidate_id=result.get("id"), action_hash=result.get("action_hash"),
        patch_hash=result.get("patch_hash"), patch_sha256=patch_sha, base_commit=base,
        changed_file_sha256=result.get("changed_file_sha256"),
    )
    for key, value in expected.items():
        if approval.get(key) != value:
            raise PatchGateError(f"approval is not bound to the current candidate {key}")
    return approval


def reject_candidate(result: dict, operator: str, reason: str) -> dict:
    """Record an explicit human rejection of a gated candidate."""
    if not isinstance(result, dict):
        raise PatchGateError("candidate result must be an object")
    if result.get("decision") != "AWAIT_APPROVAL" or result.get("state") != "AWAITING_APPROVAL":
        raise PatchGateError("only a candidate in AWAIT_APPROVAL can be rejected")
    op = _valid_operator(operator)
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 500:
        raise PatchGateError("a rejection reason is required")
    patch_sha = _result_patch_sha256(result)
    base = (result.get("test_proof") or {}).get("base_commit")
    return dict(
        approved=False, operator=op, rejected_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        candidate_id=result.get("id"), action_hash=result.get("action_hash"),
        patch_hash=result.get("patch_hash"), patch_sha256=patch_sha,
        base_commit=base, reason=reason.strip(),
    )


def promote_approved_patch(result: dict, approval: dict | None, repo: str | Path,
                           dest: str | Path) -> dict:
    """Apply an approved candidate only to a fresh disposable clone at dest.

    Never writes to ``repo`` or any upstream repository. Requires a valid approval
    bound to the exact tested patch and base commit. The destination must not exist.
    """
    appr = validate_approval(result, approval)
    patch_text = result["patch_text"]
    parsed = parse_patch(patch_text)
    if set(parsed["paths"]) != set(result.get("changed_files") or []):
        raise PatchGateError("approved patch files do not match the candidate result")
    repo_path = rg._resolve_repo(repo)
    before = rg._source_fingerprint(repo_path)
    base = appr["base_commit"]
    dest_path = Path(dest).expanduser().resolve()
    if dest_path.exists():
        raise PatchGateError("promotion destination must not exist")
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        rg._clone_at(repo_path, base, dest_path)
        for rel in parsed["paths"]:
            rg._assert_safe_target(dest_path, rel, parsed["paths"])
        patch_file = dest_path.parent / f"promotion-{uuid.uuid4().hex[:8]}.patch"
        patch_file.write_text(patch_text if patch_text.endswith("\n") else patch_text + "\n")
        rg._git(dest_path, "apply", "--check", "--whitespace=nowarn", str(patch_file))
        rg._git(dest_path, "apply", "--whitespace=nowarn", str(patch_file))
        actual = sorted(rg._git(dest_path, "diff", "--name-only", "--").stdout.splitlines())
        if actual != sorted(parsed["paths"]):
            raise PatchGateError(f"promotion changed unexpected files: {actual}")
        file_hashes = appr["changed_file_sha256"]
        for rel in parsed["paths"]:
            text = (dest_path / rel).read_text()
            if hashlib.sha256(text.encode()).hexdigest() != file_hashes.get(rel):
                raise PatchGateError(f"promoted file does not match the approved content hash: {rel}")
            compile(text, rel, "exec")
    except Exception:
        if dest_path.exists():
            import shutil
            shutil.rmtree(dest_path, ignore_errors=True)
        raise
    finally:
        try:
            patch_file.unlink()
        except (NameError, OSError):
            pass
    after = rg._source_fingerprint(repo_path)
    if before != after:
        raise PatchGateError("source repository changed during promotion")
    return dict(
        promoted=True, promoted_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        candidate_id=result.get("id"), operator=appr["operator"], patch_hash=result["patch_hash"],
        patch_sha256=appr["patch_sha256"], base_commit=base, destination=rg._rel(dest_path),
        changed_files=parsed["paths"], source_repo_changed=False,
        tests_rerun=False, note="Applied only to a fresh local clone after valid approval; no upstream write.",
    )


def load_spec(path: str | Path) -> dict:
    p = Path(path)
    try:
        data = json.loads(p.read_text())
    except Exception as e:
        raise PatchGateError(f"cannot read spec {p}: {e}")
    required = ("repo", "tests", "allowed_paths", "candidates")
    missing = [k for k in required if k not in data]
    if missing:
        raise PatchGateError(f"spec missing required keys: {missing}")
    repo = Path(data["repo"])
    if not repo.is_absolute():
        repo = (p.parent / repo).resolve()
    return dict(
        repo=repo, base_ref=data.get("base_ref", "HEAD"), tests=data["tests"],
        allowed_paths=data["allowed_paths"], candidates=data["candidates"],
        pythonpath=data.get("pythonpath"), repo_label=data.get("repo_label") or repo.name,
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Firebreak multi-file unified-diff patch gate")
    ap.add_argument("--spec", required=True, help="path to a local patch-gate spec JSON")
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--timeout", type=float, default=20.0)
    ap.add_argument("--isolation", choices=rg.ISOLATION_MODES, default="docker")
    a = ap.parse_args(argv)
    try:
        spec = load_spec(a.spec)
        artifact = run_patch_gate(
            spec["repo"], base_ref=spec["base_ref"], tests=spec["tests"],
            candidates=spec["candidates"], allowed_paths=spec["allowed_paths"],
            out_dir=a.out_dir, timeout_s=a.timeout, repo_label=spec["repo_label"],
            isolation=a.isolation, pythonpath=spec["pythonpath"],
        )
    except (rg.RepoGuardError, PatchGateError) as e:
        print(json.dumps(dict(ok=False, error=str(e)), indent=2))
        return 2
    summary = dict(
        ok=not artifact["errors"], artifact=artifact.get("artifact"),
        base_commit=artifact["source"]["base_commit"],
        failing_tests_at_base=artifact["source"]["failing_tests_at_base"],
        candidates=[dict(id=c["id"], decision=c["decision"], state=c["state"],
                         changed_files=c["changed_files"], patch_hash=c["patch_hash"],
                         tests=c["test_proof"]["summary"], chain_ok=c["hash_chain"]["ok"])
                    for c in artifact["candidates"]],
        source_repo_unchanged=artifact["source"]["source_repo_unchanged"],
    )
    print(json.dumps(summary, indent=2))
    return 0 if not artifact["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
