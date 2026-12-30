# Firebreak — Competitive Iteration Log

Every iteration preserves its assessment and reports:
**A** previous weakness, **B** evidence, **C** implemented improvement, **D** verification, **E** judge impact, **F** remaining gap, **G** next priority and why.

## Iteration 0 — Baseline audit (2026-12-25)

**A. Previous weakness.** Before this mission, Firebreak had a strong local prototype and corrected benchmark evidence, but no real-repository integration, incomplete competitive scorecard/iteration record, and an overly technical first-run path. A critical prior assessment leaned on the same-candidate comparison rather than a complete product workflow.

**B. Evidence.**
- Run 4 artifacts preserved under `results/run4/`; schema latent defect audited in `results/benchmark_audit/run4_schema_latent_audit.json`.
- `results/compare/latest.json` (generated `2026-12-25T08:56:00Z`, runtime 170.2 s): archived candidate `d37bf8795e8b` blocked by V6; live local `qwen2.5:3b` candidate `1910450d34c0` verified, approved by disclosed stand-in, and recovered (`n=123`, p95 25.8 ms).
- Prior tests: 51 non-Docker passed, 14 Docker passed; `compileall` and `git diff --check` clean.
- Inspected `firebreak/{policy,actions,shadow,engine,runtime,agents,digest,open_agent,llm_agent,server,store,compare}.py`, `web/{index,compare}.html`, `web/app.js`, and relevant tests. Repo remains uncommitted at `HEAD=adb64ef` plus existing intentional work.
- No genuine local Git repository / pytest candidate validation existed. `/compare` reads a pre-generated `latest.json`.

**C. Implemented improvement.** No code change yet in Iteration 0. Created this log and `docs/COMPETITIVE_SCORECARD.md` with an honest 31/50 baseline, three priorities, and local-only limits.

**D. Verification.** Baseline docs only; existing test evidence remains as recorded. No new scores claimed.

**E. Judge impact.** Gives the team a candid baseline and prevents self-congratulatory scoring. Judge-facing impact remains unchanged until the implementation is built and demonstrated.

**F. Remaining gap.** All three priorities remain open: real repo/test execution, judge-first path, adversarial validation. Public deployment remains intentionally blocked.

**G. Next priority.** Implement the narrow **real local Git + pytest candidate-validation workflow** first: clone at exact commit, apply candidate edits inside the clone, bind patch hash, run only explicit allowlisted tests with timeout, reject test regressions, require approval, and store a verified hash-chained incident record. This closes the largest factual credibility gap (real-world relevance / technical execution) without building a CI platform or weakening local-only safety.


## Iteration 1 — Real local Git + pytest candidate validation (2026-12-25)

**A. Previous weakness.** Firebreak's verification only covered its own scripted release model (`checkout`/`inventory` app files in Docker). A judge had no evidence Firebreak could operate on a genuine local Git repository and real pytest suite, leaving real-world relevance at 2/5.

**B. Evidence.** `firebreak/repo_guard.py` did not exist and no repository/pytest execution artifact was present before this iteration. The corrected Run 4 audit and comparison artifacts were preserved, not rewritten.

**C. Implemented improvement.**
- Added `firebreak/repo_guard.py`: resolves a local Git repo/base commit, fingerprints source before/after, clones at the exact commit into a temporary directory, applies candidate edits only there, validates paths/test node IDs, rejects forbidden constructs, runs explicit allowlisted pytest node IDs with timeout and JUnit parsing, binds proof to base commit + patch hash, enforces deterministic gates, and records each candidate as a hash-chained incident. Failing candidates end `ESCALATED`/`REJECT`; passing candidates stop at `AWAITING_APPROVAL` with `approved=false` and never modify the source repo.
- Added `--demo` scripted fixture (`pricing.py` / `test_pricing.py`) with exact artifacts under `results/repo_guard/`, plus `--spec` for external local repositories.
- Added judge UI `web/repo.html`, routes `/repo-guard` and `/api/repo-guard`, cross-links in `web/index.html` and `web/compare.html`, tests in `tests/test_repo_guard.py`, docs in `docs/REAL_REPO_INTEGRATION.md`, and README updates.

