# Red-team results

- **Date:** 2026-12-25
- **Scope:** internal adversarial review and regression tests of the local demo boundaries described in `docs/RED_TEAM_THREAT_MODEL.md`.
- **Status:** internal tests only. **No independent external reviewer or external pen-test has been engaged or completed.** This document does not claim the system is secure against a determined attacker.
- **Evidence:** `tests/test_red_team.py` plus supporting regression tests and the artifacts listed below.
- **Final targeted run:** `tests/test_red_team.py tests/test_repo_llm.py tests/test_repo_guard.py` → final counts/timing recorded in `docs/ZYRELYX_COMPETITIVE_TRANSFORMATION_REPORT.md`; the superseded pre-sandbox run was **17 passed in 8.72s**.

## 1. Adversarial tests performed

`tests/test_red_team.py` now contains twelve tests (eight original, four added in the transformation pass). Each assertion is against real repo-guard/model-helper/server/store code or a real local fixture, not a mocked approval decision.

| ID | Scenario / attack | Expected control | Observed result |
|---|---|---|---|
| RT-1 | Committed symlink replaces the source target in the fixture repo | Reject before applying candidate; leave outside target unchanged | `proposal_invalid` mentions symlink; decision `REJECT`; state `ESCALATED`; `patch_hash` is `null`; source fingerprint unchanged; outside file unchanged |
| RT-2 | Symlinked test file placed in the clone before pytest | Refuse test file before launching pytest | `RepoGuardError` with `symlinked test file` raised before execution |
| RT-3 | Pytest test spawns `sleep 30`, timeout set to 0.7 s | Time out, kill whole process group, record timeout | Result has `timed_out=true`, `passed=false`, `exit_code=null`; spawned child PID no longer exists in `/proc` |
| RT-4 | Secret-like env names and pytest/Python injection variables set by caller | Scrub secret-named vars and `PYTEST_ADDOPTS`/`PYTHONPATH`; set deterministic env | `FIREBREAK_API_KEY`, `OPENAI_API_KEY`, `MY_TOKEN`, `AUTHORIZATION`, `PYTEST_ADDOPTS`, `PYTHONPATH` absent; `PYTHONDONTWRITEBYTECODE=1`, `PYTHONHASHSEED=0` present |
| RT-5 | Model returns a secret string plus an oversized response | Bound response length; redact secret before storage; reject unusable output | Secret absent; `[REDACTED]` present; stored response bounded (`MAX_RESPONSE_CHARS + 80` tolerance); parser rejects it |
| RT-6 | Model returns traversal path, extra top-level field, missing field, or a test-file edit | Reject malformed/enum-violating JSON; let scope gate reject test edits | Traversal/extra/missing rejected by parser with explicit errors; a syntactically valid `test_pricing.py` candidate parses but fails `G1_scope=FAIL` and is never applied |
| RT-7 | Eight concurrent approve/reject requests for one pending incident | Exactly one decision wins; rest conflict | Exactly one `ok`; seven `409`; event is signaled |
| RT-8 | Cross-incident chain substitution and trusted-head truncation | `verify_chain` detects both | Another incident's valid chain fails for this incident; truncated chain with trusted head reports `head differs from trusted head (truncated or rewritten)` |
| RT-9 | Candidate pytest attempts to read a host canary, reach network, write `/workspace` or `/`, inspect root UID and host env | Docker boundary allows only test exit status/report; canary and host env absent; network and writes fail | Probe test passes only when all host-access attempts fail; verified inside default Docker sandbox |
| RT-10 | Candidate test hangs past timeout in Docker sandbox | Bounded host timeout force-removes the named disposable container and returns `timed_out=true` | Timeout result; container no longer exists after the call |
| RT-11 | Configured sandbox image is missing | Fail closed with no fallback to host execution | `RepoGuardError`; caller records failure; probe process not executed on host |
| RT-12 | Cross-origin and cross-site browser POST plus non-allowlisted Host on console | Reject at HTTP middleware before any mutation/read | `403` for mismatched `Origin`, `Sec-Fetch-Site: cross-site`, and Host `evil.test`; same-origin request succeeds |

## 2. Finding fixed during this pass

### Parser silently dropped unexpected top-level keys

- **Finding:** an early `repo_llm.py` parser selected only known fields and ignored extra top-level keys. A model returning an extra control-looking field such as `run_command` would still parse, contrary to the “strict, no command control” claim. Additional required fields and edit-object shape were also not enforced strictly enough in the parser.
- **Impact (bounded):** no command execution path exists from that field, and the repo-guard scope gate still restricted edits to `pricing.py`. The defect was an input-validation/schema-integrity gap and an honesty risk for the “strict schema” claim, not an established command-execution exploit.
- **Fix:** `parse_response` now rejects unexpected top-level keys, missing required keys, non-string fields, malformed edit entries, and anything other than exactly one edit.
- **Verification:** `test_model_parser_rejects_traversal_extra_fields_and_test_edits`; the model experiment was rerun after this change as `repo-guard-llm-20261225-110613-58e977.json`; the final Docker-sandbox run is `repo-guard-llm-20261225-192157-0c5409.json` (the pre-hardening run remains preserved as `...-3eadf4.json`).
- **Residual risk:** JSON parsing/strict shape is not a security boundary by itself; the deterministic scope/policy gate remains authoritative.

