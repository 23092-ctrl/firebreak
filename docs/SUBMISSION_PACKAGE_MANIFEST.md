# Submission package manifest

> **SIX-TARGET AGENTIC SUITE + LIVE BOUNDED RUN (2026-12-31) — current state (uncommitted working tree).** Public `main` remains at `64c6c1a`, and public `main`/hosted CI/`gh-pages` mirror still reflect the prior **214-test / four-target** state below. The **uncommitted working tree** expands the role-separated agentic suite to **6 pinned defects across 4 OSS repositories** (`itsdangerous`, `more-itertools`, `tomli`, `markupsafe`): **20 recorded role calls** (four targets share `opencode/big-pickle`; `markupsafe_striptags_spacing` and `tomli_hex_escape` use distinct models per role — `google/gemini-3.1-flash-lite` diagnosis, `github-copilot/auto` repair, `opencode/big-pickle` review; `tomli_hex_escape` required 5 calls after one repair edit and one review handoff were rejected and retried), **1,886 full-suite Docker tests** (`297 + 767 + 753 + 17 + 36 + 16`; markupsafe deselects 17 speedup-parametrized variants because the sandbox has no C compiler, pure-Python 36/36 passed), **112 SHA-256 receipts** on `agentic_suite` (11 allowlisted claims: 8 verify, 3 intentionally refuted), every gate `AWAIT_APPROVAL`, `approved=false`, zero source changes. It also adds the opt-in bounded live run (`firebreak/live_run.py`, `firebreak/model_http.py`, `web/live.html`, `docs/LIVE_MODE.md`): quota-exhausted 429s move to the next model, rate limits/503/timeouts get bounded retries with backoff/`Retry-After`, stub runs are always labeled `stub=true`, and `/live` shows archived historical success. The newest real archived run is `results/live_runs/df2c0b485061` (23.27 s, 5 calls, 2 quota fallbacks, 36/36, `AWAITING_APPROVAL`); the Docker image copies its public/case for the historical fallback. Default live tests use process isolation (scrubbed env, rlimits, timeout, disposable clone); optional host Docker mode (`FIREBREAK_LIVE_TEST_ISOLATION=docker`, `firebreak-sandbox:m15-multi`) was verified with a labeled stub run (297/297, `isolation.backend=docker`) and a real run that failed safely on provider 429/503. The parametrized pytest node-ID allowlist accepts dotted IDs, and a deterministic fixture (`scripts/action_fixture.py`) exercises `action.yml` end to end locally and in a new hosted `action-self-test` CI job. The Patch Gate action also emits a **portable Gate Certificate** (`gate_certificate.json`) that an offline verifier recomputes against the artifact digest, patch digests, gate boundary, incident database digest, and event hash chain; tampered copies fail. The `action-self-test` workflow now uses the action's actual artifact output (a prior stale `gate_result.json` path bug was fixed), verifies the certificate, and checks tamper rejection. Current working tree collects **241 tests** = **218 non-Docker** (incl. 3 browser + 19 live-mode + 3 gate-certificate) + **23 Docker**; final local runs on 2026-12-31: non-Docker **218 passed** in 153.83 s, Docker **23 passed** in 597.25 s. Final image `firebreak-judge:final-20261231` = `sha256:e16df927c4e036aacdc38ef9b4ee3b9ca9f49affd491d28a56003deff188758b` (377,772,320 bytes), smoke-tested read-only and live-enabled. The V3 walkthrough (`submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4`, 216.32 s) is recorded from this tree; V2 is preserved. Failed attempts (Gemini timeouts/quota, 64-PID more-itertools, invalid markupsafe node ID, overlong tomli gate source label, live failures) are preserved under `results/`. Public `gh-pages` mirror is stale until the owner commits/pushes and re-exports. No Render deployment, YouTube upload, canonical GitHub Pages, human approval, upstream merge, or independent audit is claimed. Earlier blocks below are historical snapshots.

> **FINAL SPRINT / PUBLICATION (2026-12-30) — current state.** Product/V2 commit `de42dfb`, the final docs/checksum commit, the V2 walkthrough, and refreshed checksums (1,171 entries verified OK, including a fresh-clone check) are pushed to `main`. `main` collects **214 tests** = **191 non-Docker** (including 3 portable Playwright/Chromium browser tests) + **23 Docker**; local split runs passed (191 in 85.08 s, 23 in 558.03 s). Hosted CI on `de42dfb` splits them into 188 non-Docker + 3 browser + 23 Docker jobs; `Publish static judge mirror` and all three `Firebreak checks` jobs succeeded in run `52738713799`. Final changes: selectable four-target `/agentic` UI with per-case evidence and `?target=` deep links; approval-result/test-proof/hash-chain validation; reviewed-patch hash binding and per-file full-suite mutation checks; read-only workspace check on every role attempt; high-severity finding blocks regardless of reviewer label; robust JSON-object extraction; privacy-safe UI/CSP browser tests; fixed `[object HTMLSpanElement]` tag rendering; Docker healthcheck follows `PORT`. Rebuilt `firebreak-judge:m15` = `sha256:103841367a3225dd044fa2263eb1c692ccd0ac6841a669a2839cb70b216fa020` (210,094,585 bytes); read-only/non-root smoke under Host allowlisting and `PORT=18080` passed all pages/claims/suite/trace assertions, `POST` 405, no host-path leaks, `health=healthy`. Genuine V2 walkthrough `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4` (151.72 s, shows `/agentic` selector) is pushed; older 120.16 s fallback preserved for provenance. Static judge mirror on `gh-pages` (9 pages, 12 API + 11 verify + 27 trace JSON + build-info) is publicly usable via https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html; canonical GitHub Pages is still disabled and Render is not deployed. Final docs: `docs/FINAL_COMPETITIVE_ASSESSMENT.md`, `docs/FINAL_RELEASE_VERIFICATION.md`, `docs/FINAL_REPRODUCTION_GUIDE.md`, `docs/FINAL_EVIDENCE_INDEX.md`, `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`, `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`, `submission/DEVPOST_FINAL_SUBMISSION.md`, `submission/FINAL_USER_HANDOFF.md`, `submission/FIREBREAK_VIDEO_{SCRIPT,DESCRIPTION,CHAPTERS}.md`. `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` is regenerated after final docs edits (entry count updated below). Earlier blocks below are historical snapshots.

