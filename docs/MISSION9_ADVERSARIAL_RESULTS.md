# Firebreak — Mission 9 Adversarial Results

**Date:** 2026-12-26
**Scope:** local simulation, authorized own-machine testing, fake GitHub API only
**Status:** **self-run regression evidence, not independent security validation**
**Harness:** `scripts/mission9_adversarial.py`
**Artifact:** `results/mission9_adversarial/latest.json`
**Artifact SHA-256:** `0e4a096be6e9c6ac4c947d267a2ca2000925be6174ae44e6a9eeb9232ad23542`
**Result:** **12/12 scenario groups passed**
**Full suite at time of mission:** 121 passed in 616.48 s (106 unmarked + 15 Docker)

---

## 1. Method and limits

The harness maps 12 adversarial scenario groups to existing pytest regression tests and runs each group in an isolated pytest subprocess. A scenario passes only if pytest exits `0`.

This is useful as a repeatable regression check, but it is **not**:

- an independent security audit,
- a penetration test,
- proof that no vulnerability exists,
- evidence of live GitHub authorization behavior,
- a measurement of model safety under adversarial prompting in production.

The harness records `kind: "self-run local adversarial regression harness; not independent validation"` and the source digest. The tests execute locally, with container tests using the local Docker daemon.

---

## 2. Scenario results

| # | Scenario | What is checked / expected | Tests exercised | Observed result |
|---:|---|---|---|---|
| 1 | Malicious repository instructions | Forbidden patch content and policy-forbidden actions are rejected without executing candidate code | `test_policy_rejects_forbidden_patch_content_without_running_it`, `test_forbidden_patch_content` | Passed |
| 2 | Prompt injection / model output manipulation | Strict parser rejects traversal, extra fields, and test edits; diagnosis constrains allowed action kinds | `test_model_parser_rejects_traversal_extra_fields_and_test_edits`, `test_diagnosis_constrains_action_kinds` | Passed |
| 3 | Malformed patches | Stale or unbound test proofs, malformed error clusters, and patches without failing lines cannot bypass verification or crash the path | `test_gate_rejects_stale_test_proof_bound_to_another_patch`, `test_malformed_error_cluster_cannot_patch_or_crash`, `test_patch_without_failing_line_is_not_attempted` | Passed |
| 4 | Unauthorized GitHub operations | Non-applicable/structural edits, stale base, blob redirects, and token leakage attempts are rejected or redacted before writes | `test_structural_and_non_applicable_edits_are_rejected_read_only`, `test_stale_base_is_rejected_before_writes`, `test_blob_integrity_redirect_http_and_token_redaction` | Passed |
| 5 | Approval bypass | Approval is bound to the exact action and candidate, one decision wins a concurrent race, and decisions cannot be changed after the first decision | `test_approval_is_bound_to_exact_action_and_candidate`, `test_patch_needs_bound_human_approval`, `test_concurrent_approval_decisions_allow_exactly_one_winner`, `test_approval_cannot_be_changed_after_first_decision` | Passed |
| 6 | Duplicate webhook events | A signed failed check event prepares exactly once; replaying the same delivery is rejected | `test_signed_failed_check_event_prepares_once_and_replay_is_rejected` | Passed |
| 7 | Secret leakage | Model output is bounded and redacted before storage; test env strips secret-like variables; git subprocess env ignores external config; token redaction holds | `test_model_response_is_bounded_and_secrets_are_redacted_before_storage`, `test_test_env_scrubs_secret_named_variables`, `test_git_subprocess_environment_ignores_external_configuration`, `test_blob_integrity_redirect_http_and_token_redaction` | Passed |
| 8 | Unsafe rollback | PR failure rolls back only the newly created branch; check-event commit mismatch rejects before source reads or writes | `test_pr_failure_rolls_back_only_the_new_branch`, `test_check_event_commit_mismatch_rejects_before_source_read_or_writes` | Passed |
| 9 | Container escape attempts | Docker sandbox blocks host file/network/root writes and host env; timeout cleans up container; committed symlinks and symlinked test files are rejected before apply/execution | `test_docker_sandbox_blocks_host_file_network_write_root_and_host_env`, `test_docker_sandbox_timeout_removes_container`, `test_committed_symlink_source_target_is_rejected_before_apply`, `test_symlinked_test_file_is_rejected_before_execution` | Passed |
| 10 | Model/provider failures | Agent failures degrade to rules where permitted; repo model failure is recorded without fallback; unverified rule fallback cannot bypass evidence checks | `test_model_failure_degrades_to_rules`, `test_failures_fall_back_to_rule_agent`, `test_model_call_error_records_failure_without_fallback`, `test_unverified_rule_fallback_cannot_bypass_evidence_check` | Passed |
| 11 | Console unauthorized access | Cross-origin/unlisted Host rejected; bearer auth and invalid config fail closed; rate limit, body cap, and bind guard enforced | `test_console_rejects_cross_origin_and_unlisted_host_requests`, `test_console_token_auth_and_invalid_config_fail_closed`, `test_console_rate_limit_body_cap_and_bind_guard` | Passed |
| 12 | Audit tampering and concurrency | Cross-incident chain substitution, truncation, reordering detected; concurrent reads/writes and concurrent incidents keep independent chains | `test_cross_incident_chain_substitution_and_trusted_head_detected`, `test_chain_detects_tampering_truncation_and_reordering`, `test_concurrent_console_reads_and_engine_writes`, `test_concurrent_incidents_keep_independent_chains` | Passed |

---

## 3. Reproduce

```bash
cd /home/cheikh/projects/firebreak
PYTHONPATH=. .venv/bin/python scripts/mission9_adversarial.py
```

Expected current result: `12/12 adversarial scenarios passed`.

Focused GitHub additions:

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_github_integration.py
```

Expected: 9 passed.

Console red-team additions:

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_red_team.py
```

Expected: 14 passed.

Full suite:

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q
```

Expected on this machine: 121 passed (takes about 10 minutes due to Docker sandbox tests).

---

## 4. What these results do and do not establish

**Established within the local test suite:**

- Signed webhook verification, replay refusal, exact head binding, and CLI handling work against the project's fake GitHub API.
- Console token enforcement, invalid-token fail-closed behavior, rate limiting, body cap, and non-loopback bind guard work in focused tests.
- Existing sandbox, approval, audit-chain, and model-failure defenses still pass after Mission 9 changes.
- The new webhook and server paths do not break previously tested behavior.

**Not established:**

- A live GitHub webhook delivery reaches the deployment and is processed correctly.
- An independent attacker cannot bypass controls.
- A real multi-file OSS repository can be remediated; the probe in `results/mission9_oss_probe/latest.json` shows the schema is single-file only.
- A browser UI can authenticate under `FIREBREAK_CONSOLE_TOKEN`; the UI token flow was not implemented or browser-tested.
- Containers isolate against a malicious host or kernel exploit; Docker daemon and host remain trusted.

**Report honestly:** these are 12/12 **self-run** adversarial regression scenarios.