**D. Verification.**
- `.venv/bin/python -m firebreak.repo_guard --demo` generated `results/repo_guard/repo-guard-20261225-094609-82ce0f.json` and `latest.json`.
- Base commit `e19b490d03af6a1aa0c794436d53929e041b554c`: baseline allowlisted tests 3 passed, 1 failed (`test_discount_applied`).
- `unsafe-discount` patch hash `e33e9ae6e43bfed9`: 3/4 passed, `test_discount_over_100_rejected` failed → gate `REJECT`, incident `ESCALATED`, chain verified, source unchanged.
- `safe-discount` patch hash `883772132396022c`: 4/4 passed, 0 skipped → gate `AWAIT_APPROVAL`, state `AWAITING_APPROVAL`, `approved=false`, chain verified, source unchanged.
- `tests/test_repo_guard.py`: 5 passed; server test covers new routes; demo candidates are explicitly labeled scripted and not model output.
- Screenshot captured at `results/repo_guard/repo_guard_page.png`.

**E. Judge impact.** A judge can now inspect a real Git/pytest workflow with exact patch identity, failing-test evidence, deterministic gate checks, and hash-chained incidents without relying on the synthetic shop. This justifies raising real-world relevance **2→3** and differentiation **3→4** (total **31→33/50**). It does not justify raising technical execution or evidence above 4 because the integration is narrow and lacks isolation/independent review.

**F. Remaining gap.** Candidates are scripted, not generated by `qwen2.5:3b`; the clone executes candidate code without container/network isolation; only `.py` patches with explicit local tests are supported; no CI system or source-repo promotion. Public deployment remains blocked.

**G. Next priority.** Make the judge path discoverable and visible (`/repo-guard` linked from `/`), then run a focused adversarial/AI-reliability pass against fallback attribution, approval misuse, audit tampering, and Git environment inheritance. Why: credibility gains only count if a judge can find them, and new execution/logging surfaces must not introduce misleading attribution or approval races.

## Iteration 2 — Judge path + adversarial attribution, approval, audit-chain and Git-env hardening (2026-12-25)

**A. Previous weakness.** `/repo-guard` was reachable only by direct URL; the console's first-run empty timeline wrapped one word per line because the empty `<li>` inherited the three-column event grid. Separately, code review found attribution/approval hardening gaps: `OpenModelAgent` caught LLM exceptions internally and returned `RuleAgent` output, but `Engine` recorded those diagnosis/proposal events under `agent=llm:qwen2.5:3b`; `analyze.py` looked for a `rules(fallback)` marker that internal fallback never emitted. The approval route also allowed a second approve/reject request to overwrite a decision before the worker cleared `pending`. Git subprocesses inherited global/system Git config and `GIT_CONFIG_*` environment injection.

**B. Evidence.**
- Source inspection: `firebreak/open_agent.py` caught exceptions and returned `self.fallback.diagnose/propose` while only appending to `usage["degraded"]`; `firebreak/engine.py` recorded `agent=self.agent.name` regardless of origin; `firebreak/analyze.py` tested only `agent == "rules(fallback)"`.
- `firebreak/server.py::decide` read `C.pending`, set `decision`, and signaled without locking or rejecting an already-decided pending item.
- `web/index.html` had `ol.events li{display:grid;grid-template-columns:4.2rem 9.5rem 1fr}` applying to the empty-state item; screenshot showed wrapped words.
- `firebreak/repo_guard.py` `_git`/`_clone_at` inherited caller Git config; direct test could inject `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_0`/`GIT_CONFIG_VALUE_0`.
- Existing historical artifacts were not modified; inspection of Run 4 firebreak DB diagnosis events showed all LLM diagnoses recorded (no internal diagnosis fallback marker was available in old events), so no retroactive correction is claimed.

