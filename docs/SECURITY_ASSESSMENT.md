# Focused security assessment

**Date:** 2026-12-26  
**Scope:** current `firebreak/` source, tests, local console, model endpoint handling, Git/pytest repository guard, restricted GitHub integration, and Mission 9 webhook/console hardening.  
**Review type:** internal source review plus targeted automated tests. **Not an independent audit or penetration test.**  
**Verdict:** suitable only as a **local, trusted single-user demo**. Public/multi-user deployment remains blocked. The restricted GitHub integration is approval-gated and draft-only, with Mission 9 signed check-event/replay protection, but has not been exercised against live GitHub. Mission 9 adds optional bearer-token auth, API rate limiting/body cap, and a non-loopback bind guard; Mission 11 adds explicit approval binding/rejection/promotion checks for Patch Gate candidates. These are local hardening controls, not a production auth architecture.

## Confirmed findings and remediation

### 1. Malformed stack/error data could target or crash code-patch generation
- **Severity:** medium (incident-handling availability/correctness; could otherwise target unrelated source lines).
- **Evidence:** Run 7 row 12 (`results/run7/bench.jsonl`) recorded `propose: list index out of range` as a degraded model step for a malformed dependency. The old `_patch` path indexed checkout source from any integer in an error cluster, including foreign frames such as `json/decoder.py:355`.
- **Fix:** `firebreak/open_agent.py` now maps only `app.py` error lines within the current checkout source bounds through `_source_error`; invalid, stale-release, non-integer/boolean, negative, missing-file, and out-of-range targets are rejected with an explicit `LLMError`. `firebreak/digest.py` now carries the source file in error-cluster facts.
- **Tests:** `tests/test_open_agent.py::test_malformed_error_cluster_cannot_patch_or_crash` covers foreign file, out-of-range, zero, boolean, stale release, and missing file; `test_patch_without_failing_line_is_not_attempted` covers absent valid target. These tests passed (26 total in the focused open-agent/repo-guard run).

### 2. Git subprocess environment leaked unrelated secrets
- **Severity:** medium. `firebreak/repo_guard.py` already sanitized test candidate environments, but `_git_env` preserved secret-named variables (for example a GitHub/API token) in the environment of local Git subprocesses.
- **Fix:** `_git_env` now excludes `SECRET_ENV_RE`-matching names (in addition to hostile Git config variables) while retaining the local Git controls needed for the operation.
- **Tests:** `tests/test_repo_guard.py::test_git_subprocess_environment_ignores_external_configuration` now sets fake `FIREBREAK_GITHUB_TOKEN`/`OPENAI_API_KEY` values and verifies they are absent. Passed.

### 3. Model API endpoint allowed plaintext remote transport and redirects
- **Severity:** medium (credential/request metadata exposure if configured to a remote provider). The open-agent request helper could send `Authorization` over plain HTTP to a non-loopback endpoint and followed HTTP redirects.
- **Fix:** `firebreak/open_agent.py` now validates the endpoint at construction and on each call: only `http`/`https`, no embedded credentials/query/fragment; plain HTTP is accepted only for loopback (`127.0.0.0/8`, `::1`, `localhost`), and an opener refuses all redirects.
- **Tests:** `tests/test_open_agent.py` rejects non-loopback HTTP, non-HTTP schemes, and credentialed/query URLs, while allowing loopback HTTP and remote HTTPS. Passed.
- **Residual:** this prevents accidental cleartext/redirect use in this code path; it does not provide endpoint certificate pinning, provider-side data retention controls, or protection for other tools.

### 4. Secret redaction missed newer GitHub token formats
- **Severity:** medium (credential leakage into audit/incident output/logs if a token appeared in model output or an error).
- **Fix:** `firebreak/store.py` now redacts GitHub classic prefixes (`ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`) and fine-grained `github_pat_...` patterns in addition to earlier secret patterns.
- **Tests:** `tests/test_github_integration.py::test_blob_integrity_redirect_http_and_token_redaction` exercises redaction with a fake token and verifies it does not appear in results.

