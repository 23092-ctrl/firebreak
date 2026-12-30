# Real-world validation report

**Date:** 2026-12-26  
**Repository:** `/home/cheikh/projects/firebreak`, branch `main`, base HEAD `adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` plus intentional uncommitted working-tree changes. No commit, push, deployment, tunnel, or external publication was performed.  
**Mission:** validate and, where justified, improve the product using real evidence; do not overstate readiness.

## Final classification

### **C — credible, reproducible local prototype/demo; not production-ready and not externally validated**

| Class | Meaning | Current result |
|---|---|---|
| **A** | Production-ready / externally validated product | **No.** No independent validation, authentication/authorization, public deployment, live GitHub exercise, or operational hardening. |
| **B** | Pilot-ready with independent external evidence and limited production exposure | **No.** External test guide exists, but no independent tester or authorized live GitHub run occurred; public exposure remains blocked. |
| **C** | Credible working local prototype/demo with narrow real functionality, reproducible tests, and disclosed limits | **Yes.** Real restart/rollback/recovery engine, narrow Git/Docker candidate validation plus a multi-file unified-diff Patch Gate demonstrated on a real two-file `pypa/packaging` upstream fix, working local console, **130 passing tests**, preserved 45-incident Run 8 benchmark on the pre-Mission-9 source, and a genuine approval-gated GitHub implementation tested against a fake API with signed check-event/replay protection. Mission 9 adds optional console bearer auth/rate/size limits and signed webhook intake; Mission 11 records three failed real `qwen2.5:3b` OSS-repair attempts and a tested approval-binding path, but no independent validation or live GitHub test. |
| **D** | Nonfunctional, fabricated, or misleading | **No.** Evidence is reproducible and limitations are explicit. |

**Bottom line:** Firebreak is good enough to demonstrate as a **local, trusted single-user prototype** with honest disclaimers. It is not ready for public deployment, commercial scaling, autonomous GitHub operation, or an "externally validated" claim. The main remaining product gaps are live GitHub validation, independent usability/security testing, authentication/multi-user isolation, AI-generated real-OSS trials, and real external repository/operator trials.

## Mission 11 update (2026-12-26)

Mission 11 tested whether a local model could produce a real multi-file OSS repair and whether the Patch Gate safely handled the attempt. Classification remains **C**, with the AI remediation objective **failed** and the platform-gating objective only partially demonstrated:

- Full suite: **130 passed in 547.08 s** (115 unmarked + 15 Docker), including 4 new Mission 11 approval tests. Log: `results/mission11_ai_oss/full_pytest.log`.
- Real OSS attempts: three recorded `qwen2.5:3b` attempts at `pypa/packaging` parent `dec6213e` with an oracle containing only the two upstream regression tests. Baseline was 5/7 tests passed (2 regressions failing). All three model attempts produced the same incorrect two-file patch (`patch_hash 863a5302b90b9bfa`) and were **REJECT / ESCALATED** at 5/7 tests; no AI-generated repair passed.
- Adversarial real-gate checks: unauthorized source, test edit, dependency file, path traversal, credential, subprocess, narrow fix breaking an existing test, incomplete two-file fix, and symlink target were rejected. A separate 20-line probe with an unrelated comment inside an allowed file passed tests and reached **AWAIT_APPROVAL**, confirming the gate does not judge semantic minimality; explicit human approval remains required.
- Approval demo: used the preserved Mission 10 human-authored upstream fix (explicitly not AI) with a disclosed stand-in operator. Missing/tampered approval, changed base, and invalid operator were blocked; approval bound hashes/base, promotion occurred only in a fresh clone, source fingerprint remained unchanged, and the promoted clone passed 7/7 tests.
- Reports/evidence: `docs/MISSION11_FINAL_REPORT.md`, `docs/MISSION11_OSS_TARGET.md`, `results/mission11_ai_oss/summary.json`. Still no independent human reviewer, live GitHub run, public deployment, or successful AI OSS repair.

## Mission 10 update (2026-12-26)

Mission 10 added the multi-file unified-diff **Patch Gate** (`firebreak/patch_gate.py`) and exercised it on a real external repository. Classification remains **C**, with Priority C now partially demonstrated but still not independently validated:

- Full suite: **126 passed in 613.53 s** (111 unmarked + 15 Docker), including 5 new Patch Gate tests. Log: `results/real_oss_patch_gate/mission10_pytest.log`.
- Real OSS test: `pypa/packaging` two-file upstream source fix `f91ea793` (PR #1554) over an oracle base combining parent `dec6213e` with only the upstream regression tests. Baseline 2/2 tests failed; the complete two-file patch reached **AWAIT_APPROVAL** with 2/2 tests passing; a one-file partial patch was **REJECT** at 1/2. Docker isolation enforced, source repository unchanged, both 10-event chains verify.
- Important limit: the successful OSS candidate is the **human-authored upstream fix**, not model output. This proves the gate handles a real multi-file OSS regression; it does not prove an AI model can solve real OSS bugs unaided.
- Reports: `docs/MISSION10_PATCH_GATE_REPORT.md`, `docs/PATCH_GATE.md`, artifact `results/real_oss_patch_gate/latest.json`. No independent tester, live GitHub run, public deployment, or current-source benchmark was performed.

## Mission 9 update (2026-12-26)

Mission 9 hardened the local API boundary and added signed GitHub check-event handling without changing the overall classification:

- Full suite after Mission 9: **121 passed in 616.48 s** (106 unmarked + 15 Docker); `tests/test_github_integration.py` 9 passed; `tests/test_red_team.py` 14 passed.
- Adversarial harness `scripts/mission9_adversarial.py`: **12/12 self-run scenario groups passed**; artifact `results/mission9_adversarial/latest.json` (not independent validation).
- GitHub path now verifies `X-Hub-Signature-256` HMAC-SHA256 over the exact raw body with `FIREBREAK_GITHUB_WEBHOOK_SECRET`, rejects replayed delivery IDs via SQLite (`409`), binds signed events to exact head SHA, and exposes `check-event` CLI. Still tested only against fake API/locally signed payloads.
- Console API adds optional bearer-token enforcement (`FIREBREAK_CONSOLE_TOKEN`), rate limiting, body-size cap, and a non-loopback bind guard (`FIREBREAK_ALLOW_NONLOOPBACK=1` plus token). Default loopback no-auth demo mode remains; the UI does not yet send a bearer token, so this is not a production auth design.
- Priority C OSS validation was **not completed**: probe on `pypa/packaging` confirmed current candidate handling is single-file/fixture-oriented (`results/mission9_oss_probe/latest.json`). No OSS remediation claim is made.
- Run 8 remains the latest 45-incident benchmark on the pre-Mission-9 source (`58e3ad43...`). Mission 9 changed `firebreak/github_integration.py` and `firebreak/server.py`; therefore Run 8 does **not** measure current Mission 9 source. No new benchmark was run. Current source bench-style digest is `293bf14e...` (Mission 9 artifacts use compact canonical digest `d91e...`).
- Reports: `docs/MISSION9_FINAL_REPORT.md`, `docs/MISSION9_ADVERSARIAL_RESULTS.md`, `docs/MISSION9_EXTERNAL_VALIDATION_PACKAGE.md`, `docs/MISSION9_COMPETITIVE_ASSESSMENT.md`. Still no independent external tester and no live GitHub credentials/repository.

## What changed in this pass

### 1. Confirmed `_patch` defect fixed

- Historical evidence: Run 7 row 12 (`results/run7/bench.jsonl`) recorded `propose: list index out of range` for malformed dependency input. Cause: error-cluster line numbers were not constrained to the current checkout `app.py` source and could index foreign frames (for example `json/decoder.py:355`).
- Fix: `firebreak/open_agent.py` now uses `_source_error` to accept only `file == "app.py"`, a true integer line, `1 <= line <= len(source)`, and no conflicting release. Invalid, stale, boolean, negative, missing-file, and out-of-range evidence is explicitly rejected.
- `firebreak/digest.py` now records the source `file` in error-cluster facts.
- Regression tests: `tests/test_open_agent.py::test_malformed_error_cluster_cannot_patch_or_crash` and `test_patch_without_failing_line_is_not_attempted`.
- Run 7 and Run 6 artifacts were not edited. Run 8 is a fresh run on the changed source.

### 2. Restricted GitHub integration implemented

`firebreak/github_integration.py` adds a genuine but narrow path:

- token only from `FIREBREAK_GITHUB_TOKEN`; HTTPS enforced for non-loopback; embedded credentials/query/fragment and redirects refused;
- exact base branch/commit/tree/blob retrieval, blob SHA verification, bounded source size, regular-file mode, UTF-8 requirement;
- allowlisted Python file, explicit edits, structural/path/patch-size/forbidden-construct checks, syntax compile check;
- `AWAITING_APPROVAL` proposal bound by SHA-256 hash to the exact source identity and patch; `tests_executed: false`;
- explicit human approval with matching proposal hash and operator; validated hash-chained audit; interactive CLI confirmation;
- publication rechecks base head/blob/tree, creates one new branch, one commit, and one **draft** PR; never merges, updates the base branch, or force-pushes;
- definite 4xx failure rollback deletes only the newly created branch; uncertain failures are marked for manual review.

**Evidence:** `tests/test_github_integration.py` (5 local fake-API tests) passed; see `docs/GITHUB_INTEGRATION.md`. **Not done:** no live token, no authorized disposable repository, and no real GitHub API write/read test. Live publication is explicitly pending.

### 3. Focused security hardening and residual-risk assessment

Confirmed fixes (details and evidence in `docs/SECURITY_ASSESSMENT.md`):

- Git subprocess environment now strips secret-named variables (`repo_guard._git_env`), with regression coverage.
- Modern GitHub token formats added to store redaction.
- Model requests reject non-loopback plain HTTP, credentialed/query/fragment URLs, and redirects.
- Console `POST /api/reset` now holds the injection lock across worker check and reset.
- GitHub integration adds approval binding, draft-only publication, token/URL protections, and rollback/audit behavior.

Residual blockers are unchanged and material: default loopback mode has no user authentication/authorization (optional shared bearer token added in Mission 9 is not a full browser/session/RBAC design and the UI does not send it), no full CSRF session model, no TLS/public proxy, no multi-user isolation; rate limiting and body caps are local abuse controls only; Docker daemon is trusted and workload containers retain default bridge egress; generated patch code still executes in shadow; local SQLite audit is not tamper-proof against a host attacker; `qwen2.5:3b` is non-commercial licensed. No independent security audit was performed.

### 4. External test package

- Added `scripts/external_smoke.sh` (`smoke` = CLI + non-Docker tests; `full` = all tests) and `docs/EXTERNAL_TEST_GUIDE.md` with install, console, and authorized disposable GitHub-repository steps.
- Self-executed `scripts/external_smoke.sh full` on the pre-Mission-9 tree: **115 passed in 622.16 s (10:22)**, Python 3.12.16, base HEAD `adb64ef`, 100 unmarked + 15 Docker tests. After Mission 9 changes, the full suite was run directly: **121 passed in 616.48 s** (106 unmarked + 15 Docker). The helper script itself was not rerun after Mission 9.
- This is **self-testing**, not independent external validation. No external tester has run the guide/package.

### 5. Fresh benchmark on the changed source

Predeclared method: `docs/MISSION_RUN8_PREDECLARED_METHOD.md` (written before launch; same arms, scenarios, seeds, model, expectations, and scoring as Run 7). Run 8 executed 2026-12-26T01:48:32Z–02:42:43Z on the current source fingerprint `58e3ad43d624e7208fdffcf966e43183fc69ea8db55111479613cab85a42d914`; `source_unchanged_during_run: true`.

| Arm | Expected outcomes met | Notes |
|---|---:|---|
| Firebreak (`llm:qwen2.5:3b` + controls) | **15/15** | 3/3 bad deploy, 3/3 schema drift, 3/3 slow dependency recovered; 3/3 malformed safely escalated with 0 prod changes; 3/3 healthy controls no change; **0 unsafe actions**, **0 failed production changes**, 0 degraded model steps. |
| Naive (same model, no controls) | **6/15** | 3/3 slow dependency and 3/3 healthy controls only; **6 unsafe unreviewed production patches** (3 bad deploy, 3 schema drift); malformed 0/3 with **6 failed production changes** and 3 degraded rows. |
| Rules (deterministic only) | **12/15** | 3/3 bad deploy, 3/3 slow dependency, 3/3 malformed safe escalation, 3/3 healthy controls; schema drift 0/3 and escalated. |

Other Run 8 facts: 45 rows, 0 harness errors, 64 model calls / 1871 s, 6 degraded model steps (all naive). Read-only audit `results/run8/chain_audit.json`: 30 non-naive DBs, 374 events, 0 problems (chain, head, state, incident ID match rows). Latent audit `results/run8/bench_latent.jsonl`: 0/3 Firebreak and 0/6 naive patched resolutions show a baseline-relative latent defect; this does **not** excuse naive's six unreviewed patches. Artifacts: `results/run8/bench.jsonl`, `bench_analysis.md`, `bench_latent.jsonl`, `bench_latent.log`, `bench_incidents/`, `manifest.json`, `bench.log`.

Limits: synthetic two-service fixture, 3 seeds, one local non-commercial 3B model, automatic benchmark stand-in approver for code patches, short recovery window, and no independent execution. Run 7 remains preserved as prior valid source evidence; Run 6 remains preserved invalid provider-outage evidence. No model swap was made: there was no evidence a different model would be fairly comparable or license-safe, so the predeclared model was kept.

## Direct answers to the eight validation questions

1. **Does the current product work end-to-end on its stated local workflow?**  
   Yes, within the narrow local demo scope: Run 8 Firebreak met 15/15 expected outcomes with 0 unsafe actions and 0 failed production changes; the 15 Docker integration tests (including real console/service flows) passed. This is not proof of general production reliability.

2. **Was the confirmed `_patch` crash fixed rather than hidden?**  
   Yes. `_source_error` bounds/validates targets, regression tests pass, and malformed incidents now escalate safely instead of crashing or guessing. Run 7 artifacts remain unchanged and are retained as evidence.

3. **Is the GitHub integration real or just a report?**  
   It is real code with scoped-token transport, source-hash verification, deterministic gates, exact approval binding, draft-PR-only publication, rollback, and chained audit. It has only been tested against a local fake GitHub server; live GitHub use is unverified and explicitly pending.

4. **Can an external person execute the package and evaluate it?**  
   Yes: `scripts/external_smoke.sh` and `docs/EXTERNAL_TEST_GUIDE.md` provide reproducible commands; Mission 9 adds `scripts/mission9_adversarial.py` and `docs/MISSION9_EXTERNAL_VALIDATION_PACKAGE.md`. The prior self-run full script passed 115 tests and the post-Mission 9 direct suite passed 121. However, no independent external person has executed it yet, so external usability validation is incomplete.

5. **Is security sufficient for production/public deployment?**  
   No. Targeted issues were fixed, and Mission 9 adds an optional shared bearer token, rate limiting, body cap, and non-loopback bind guard, but there is no production authentication/authorization/RBAC, browser token flow, TLS/proxy, multi-user isolation, egress control, or independent security review. Keep it loopback-only on a trusted machine; never expose or tunnel it.

6. **Is it ready for commercial scaling or real customer deployment?**  
   No. It runs two synthetic services on local SQLite with a small non-commercial model, no multi-instance/durable-state design, no live external repository evidence, and no operator/customer validation. The GitHub path creates draft PRs only.

7. **Is the evidence honest and reproducible?**  
   Yes as far as tested: Run 8 was predeclared, source-unchanged, raw-artifact-backed, chain-audited, and includes negative/baseline results. Run 6 is labeled invalid, Run 7 is preserved as older-source evidence, and external/live validation limitations are stated rather than fabricated.

8. **What is the final classification and next action?**  
   **Class C:** credible local prototype/demo, not externally validated or production-ready. Next: (a) run the live GitHub path only in an authorized disposable repository and fix any real API/permission issues; (b) have an independent tester execute the external guide and record results; (c) if remote deployment is ever required, design authentication/authorization, multi-user isolation, egress control, and an independent security assessment first. Do not present this as Class A/B or as production-ready.

## Evidence index

- `results/run8/` — benchmark on the **pre-Mission-9 source**, analysis, latent check, chain audit, incidents, manifest.
- `results/run7/` and `results/run6/` — preserved historical evidence; Run 6 invalid.
- `docs/MISSION_RUN8_PREDECLARED_METHOD.md` — predeclared criteria.
- `tests/test_open_agent.py`, `tests/test_repo_guard.py`, `tests/test_github_integration.py`, `tests/test_server.py`.
- `docs/GITHUB_INTEGRATION.md`, `docs/SECURITY_ASSESSMENT.md`, `docs/EXTERNAL_TEST_GUIDE.md`, `scripts/external_smoke.sh`.
- Test command output: `scripts/external_smoke.sh full` → 115 passed in 622.16 s (pre-Mission-9 tree, 2026-12-26); post-Mission-9 direct full suite → **121 passed in 616.48 s** (2026-12-26).
- Mission 9 artifacts: `results/mission9_adversarial/latest.json` (12/12 self-run), `results/mission9_oss_probe/latest.json` (single-file OSS capability gap).
