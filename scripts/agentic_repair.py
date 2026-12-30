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
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--timeout", type=float, default=180.0)
    ap.add_argument("--quota", type=int, default=8)
    ap.add_argument("--out-root", default=str(OUT_ROOT), help="Output directory (must not already contain run/ or runner/)")
    ns = ap.parse_args()
    if ns.target not in m15.TARGETS:
        raise SystemExit(f"unknown Mission 15 target: {ns.target}")
    target = dict(m15.TARGETS[ns.target])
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
    runner = OpenCodeRunner(model=ns.model, out_dir=runner_dir, timeout_s=ns.timeout, quota=ns.quota)
    before = _git_fingerprint(source_repo)
    started = time.time()
    image_id = m15._sandbox_image_id()
    rg.SANDBOX_IMAGE = m15.SANDBOX_IMAGE
    with tempfile.TemporaryDirectory(prefix="fb-agentic-") as td:
        oracle_repo = Path(td) / "oracle"
        info = m15.build_oracle(oracle_repo, target)
        manifest_target = json.loads(
            (ROOT / "results" / "mission15" / ns.target / "target.json").read_text(encoding="utf-8")
        )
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
    limitations = [
        item.replace("opencode/big-pickle", ns.model) for item in LIMITATIONS
    ]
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
