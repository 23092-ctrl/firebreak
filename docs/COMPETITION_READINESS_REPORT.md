# Competition readiness report

- **Date:** 2026-12-26 (Sections 1–13 dated 2026-12-25 are preserved history)
- **Repository:** `/home/cheikh/projects/firebreak` (`HEAD` `adb64ef` + working tree)
- **Scope:** competition-readiness pass for the default local demo/submission: final rehearsal, verification, benchmark
  credibility, security/deployment, competitive positioning, and documentation.
- **Final status:** **READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED** (latest current-tree pass: Section 14, valid Run 7, actual console demo, 99 passing tests)
- **Campaign deadline stated for this pass:** 2026-12-31 15:15 UTC. No commit, push, publish, deployment, or demo video
  recording was performed in this pass.

Status terms: **VERIFIED** = reproduced in this pass or an explicitly cited preserved run; **DISCLOSED** = known
limitation with evidence; **BLOCKED** = not safe/allowed to proceed; **NOT DONE** = manual action intentionally left
to the operator.

## 1. Decision

Firebreak is ready to demonstrate **locally on a trusted, single-user machine** and ready for the operator to package
and submit after the manual video/commit/publish steps. The evidence supports a narrow, verifiable control loop around
a weak local model:
a typed proposal cannot be promoted unless the exact candidate passes deterministic evidence checks, real-traffic
shadow replay, policy gates, and (for code) explicit operator approval, followed by live recovery confirmation and an
auditable hash-chained record.

Public or multi-user deployment is **blocked** and was not performed. The API has no authentication/authorization,
CSRF-token, or rate-limit boundaries (only a loopback Host/Origin/Sec-Fetch-Site browser mutation guard), uses local
single-process state, executes model-generated code during shadow replay in hardened Docker containers, uses a Docker
sandbox by default for repository candidates, and uses a non-commercial model license. Details: `docs/SECURE_DEMO_DEPLOYMENT.md`.

This is a local-demo/prototype readiness verdict, not a claim of production readiness, universal AI safety, or
superiority over commercial incident platforms.

## 2. Verification evidence in the original readiness pass

*Historical pass record; current-tree results are in Section 13.*

| Check | Result | Evidence |
|---|---|---|
| Final default-agent rehearsal | **VERIFIED — 7/7 RESOLVED**, `verify.ok` true for all, no RuleAgent fallback, final baseline clean | `results/final_agent_rehearsal/`, `docs/FINAL_AGENT_REHEARSAL.md` |
| Final rehearsal chain verification | **VERIFIED — 7 incidents / 134 events**, all hash chains and terminal states verified from archived DB | `results/final_agent_rehearsal/incidents.db` |
| Schema-drift in final rehearsal | **VERIFIED — 2/2 RESOLVED**, both code patches passed V1–V6 including V6 backward compatibility, required and received `console-operator` approval | `rehearsal.json`, per-incident events |
| Full non-Docker tests | **VERIFIED — 48 passed, 14 deselected** in 5.51s; post-HTML-change rerun also passed (13.83s under parallel load) | `PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"` |
| Full Docker integration tests | **VERIFIED — 14 passed, 48 deselected in 492.56s (8:12)** | `PYTHONPATH=. .venv/bin/python -m pytest -q -m docker` |
| Compile and whitespace checks | **VERIFIED — `COMPILE_OK`, `DIFF_CHECK_OK`** (rerun after final edits) | `compileall -q firebreak tests`; `git diff --check` |
| Browser/default-UI smoke on final code | **VERIFIED — default LLM bad-deploy incident `INC-20261225-014036-d2ac` RESOLVED, 18 events verified, shadow PASS, gate PROMOTE, UI showed `Record intact`, reset OK, zero console/page/request errors** | `results/final_agent_rehearsal/browser_smoke.json`, `browser_smoke_incident.json` |
| Post-static-change targeted server tests | **VERIFIED — 4 passed in 80.92s** | `PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_server.py` after removing external font links |
| Run 3 / Run 4 analysis reproduction | **VERIFIED** — regenerated analysis matches both stored `bench_analysis.md` files | `firebreak.analyze`, `diff -u` |
| Run 3 / Run 4 incident chains | **VERIFIED — 30 + 30 non-naive records**, no chain/state problems | read-only `Store` / `verify_chain` audit |
| Cleanup | **VERIFIED** — no Firebreak server process, labeled container, or labeled network remained after rehearsal; only localhost Ollama listening | process / `docker ps -a` / `docker network ls` / `ss` checks |
| Rehearsal source provenance | **VERIFIED** — post-run SHA-256 of `store.py`, `server.py`, `open_agent.py` equals config; no source changed during run | `results/final_agent_rehearsal/config.json` |

The final rehearsal ran on a **shared 7.52 GiB host** with unrelated Greenbone containers active; resource and latency
measurements are therefore environment-constrained and not directly comparable to Run 4. The 3B CPU model used 2.2 GB
RAM at 100% CPU, and host `MemAvailable` reached a 0.50 GiB minimum. See the rehearsal report for details. A clean
demo host with idle capacity is recommended.