### 5. Console reset race around an active incident
- **Severity:** low-to-medium local availability/integrity risk. The route checked `worker.is_alive()` before `Console.reset` acquired its locks; a worker could start between the check and environment teardown, although the normal UI serializes operations.
- **Fix:** `POST /api/reset` now holds `C.inject_lock` across the worker check and reset, matching the incident-start lock order.
- **Evidence:** source inspection; no deterministic race test was added. Full Docker console tests passed after the edit.

## Mission 9 console and webhook hardening

- **Optional console bearer token:** when `FIREBREAK_CONSOLE_TOKEN` is configured, API requests must present `Authorization: Bearer <token>`; missing/wrong tokens return `401` with `WWW-Authenticate: Bearer`. Invalid token configuration fails closed with `503`. Not set means the historic loopback-only no-auth demo mode; the shipped UI does not yet attach a token.
- **Rate limiting and body cap:** API requests are limited (default 120 requests per 10-second window via `FIREBREAK_RATE_LIMIT_REQUESTS` / `FIREBREAK_RATE_LIMIT_WINDOW_S`) and return `429` with `Retry-After`; API bodies over 65,536 bytes (configurable via `FIREBREAK_MAX_API_BODY_BYTES`) return `413`.
- **Bind guard:** non-loopback binding is refused unless a valid console token is configured and `FIREBREAK_ALLOW_NONLOOPBACK=1` is explicitly set. This is a fail-closed guard, not a deployment endorsement; TLS, multi-tenant authorization, and independent review remain absent.
- **Signed GitHub check events:** `FIREBREAK_GITHUB_WEBHOOK_SECRET` enables HMAC-SHA256 verification over the exact raw body, delivery-ID replay rejection via SQLite, exact commit binding, and `IGNORED` handling for unsupported/non-failing events.

**Tests:** `tests/test_red_team.py` (14 passed) covers token/invalid-config, rate limit/body cap/bind guard, and Host/Origin; `tests/test_github_integration.py` (9 passed) covers signature, body tampering, replay, commit mismatch, and CLI handling. **Not tested live:** no real GitHub webhook or public deployment.

## Mission 11 Patch Gate approval and adversarial validation

- **Approval binding:** `approve_candidate` requires an explicit operator and binds candidate id, action hash, patch hash, full patch SHA-256, base commit, and changed-file hashes; `validate_approval` rechecks all fields; `reject_candidate` records explicit rejection; `promote_approved_patch` requires a valid approval and applies only to a fresh disposable clone, rejecting existing destinations and verifying source-repo fingerprint unchanged.
- **Tests:** `tests/test_mission11_approval.py` (4 tests) passed; full suite **130 passed in 547.08 s**.
- **Real-gate adversarial checks:** unauthorized file, test edit, dependency file, path traversal, hardcoded credential, subprocess import, narrow fix breaking an existing test, incomplete two-file fix, and symlink target were rejected. A 20-line allowed-file probe with an unrelated comment passed tests and reached `AWAIT_APPROVAL`, confirming the gate does not judge semantic minimality; approval remains mandatory.
- **Approval demo:** exercised the new functions with the preserved human-authored Mission 10 upstream fix and a disclosed stand-in operator (not an independent reviewer). Missing/tampered approval, changed base, and invalid operator were blocked; promotion stayed in a fresh clone and post-promotion tests passed 7/7.
- **Residual:** no live GitHub path, no independent reviewer/audit, and no successful AI-generated OSS repair (three real `qwen2.5:3b` attempts were rejected). See `docs/MISSION11_FINAL_REPORT.md`.

## New security controls: restricted GitHub integration

`firebreak/github_integration.py` was added during this assessment. It has:

- token only from `FIREBREAK_GITHUB_TOKEN`; HTTPS required for non-loopback, redirects refused, no credentials/query/fragment in URLs;
- signed `check_run` intake using HMAC-SHA256 over the exact raw body, 16–256-character `FIREBREAK_GITHUB_WEBHOOK_SECRET`, delivery-ID replay protection, and explicit commit binding;
- read-only prepare path, bounded source/response size, non-truncated tree requirement, regular-file mode, UTF-8 decoding, and local Git blob SHA verification;
- structural/path/patch-size/forbidden-construct checks and compilation before proposal; explicitly reports `tests_executed: false`;
- proposal hash binding, exact approval match, operator identity, verified audit chain, and `AWAITING_APPROVAL` state required before publication;
- base branch/blob/tree revalidation before writes; only one new branch, one commit, and one **draft** PR; never merges, updates the base branch, or force-pushes;
- rollback of the newly created branch only on definite 4xx failure; uncertain failures are marked for manual review; token redaction on errors and stored audit events.