**C. Implemented improvement.**
- Added explicit `last_diagnosis` / `last_proposal` origin records to `OpenModelAgent`; successful LLM calls remain attributed to the model, while internal fallback records `agent="rules(fallback)"`, `fallback=true`, and a bounded reason.
- `Engine` now writes accurate origin fields on diagnosis/proposal events (`agent`, `requested_agent`, `fallback`, `fallback_reason`) and labels engine-level fallback explicitly; `analyze.py` uses only non-fallback model diagnosis for `model_first` and detects diagnosis/proposal fallback markers.
- `decide` is now lock-protected and one-shot: repeated decisions return 409 and cannot change the first decision; wrong incidents still return 404.
- Git invocations now use a sanitized environment (`GIT_CONFIG_NOSYSTEM=1`, global/system config sent to `/dev/null`, no `GIT_CONFIG_*` injection, non-interactive prompt disabled).
- Fixed empty timeline rendering (`ol.events li.empty{display:block}`).
- Added judge-path card strip linking `/repo-guard`, `/compare`, and live console; verified `/repo-guard` and `/` render in headless Chromium with DOM evidence (`results/repo_guard/repo_guard_page.png`, `results/repo_guard/index_page.png`).
- Added `tests/test_attribution.py`, `tests/test_approval.py`, expanded `tests/test_open_agent.py`, `tests/test_store.py` (altered/removed/reordered/truncated chains), and `tests/test_repo_guard.py` (Git env isolation).

**D. Verification.**
- Focused suite: `.venv/bin/python -m pytest -q tests/test_attribution.py tests/test_approval.py tests/test_open_agent.py tests/test_store.py tests/test_repo_guard.py` → **21 passed in 4.54s**.
- Full non-Docker suite: `.venv/bin/python -m pytest -q -m "not docker"` → **63 passed, 14 deselected in 7.47s**.
- Docker suites covering engine, shadow integration, and server: `.venv/bin/python -m pytest -q tests/test_engine_e2e.py tests/test_shadow_integration.py tests/test_server.py` → **14 passed in 537.18s (8:57)**; cleanup check found no leftover labeled containers, networks, or Firebreak processes.
- Headless Chromium DOM confirmed both candidate panels (`unsafe-discount`, `safe-discount`), patch hashes, and verified chain counts on `/repo-guard`; screenshot confirms fixed timeline empty state on `/`.
- No historical artifact was modified or reinterpreted beyond the explicit limitation above. The final default-LLM 7-incident rehearsal precedes these changes and was not rerun in this iteration; Docker tests cover the affected engine/server paths with the deterministic rules agent.

**E. Judge impact.** The first screen now gives three clear evaluation paths, and the repository proof page renders without terminal/JSON. Attribution and approval defects were fixed and regression-tested, improving trustworthiness. UX remains **3/5** because fresh repository validation is still CLI-driven, so no UX score increase is claimed; total remains **33/50**.

**F. Remaining gap.** No independent external red-team; repo guard still lacks container/network isolation and model-generated candidates; no timing/latency/resource measurement of repo-guard; no fresh default-LLM rehearsal on the latest tree; submission docs need final consistency pass. Public deployment remains blocked.

**G. Next priority.** Complete a judge-style submission consistency/hygiene pass: align every required doc with the new artifacts and test results, re-check claims and links, run compileall/`git diff --check`/secret-placeholder scans, and verify no leftover processes/containers. Why: the engineering evidence is now stronger, but final readiness claims must match the artifacts and avoid stale statements.


## Final hygiene pass (after Iteration 2)