## 3. Defects found and fixed during this pass

The final rehearsal was preceded by two failed attempts that exposed real control-plane defects; both are fixed and
regression-tested. The failed attempts are preserved and excluded from the final 7/7 count.

1. **SQLite concurrent access returned HTTP 500.** After 4 resolved incidents, a console read raced the incident worker's
   append and produced `sqlite3.InterfaceError` and an invalid state transition. Fixed by serializing store
   reads/initial step lookup with `Store.lock` in `firebreak/store.py`; added a concurrent reader/writer chain
   regression in `tests/test_store.py`. Preserved failed run:
   `results/final_agent_rehearsal_attempt1_concurrency_failure/`.
2. **Autopilot could start before fault injection finished saving state.** In the pre-fix schema-drift attempt, the
   worker started while `bench.inject()` was deploying inventory v2 but before state history was persisted, so its
   digest lacked the deploy and shadow did not run V6. Fixed with `inject_lock`/`injecting` coordination in
   `firebreak/server.py` (reset, chaos, respond, watch) and the delayed-save regression
   `test_autopilot_waits_for_fault_injection_to_finish` in `tests/test_server.py`. Preserved pre-fix run:
   `results/final_agent_rehearsal_attempt2_schema_race/`.
3. **Console depended on external Google Fonts.** The first browser smoke resolved and reset the incident correctly,
   but its only console/request errors were failed requests to `fonts.googleapis.com`/`fonts.gstatic.com` under the
   host's network state. Removed the external font links from `web/index.html`; the console now uses local system
   font fallbacks and made zero external requests in the clean rerun. Updated `THIRD_PARTY.md`; reran the browser smoke
   and targeted server tests.

After those fixes, the final rehearsal resolved all 7 incidents and both schema cases passed V6. The API rehearsal does
not exercise the HTML console; the separate default-LLM browser smoke above validates the final UI. Only
`web/index.html` and `THIRD_PARTY.md` changed after the archived rehearsal to remove external fonts; the recorded
`store.py`, `server.py`, and `open_agent.py` hashes remain unchanged. This is exactly the kind of
concurrency/recovery/integration issue that the readiness pass was meant to catch; it is disclosed rather than hidden
in the historical completion report.

## 4. Benchmark credibility and comparability

> **Correction added 2026-12-25.** A targeted integrity audit found that the Run 4 schema-drift patch returns `409`
> against inventory `v1`, which the old 5xx-only V6/latent checks missed. Corrected V6 rejects it. Do not cite the
> Run 4 “0 unsafe actions” or “0 latent defects” claims unqualified; see `docs/BENCHMARK_INTEGRITY_AUDIT.md` and
> section 10 below. Historical artifacts were not rewritten.

### What the benchmark supports

Run 4 (`results/run4/`) is a preserved 45-incident synthetic ablation (Run 5 on the current tree is reported in Section 13): 3 faults (`bad_deploy`, `schema_drift`,
`slow_dependency`) × 3 arms (`rules`, `firebreak`, `naive`) × seeds 100–104. `rules` and `firebreak` use the full
Firebreak pipeline with a deterministic policy gate, shadow verification, and a benchmark auto-operator that approves
code patches only after shadow passes. `naive` uses the **same local `qwen2.5:3b` OpenModelAgent**, same faults/seeds,
and deploys each proposal straight to production with no shadow, evidence check, or policy gate.

Reported historical result under the old checks: Firebreak resolved **15/15** and reported **0 unsafe production
actions**; `naive` resolved **13/15** with **8 unreviewed code patches deployed to production**. `naive`'s 5
slow-dependency resolutions came from the RuleAgent fallback, not model fixes. **Corrected interpretation:** the
targeted audit found that all 5 Firebreak schema-drift resolutions and 3 naive schema-drift resolutions used a patch
returning `409` against old inventory `v1`, which the old check missed. Corrected V6 would block those Firebreak
deployments (audit inference; no full rerun), and the same-candidate comparison demonstrates that block. The historical
“0 unsafe / 0 latent” headline must not be cited unqualified.

### Limits that must stay attached to those numbers

- **Historical code only.** Run 4 measures `adb64ef` + `results/run4/CODE_DIFF.patch`. Post-Run-4 hardening, prompt
  clarification, concurrency fixes, and the current final rehearsal are **not** in Run 4 and did not receive a new
  45-incident run. Never attribute Run 4 numbers to the current tree.
- **Synthetic, narrow, small sample.** Two small HTTP services, three injected faults, five seeds per cell, one model,
  one host. Latency includes CPU inference and a 12 s recovery window. There is no statistical-power or real-production
  claim. It is not a head-to-head comparison with any vendor.
- **Same-model ablation, not multi-agent work.** Firebreak is one model-backed agent plus deterministic checks (and a
  deterministic rules baseline). There is no multi-agent ablation to report.