## 2.1 Gaps identified by audit and addressed in the transformation pass

These were design/review findings, not runtime exploits; none is claimed as a discovered weaponized vulnerability.

1. **Candidate execution previously ran directly on the host.** `repo_guard.py` evaluated allowlisted pytest in a temporary clone without container isolation. Fixed by making a disposable Docker sandbox the default (`--network none`, read-only root and `/workspace`, UID/GID 65534, `--cap-drop ALL`, `no-new-privileges`, 64 PIDs, 128 MiB, 1 CPU, no writable host mount, sanitized env). RT-9–RT-11 cover the boundary, timeout container removal, and fail-closed behavior; host mode remains explicit and unsafe.
2. **Workload containers retained default Docker capabilities/rootfs behavior.** `runtime.py` now applies `--cap-drop ALL`, `no-new-privileges`, read-only rootfs, a 16 MiB `noexec,nosuid` `/tmp`, and a 128-PID limit in addition to 96 MiB/1 CPU. Default Docker bridge egress and the trusted daemon remain.
3. **Console mutations lacked a browser-origin/Host guard.** `server.py` now rejects unallowlisted `Host` headers and cross-origin/cross-site browser mutations via middleware (RT-12). It remains unauthenticated; there is no CSRF token, login, or rate limit.

## 3. Existing adversarial hardening retained

These were found/fixed in earlier iterations and remain covered by the current test suite:

- **Git environment injection:** Git subprocesses remove `GIT_CONFIG*`, `GIT_CONFIG_COUNT`/key/value pairs, and ignore global/system config; prompts are disabled. Tested in `tests/test_repo_guard.py`.
- **Fallback attribution:** internal `OpenModelAgent` fallback is recorded as `rules(fallback)` with requested agent/reason; `analyze.py` does not count fallback diagnoses as model-first. Tested in `tests/test_attribution.py` and `tests/test_open_agent.py`.
- **Approval race:** lock-protected one-shot approval/rejection; repeated decisions return `409`. Tested in `tests/test_approval.py` and `tests/test_red_team.py`.
- **Audit-chain tampering:** altered/reordered/removed events and trusted-head truncation rejected; chain lock handles concurrent store access. Tested in `tests/test_store.py` and RT-8.
- **Autopilot vs fault injection race:** worker cannot start before injection state is saved; caught in rehearsal and fixed in `firebreak/server.py`, with regression in `tests/test_server.py`.
- **External font requests:** removed from console; browser validation requires zero external requests.
- **Stale-proof reuse:** modified patch reusing prior proof rejected by gate hash binding (`results/development_smoke/patch_identity.json`).

## 4. Checks that remain gaps or open questions

| Area | Current state | Required handling |
|---|---|---|
| Independent external review | Not performed | Use `docs/EXTERNAL_RED_TEAM_REVIEW_PACKAGE.md`; do not describe internal tests as an external audit |
| Code execution isolation in repo_guard | Default is now a disposable Docker sandbox: `--network none`, read-only root/workspace, UID/GID 65534, dropped caps, no-new-privileges, 64 PIDs/128 MiB/1 CPU, no writable host mount; explicit `--isolation host` is unsafe | Docker daemon and host remain trusted; not a kernel-level multi-tenant sandbox; do not use host mode for untrusted code |
| Approval auth/CSRF | Loopback-only; no authentication/session. Host allowlist and Origin/Sec-Fetch-Site checks reject cross-origin/cross-site browser mutations, but a local process or non-browser client can still call the API | Public deployment remains blocked by missing auth/authorization, rate limits, and per-user isolation |
| Secret redaction completeness | Pattern-based redaction of known token forms and output limits | Do not feed secrets to the model; not a DLP control |
| Hash chain trust anchor | Local SQLite only; whole-file replacement possible | Remote/independent anchor is future work |
| Prompt injection | Tested only against the fixed fixture prompt and strict parser; not arbitrary untrusted repositories | Keep prompt/task fixed and repo trusted; future evaluation needed |
| Full 45-incident rerun | Run 4 preserved and corrected by audit; Run 5 was completed on the current worktree in this pass | Report Run 5 only with its own evidence/harness-error counts; do not backfill or rewrite Run 4 |
| Full current-tree suites | Prior verified run was 14 marked-Docker passed / 74 deselected in 507.30s; current tree adds sandbox, hardening, and CSRF tests | Final current-tree counts/timings are recorded in the transformation report after the final code/test pass |

## 5. Reproduction

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_red_team.py
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_red_team.py tests/test_repo_llm.py tests/test_repo_guard.py
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_attribution.py tests/test_approval.py tests/test_open_agent.py tests/test_store.py
```

## 6. Assessment

The input-validation/adversarial work found and fixed one real parser defect (extra-key projection) and confirms the expected behavior for the remaining original scenarios; the transformation pass added four boundary regressions and implemented the three hardening gaps in section 2.1. That is meaningful local hardening, not proof of security. The strongest honest claim is: **within a trusted local demo boundary, the latest tree has focused regression evidence for path/symlink handling, test isolation, model-output bounding/redaction, approval concurrency, and audit-chain tampering.** External review remains open and must be disclosed wherever security readiness is discussed.