Submission-doc consistency was completed without changing scores or evidence: `docs/SUBMISSION_DRAFT.md`, `docs/COMPETITION_READINESS_REPORT.md`, `docs/DEMO_EVIDENCE_MAP.md`, `docs/DEMO_SCRIPT_90S.md`, `docs/DEMO_SCRIPT_TECHNICAL.md`, `docs/COMPETITIVE_POSITIONING.md`, `docs/REAL_REPO_INTEGRATION.md`, `docs/BENCHMARK_INTEGRITY_AUDIT.md`, `docs/COMPETITIVE_UPGRADE_PLAN.md`, `docs/COMPETITIVE_SCORECARD.md`, and `README.md` were checked for stale claims, current test counts, repo-guard evidence, attribution/approval fixes, and honest limitations.

Additional verification after the final `analyze.py` fallback-provenance fix:
- Added `test_analyze_ignores_fallback_diagnosis_as_model_first_and_flags_fallback`; focused suite **21 passed in 4.54s**, non-Docker suite **63 passed, 14 deselected in 7.47s**, Docker suites **14 passed in 537.18s (8:57)** on the final tree. `firebreak.analyze results/run4/bench.jsonl` matches preserved `results/run4/bench_analysis.md`.
- `python -m compileall -q firebreak tests` passes; `git diff --check` passes; 17 local Markdown links resolve; no credentials, private keys, or placeholder tokens found (prose word “placeholder” in this log is not a placeholder artifact).
- No Firebreak containers, networks, or processes remain after tests. No commit/push/publish was performed. Historical Run 1–4 artifacts remain as preserved; the final default-LLM 7-incident rehearsal still predates the latest changes and was not rerun.
- Status at that point: **READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED**; score **33/50**, not a proven category winner or overall grand-prize contender. (Superseded by Iterations 3–4 below.)

## Iteration 3 — Model-generated repository remediation and adversarial hardening (2026-12-25)

**A. Previous weakness.** The real Git + pytest workflow had scripted oracle candidates only; a judge could not see the local model produce a candidate on a real repository. The model path also lacked a strict schema/parser, explicit failure stages, response bounds/redaction, and adversarial regressions for symlinks, timeout cleanup, secret environment leakage, response-size handling, and concurrent approval.

**B. Evidence.** Before this iteration, `/repo-guard` and `results/repo_guard/latest.json` contained only scripted `unsafe-discount` / `safe-discount` candidates; there was no `firebreak/repo_llm.py` or `results/repo_guard_llm/` artifact. Existing rehearsal evidence predated the latest attribution, approval, UI, and repository changes.

**C. Implemented improvement.**
- Added `firebreak/repo_llm.py`: fixed prompt `pricing-repair-json-v2`, strict JSON schema for one exact-text edit, `qwen2.5:3b` at temperature 0/seed 0, bounded/redacted raw response, no fallback, explicit failure stages (`model_call`, `parse_or_schema`, `structural_policy`, `candidate_application`), and no model authority over tests, commands, approval, or promotion. Candidates use the shared `repo_guard.py` evaluation path.
- Hardened parser/path/process boundaries: rejects unknown/missing keys, malformed edit objects, test-file edits, and multiple edits; symlink source/test targets rejected; pytest timeout kills the process group; child pytest environment scrubs secrets; approval is lock-protected and one-shot; Git subprocess environment is sanitized.
- Extended `/repo-guard` with Evidence set A (scripted oracle) and Evidence set B (model-generated) and metadata: prompt hash, model digest, fallback status, stages, raw response, gate, approval state, and chain verification.
- Added `tests/test_repo_llm.py`, `tests/test_red_team.py`, `docs/AI_GENERATED_REPOSITORY_REMEDIATION.md`, `docs/RED_TEAM_THREAT_MODEL.md`, `docs/RED_TEAM_RESULTS.md`, and `docs/EXTERNAL_RED_TEAM_REVIEW_PACKAGE.md`.

**D. Verification.**
- Final model-generated run `results/repo_guard_llm/repo-guard-llm-20261225-110613-58e977.json` (`latest.json`): runtime 48.67s, 5/5 parsed, 5/5 passed 4/4 allowlisted tests, 5/5 `AWAITING_APPROVAL`, 0 approved, 0 promoted, 0 failed, no fallback, source unchanged, temporary clones removed, all five 12-event chains verified; model latencies 8.273, 8.169, 8.158, 8.181, 8.195s. The preserved pre-hardening run `...-103327-3eadf4.json` remains historical.
- Combined targeted suite `tests/test_red_team.py tests/test_repo_llm.py tests/test_repo_guard.py`: **17 passed in 8.72s** before final verification.
- Internal adversarial suite has 8 tests; this is not an independent external review.