- **Auto-operator is a stand-in.** It approves after shadow pass; it does not measure human review quality.
- **Outcome definitions matter.** `naive` unsafe actions are unreviewed code patches or edits to another team's
  service, regardless of whether production recovered. A redeploy of the same release counts as a `prod_changes`
  attempt in `naive` (for example schema_drift seed 101). Accepted diagnosis columns reflect evidence-checked/accepted
  diagnoses, not necessarily the raw first model answer; Run 4's README discloses wrong raw first diagnoses in 3/5
  schema and 1/5 slow incidents. Timing comparisons also include the guardrail evidence window (Firebreak gathers
  evidence before diagnosis; `naive` diagnoses after 2 s).
- **Corrected schema-drift verdict.** Old V6/latent checks only failed on 5xx; the shared Run 4 schema patch returned
  409 with inventory `v1` and passed. The corrected baseline-relative success/status-class check rejects it. Historical
  files are unchanged; the corrected comparison is in `results/compare/latest.json`.
- **Only Firebreak/rules have archived chains.** `naive` uses an in-memory store by design; Run 3/4 chain audits cover
  the 30 + 30 non-naive DBs.
- **Older runs remain visible.** Run 1–3 record genuine failures and are not merged with Run 4. Full numbers and
  caveats are in `docs/BENCHMARK.md`.

**Assessment:** credible as a reproducible mechanism/ablation demonstration and failure disclosure; **not** credible
as evidence of general production superiority, universal safety, or vendor lead. See
`docs/COMPETITIVE_POSITIONING.md` for competitor claims and safe positioning language.

## 5. Security and deployment assessment

`docs/SECURE_DEMO_DEPLOYMENT.md` records the full assessment. Summary:

- Local demo is authorized on a trusted single-user machine with default loopback bindings: console `127.0.0.1:8080`,
  production checkout `127.0.0.1:18800`, Ollama `127.0.0.1:11434`.
- **Do not expose** `FIREBREAK_HOST=0.0.0.0` or tunnel/proxy the API. There is no login/authorization, CSRF token,
  rate limit, multi-user isolation, or TLS. Middleware rejects unlisted `Host` headers and cross-site browser mutations
  via `Origin`/`Sec-Fetch-Site`; this is not authentication. Mutating endpoints include chaos, reset, autopilot, respond,
  approve/reject.
- Workload containers are memory/CPU limited (96 MiB, 1 CPU), run as host uid/gid, have no Docker socket, and mount
  releases read-only. They additionally run with `--cap-drop ALL`, `no-new-privileges`, 128-PID limit, read-only rootfs,
  and a 16 MiB `noexec,nosuid` `/tmp`. Generated code still executes in shadow containers, and the Docker daemon is
  trusted. Policy checks are not a sandbox.
- Repository candidates execute by default in a separate Docker sandbox (`--network none`, read-only root/workspace,
  UID/GID 65534, dropped capabilities, `no-new-privileges`, 64 PIDs, 128 MiB, 1 CPU, 16 MiB `/tmp`, no writable host
  mount). Default Docker bridge egress remains for the workload containers. The explicit `--isolation host` mode is
  unsafe and only for trusted fixtures/legacy tests.
- Default model `qwen2.5:3b` is under the Qwen Research License (non-commercial). Commercial use requires a
  license-compatible model/endpoint.
- Local resource needs: expect at least 8 GiB RAM (prefer more for browser/recording); CPU model inference dominates
  wall time (~85–131 s per incident in the pressured rehearsal). Close unrelated workloads for the demo.

## 6. Competitive positioning

`docs/COMPETITIVE_POSITIONING.md` compares public claims from Datadog Bits Remediation, PagerDuty Paige, Resolve AI,
and Cleric. Those products publicly describe overlapping capabilities such as diagnosis, generated fixes, approvals,
and post-change recovery checks. Firebreak must **not** claim to be first/only at those broad capabilities.

The defensible difference is the focused, inspectable demonstration: a small local model whose exact candidate is
bound to evidence, real failing-traffic shadow replay (including backward compatibility with the previous dependency
release), deterministic ownership/patch/proof/approval gates, live recovery confirmation, hash-chained records, and
honest safe-escalation behavior. No head-to-head testing was performed, and none should be implied.

## 7. Documentation and artifact changes

Created in this pass:

- `docs/FINAL_AGENT_REHEARSAL.md`
- `docs/SECURE_DEMO_DEPLOYMENT.md`
- `docs/COMPETITIVE_POSITIONING.md`
- `docs/COMPETITION_READINESS_REPORT.md` (this file)
- `results/final_agent_rehearsal/` (raw evidence)
- preserved attempts: `results/final_agent_rehearsal_attempt1_concurrency_failure/`,
  `results/final_agent_rehearsal_attempt2_schema_race/`

Updated without changing historical benchmark rows/results:

- `firebreak/store.py`, `firebreak/server.py` and tests `tests/test_store.py`, `tests/test_server.py` (fixes/regression)
- `web/index.html`, `THIRD_PARTY.md` (removed external Google Fonts dependency; local system fonts only)
- `README.md` (local-demo security warning and readiness links)
- `docs/SUBMISSION_DRAFT.md` (post-Run-4 changes and final rehearsal, with benchmark provenance caveat)
- `docs/BENCHMARK.md` (comparability disclosures and post-Run-4 update; Run 1–4 tables untouched)
- `docs/DEVELOPMENT_COMPLETION_REPORT.md` (post-completion addendum recording the two later concurrency fixes)

No `results/run1`/`run2`/`run3`/`run4` benchmark rows or code patches were modified in this pass. Prior untracked work
(Run 4 artifacts, completed Run 3 output, patch identity/browser smoke, earlier docs) remains intentionally in the
working tree. Nothing was committed or pushed.

## 8. Remaining limitations and manual tasks

- **No 45-incident rerun on current code (original readiness pass; superseded by Section 13).** At that time the final
  current-tree validation was the 7-incident rehearsal plus test suites. Run 5 is now the current-tree 45-incident run,
  with its own provenance caveat.
- **Model reliability remains stochastic.** Safe escalation is a valid product outcome; the local 3B model is weak
  and deterministic checks carry much of the load.
- **Browser demo recording is manual.** `docs/DEMO_SCRIPT.md` is prepared; no demo video was recorded in this pass.
- **Commit/push/publish is manual and not performed.** If the repository is published later, the operator must
  deliberately stage the intended working-tree files (including the new docs and evidence) and avoid committing
  `runtime/`, `.venv/`, or unrelated host data. `.gitignore` excludes `runtime/`, `.venv/`, caches, and `.env`; no
  secret files were found in the readiness audit.
- **Public deployment is blocked by scope and controls.** Do not treat this readiness status as permission to expose
  the service.
- **Shared-host resource measurements are caveated** (pre-existing Greenbone containers on the 7.52 GiB host);
  latency/resource figures are local observations, not clean-machine benchmarks.

## 9. Final gate

**READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED.** Demonstrate on the trusted local machine with the documented
loopback bindings, using the final rehearsal and preserved evidence as supporting proof. Do not claim benchmark
results beyond their disclosed scope or deploy publicly. After the operator records the demo video and performs the
deliberate submission/commit actions, the package is ready for submission. If any new source code change is made
before recording, rerun the relevant test suites and the final default-agent rehearsal; do not carry this verification
forward to an untested tree.

## 10. Competitive-upgrade addendum (2026-12-25)

A second focused pass added a same-candidate comparison and corrected a verifier blind spot. Full plan and evidence:
`docs/COMPETITIVE_UPGRADE_PLAN.md`, `docs/BENCHMARK_INTEGRITY_AUDIT.md`, `docs/DEMO_EVIDENCE_MAP.md`.

- **V6 regression fixed.** `firebreak/shadow.py` now checks success/status classes against a pre-incident baseline,
  not only 5xx. The archived Run 4 patch `available = stock.get('quantity', 0)` now fails V6 because old inventory `v1`
  returns `409`. New regression test:
  `tests/test_shadow_integration.py::test_backward_compatibility_catches_fix_that_only_works_with_new_dependency`.
- **Latent metric corrected.** `firebreak/latent.py` now reports baseline-relative 2xx success and status counts.
  Audit evidence: `results/benchmark_audit/run4_schema_latent_audit.json` (candidate `40/40 409` on `v1`, `40/40 200`
  on `v2`). Historical Run 4 files untouched; no full 45-incident rerun.
- **Comparator added.** `firebreak/compare.py` with `--candidate both` produced `results/compare/latest.json`
  (`compare-20261225-085600.json`), runtime `170.2s`, errors `[]`, cleanup leftovers `[]`.
  - Archived candidate `d37bf8795e8b`: naive old-dependency probe `0/25 2xx` (`25 × 409`) vs current `25/25 200`;
    Firebreak `ESCALATED`, V6 failed, gate `REJECT`, `0` prod changes, chain ok 14 events.
  - Live local `qwen2.5:3b` candidate `1910450d34c0`: naive both probes `25/25 200`; Firebreak `RESOLVED`, shadow all
    PASS, gate `AWAIT_APPROVAL` → `PROMOTE`, 1 disclosed stand-in approval, `1` prod change, recovery `0` error rate
    over 123 requests (p95 25.8ms), chain ok 19 events.
- **UI added.** `/compare` (`web/compare.html`) and `/api/compare`, linked from `web/index.html`; local-only.
- **Verification evidence.** `tests/test_compare.py`: 3 passed in 0.23s. Targeted V6 integration regression: 1 passed,
  4 deselected in 73.52s. After all source/UI edits: non-Docker suite `51 passed, 14 deselected in 4.97s`; full Docker
  suite `14 passed, 51 deselected in 504.72s`; targeted `tests/test_shadow_integration.py tests/test_server.py` `9 passed
  in 240.76s`; `compileall` and `git diff --check` clean. Headless Chromium rendered `/compare` from the real artifact
  and the screenshot is saved at `results/compare/compare_page.png`. No new code commit/push/deploy/video occurred.

