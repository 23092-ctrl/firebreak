# Final Security Status

**Date:** 2026-12-29  
**Scope:** repository working tree, agentic workflow, judge portal, and preserved evidence. This is an internal assessment, not an independent audit.

## Security properties demonstrated

1. **Approval boundary.** Candidate patches stop at `AWAIT_APPROVAL`; `approved=false`; G7 remains `PENDING`; source repositories are unchanged. The workflow cannot approve or promote its own output.
2. **Deterministic patch constraints.** G1 scope, G2 size, G3 forbidden content, G8 executable-change relevance, G4 exact patch hash binding, G5 base commit, and G6 test proof are checked independently of the model.
3. **Candidate isolation.** Candidate tests run in Docker with `--network none`, read-only root/workspace, non-root user, dropped capabilities, no-new-privileges, and pids/memory/CPU limits.
4. **Read-only judge.** The public-safe judge imports only evidence/analysis code and serves GET/HEAD only. It has optional Host allowlisting, rate limiting, strict claim IDs, security headers, path containment, and sanitized public evidence. The interactive console is separate and loopback-oriented.
5. **Evidence integrity.** The agentic claim verifier recomputes hashes for state, trace, handoffs, patches, test results, gate results, and role responses, checks trace/response consistency, and verifies the Patch Gate hash chain.
6. **Honest claim controls.** `agentic_repair` and `agentic_suite` (72 receipts) verify; `agentic_self_approval` is `CONTRADICTED`. Mission 12 claims that fail verification remain visible as refuted.
7. **Failure preservation.** Timeout/quota failures (`results/agentic_repair_gemini_attempt1/`) and the initial 64-PID `more-itertools` thread-limit failure (`results/agentic_repair_suite_attempt1/`) are preserved rather than discarded.
8. **Repository secret hygiene.** GitHub token redaction, Git subprocess environment scrubbing, HTTPS/no-redirect model endpoint checks, and body/rate/auth controls exist in the local console path; no credentials were committed.

## Residual risks and limitations

- **Model process isolation is not OS-level.** OpenCode runs locally against read-only snapshots with post-call tree fingerprints. It can execute tools during a role call; the fingerprint proves the snapshot stayed unchanged but does not contain a malicious process in real time.
- **One model, three roles.** Diagnosis, repair, and review are separate invocations of `opencode/big-pickle`; they are not independent models or independent human reviewers.
- **No human or upstream approval.** No patch was promoted, merged, disclosed upstream, or accepted by maintainers.
- **Bounded single-file agentic scope.** The agentic suite covers 4 pinned single-file defects across 3 repositories; it is not evidence of broad monorepo autonomous repair safety.
- **Full-suite PID limit raised for thread tests.** Targeted Docker runs keep `--pids-limit 64`; suite full-suite verification uses `full_pids_limit=128` so `more-itertools`'s 100-thread test can run. Container isolation remains `--network none`, read-only root/workspace, non-root, caps dropped, `no-new-privileges`, memory/CPU limited.
- **Judge is not a production multi-tenant service.** It has no authentication/session model, TLS termination, or per-user isolation; deploy only the read-only judge behind a TLS proxy/CDN, and keep the console local.
- **Docker trust boundary.** The Docker daemon and host are trusted; workload containers retain default bridge egress unless configured otherwise.
- **No independent validation.** No external red team, third-party audit, or independent execution has been performed.
- **Optional test dependencies.** Full upstream-suite execution requires the pinned sandbox images and dependencies; do not generalize from collection-blocked runs.
- **Platform and legal constraints.** Free-tier provider timeouts/quotas are external constraints. Confirm licenses and student/team eligibility before submitting.

## Operational checks completed

- Agentic workflow tests cover provider errors, read-only enforcement, invalid edits, retry limits, timeout/quota handling, review revision, gate rejection, fake-runner execution, source mutation detection, and artifact tampering.
- Judge tests cover pages, APIs, all 11 claims (including `agentic_repair`, `agentic_suite`, and `agentic_self_approval`), method restrictions, host/path validation, and the `web/judge.html` card-wiring regression.
- Agentic workflow tests include suite-level artifact tamper detection (`test_agentic_suite_claim_detects_suite_tampering`).
- All 9 `web/*.html` inline scripts passed `node --check`.
- `pytest` now excludes preserved `results/` snapshots from collection so embedded historical test files cannot corrupt the repository suite.

## Required disclosures

Any public description of the agentic workflow must state that:

1. the recorded run used `opencode/big-pickle` for all three roles after Gemini helium timeouts and a Gemini 3.6 quota failure;
2. the roles are separate invocations of one model, not independent-model validation;
3. model calls were not OS-sandboxed; candidate validation was Docker-sandboxed;
4. the patch remains `AWAITING_APPROVAL` with no source change;
5. no deployment, independent audit, or upstream acceptance occurred.