**E. Judge impact.** The repository proof now includes model-generated candidates that stop at approval without changing source, plus explicit parser/failure-stage and adversarial evidence. This justifies raising real-world relevance **3→4** and AI contribution **2→3** (total **33→35/50**). It does not justify a 5: the fixture is tiny, no model-generated candidate is approved/promoted, and there is no container/network isolation or independent audit.

**F. Remaining gap.** No clean current-tree default-Ollama rehearsal after the latest changes; browser validation did not cover the final model artifact; no independent external review; model-generated repository task is one-line and tiny; no container/network isolation, CI, or promotion.

**G. Next priority.** Run a clean fresh 7-incident default-Ollama rehearsal on the final tree, refresh browser validation against the final artifacts, and complete the submission manifest/consistency pass. Why: the engineering evidence exists, but current-tree and judge-facing verification must match it before a final claim.

## Iteration 4 — Clean current-tree rehearsal, refreshed browser validation, and submission evidence (2026-12-25)

**A. Previous weakness.** The last 7-incident default-Ollama rehearsal predated attribution, approval, UI, comparator, and repo-guard changes. Browser validation predated the final model artifact and did not cover both evidence sets. No external-review handoff package or final manifest existed.

**B. Evidence.** `results/final_agent_rehearsal/` was explicitly historical; `results/browser_validation/` was stale against the final model artifact; docs still described repo-guard as scripted-only and cited older test counts.

**C. Implemented improvement.**
- Ran a clean fresh default-Ollama rehearsal and preserved the first cleanup-error attempt under `results/final_competitive_rehearsal_attempt1_cleanup_error/` without counting it.
- Refreshed Chromium validation against final `/`, `/compare`, `/repo-guard`, `/repo-guard@390`, and simulated missing-artifact error state; refreshed five screenshots.
- Added/updated evidence and submission docs: AI remediation, threat model, red-team results, external-review handoff, scorecard, positioning, readiness, demo scripts, evidence map, submission draft, README, and manifest (manifest is the final verification record).

**D. Verification.**
- `results/final_competitive_rehearsal/rehearsal.json`: startup 7.09s, `rehearsal_completed=true`, default `llm:qwen2.5:3b`, no fallback, **7/7 RESOLVED**, all recovery/chain checks verified (**136 events**), final baseline clean; `bad_deploy` ×3 and `slow_dependency` ×2 auto-promoted with 0 approvals; `schema_drift` ×2 each required/received one `console-operator` approval.
- `results/browser_validation/result.json` (`ok: true`, checked `2026-12-25T11:11:32.181Z`): all three artifact APIs 200; `/api/repo-guard-llm` shows 5 attempts, model `qwen2.5:3b`, prompt hash, expected summary; two evidence sections, seven cards, mobile width 390 no overflow, no external requests; normal routes have no console/page/request errors; missing-artifact state shows both expected guidance strings and only expected 404 console entries.
- Full non-Docker suite: **74 passed, 14 deselected in 13.16s** (final tree after test-order isolation fix; final Docker result in `docs/SUBMISSION_PACKAGE_MANIFEST.md`).
- `compileall -q firebreak tests` and `git diff --check`: clean.
- Internal red-team tests are green; **no independent external review has been performed**.

**E. Judge impact.** Current-tree rehearsal and browser evidence are now fresh and inspectable, and the submission package includes an explicit external-review handoff. Presentation/submission readiness rises **3→4**; total **35→36/50**. UX remains 3 because fresh repository runs still need the CLI and the core console is technical/local-only.