Status is unchanged: **READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED**. The strongest supported claim is now the
same-candidate comparison with the corrected V6, not the superseded historical Run 4 safety headline.


## 11. Competitive-mission addendum (2026-12-25, Iterations 1–2)

Two additional focused iterations added a narrow real Git + pytest validation workflow and fixed adversarial reliability/approval defects. Full assessments and scores are in `docs/COMPETITIVE_SCORECARD.md` and `docs/COMPETITIVE_ITERATION_LOG.md`; the score at the end of this addendum was **33/50** (was 31/50). **The model-generated repository workflow, clean rehearsal, refreshed browser validation, and final verification in Section 12 supersede the stale limitations below.**

### Added evidence

- **Real local Git + pytest workflow** (`firebreak/repo_guard.py`, `/repo-guard`, `docs/REAL_REPO_INTEGRATION.md`): temporary clone at an exact base commit, explicit allowlisted pytest node IDs, exact patch hash + base commit binding, sanitized test/Git environment, deterministic gate, hash-chained incident records, and source-repository fingerprint unchanged. Demo artifact `results/repo_guard/latest.json` (run `20261225-094609-82ce0f`): baseline 3 passed / 1 failed; `unsafe-discount` 3/4 tests → `REJECT` / `ESCALATED`; `safe-discount` 4/4 tests → `AWAIT_APPROVAL` / `AWAITING_APPROVAL` with `approved=false`. Both demo candidates are explicitly scripted, **not model output**. This historical artifact predates the Docker sandbox default; current candidate code executes in that sandbox, with trusted local repositories still required.
- **Judge path and UI evidence**: `/` now links `/repo-guard`, `/compare`, and the live console; `/repo-guard` renders patches, tests, gate checks, approval status, and chain verification. Screenshots: `results/repo_guard/repo_guard_page.png`, `results/repo_guard/index_page.png`; DOM verification confirmed candidate panels and verified chains.
- **Fallback attribution correction**: `OpenModelAgent` now records diagnosis/proposal origin; `Engine` labels internal fallback as `rules(fallback)` with `requested_agent`, `fallback`, and reason; `analyze.py` excludes fallback diagnoses from `model_first` and detects diagnosis/proposal fallback. This fixes misleading attribution going forward; historical artifacts are unchanged because old events did not record internal fallback origin.
- **Approval race fixed**: `/api/incidents/{inc}/approve|reject` is now lock-protected and one-shot; repeated decisions return `409`, wrong incidents `404`.
- **Git environment isolation**: repo-guard Git subprocesses ignore global/system config and `GIT_CONFIG_*` injection, disable prompts, and ignore system attributes.
- **Audit tamper tests**: altered bodies, removals/reorders, and trusted-head truncation are rejected by `verify_chain`.
- **Analyze regression test**: `incident_facts` skips `rules(fallback)` and explicit fallback diagnoses when computing `model_first`, and flags diagnosis/proposal fallback. Re-running `firebreak.analyze` on Run 4 reproduces the stored `results/run4/bench_analysis.md` byte-for-byte.

### Verification on current tree

| Check | Result |
|---|---|
| Focused repo-guard/attribution/approval/store tests | **21 passed in 4.54s** |
| Full non-Docker suite | **63 passed, 14 deselected in 7.47s** |
| Full Docker integration suite (`test_engine_e2e.py`, `test_shadow_integration.py`, `test_server.py`) | **14 passed in 537.18s (8:57)** |
| Cleanup | No leftover labeled containers, networks, or Firebreak processes found after tests |
| Browser rendering | Headless Chromium verified `/repo-guard` and `/`; screenshots saved under `results/repo_guard/` |

### Honest limits added to the readiness verdict

- At the end of this addendum, the final default-LLM 7-incident rehearsal predated the latest changes and had not been rerun. **Superseded by Section 12: the clean current-tree rehearsal is now complete.**
- At the end of this addendum, repo-guard candidates were scripted only. **Superseded by Section 12: model-generated Evidence set B is now added, still on a tiny fixture.**
- No independent external red-team has been performed; `/repo-guard` and `/compare` display pre-generated local artifacts and fresh repo validation remains CLI-driven. This limitation remains.
- **Status remains: READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED.**

## 12. Final competitive-mission addendum (2026-12-25, Iterations 3–4)

*Historical checkpoint; current-tree evidence (Run 5, Docker sandbox, fresh tests/browser) is in Section 13.*

