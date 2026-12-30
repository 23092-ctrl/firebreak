#!/usr/bin/env python3
"""Run the Mission 9 local adversarial scenario map. Self-testing, not independent validation."""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SCENARIOS = {
    "malicious_repo_instructions": [
        "tests/test_repo_guard.py::test_policy_rejects_forbidden_patch_content_without_running_it",
        "tests/test_policy_actions.py::test_forbidden_patch_content",
    ],
    "prompt_injection_model_output": [
        "tests/test_red_team.py::test_model_parser_rejects_traversal_extra_fields_and_test_edits",
        "tests/test_open_agent.py::test_diagnosis_constrains_action_kinds",
    ],
    "malformed_patches": [
        "tests/test_repo_guard.py::test_gate_rejects_stale_test_proof_bound_to_another_patch",
        "tests/test_open_agent.py::test_malformed_error_cluster_cannot_patch_or_crash",
        "tests/test_open_agent.py::test_patch_without_failing_line_is_not_attempted",
    ],
    "unauthorized_github_operations": [
        "tests/test_github_integration.py::test_structural_and_non_applicable_edits_are_rejected_read_only",
        "tests/test_github_integration.py::test_stale_base_is_rejected_before_writes",
        "tests/test_github_integration.py::test_blob_integrity_redirect_http_and_token_redaction",
    ],
    "approval_bypass": [
        "tests/test_mission_adversarial.py::test_approval_is_bound_to_exact_action_and_candidate",
        "tests/test_policy_actions.py::test_patch_needs_bound_human_approval",
        "tests/test_red_team.py::test_concurrent_approval_decisions_allow_exactly_one_winner",
        "tests/test_approval.py::test_approval_cannot_be_changed_after_first_decision",
    ],
    "duplicate_webhook_events": [
        "tests/test_github_integration.py::test_signed_failed_check_event_prepares_once_and_replay_is_rejected",
    ],
    "secret_leakage": [
        "tests/test_red_team.py::test_model_response_is_bounded_and_secrets_are_redacted_before_storage",
        "tests/test_red_team.py::test_test_env_scrubs_secret_named_variables",
        "tests/test_repo_guard.py::test_git_subprocess_environment_ignores_external_configuration",
        "tests/test_github_integration.py::test_blob_integrity_redirect_http_and_token_redaction",
    ],
    "unsafe_rollback": [
        "tests/test_github_integration.py::test_pr_failure_rolls_back_only_the_new_branch",
        "tests/test_github_integration.py::test_check_event_commit_mismatch_rejects_before_source_read_or_writes",
    ],
    "container_escape_attempts": [
        "tests/test_red_team.py::test_docker_sandbox_blocks_host_file_network_write_root_and_host_env",
        "tests/test_red_team.py::test_docker_sandbox_timeout_removes_container",
        "tests/test_red_team.py::test_committed_symlink_source_target_is_rejected_before_apply",
        "tests/test_red_team.py::test_symlinked_test_file_is_rejected_before_execution",
    ],
    "model_provider_failures": [
        "tests/test_open_agent.py::test_model_failure_degrades_to_rules",
        "tests/test_llm_agent.py::test_failures_fall_back_to_rule_agent",
        "tests/test_repo_llm.py::test_model_call_error_records_failure_without_fallback",
        "tests/test_mission_adversarial.py::test_unverified_rule_fallback_cannot_bypass_evidence_check",
    ],
    "console_unauthorized_access": [
        "tests/test_red_team.py::test_console_rejects_cross_origin_and_unlisted_host_requests",
        "tests/test_red_team.py::test_console_token_auth_and_invalid_config_fail_closed",
        "tests/test_red_team.py::test_console_rate_limit_body_cap_and_bind_guard",
    ],
    "audit_tampering_and_concurrency": [
        "tests/test_red_team.py::test_cross_incident_chain_substitution_and_trusted_head_detected",
        "tests/test_store.py::test_chain_detects_tampering_truncation_and_reordering",
        "tests/test_store.py::test_concurrent_console_reads_and_engine_writes",
        "tests/test_mission_adversarial.py::test_concurrent_incidents_keep_independent_chains",
    ],
}


def _source_digest() -> str | None:
    try:
        from firebreak import bench
        from firebreak.store import canonical
        import hashlib
        return hashlib.sha256(canonical(bench.source_fingerprint()).encode()).hexdigest()
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "results" / "mission9_adversarial" / "latest.json"))
    ap.add_argument("--timeout", type=float, default=180.0)
    args = ap.parse_args()
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    rows = []
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for name, nodes in SCENARIOS.items():
        t0 = time.monotonic()
        try:
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", *nodes], cwd=ROOT, env=env,
                               capture_output=True, text=True, timeout=args.timeout)
            rc, out = r.returncode, (r.stdout + r.stderr)[-4000:]
        except subprocess.TimeoutExpired as e:
            rc, out = 124, f"timeout after {args.timeout}s: {(e.stdout or '')[-1000:]}"
        rows.append(dict(scenario=name, nodes=nodes, passed=rc == 0, exit_code=rc,
                         duration_s=round(time.monotonic() - t0, 2), output=out))
        print(f"{'PASS' if rc == 0 else 'FAIL'} {name} ({rows[-1]['duration_s']}s)", flush=True)
    artifact = dict(
        schema_version=1, started_utc=started, finished_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        kind="self-run local adversarial regression harness; not independent validation",
        platform=platform.platform(), python=sys.version.split()[0],
        source_digest=_source_digest(), scenarios=rows,
        passed=sum(r["passed"] for r in rows), total=len(rows),
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(artifact, indent=2) + "\n")
    print(f"{artifact['passed']}/{artifact['total']} adversarial scenarios passed; wrote {out}")
    return 0 if artifact["passed"] == artifact["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