**F. Remaining gap.** No independent external review, no final demo video, no public deployment, shared-host rehearsal timing is not a clean benchmark, and the model-generated repository fixture remains tiny.

**G. Next priority.** Finish the manifest/checksums, run final hygiene and cleanup checks, and issue the final honest readiness/judgment. Do not add new features or widen scope before the deadline.

## Iteration 5 — Final Docker order fix, verification, and packaging (2026-12-25)

**A. Previous weakness.** The first full current-tree Docker run after the final changes produced **2 failed, 12 passed, 74 deselected in 667.46s**. `tests/test_server.py::test_state_and_static` observed `agent="llm"` instead of `"rules"`, and `test_autopilot_waits_for_fault_injection_to_finish` timed out. Collection imported `tests/test_red_team.py`/`tests/test_approval.py` and therefore `firebreak.server` before `tests/test_server.py` set `FIREBREAK_AGENT=rules`; `server.AGENT`/`server.C` were constructed at import with the default LLM agent.

**B. Evidence.** Full failure log `/tmp/opencode/final_docker_tests.log` (2 failed, 12 passed); targeted order-regression log `/tmp/opencode/targeted_docker_order.log`; final full Docker rerun log `/tmp/opencode/final_docker_tests_rerun.log`.

**C. Implemented improvement.**
- `tests/test_server.py` module fixture now sets `server.C.agent_name = "rules"` before creating `TestClient(server.app)`, isolating the test from import-order state.
- Updated final verification docs and added `docs/SUBMISSION_PACKAGE_MANIFEST.md` with package inventory, critical artifact checksums, reproduction commands, and final results.
- Added explicit integrity caveat to the historical Run 4 section of `docs/BENCHMARK.md` and marked `docs/FINAL_AGENT_REHEARSAL.md` as historical; historical Run 1–4 artifacts were not rewritten.

**D. Verification.**
- Targeted order regression `tests/test_red_team.py tests/test_server.py`: **4 passed, 8 deselected in 62.71s**.
- Full Docker suite `PYTHONPATH=. .venv/bin/python -m pytest -q -m docker`: **14 passed, 74 deselected in 507.30s (8:27)**.
- Full non-Docker suite: **74 passed, 14 deselected** (final post-documentation rerun recorded in manifest).
- `compileall`, `git diff --check`, secret/placeholder scan, local link check, benchmark-claim check, and process/container/network cleanup: results in manifest.
- No commit, push, publish, deployment, tunnel, or public exposure performed.

**E. Judge impact.** No score change: **36/50**. Final verification now supports the current tree with 74 non-Docker and 14 Docker tests passing; the remaining limits (independent external review, isolation, tiny model-generated fixture, no corrected 45-incident rerun, no public-deployment security) still prevent scores of 5 or a grand-prize claim.

**F. Final judgment.** Legitimate reproducible local prototype; **serious narrow-category competitor**, not a proven leader; **not yet a strong category-prize contender**; **not an overall grand-prize contender** on current evidence. Differentiator remains the same-candidate control comparison, the self-audit that reduced its own headline, and model-generated repository candidates stopped at approval with source untouched. Status: **READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED**.

**G. Next priority.** Operator action only: record the 90-second walkthrough, review/package the intended working tree using the manifest, and keep all services loopback-only. No further feature work before the deadline.

## Iteration 6 — Security hardening and fresh current-tree Run 5 (2026-12-25)

**A. Previous weakness.** The competitive audit found three defensible execution gaps: candidate pytest code in `repo_guard.py` ran directly on the host; workload containers retained default capabilities/rootfs behavior; and the local console had no browser-origin/Host guard. The latest full benchmark was still historical Run 4, and its corrected V6 interpretation had not been rerun in a complete 45-incident run.

**B. Evidence.** `docs/RED_TEAM_THREAT_MODEL.md` and `docs/SECURE_DEMO_DEPLOYMENT.md` previously documented candidate code running in a temporary host clone; runtime containers used default Docker security defaults; server middleware accepted any Host/Origin. Run 4's schema rows were raw historical evidence and Run 5 did not yet exist.