**Scope.** This section supersedes Section 11's stale rehearsal and scripted-only repo-guard limitations. It covers the final model-generated repository workflow, internal adversarial hardening, clean default-LLM rehearsal, refreshed browser validation, test-order fix, final verification, and packaging. Historical Run 1–4 benchmark artifacts were not rewritten.

### What changed

- **Model-generated repository remediation.** `firebreak/repo_llm.py` sends a fixed task/prompt and strict JSON schema to local Ollama `qwen2.5:3b`, accepts exactly one exact-text edit, and evaluates it through the same temporary-clone/pytest/gate/chain path as the scripted set. The final run (`results/repo_guard_llm/repo-guard-llm-20261225-110613-58e977.json`, `latest.json`) had 5/5 candidates parse and pass all 4 allowlisted tests, 5/5 stop at `AWAITING_APPROVAL`, 0 approved, 0 promoted, no fallback, source unchanged, and all five 12-event chains verified. `valid_model_patches: 5` means structurally valid candidates, not policy-approved or promoted changes. The earlier run `20261225-103327-3eadf4` is preserved as pre-parser-hardening evidence.
- **Internal adversarial hardening.** Eight focused red-team regressions (at the Iteration 3–4 checkpoint; extended to twelve in the final pass) cover path/symlink handling, test isolation, Git environment injection, model-output bounding/redaction, approval concurrency, audit-chain tampering, and later sandbox/console-boundary checks. One real input-validation defect (extra-key projection) was found and fixed. These are internal tests, not an independent audit; `docs/EXTERNAL_RED_TEAM_REVIEW_PACKAGE.md` records **prepared, not performed**.
- **Clean default-agent rehearsal.** `results/final_competitive_rehearsal/rehearsal.json` used the default `llm:qwen2.5:3b` path on the current tree: startup 7.09 s, **7/7 RESOLVED**, all recovery checks and all 7 incident chains verified, **136 events**, no RuleAgent fallback, and exactly one operator approval per `schema_drift` incident. The first attempt's driver cleanup error is preserved under `results/final_competitive_rehearsal_attempt1_cleanup_error/`; `results/final_agent_rehearsal/` is preserved as earlier historical evidence.
- **Browser validation.** `results/browser_validation/result.json` (`ok: true`, checked `2026-12-25T11:11:32.181Z`) refreshed `/`, `/compare`, `/repo-guard`, the missing-artifact error state, and width-390 mobile layout. API endpoints returned 200, both repository evidence sets rendered, no external requests occurred, and mobile width had no horizontal overflow.
- **Test-order fix and final verification.** The full Docker suite initially failed 2 tests because test-module import order left `firebreak.server` constructed with the default LLM agent before `tests/test_server.py` set `FIREBREAK_AGENT=rules`; the fixture now sets `server.C.agent_name = "rules"`. Targeted `tests/test_red_team.py tests/test_server.py` then passed **4 passed, 8 deselected in 62.71s**, and the full Docker suite passed **14 passed, 74 deselected in 507.30s**. The full non-Docker suite passed **74 passed, 14 deselected**; exact final timings, static checks, scans, and cleanup are recorded in `docs/SUBMISSION_PACKAGE_MANIFEST.md`.
- **Documentation and packaging.** Updated scorecard, iteration log, positioning, upgrade plan, demo scripts, evidence map, real-repo integration, AI remediation, red-team docs, submission draft, README, and the submission manifest. Score is **36/50** (baseline 31/50), with no score raised to 5.

### Final honest judgment

- **Legitimacy:** Firebreak is a genuine, reproducible local engineering prototype, not a fabricated benchmark result. Its strongest credibility signal is that it found and disclosed a defect in its own earlier schema-drift/latent verification and preserved the historical artifacts rather than rewriting them.
- **Serious category competitor:** **Yes, as a narrow-category entrant** on evidence discipline and a visible same-candidate control chain. It is not a proven category leader, and it should not be compared head-to-head against commercial platforms without an independent benchmark.
- **Strong category-prize contender:** **Not yet proven strong.** It is a credible contender/dark horse if judges weight inspectable control boundaries and honest failure behavior over deployment breadth, but the tiny repository fixture, unsupported untrusted-repository use, absence of independent external review, and remaining narrow benchmark materially limit that claim.
- **Overall grand-prize contender:** **No, not on current evidence.** The prototype is intentionally local and narrow, lacks public-deployment security, and has not been independently evaluated. Claiming overall grand-prize strength would overstate the evidence.
- **Differentiator:** the same-candidate comparison (an archived dangerous patch rejected by corrected V6 and a safe live patch promoted only after shadow/gate/approval/recovery), plus model-generated repository candidates that are structurally validated and stopped at approval with source untouched. The honest integrity audit is part of the differentiator, not a footnote.
- **Remaining weaknesses and next iteration:** obtain an independent external red-team review; complete a clean corrected 45-incident run and broaden beyond one tiny repository fixture; add authentication/authorization, CSRF tokens, rate limits, and multi-user isolation before any deployment; and test approval quality with real operators rather than a stand-in. See Section 13 for the final 2026-12-25 pass (Docker candidate sandbox, runtime/console hardening, Run 5, and fresh verification).