**Tested** via local fake-API tests (**9 passed**, including Mission 9 webhook signature/replay/check-event coverage). **Not tested live**: no authorized disposable repository/token or real webhook delivery was used. Real repository permission configuration, branch protection, GitHub webhook delivery, availability/rate limits, and PR review workflow remain unverified.

## Controls reviewed and accepted for the local-demo boundary

- Console defaults to `127.0.0.1`; Host allowlist rejects unexpected Host headers; browser mutations reject mismatched Origin or `Sec-Fetch-Site: cross-site`. Mission 9 adds optional bearer-token auth, rate/body limits, and a non-loopback bind guard. These are local hardening controls, not a complete browser auth/session architecture; the shipped UI does not send a bearer token.
- Candidate repository tests default to a disposable Docker sandbox with `--network none`, read-only root/workspace, non-root UID/GID, dropped capabilities, no-new-privileges, and PID/memory/CPU limits. `--isolation host` remains explicitly unsafe.
- Model patch proposals are gated by deterministic policy, shadow replay, ownership/path checks, and explicit approval in the demo/engine path. The GitHub integration adds a narrower path but does not execute repository tests.
- No shell invocation was found for dependency probes; subprocess calls use explicit argv/lists in reviewed paths.

## Residual risks and blockers (not fixed / not claimed)

1. **No production authentication/authorization architecture** on the console API. Default loopback mode remains unauthenticated; the optional bearer token is a single shared secret, not user identity/RBAC, and the browser UI does not yet attach it. No sessions, full CSRF token model, or multi-user isolation. Local auth/rate limits reduce accidental and simple abuse but do not make public deployment safe.
2. **Docker daemon and host are trusted.** Workload containers currently use default bridge egress, and isolation is not a hardened multi-tenant boundary. Sandbox images are not digest-pinned. The Docker sandbox is a containment layer for local evaluation, not a multi-tenant kernel boundary.
3. **Generated code**: model-authored patches are untrusted code; shadow execution can consume resources and execute logic. Only run on a trusted machine and trusted model/inputs.
4. **Secrets in process environments** can still be read by same-user processes/containers that inherit them; secret scrubbing is limited to reviewed subprocess env builders. Use a dedicated low-privilege account and no production secrets for demos.
5. **Model/provider risk**: local `qwen2.5:3b` is non-commercial licensed; remote providers receive inputs subject to their data terms. No model output is a security guarantee.
6. **Data/supply chain**: local SQLite audit logs and files are not tamper-proof against a host-level attacker; no image signing, SBOM enforcement, structured remote audit, or backup/restore.
7. **Live GitHub path and external validation** remain unverified. Signed check-event/replay/commit-binding logic is fake-API-tested locally; no live webhook, token, or disposable repository has exercised it. Treat the workflow as experimental until independently tested in an authorized repository. No independent security review has occurred.

## Evidence commands

Observed on 2026-12-26 after Mission 9 changes:

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q   # Mission 11: 130 passed in 547.08 s (115 unmarked + 15 Docker); Mission 10 was 126
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_github_integration.py   # 9 passed
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_red_team.py              # 14 passed
PYTHONPATH=. .venv/bin/python scripts/mission9_adversarial.py                 # 12/12 self-run scenarios
```

Prior evidence: `scripts/external_smoke.sh full` self-run on the pre-Mission-9 tree passed 115 tests in 622.16 s; it was not rerun after Mission 9 changes. Targeted security regression runs also passed: `tests/test_open_agent.py` + `tests/test_repo_guard.py` 26 passed, including malformed-cluster, unsafe-endpoint, and secret-environment tests.

Do not deploy this build publicly or expose the console/model/GitHub token to untrusted users.