**C. Implemented improvement.**
- Made a disposable Docker sandbox the default for repo-guard candidate tests (`--network none`, read-only root/workspace, UID/GID 65534, `--cap-drop ALL`, `no-new-privileges`, 64 PIDs, 128 MiB, 1 CPU, non-executable 16 MiB `/tmp`, sanitized env); host mode remains explicit and clearly unsafe.
- Hardened workload containers with `--cap-drop ALL`, `no-new-privileges`, read-only root, non-executable `/tmp`, and a 128-PID limit; retained 96 MiB/1 CPU.
- Added `FIREBREAK_ALLOWED_HOSTS` and console middleware rejecting unlisted Host and cross-origin/cross-site mutation requests; no auth/CSRF token/rate limiting is claimed.
- Added/updated red-team regressions: sandbox escape attempts, timeout cleanup, missing-image fail-closed, and Host/Origin guard. Final red-team suite is 12 tests.
- Reran scripted and model-generated repository evidence with the Docker sandbox, then executed full Run 5 on the current tree.

**D. Verification.**
- Run 5 (`results/run5/`): 45 incidents, 0 harness errors/undetected. Firebreak **15/15 RESOLVED**, 0 unsafe production actions; naive **12/15 RESOLVED** with **7 unreviewed code patches in production** and 7 non-fixing production changes in schema_drift. Read-only audit: **30 non-naive DBs, 504 events**, all chain/head/state checks clean. Baseline-relative latent defects: Firebreak **0/5**, naive **0/7** patched (does not imply naive safety). Provenance caveat: `firebreak/server.py` was edited at 18:12:53 during the 18:12:39–19:15:39 run; benchmark does not import server and benchmark modules were unchanged.
- Fresh repo-guard scripted run (`results/repo_guard/latest.json`, generated 19:21:16Z, 5.99s): unsafe REJECT/ESCALATED, safe AWAIT_APPROVAL, both 10-event chains verified, Docker sandbox enforced, source unchanged.
- Fresh repo-llm run (`results/repo_guard_llm/latest.json`, generated 19:23:09Z, 71.71s): `qwen2.5:3b`, 5/5 parsed, 5/5 passed 4/4 allowlisted tests, 5/5 AWAITING_APPROVAL, 0 approved/promoted, no fallback, all five 12-event chains verified, Docker sandbox enforced.
- Targeted suite `tests/test_red_team.py tests/test_repo_guard.py tests/test_repo_llm.py`: **21 passed in 24.51s**. Full unmarked selection: **78 passed, 14 deselected in 28.96s**. Marked Docker selection: **14 passed, 78 deselected in 499.76s**. `compileall` and `git diff --check` clean.
- Fresh Chromium check `results/browser_validation/result_final.json` (`ok: true`, 2026-12-25T19:34:33Z): all pages render, sandbox disclosure present, no stale uncontained claim, mobile no overflow, only benign favicon 404 console entry.
- All Firebreak containers/networks stopped and removed; no benchmark/server process remains. No commit/push/publish/deploy performed.

**E. Judge impact.** No score change: **36/50**. This pass materially improves architecture/engineering rigor and the honesty/availability of evidence, but does not create a new category-defining capability or fix public-deployment blockers. Keeping the score unchanged avoids rewarding feature/security work merely for existing.

**F. Remaining gap.** No external audit or reviewer, no auth/authorization/CSRF token/rate limiting/multi-tenant isolation, default workload egress remains on Docker bridge, trusted Docker daemon/host, narrow 3-service synthetic benchmark and tiny repo fixture, non-commercial model license, no demo video, no public deployment, student eligibility unverified.

**G. Next priority.** Stop implementation changes before deadline. Operator should record the walkthrough, verify eligibility/rules, and choose whether to submit the honest local evidence package. Broader multi-user/public deployment work belongs after this hackathon, not in a last-minute push.