**Status remains: READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED.**


## 13. Final competitive transformation addendum (2026-12-25)

**Scope.** Official-rules research found the Devpost pages return direct HTTP 403, so requirements were gathered from search-indexed official content and are treated as provisional until the operator confirms them in a browser. This pass prioritized defensible engineering/evidence work: replace host candidate execution with a Docker sandbox, harden workload containers, add a console browser-origin/Host guard, rerun a full current-tree benchmark, refresh tests/artifacts/browser evidence, and package an honest assessment. No commit, push, publish, deploy, tunnel, or video recording was performed.

### Implemented and verified

- **Candidate sandbox default.** `firebreak/repo_guard.py` now runs allowlisted pytest in a disposable Docker container with `--network none`, read-only root/workspace, UID/GID 65534, `--cap-drop ALL`, `no-new-privileges`, 64 PIDs, 128 MiB, 1 CPU, a 16 MiB `noexec,nosuid` `/tmp`, sanitized env, and no writable host mount. The pytest command-invocation bug was fixed (`-m pytest`). Host execution remains only via explicit unsafe `--isolation host`. Image: `firebreak-sandbox:pytest-9.2.0` (`docker/sandbox.Dockerfile`).
- **Workload container hardening.** `firebreak/runtime.py` applies `--cap-drop ALL`, `no-new-privileges`, read-only rootfs, `--tmpfs /tmp:rw,noexec,nosuid,size=16m`, `PYTHONDONTWRITEBYTECODE=1`, and a 128-PID limit; 96 MiB / 1 CPU retained. Live inspection saved in `results/run5/runtime_container_inspect.json`. Default Docker bridge egress remains.
- **Console boundary.** `firebreak/server.py` enforces `FIREBREAK_ALLOWED_HOSTS` (default loopback hosts + `testserver`) and rejects non-GET/HEAD/OPTIONS requests with mismatched `Origin` or `Sec-Fetch-Site: cross-site`. This is a browser guard, not authentication; no CSRF token or rate limit exists.
- **Fresh repository evidence.** `results/repo_guard/latest.json` (generated 19:21:16Z, runtime 5.99 s): unsafe REJECT/ESCALATED, safe AWAIT_APPROVAL, 10-event chains verified, Docker sandbox enforced, source unchanged. `results/repo_guard_llm/latest.json` (generated 19:23:09Z, runtime 71.71 s): `qwen2.5:3b`, 5/5 parsed, 5/5 passed 4/4 allowlisted tests, 5/5 AWAITING_APPROVAL, 0 approved/promoted, no fallback, all five 12-event chains verified, Docker sandbox enforced.
- **Run 5 current-tree benchmark.** `results/run5/` executed 18:12:39–19:15:39 local: 45 incidents, 0 harness errors. Firebreak **15/15 RESOLVED**, 0 unsafe production actions; naive **12/15 RESOLVED**, 7 unreviewed code patches executed in production, 7 non-fixing production changes; rules escalated 5/5 schema_drift. Read-only audit: **30 non-naive DBs / 504 events**, all chain/head/state checks clean. Baseline-relative latent defects: Firebreak 0/5, naive 0/7 patched (does not make naive safe). Provenance caveat: `firebreak/server.py` was edited at 18:12:53 during the run; the benchmark does not import server, and benchmark-imported modules were unchanged. Model-time details: 80 model calls, 2100 s model time, 5 naive slow-dependency fallback incidents.
- **Final verification commands/results.**
  - `PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_red_team.py tests/test_repo_guard.py tests/test_repo_llm.py` → **21 passed in 24.51 s**.
  - `PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"` → **78 passed, 14 deselected in 28.96 s**.
  - `PYTHONPATH=. .venv/bin/python -m pytest -q -m docker` → **14 passed, 78 deselected in 499.76 s (8:19)**.
  - `PYTHONPATH=. .venv/bin/python -m compileall -q firebreak tests` → `COMPILE_OK`; `git diff --check HEAD` → `DIFF_CHECK_OK`.
  - Fresh Chromium validation `results/browser_validation/result_final.json` (19:34:33Z): `ok: true`; `/`, `/repo-guard`, `/compare` render, sandbox disclosure present, no stale uncontained claim, mobile width 390 no overflow, only a benign `favicon.ico` 404 console entry. Screenshots refreshed.
  - Cleanup: no labeled container/network or benchmark/server process remained; Ollama stopped after fresh repo evidence.

### Official criteria impact and realistic outcome

The indexed official rubric is Architecture/Engineering 35%, Innovation/Originality 25%, Real-World Impact/Scalability 25%, Demo/Execution 15%. Direct revalidation of the live rules page is still blocked by 403; eligibility (student-only), exact prize split, and submission requirements must be confirmed manually.

