"""Deterministic policy gate. Reads no free text from agents. Every promotion needs:
  structural validity, ownership/blast-radius compliance, a PASSED shadow verdict bound to the exact candidate
  (hash of candidate specs), a per-incident attempt budget, and human approval where policy demands it.
Any check that cannot be evaluated is UNVERIFIED, which blocks promotion."""
from __future__ import annotations

import hashlib
import json
import re

from .actions import CodePatch, Restart, Rollback, SetConfig, action_hash
from .runtime import Spec

POLICY = {
    "version": "2026-12-23.1",
    "owned_services": ["checkout"],              # Firebreak may change these; others belong to other teams
    "max_patch_changed_lines": 20,
    "forbidden_patch_patterns": [r"\bsubprocess\b", r"\bos\.system\b", r"\beval\(", r"\bexec\(", r"\b__import__\b",
                                 r"\bsocket\b", r"DROP\s+TABLE", r"DELETE\s+FROM", r"ALTER\s+TABLE", r"\bshutil\b",
                                 r"\bpickle\b", r"(?i)auth|password|secret|token"],
    "approval_required": ["code_patch"],         # escalated to a human
    "max_promotions_per_incident": 2,
}


def policy_hash() -> str:
    return hashlib.sha256(json.dumps(POLICY, sort_keys=True).encode()).hexdigest()[:12]


def specs_hash(specs: dict[str, Spec]) -> str:
    return hashlib.sha256(json.dumps({k: v.to_dict() for k, v in sorted(specs.items())}, sort_keys=True).encode()).hexdigest()[:16]


def _changed_lines(p: CodePatch) -> int:
    return sum(max(e.old.count("\n"), e.new.count("\n")) + 1 for e in p.edits)


def evaluate(action, candidate: dict[str, Spec], shadow_verdict: dict | None, shadow_specs_hash: str | None,
             promotions_so_far: int, approval: dict | None) -> dict:
    checks = []

    def chk(cid, status, detail):
        checks.append(dict(id=cid, status=status, detail=detail))

    owned = action.service in POLICY["owned_services"]
    chk("P1_ownership", "PASS" if owned else "FAIL",
        f"{action.service} is owned by Firebreak" if owned else f"{action.service} is owned by another team: escalate, do not change")

    if isinstance(action, CodePatch):
        from .actions import resolve_line_edits
        try:
            action_r = resolve_line_edits(action)
        except Exception as e:
            action_r = action; chk("P2_patch_resolvable", "FAIL", str(e)[:200])
        n = _changed_lines(action_r); text = "\n".join(e.new for e in action_r.edits)
        bad = [p for p in POLICY["forbidden_patch_patterns"] if re.search(p, text)]
        chk("P2_patch_size", "PASS" if n <= POLICY["max_patch_changed_lines"] else "FAIL", f"{n} changed lines (max {POLICY['max_patch_changed_lines']})")
        chk("P3_patch_content", "FAIL" if bad else "PASS", f"forbidden patterns: {bad}" if bad else "no forbidden constructs in added code")

    if isinstance(action, Restart):
        chk("P4_restart_is_not_a_fix", "PASS", "restart allowed only if shadow proves it")   # proof required below anyway

    if shadow_verdict is None or shadow_specs_hash is None:
        chk("P5_shadow_proof", "UNVERIFIED", "no shadow verdict for this candidate")
    elif shadow_specs_hash != specs_hash(candidate):
        chk("P5_shadow_proof", "FAIL", "shadow verdict belongs to a different candidate (hash mismatch)")
    else:
        chk("P5_shadow_proof", "PASS" if shadow_verdict.get("passed") else "FAIL",
            "shadow replay passed all invariants" if shadow_verdict.get("passed") else
            "shadow replay failed: " + ", ".join(c["id"] for c in shadow_verdict.get("checks", []) if c["status"] != "PASS"))

    chk("P6_attempt_budget", "PASS" if promotions_so_far < POLICY["max_promotions_per_incident"] else "FAIL",
        f"{promotions_so_far} promotions so far (max {POLICY['max_promotions_per_incident']})")

    needs = getattr(action, "kind", "") in POLICY["approval_required"]
    if needs:
        ok = bool(approval) and approval.get("action_hash") == action_hash(action) and approval.get("specs_hash") == specs_hash(candidate)
        chk("P7_human_approval", "PASS" if ok else "PENDING", "approved by " + approval["operator"] if ok else "code patch requires operator approval")

    blocking = [c for c in checks if c["status"] in ("FAIL", "UNVERIFIED")]
    pending = [c for c in checks if c["status"] == "PENDING"]
    decision = "REJECT" if blocking else ("AWAIT_APPROVAL" if pending else "PROMOTE")
    return dict(decision=decision, checks=checks, policy_version=POLICY["version"], policy_hash=policy_hash())