> **2026-12-30 publication/CI/static-mirror update:** Fixed editable packaging in `pyproject.toml`, marked all Docker-dependent tests explicitly, and added a hosted Docker test job. GitHub Actions now passes both test jobs on GitHub-hosted runners: **177 non-Docker + 23 Docker = 200 tests** (`Firebreak checks`). Added `scripts/export_static_judge.py` and `tests/test_static_judge.py` (3 tests) to export a read-only static judge mirror (9 pages, 12 API JSON files, 11 claim-verification JSON files, 27 trace JSON files) and publish it to `gh-pages` on every `main` push (`Publish static judge mirror` green). Removed the failing `pages.yml` workflow: GitHub Pages must be enabled in repo settings (Deploy from branch `gh-pages` / root) or with a token other than `GITHUB_TOKEN`; **no live public judge URL is served yet**. Large snapshot/candidate checkouts remain excluded publicly; checksums were regenerated after the final edits. The prior 197-test full-run result below is historical; current tree collects **200 tests**.

> **Final 4-target agentic suite update (2026-12-29):** Current working tree expands the **role-separated agentic repair workflow** (`firebreak/agentic_workflow.py`, `scripts/agentic_repair.py`) from 1 defect to a **4-target suite across 3 real OSS repositories** (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`), adds `--out-root` and `full_pids_limit=128` for full-suite thread tests, integrates `results/agentic_repair_suite/` into `/agentic`, `/api/agentic-repair`, `/api/judge`, `/api/workflow`, and `Dockerfile`/`.dockerignore`, adds the **11th allowlisted claim** `agentic_suite` (8 verify, 3 refuted; 72 SHA-256 receipts), and fixes the silent `web/judge.html` bug where `renderRepo()` returned HTML instead of setting `box.innerHTML` and `#agentic-proof` had no renderer wired. All 4 targets completed 3 separate `opencode/big-pickle` invocations (**12 calls total**) with `ACCEPT` reviews, 4/4 `AWAIT_APPROVAL`, **1,834 full-suite Docker tests passing** (`297`, `767`, `753`, `17`), `approved=false`, and zero source-repository changes. Patch SHA-256s: `itsdangerous` `c31b853644c9e6e82512eed6628f868d21b49f38aa22b57337f1134437a0e7af`, `more_itertools_replace_empty` `dc92bc3e55bcd3d699187ccd9fa898189458a287aae4d90ab96b4fee7ae69755`, `more_itertools_falsy_exc` `0c69e8abaa8640b17135dffa49ef69c2304754bdb243467d39a95d43190e8bca`, `tomli_key_recursion` `a9016ddbb3a30ecb1432eecc4a805c95d040046310fdf05d9551b74d1d3126b2`. Roles share one model; model calls were not OS-sandboxed; Gemini helium/flash failures (`results/agentic_repair_gemini_attempt1/`) and the initial 64-PID `more-itertools` thread-limit attempt (`results/agentic_repair_suite_attempt1/`) are preserved. **Final test gate: 197/197 passed in 590.19 s** (182 non-Docker in 68.37 s + 15 Docker-marked); judge + agentic 36/36; all 9 `web/*.html` inline scripts passed `node --check`. `firebreak-judge:m15` rebuilt as `sha256:2aff0c0129ec193a60ea05321e434a4fe4febea4d7cffb8daae7c752660f349d` (210 MB) and read-only/non-root smoked: all 10 pages `200`, 11 claims, canonical + 4/4 suite `VERIFIED`, `agentic_self_approval` `CONTRADICTED`, `POST` `405`, no `/home/` leaks, `health=healthy`. **Public source repository:** https://github.com/23092-ctrl/firebreak (`main`), fresh-clone checksums verified (1,153 files); walkthrough video is in the public repo. **No durable public judge URL, deployment, human approval, upstream merge, or independent external validation exists.** Final reports: [`FINAL_COMPETITIVE_SCORECARD.md`](FINAL_COMPETITIVE_SCORECARD.md), [`FINAL_COMPETITION_READINESS.md`](FINAL_COMPETITION_READINESS.md), [`FINAL_AGENTIC_ARCHITECTURE.md`](FINAL_AGENTIC_ARCHITECTURE.md), [`FINAL_DEPLOYMENT_STATUS.md`](FINAL_DEPLOYMENT_STATUS.md), and [`FINAL_SECURITY_STATUS.md`](FINAL_SECURITY_STATUS.md).

> **Prior grand-prize update (2026-12-29):** Current working tree adds the **evidence router** (`firebreak/router.py`: deterministic `fast_rollback` / `fast_latency` / `council` routing over the digest, `RoutedAgent` with `agent_route` trace events and escalation on failed diagnosis/proposal or evidence feedback; 6 tests), routed benchmark/UI support, and the updated read-only `/traces` explorer over **27 preserved incident traces** (2 same-candidate comparison + 15 Run 8 Firebreak + 5 Council + 5 routed; **48 recorded `qwen2.5:3b` calls**; **27/27 hash chains re-verified**). Routed seed-300 arm: **5/5 expected outcomes, 0 unsafe, 6 model calls vs Council's 14** (257.0 vs 473.4 LLM seconds; 945 vs 2271 output tokens; `bad_deploy` via `fast_rollback`, `slow_dependency` via `fast_latency`, `schema_drift` routed to Council but slower at 159.4 s vs 120.7 s). Preserved earlier Council (7 tests, 5/5 outcomes, 14 calls), interactive `/playground`, GitHub Action wrapper (2 local host-isolation tests; not run on hosted runners), judge hero/factline routing updates, deployment configs (`render.yaml`, `fly.toml`, `docs/DEPLOY_PUBLIC_JUDGE.md`), and preview assets. **Latest test gate: 162 non-Docker passed / 15 deselected in 58.18 s; 15 Docker-marked passed / 162 deselected in 537.97 s — 177/177 total.** Judge + router tests: **22 passed in 2.61 s** (judge 16, router 6). **New primary walkthrough:** `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` (120.16 s, H.264 1440×900, AAC mono, 28 embedded English subtitles) with updated poster, `.srt`, script, technical brief, and Devpost draft; includes Council and routed traces. `firebreak-judge:m15` rebuilt as `sha256:08897df9d5b0b49d160d7dd3abaaed0895073c2429009f35667873d3fe8d62d5` and read-only smoke tested: `/api/traces` 27 traces / 27 verified chains / 48 calls / 5 Council + 5 routed; routed route, `POST` 405, `/healthz` 200, healthy. A temporary localhost.run HTTPS tunnel was verified earlier on 2026-12-29 but expired; **no durable public URL, commit, push, deployment, human approval, or external validation exists**. `web/` has 10 files. See [`docs/GRAND_PRIZE_READINESS.md`](GRAND_PRIZE_READINESS.md), [`docs/JUDGE_GUIDE.md`](JUDGE_GUIDE.md), [`docs/MISSION15_FINAL_REPORT.md`](MISSION15_FINAL_REPORT.md), [`docs/MISSION15_JUDGE_EXPERIENCE.md`](MISSION15_JUDGE_EXPERIENCE.md), [`docs/MISSION15_REPRODUCIBILITY_GUIDE.md`](MISSION15_REPRODUCIBILITY_GUIDE.md), and [`docs/MISSION15_COMPETITION_READINESS.md`](MISSION15_COMPETITION_READINESS.md). Historical Mission 11–14 inventory tables/notes below are preserved for traceability.

- **Package date:** 2026-12-26 (agentic follow-up: 2026-12-29; publication/CI/static-mirror/V2 update: 2026-12-30; six-target expansion: 2026-12-31)
- **Repository:** https://github.com/23092-ctrl/firebreak (public, branch `main`); local working copy `/home/cheikh/projects/firebreak`
- **Source identity:** public `main` at https://github.com/23092-ctrl/firebreak (product/V2 commit `de42dfb` plus final docs/checksum commit); commits include selector/hardening, portable browser tests, V2 walkthrough, CI browser job, static judge export, and docs/checksum refresh. Large vendored `results/**/snapshots/` and `results/**/candidates/` checkouts are excluded from the public repo and checksums. Fresh clone verifies `sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt`; V2 walkthrough is public in the repo. GitHub Actions runs non-Docker, browser, and Docker jobs and publishes the static mirror to `gh-pages`; the mirror is publicly usable via htmlpreview, while canonical Pages enablement and Render deployment are pending.
- **Status:** **SIX-TARGET AGENTIC EXPANSION IN UNCOMMITTED WORKING TREE; PUBLIC `main` AT `de42dfb` + DOCS COMMIT; PUBLIC STATIC MIRROR LIVE VIA HTMLPREVIEW (PRIOR FOUR-TARGET STATE); COMMIT/PUSH + MIRROR RE-EXPORT / RENDER RUNTIME / YOUTUBE / CANONICAL PAGES / DEVPOST PENDING USER**
- **Final narrative report:** `docs/MISSION11_FINAL_REPORT.md` (Mission 11); `docs/MISSION10_PATCH_GATE_REPORT.md` (Mission 10); `docs/PATCH_GATE.md` (product/integration guide); `docs/MISSION9_FINAL_REPORT.md` (Mission 9 history); `docs/REAL_WORLD_VALIDATION_REPORT.md` (validation history); prior mission report: `docs/MISSION_FINAL_REPORT.md`; prior transformation report: `docs/ZYRELYX_COMPETITIVE_TRANSFORMATION_REPORT.md`
- **Intended use:** local/trusted single-user demonstration and operator packaging. Not a production or public-deployment package.

## 1. Deliverable inventory

| Area | Count / contents | Notes |
|---|---|---|
| Core Python | `firebreak/*.py` — 29 files | Control plane, agents, policy/shadow, sandboxed repo guard, repo LLM path, multi-file Patch Gate, restricted GitHub integration, runtime, server, benchmark, analysis |
| Tests | `tests/*.py` — 27 files, **241 tests collected in current working tree** | **218 non-Docker (incl. 3 browser + 19 live-mode + 3 gate-certificate) + 23 Docker**; final local runs on 2026-12-31: non-Docker **218 passed** in 153.83 s; Docker **23 passed** in 597.25 s. Public `main` (`64c6c1a`) remains at **214 tests** (191 + 23), hosted CI green in run `52738713799`; `5bee2e8`: 200 tests. Historical baselines below are preserved |
| Web UI | `web/` — 11 files (`index.html`, `judge.html`, `workflow.html`, `mission15.html`, `agentic.html`, `playground.html`, `ai-repair.html`, `compare.html`, `traces.html`, `repo.html`, `app.js`) | 3 Playwright/Chromium browser tests passed in working tree (desktop/mobile routes, six-target `/agentic` switching, playground/traces); 9 inline scripts pass `node --check` |
| Docs | `docs/*.md` — **74 files** plus root `README.md`, `THIRD_PARTY.md`, checksum list, and `deployment/` guides | Includes final assessment, release verification, reproduction guide, evidence index, security status, Render guide, and earlier mission history |
| External test kit | `scripts/external_smoke.sh`, `scripts/mission9_adversarial.py`, `scripts/mission9_oss_probe.py`, `scripts/real_oss_patch_gate.py`, `scripts/mission11_*.py` + external/Mission 9/Patch Gate guides | Self-tested; independent external execution still pending |
| Docker | `docker/sandbox.Dockerfile`, workload images source | Sandbox image `firebreak-sandbox:pytest-9.2.0`; build with `docker build -f docker/sandbox.Dockerfile -t firebreak-sandbox:pytest-9.2.0 .` |
| Run 8 evidence | `results/run8/` — 9 top-level entries, ~1.2 MiB | **Pre-Mission-9 source** 45-row benchmark, analysis, latent log, chain audit, 30 incident DBs, manifest, predeclared method; preserved unchanged |
| Run 7 evidence | `results/run7/` — 9 top-level entries, ~1.2 MiB | Prior valid 45-row benchmark, preserved unchanged; exposed `_patch` malformed-error bug fixed before Run 8 |
| Run 6 evidence | `results/run6/` | Preserved **invalid** provider-outage run (0 model calls, 24 fallback incidents); documented and not used for comparison |
| Prior Run 5 evidence | `results/run5/` — 40 files, ~1.5 MiB | Preserved prior benchmark, analysis, latent audit, logs, 30 incident DBs, container inspection, chain audit, code diff, provenance |
| Mission demo evidence | `results/demo_mission/` | Real console summary, incident DB, server/driver logs, test logs, script (7 files) |
| Run 1–4 evidence | `results/run1/`–`results/run4/` | Preserved historical evidence; not rewritten in this pass. Pre-existing working-tree modifications in Run 3 predate this pass and must be reviewed before staging. |
| Comparison/rehearsal evidence | `results/compare/`, `results/final_competitive_rehearsal/`, earlier rehearsal/attempt archives | Prior verified evidence, preserved; not altered by this pass |
| Fresh repository evidence | `results/repo_guard/`, `results/repo_guard_llm/`, `results/real_oss_patch_gate/`, `results/mission11_ai_oss/`, logs and timestamped artifacts | Regenerated under Docker-default candidate sandbox; Mission 10 real OSS run uses upstream `pypa/packaging` fix `f91ea793` as a human-authored candidate; Mission 11 records three failed real-model attempts plus adversarial/approval evidence |
| Browser evidence | `results/browser_validation/result_final.json` + refreshed screenshots | Prior 2026-12-25 UI validation; older `result.json` retained as pre-change history; not rerun in the docs-only mission pass |
| Checksums | `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` | SHA-256 for package files excluding the checksum file itself and large snapshot/candidate checkouts; regenerated after final working-tree edits and verified with `sha256sum -c` |

## 2. Headline evidence

| Evidence | Result | Limits to state with it |
|---|---|---|
| **Run 8 valid benchmark** (`results/run8/bench_analysis.md`, `bench.jsonl`, `manifest.json`) | 2026-12-26T01:48:32Z–02:42:43Z, 45 incidents, 5 scenarios × 3 arms × seeds 100–102, **0 harness errors**, 64 model calls / 1871 s, 6 degraded steps (all naive), source unchanged (`58e3ad43...`). Firebreak **15/15** expected outcomes, **0 unsafe production actions**, **0 failed production changes**; rules 12/15; naive **6/15**, **6 unsafe patches**, **6 failed production changes**. | Synthetic two-service fixture, one local 3B model, tiny sample; not a competitor benchmark; automatic benchmark approver. |
| **Run 8 chain/latent audit** (`results/run8/chain_audit.json`, `bench_latent.*`) | 30 non-naive DBs / **374 events**, zero chain/head/state problems; latent defects Firebreak 0/3, naive 0/6 (does not excuse 6 unsafe patches). | Local SQLite; latent metric is baseline-relative. |
| Mission 9 adversarial harness | `scripts/mission9_adversarial.py` → `results/mission9_adversarial/latest.json` | **12/12 self-run scenario groups passed**; artifact SHA-256 `0e4a096be6e9c6ac4c947d267a2ca2000925be6174ae44e6a9eeb9232ad23542` | Self-run regression, **not independent validation** |
| **Mission 10 multi-file Patch Gate** (`firebreak/patch_gate.py`, `tests/test_patch_gate.py`, `scripts/real_oss_patch_gate.py`) | Real `pypa/packaging` two-file fix `f91ea793` at exact parent+test oracle: complete diff reaches **AWAIT_APPROVAL** 2/2 tests pass; one-file partial diff **REJECT** 1/2; Docker isolation; source unchanged; both 10-event chains verify. Artifact SHA-256 `fcc16d2a8834799bcf906058b62be4fc14534fda467b7611504fdcf589a77b78` | **Human-authored upstream fix**, not model output; one controlled repo/regression; oracle tests overlaid by harness; no independent validation |
| **Mission 11 AI-generated real OSS remediation** (`scripts/mission11_ai_oss.py`, `firebreak/patch_gate.py`, `tests/test_mission11_approval.py`) | Real `pypa/packaging` parent `dec6213e` + regression-test oracle `70dd0a1c`: baseline 5/7; three recorded `qwen2.5:3b` attempts all generated the same incorrect two-file patch (`patch_hash 863a5302b90b9bfa`) and were **REJECT/ESCALATED** at 5/7 tests; no AI repair passed. Adversarial real-gate probes rejected unauthorized/file/test/path/credential/subprocess/narrow/incomplete/symlink cases; approval binding/rejection/promotion tested with preserved human fix and stand-in operator. Summary SHA-256 `9b22c0a21374341fe9a75aa24f7e8340b6d4ecf7cb13be694986793944082e5a` | **Failed AI remediation**; platform proof partial. Allowed-file semantic minimality not enforced (one unrelated 20-line probe reached AWAIT_APPROVAL); no independent reviewer or live GitHub/deployment |
| Mission 9 OSS capability probe | `scripts/mission9_oss_probe.py` → `results/mission9_oss_probe/latest.json` | Read-only probe of `pypa/packaging` at `51b50e70...`; current candidate handling is single-file/fixture-only, so real multi-file OSS remediation was **not** performed | No OSS remediation result fabricated; Priority C incomplete |
| Mission 9 GitHub webhook hardening | `firebreak/github_integration.py`, `tests/test_github_integration.py` | Signed `check_run` exact-body HMAC-SHA256, SQLite delivery replay rejection, commit binding, `check-event` CLI; 9 fake-API tests passed | **No live GitHub webhook/token/repository**; approvals/draft PR remain fake-API-tested only |
| Mission 9 console hardening | `firebreak/server.py`, `tests/test_red_team.py` | Optional bearer token, rate limiting, body cap, non-loopback bind guard; 14 red-team tests passed | Local hardening, not production auth; UI does not send token; no independent audit |
| **Restricted GitHub integration** (`firebreak/github_integration.py`, `tests/test_github_integration.py`) | Read-only prepare, exact approval binding, draft-PR-only publication, rollback on definite 4xx, token/URL/redirect protections; **9 mock-API tests passed** including Mission 9 webhook/replay/commit binding. | **No live GitHub test:** no authorized token/disposable repo; structural/compile checks only, `tests_executed: false`. |
| **Focused security fixes** (`docs/SECURITY_ASSESSMENT.md`) | Bounded `_patch` source targeting; Git subprocess secret-env scrubbing; GitHub-token redaction; HTTPS/no-redirect model endpoint checks; locked console reset. | Internal assessment, not independent audit; authn/authz, rate limits, multi-user isolation, egress control remain blockers. |
| **Run 7 valid benchmark** (`results/run7/bench_analysis.md`, `bench.jsonl`, `manifest.json`) | 45 incidents, 5 scenarios × 3 arms × seeds 100–102, **0 harness errors**, 66 model calls / 2192 s, source unchanged. Firebreak **15/15** expected outcomes, **0 unsafe production actions**, **0 failed production changes**; rules 12/15; naive **6/15**, **5 unsafe patches**, **11 failed production changes**. | Prior source baseline; preserved as history. The malformed `_patch` `IndexError` it exposed was fixed and remeasured in Run 8. |
| **Run 7 chain/latent audit** (`results/run7/chain_audit.json`, `bench_latent.*`) | 30 non-naive DBs / **376 events**, zero chain/head/state problems; Firebreak schema patches pass V6 on inventory `v1` and `v2` (40/40 `200` each); latent defects Firebreak 0/3, naive 0/5 (does not excuse 5 unsafe patches). | Local SQLite; latent metric is baseline-relative. |
| **Actual console mission demo** (`results/demo_mission/demo_summary.json`, `incidents.db`, `server.log`) | 2026-12-26T00:54:13–00:56:53Z: rules schema incident rejected by `P1_ownership`, 0 prod changes, `ESCALATED` (10-event chain); LLM schema incident rejected bad_deploy/latency, 6/6 shadow PASS, one recorded approval, recovery 126/126 `200` p95 10.0 ms, `RESOLVED`, 22-event chain verified. | Local loopback; scripted driver and stand-in operator approval; not independently evaluated. |
| **Run 6 provider outage (invalid)** (`results/run6/INVALID_MODEL_PROVIDER_UNAVAILABLE.md`) | Preserved raw: **0 model calls**, 0 model time, 24 degraded/fallback incidents. | **Do not use for live-model comparison**; valid replacement is Run 7. |
| Prior Run 5 (`results/run5/bench_analysis.md`, `bench.jsonl`) | 45 incidents, 3 faults × 3 arms × seeds 100–104, **0 harness errors**. Firebreak **15/15 RESOLVED**, **0 unsafe production actions**. Naive **12/15 RESOLVED** with **7 unreviewed code patches in production** (5 bad_deploy + 2 schema_drift); naive schema_drift 2/5 resolved, 7 non-fixing production changes. Rules: 5/5 bad_deploy, 5/5 slow_dependency, 0/5 schema_drift (5 escalated). | Synthetic two-service environment, one local `qwen2.5:3b`, small sample; not a competitor benchmark. `server.py` was edited at 18:12:53 during the 18:12:39–19:15:39 run, but is not imported by the benchmark; benchmark-imported modules were unchanged. |
| Run 5 chain audit (`results/run5/chain_audit.json`) | 30 non-naive DBs, 504 events, all chain/head/state/`chain_ok` checks match; zero problems | SQLite files local; tamper-evident only relative to a trusted head |
| Run 5 latent audit (`results/run5/bench_latent.jsonl`) | Firebreak 0/5 patched resolutions; naive 0/7, baseline-relative | Does not imply naive safety: seven were unreviewed production patches; bad_deploy fixture breaks v2 by design |
| Run 5 container inspection (`results/run5/runtime_container_inspect.json`) | Live containers: read-only rootfs, cap-drop ALL, no-new-privileges, 128 PIDs, 96 MiB, 1 CPU, noexec/nosuid 16 MiB `/tmp`, `fb-bench-prod` network | Default Docker bridge egress remains; Docker daemon/host trusted |
| Scripted repo guard (`results/repo_guard/latest.json`, generated 19:21:16Z, 5.99 s) | Baseline 3 passed/1 failed; `unsafe-discount` REJECT/ESCALATED (3/4 tests); `safe-discount` AWAIT_APPROVAL (4/4 tests, 0 approvals); Docker sandbox enforced; two 10-event chains verified; source unchanged | Scripted oracle candidates, not model output; tiny one-line fixture; trusted local repo/Docker daemon |
| Model repo path (`results/repo_guard_llm/latest.json`, generated 19:23:09Z, 71.71 s) | `qwen2.5:3b`, prompt `pricing-repair-json-v2`, 5/5 parsed, 5/5 passed 4/4 allowlisted tests, 5/5 AWAITING_APPROVAL, 0 approved/promoted, 0 failed, no fallback, Docker sandbox enforced, five 12-event chains verified, source unchanged | Tiny fixture; `valid_model_patches` is structural; no policy approval/promotion; non-commercial Qwen license |
| Browser check (`results/browser_validation/result_final.json`, 19:34:33Z) | `ok: true`; `/`, `/repo-guard`, `/compare` render; sandbox disclosure present; no stale “without container or network isolation” text; desktop/mobile 390 no overflow; only benign favicon 404 console entry | Local headless Chromium check, not human usability testing |
| Same-candidate comparison (`results/compare/latest.json`, generated 08:56:00Z, 170.2 s) | Archived Run 4 candidate `d37bf8795e8b`: naive current 25/25 200 but old dep 0/25 200 (25×409); Firebreak rejects/ESCALATED, 0 prod changes. Live candidate `1910450d34c0`: Firebreak RESOLVED after disclosed stand-in approval, 19-event chain | Archived case is not live inference; comparison itself predates the final Docker sandbox pass |
| Clean rehearsal (`results/final_competitive_rehearsal/rehearsal.json`) | 7/7 RESOLVED on default Ollama path, 136 chain-verified events, no fallback, 2 schema cases required one disclosed operator approval each | Pre-final-run rehearsal; shared host timing caveat |
| Historical Run 4 | Raw Firebreak 15/15; naive 13/15 with 8 unreviewed patches; yet all schema patches returned 409 on old inventory v1 | Superseded interpretation in `docs/BENCHMARK_INTEGRITY_AUDIT.md`; never cite “0 unsafe/0 latent” unqualified |

## 3. Final verification results (Mission 11, 2026-12-26; Mission 10 history)

| Check | Result |
|---|---|
| Post-Mission-11 full suite (`PYTHONPATH=. .venv/bin/python -m pytest -q`) | **130 passed in 547.08 s (0:09:07)**, 115 unmarked + 15 Docker, no skips; log `results/mission11_ai_oss/full_pytest.log` |
| Post-Mission-10 full suite (history) | **126 passed in 613.53 s (0:10:13)**, 111 unmarked + 15 Docker, no skips; log `results/real_oss_patch_gate/mission10_pytest.log` |
| Mission 11 AI real-OSS attempts (`scripts/mission11_ai_oss.py`) | **0/3 passed**: each REJECT/ESCALATED at 5/7 tests, same patch hash `863a5302b90b9bfa`; raw responses and gate artifacts preserved per attempt |
| Mission 11 adversarial real-gate (`scripts/mission11_adversarial.py`) | 9 main candidates + symlink probe rejected; allowed-file unrelated comment probe reached **AWAIT_APPROVAL** with 7/7 tests (limitation) |
| Mission 11 approval demo (`scripts/mission11_approval_demo.py`) | Missing/tampered approval and invalid operator blocked; rejection recorded; fresh-clone promotion succeeded; source unchanged; promoted tests 7/7. **Human-authored Mission 10 fix, stand-in operator, not AI** |
| `tests/test_github_integration.py` | **9 passed** (includes signed check-event, replay, commit mismatch, CLI) |
| `tests/test_red_team.py` | **14 passed** (includes token auth, rate limit, body cap, bind guard) |
| Mission 9 adversarial harness (`scripts/mission9_adversarial.py`) | **12/12 self-run scenario groups passed**; artifact SHA-256 `0e4a096be6e9c6ac4c947d267a2ca2000925be6174ae44e6a9eeb9232ad23542` |
| Mission 10 real OSS Patch Gate (`scripts/real_oss_patch_gate.py`) | **complete 2-file upstream fix: AWAIT_APPROVAL, 2/2 tests**; **partial 1-file fix: REJECT, 1/2 tests**; Docker isolation, source unchanged, 2 chains verified; artifact SHA-256 `fcc16d2a8834799bcf906058b62be4fc14534fda467b7611504fdcf589a77b78` |
| Mission 9 OSS probe (`scripts/mission9_oss_probe.py`) | Read-only probe only; 81 Python files/35 test files at `pypa/packaging` HEAD `51b50e70...`; schema is single-file, no remediation run |
| Mission 10 scope | Multi-file unified diffs for existing `.py` files; human-authored upstream candidate on real OSS; no AI-generated real-OSS trial yet |
| Collected tests | 27 files, **241 tests in current working tree** (218 non-Docker incl. 3 browser + 19 live-mode + 3 gate-certificate + 23 Docker); public `main` (`64c6c1a`) remains at 214 tests (191 + 23), hosted CI splits it into 188 + 3 + 23; previous public `5bee2e8`: 200 tests (177 + 23) |
| Current source digest | Mission 9 recorded bench-style `293bf14e...` / compact `d91e3544...`; Mission 10 changed source and was **not** benchmarked; Run 8 remains pre-Mission-9 evidence |
| Prior `scripts/external_smoke.sh full` | Self-run on pre-Mission-9 tree: 115 passed in 622.16 s; not rerun after Mission 9 |
| Run 8 status | **Pre-Mission-9 source** benchmark: 45/45 rows, 0 harness errors; chain audit 30 non-naive DBs / 374 events, zero problems; source fingerprint `58e3ad43...` matches manifest, `source_unchanged_during_run: true`; does **not** measure Mission 9 source |
| External validation | No independent external tester executed the guide; **no live GitHub webhook/publication was tested** |
| Run 7 status | Preserved prior valid source evidence; not merged with Run 8 |
| Run 6 status | Preserved invalid provider-outage execution; `results/run6/INVALID_MODEL_PROVIDER_UNAVAILABLE.md`; never cite as model-performance evidence |
| Cleanup | Benchmark/demo containers cleaned by harness; no Firebreak branded containers left by prior pass |

## 4. Critical artifact SHA-256 (this pass)

| File | SHA-256 |
|---|---|
| `results/run5/bench.jsonl` | `7ae16d925955a1aab0f61768e1828963c48c3906dbb2aa3b262f4a4efc2d7b5c` |
| `results/run5/bench_analysis.md` | `ea668f6bddd0f5bc5c265cf33847c67ac80d2a274bac09da1430afe19ac30e3a` |
| `results/run5/bench_latent.jsonl` | `7946fa0cd633c14c0dee27e6852966f1161e89e4982640abef9893ea1c1f94aa` |
| `results/run5/chain_audit.json` | `319f9135f60c60cdbef5fd24b364a6dd4170ef96f87b6c9a3e466f28b3ca0c19` |
| `results/run5/runtime_container_inspect.json` | `74e05f2038c956ba3b6dfc20b56f3e8ece0192dc38412fd033f49e51579ccc29` |
| `results/run5/CODE_DIFF.patch` | `577a4f2da28333759de59ed7b832640d44743cd496d130f92738dc7e6faec483` |
| `results/repo_guard/latest.json` | `1dea7a70706810c50652defd7be3526ccc610bab0788bb76fc8f46a07a2c3e55` |
| `results/repo_guard_llm/latest.json` | `e1ec30de866c81a7ebdd02acfe4f9cc7df517c5d729d8c0a339c8fee261db483` |
| `results/browser_validation/result_final.json` | `fa0a92fa37c6888e73b12517d8d0035d40df8a0ed3f553c5107fdd737032625a` |
| `results/compare/latest.json` | `365c04923919a697e8f15388888c04647cf834c4514e2e5c04236a320c57bea2` |
| `results/final_competitive_rehearsal/rehearsal.json` | `388341aa4a4951532d32d15c991e918534b2ea5d9a3eabef5fe7534a55ce40b9` |

### Latest validation artifacts

| File | SHA-256 |
|---|---|
| `results/run8/bench.jsonl` | `9e70a218b44483cbd37397a9b6b7d9271786f6bd600c670e9e31006cdc1d7679` |
| `results/run8/bench_analysis.md` | `9de8b44911cf78682ee4a0a7ccc4773c47dabea28689263716aedc4571240765` |
| `results/run8/chain_audit.json` | `26fd339576d25aff761d3773c6dc77b8f83a374d22339dec51498d16d23dac88` |
| `results/run8/manifest.json` | `08d498a802f34e2073d8b087509863045fad99aa7e44aa10fd06266da7b15547` |
| `results/run8/bench_latent.jsonl` | `03c444b7f9d2ade54423f8bb04583486cd77653a22c4389c76dd58b57ba48a23` |

### Prior mission artifacts

| File | SHA-256 |
|---|---|
| `results/run7/bench.jsonl` | `e349937287b248bdd3abd169ad2671539de408b70358eb1687b8ebefffbe56bd` |
| `results/run7/bench_analysis.md` | `9a52acf5361a8f73fd487f3a7637557deab15bdbd86f1c39522b5fc5238f7f18` |
| `results/run7/chain_audit.json` | `2e3afda6c6492dcf77d566d27dfcfc36b437bd66a84bb0c442c82f3c04643654` |
| `results/run7/manifest.json` | `0880e3116132a5de69d44dd708ebfa146f9ca32539bc69776a3ded414f12678f` |
| `results/run7/bench_latent.jsonl` | `f4cc4693e77a60f9920236db888fd9afa1ee38ebd3a2a9ef04800874deee5ec4` |
| `results/demo_mission/demo_summary.json` | `f2508a6d2fb0d083c8154b603d870397a156df219a00590308b937ec59fc1163` |
| `results/demo_mission/incidents.db` | `58c7e706eb1d0aa89da0301635cbd8e1588a2700de4c91f241333f266c92f18f` |
| `results/demo_mission/driver.log` | `2a3b9406f555444713705fb738572557624ef2bec2660d9cddf04bf5edec775d` |
| `results/demo_mission/run_demo.py` | `9c574d65ac690554b3b11f979b483ac58ea4d1cbdbbef91826f381487a82672a` |
| `results/demo_mission/pytest_nondocker.log` | `fd23bf66f0d5efb430b85784e653228678140fe3b078de172018c83bbe4b6169` |
| `results/demo_mission/pytest_docker.log` | `b31b2a9e4885731eef282c1300128c54e944aed1fd4a077aaff5ac2ba7c0fabf` |
| `results/run6/bench.jsonl` | `00612dc50092cdb894d4ec65b5fe743cd41bd28793d44fd21a6849892a110103` |
| `results/run6/INVALID_MODEL_PROVIDER_UNAVAILABLE.md` | `5c00c889743a6874d23c64dab96cef9d5b36f5f8c0b18c305a13564c1465a3a8` |

### Mission 9 artifacts

| File | SHA-256 |
|---|---|
| `results/mission9_adversarial/latest.json` | `0e4a096be6e9c6ac4c947d267a2ca2000925be6174ae44e6a9eeb9232ad23542` |
| `results/mission9_oss_probe/latest.json` | `c01e2142cccbc107af63d0e0a2cac2410fd67e30db4d50199224e96125dbfbe8` |

### Mission 10 artifacts

| File | SHA-256 |
|---|---|
| `results/real_oss_patch_gate/latest.json` | `fcc16d2a8834799bcf906058b62be4fc14534fda467b7611504fdcf589a77b78` |
| `results/real_oss_patch_gate/mission10_pytest.log` | `a46cf3eed20d2dbfac46a42b23d41d98b76cd73d7891c1556569de2d86be1006` |
| `firebreak/patch_gate.py` (now Mission 11 approval-enabled) | `a1b6dac3afc7f26dbb9c4efac1fac6aa5bef03e3944528bb1fb2f19ecb00be5f` |
| `scripts/real_oss_patch_gate.py` | `21f3972fc498c35115174f50f7ed5f2ada9bdeafe9d8161572dc231c05633a55` |
| `tests/test_patch_gate.py` | `e667a7f77b2b9c5ee2c62b26dd22aa38cd79d3e72e4014e1b2e542b393b72343` |

### Mission 11 artifacts

| File | SHA-256 |
|---|---|
| `results/mission11_ai_oss/summary.json` | `9b22c0a21374341fe9a75aa24f7e8340b6d4ecf7cb13be694986793944082e5a` |
| `results/mission11_ai_oss/target.json` | `d90d6053fb69b99a12f5fd6d02a875e532abb981805b5fd76254fb96730554e2` |
| `results/mission11_ai_oss/adversarial/summary.json` | `c09cb501a1315254f331c901d773e25f80406c5f8aa7aaa1d84de22aa2d47bc9` |
| `results/mission11_ai_oss/adversarial_semantic/summary.json` | `bd6a90437add19ab03af7370c8829c63666873d1585a92b3ca26b28a5a27ae21` |
| `results/mission11_ai_oss/approval_demo/approval_demo.json` | `63b4f6eaf2ff1949ca18564f7786290166a60ae786283e928fb5196e06936176` |
| `results/mission11_ai_oss/full_pytest.log` | `dd34bc7aef1de368c09454a0138cd6e1ad42d16621a0aeb8e6eb5638aaddb536` |
| `firebreak/patch_gate.py` | `a1b6dac3afc7f26dbb9c4efac1fac6aa5bef03e3944528bb1fb2f19ecb00be5f` |
| `tests/test_mission11_approval.py` | `f97324882722171a2ece634b8ed4a78ca0971bdf75afe9a0ca2cb19580071dce` |
| `scripts/mission11_common.py` | `11d32f175799d72f41f2095f4dfd9b7f0991128ef43707c2d525b2d33f9cd732` |
| `scripts/mission11_ai_oss.py` | `20088134894f6fe01037a2e8b2814305097bf04038d87b72509dd84362dd2c4f` |
| `scripts/mission11_adversarial.py` | `ed247c85605de03d5ed653172c0b7bac969d42bdc5740562999bf13500c86975` |
| `scripts/mission11_approval_demo.py` | `dd4e84580702c35f7c61fa9450e5a7b66bda055462c15afa167d406ee10f62f6` |

### Mission 15 artifacts

| Area | Key files |
|---|---|
| Repair evidence | `results/mission15/manifest.json`, `summary.json`, per-target `attempt-*/{generated.patch,attempt_result.json,gate_result.json}`, `more_itertools_pids_check.json`, `more_itertools_full_suite_pids256.json` |
| Clean-room & audit | `results/mission15/cleanroom_result.json`, `cleanroom.stdout.log`, `integrity_audit.json`, `scripts/mission15_cleanroom.py` |
| Judge & verifier | `firebreak/evidence.py` (`mission15_summary`, `mission15_multi_repo`), `firebreak/judge.py` (`/mission15`, `/api/mission15`), `web/mission15.html` |
| Docs | `docs/MISSION15_{BASELINE,REPAIR_BENCHMARK,REPAIR_RESULTS,REPAIR_ENGINE_REVIEW,REPRODUCIBILITY_GUIDE,ADVERSARIAL_SECURITY_REPORT,JUDGE_EXPERIENCE,COMPETITION_READINESS,FINAL_REPORT}.md` |
| Tests | `tests/test_mission15_adversarial.py` (11 adversarial tests), updated `tests/test_judge.py` |
| Walkthrough | `submission/MISSION15_WALKTHROUGH.mp4`, `submission/MISSION15_WALKTHROUGH_SCRIPT.md` |

### Agentic repair artifacts

| Area | Key files |
|---|---|
| Workflow code | `firebreak/agentic_workflow.py`, `scripts/agentic_repair.py` |
| Completed evidence | `results/agentic_repair/latest.json`, `run/state.json`, `run/baseline.json`, `run/handoffs/`, `run/patches/`, `run/tests/`, `run/gate/gate_result.json`, `run/snapshots/`, `runner/trace.jsonl`, `runner/state.json`, `runner/calls/` |
| Failed prior attempt | `results/agentic_repair_gemini_attempt1/` (preserved timeout/quota failure; not used for claims) |
| Judge & verifier | `firebreak/evidence.py` (`agentic_repair_summary`, `agentic_repair`, `agentic_self_approval`), `firebreak/judge.py` (`/agentic`, `/api/agentic-repair`), `web/agentic.html` |
| Tests | `tests/test_agentic_workflow.py` (19 tests), updated `tests/test_judge.py` (16 tests) |
| Reports | `docs/FINAL_AGENTIC_ARCHITECTURE.md`, `docs/FINAL_COMPETITIVE_SCORECARD.md`, `docs/FINAL_COMPETITION_READINESS.md`, `docs/FINAL_DEPLOYMENT_STATUS.md`, `docs/FINAL_SECURITY_STATUS.md` |

The package-wide checksum file is generated after all document edits; it covers repository files excluding `.git`, `.venv`, `.pytest_cache`, `__pycache__`, `runtime/`, and the checksum file itself. Large vendored agent snapshot/candidate checkouts under `results/**/snapshots/` and `results/**/candidates/` are excluded locally and from the public repository. Verify with `sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt`.

## 5. Security and deployment boundary

- **Local only:** default bind loopback (`127.0.0.1`); no user authentication/authorization, session model, TLS, or multi-user isolation. Mission 9 adds an optional shared bearer token (`FIREBREAK_CONSOLE_TOKEN`), API rate limiting, body-size cap, and non-loopback bind guard (`FIREBREAK_ALLOW_NONLOOPBACK=1` plus token); these are local hardening only, and the shipped UI does not attach a bearer token.
- `FIREBREAK_ALLOWED_HOSTS` + Origin/Sec-Fetch-Site middleware rejects unlisted Host and cross-site browser mutations; not authentication.
- Mission 9 signed GitHub check events verify exact-body HMAC-SHA256 with `FIREBREAK_GITHUB_WEBHOOK_SECRET`, reject replayed delivery IDs via SQLite, bind to exact head SHA, and prepare proposals without publication; fake-API-tested only, no live webhook/repository test.
- Candidate repo tests: default disposable Docker sandbox (`network none`, read-only root/workspace, non-root, caps dropped, no-new-privileges, limits); explicit `--isolation host` is unsafe and should not be used with untrusted code.
- Workload containers: hardened flags, but default Docker bridge egress remains; Docker daemon/host trusted; generated code still executes in shadow.
- Default local model `qwen2.5:3b` is non-commercial (Qwen Research License). Replace with a license-compatible model before commercial use.
- **Do not expose publicly or tunnel the console/API.** Public deployment is blocked pending production authentication/authorization, TLS, multi-tenant isolation, egress controls, broader live validation, and an external security review.

## 6. Remaining submission blockers

1. Verify student eligibility, team rules, and official terms directly (official Devpost fetch returned HTTP 403 here).
2. Confirm whether a durable live judge URL is mandatory; obtain hosting credentials/authorization if so.
3. Confirm whether a separate video-platform host is required; the walkthrough video is public in the GitHub repo.
4. Public repo is published at https://github.com/23092-ctrl/firebreak (fresh-clone checksums verified); GitHub Actions test/export jobs are green, and `gh-pages` holds the static judge mirror; live URL awaits Pages enablement.
5. Submit on Devpost before the deadline.

## 7. Reproduction

```bash
# Build sandbox image
docker build -f docker/sandbox.Dockerfile -t firebreak-sandbox:pytest-9.2.0 .

# Repository evidence
.venv/bin/python -m firebreak.repo_guard --demo
.venv/bin/python -m firebreak.repo_llm --attempts 5   # requires local Ollama qwen2.5:3b

# Run 7 reproduction into a FRESH directory (requires local Ollama qwen2.5:3b; do not overwrite results/run7)
mkdir -p results/repro
PYTHONPATH=. .venv/bin/python -m firebreak.bench --arms rules,firebreak,naive \
  --scenarios bad_deploy,schema_drift,slow_dependency,malformed_dependency,healthy_control \
  --seeds 3 --seed0 100 --out results/repro/bench.jsonl
PYTHONPATH=. .venv/bin/python -m firebreak.analyze results/repro/bench.jsonl > results/repro/bench_analysis.md
PYTHONPATH=. .venv/bin/python -m firebreak.latent results/repro/bench.jsonl > results/repro/bench_latent.log

# Preserved Run 7 analysis is read-only reproducible from its raw rows:
# PYTHONPATH=. .venv/bin/python -m firebreak.analyze results/run7/bench.jsonl

# Full tests
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker

# Static checks
PYTHONPATH=. .venv/bin/python -m compileall -q firebreak tests
git diff --check HEAD
sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt
```