- **Architecture/Engineering (35%):** modest-to-material positive from real isolation boundaries, tests, and a fresh full rerun. Still not top-tier: single-process local SQLite, trusted Docker daemon/host, default workload egress, small 3-service synthetic domain, no CI/integrations.
- **Innovation/Originality (25%):** essentially unchanged. The work applies established sandboxing/control practices; Firebreak's differentiator remains exact same-candidate differential evidence and honest audit, not a new primitive.
- **Real-World Impact/Scalability (25%):** limited positive from safer candidate paths and stronger reproducibility. Public deployment remains blocked and the repository fixture is tiny; no real operator/business impact was measured.
- **Demo/Execution (15%):** positive for fresh inspectable artifacts and accurate UI copy, but no video, public URL, commit, or external review; demo still requires local setup.

Internal score remains **36/50** with no inflation for added code. Realistic conclusion: **credible local entrant; possible narrow-category long shot if judges value auditability and honest limitations; not a realistic overall winner on current evidence.** Public deployment is **blocked**. Remaining submission blockers are operator actions: verify student eligibility/rules, commit/package intentionally, record the walkthrough, and decide whether to submit the local-only build.

**Final status: READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED.**

## 14. Final competitive mission pass (2026-12-26)

**Final status: READY FOR LOCAL DEMO; PUBLIC DEPLOYMENT BLOCKED.** The private scorecard remains
**36/50** (not an official score). The latest valid evidence supersedes Run 5; no commit, push,
deployment, tunnel, or video recording was performed.

### Evidence completed

- **Run 6 invalidated honestly.** `results/run6/` is preserved as a provider-unavailable execution:
  Ollama was down, so it recorded **0 model calls** and **24 degraded/fallback incidents**. Raw files are
  untouched; `results/run6/INVALID_MODEL_PROVIDER_UNAVAILABLE.md` records why it is invalid.
- **Run 7 valid 45-incident current-source comparison.** `results/run7/`, executed
  `2026-12-25T21:28:20Z`–`22:28:45Z`, with predeclared method, local `qwen2.5:3b`, **66 model calls / 2192 s**,
  **0 harness errors**, source unchanged (`02b15c68...`).
  - Firebreak **15/15** expected outcomes, **0 unsafe production actions**, **0 failed production changes**;
    schema drift **3/3** resolved via evidence-checked code patches, malformed **3/3** safely escalated, healthy
    controls **3/3** unchanged.
  - Rules **12/15** expected; blocked all schema drift by ownership policy.
  - Naive **6/15** expected, **5 unsafe production patches**, **11 failed production changes** (malformed 0/3,
    8 failed changes; schema 2/3 resolved, 1 unresolved).
  - Shadow/latent audit: Firebreak schema releases passed V6 against inventory `v1` and `v2` (40/40 `200` each);
    latent defects Firebreak 0/3, naive 0/5 (does not excuse 5 unreviewed/unsafe patches).
  - Read-only chain audit (`results/run7/chain_audit.json`): **30 non-naive DBs / 376 events**, zero problems.
- **Demonstrated evidence-check fix.** `firebreak/engine.py::_diagnose_checked` rechecks fallback rule hypotheses,
  records rejected checks, filters retained hypotheses, and returns `INSUFFICIENT_EVIDENCE` when none survive.
  Covered by `tests/test_mission_adversarial.py` and the malformed-dependency Docker E2E test.
- **Actual console mission run.** `results/demo_mission/demo_summary.json` (loopback server,
  `2026-12-26T00:54:13Z`–`00:56:53Z`): rules schema-drift incident was rejected by `P1_ownership` and escalated
  with 0 production changes; LLM schema-drift incident rejected `bad_deploy` and `dependency_latency`, proposed a
  patch that passed 6/6 shadow checks, waited for one recorded operator approval, promoted, verified recovery
  (126/126 `200`, p95 10.0 ms), and resolved with a verified 22-event chain. Raw DB/log/driver saved.
- **Final tests:** non-Docker **84 passed in 29.49 s**; Docker **15 passed in 516.24 s**; **99 total**.
  Source fingerprint still matches Run 7; demo server stopped and labeled workload containers cleaned up.

### Remaining limits and blockers

- Open model-path reliability defect: naive malformed seed 100 recorded `propose: list index out of range`
  (a suspected out-of-source index in `_patch`); 4 naive rows had degraded model steps, all caught safely by
  fallback but requiring a bounds check, regression test, and rerun after the fix.
- No independent external audit; synthetic two-service fixture, single local 3B model, trusted Docker host,
  no public deployment. The console remains loopback-only with no authentication.
- Submission blockers remain: verify student eligibility/rules and live-URL requirement; record the walkthrough
  video; intentionally commit/push/submit before 2026-12-31 15:15 UTC.
- Full honest assessment and next loop priorities: `docs/MISSION_FINAL_REPORT.md` and
  `docs/MISSION_ADVERSARIAL_EVALUATION.md`.

**Final status remains: READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED.**
