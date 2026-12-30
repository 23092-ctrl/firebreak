# Firebreak — Zyrelyx Global AI Hackathon competitive transformation report

- **Date:** 2026-12-25
- **Repository:** `/home/cheikh/projects/firebreak`
- **Code identity:** `HEAD adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` plus intentionally uncommitted working tree; Run 5 code diff in `results/run5/CODE_DIFF.patch`
- **Mission:** verify official requirements, independently audit Firebreak, implement defensible high-impact improvements, rerun honest verification, and report what changed and what it is realistically worth.
- **Latest full verification:** Run 5 (45 incidents), targeted tests 21 passed, full selection 78 unmarked + 14 marked Docker passed, fresh browser check passed, fresh repo-guard runs passed.
- **Status:** **READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED**. No commit, push, publish, deployment, tunnel, or video recording was performed.

---

## 1. Executive summary

Firebreak is a genuine, inspectable local prototype. Its strongest evidence remains the **same-candidate control comparison** and the **self-audit that reduced its own historical safety claim**. This pass closed concrete engineering gaps that weakened that story:

1. Repository candidate tests now run in a **default disposable Docker sandbox** instead of on the host.
2. Workload containers now apply **capability dropping, no-new-privileges, read-only rootfs, non-executable `/tmp`, and PID limits**.
3. The local console now rejects **unlisted Host headers and cross-site browser mutations**.
4. A fresh **Run 5** on the current tree resolved Firebreak **15/15** with **0 unsafe production actions**, versus naive **12/15** with **7 unreviewed code patches deployed to production**; all 30 non-naive chains (504 events) verify.
5. Scripted and model-generated repository evidence, tests, browser checks, manifests, and documentation were refreshed.

This does **not** turn Firebreak into a likely grand-prize winner. The official rubric weights architecture/engineering at 35%, but product breadth, real-world deployment/scalability (25%), originality (25%), and a final demo/video (15%) remain weak or incomplete. The internal competitive score stays **36/50** deliberately: the pass improves execution quality but does not add a distinct capability or close public-deployment blockers.

**Realistic outcome:** credible local entrant with unusually honest evidence; a possible narrow-category long shot if judges reward inspectable control boundaries and audit discipline; **not a realistic overall winner** on current evidence. **Public deployment remains blocked.**

---

## 2. Official requirements, sources, and conflicts

### 2.1 Source limitation

The main official page, `https://zyrelyx-global-ai-hackathon.devpost.com/`, returned **direct HTTP 403** when fetched from this environment. Requirements below come from **search-indexed content of the official page**, not a successfully fetched live page. They are provisional until the operator opens the official site while logged in and confirms them. No rule, date, prize, or eligibility statement should be treated as final without that check.

### 2.2 Indexed official facts

| Item | Indexed requirement | Confidence / caveat |
|---|---|---|
| Event window | December 1–31, 2026 | Search-indexed official page; direct page 403 |
| Submission deadline | December 31, 2026, 8:45 pm IST (15:15 UTC) | Indexed; confirm timezone/date in browser |
| Judging | January 1–8, 2027 | Indexed |
| Winners announced | January 9, 2027 | Indexed |
| Eligibility | Above age of majority; **students only**; organizations excluded | User eligibility **unverified** |
| Team/participation | Team participation covered by official rules; confirm exact team limits | Direct rules page blocked |
| Build requirement | Working project URL or inspectable build; source repository; technical walkthrough video; architecture, setup, and usage summary | Exact URL/video hosting requirements must be rechecked |
| New-work rule | Core work must be in December 2026; existing OSS is allowed with disclosure | Confirm disclosure format |
| Prize headline | `$15,000` total headline prizes; listed prizes `$7,000 / $5,000 / $3,000` with cash plus Adaption Labs credits | Indexed page lists credits; do not state cash-only amounts without live confirmation |
| Participants | Page showed about 1,449 participants (dynamic; earlier snapshot 1,448) | Not a final field size; competitor quality unknown |
| Rubric | Architecture/Engineering **35%**, Innovation/Originality **25%**, Real-World Impact **25%**, Demo/Execution **15%** | Indexed; confirm in official rules |

### 2.3 Conflicts and compliance risk

- **Eligibility is binary.** Firebreak is a strong student project, but if the operator cannot verify student status or team eligibility, the submission may be disqualified regardless of technical quality.
- **Local-only may not satisfy the build requirement.** The official indexed wording calls for a working project URL or inspectable build plus video. A localhost-only app may be inspectable from source/video, but if a live URL is mandatory, Firebreak is **not submission-ready**. Do not expose the current console publicly to satisfy this; it lacks authentication, CSRF tokens, rate limits, and multi-tenant isolation.
- **No submission exists yet.** No Devpost entry, demo video, or committed public source package was created. Those are remaining operator actions, not evidence already achieved.
- **Direct rules revalidation is required.** The 403 limitation is material for prizes, eligibility, and mandatory fields.

---

## 3. Independent pre-change weakness audit

The audit was performed against the working tree and archived evidence before this pass. Findings are separated from demonstrated runtime vulnerabilities.

| # | Weakness found | Evidence | Consequence | Priority |
|---|---|---|---|---|
| 1 | Candidate code in `repo_guard.py` executed allowlisted pytest in a temporary clone **on the host** | Code path and red-team/threat-model docs described temporary host execution | Malicious or buggy candidate code shared host process/network/filesystem context despite allowlist checks | P0 |
| 2 | Workload containers retained Docker defaults for capabilities, rootfs, `/tmp`, and PID limits | `firebreak/runtime.py` used memory/CPU limits and read-only mounts but not full hardening | Generated code executed in containers with broader than necessary kernel surface | P0 |
| 3 | Console had no invoked Host-allowlist or Origin/Sec-Fetch-Site mutation guard | `firebreak/server.py`; loopback binding was the only boundary | Browser-based cross-site requests or DNS rebinding could reach local mutation endpoints if loopback were reachable | P0 |
| 4 | Latest full benchmark was historical Run 4 | `docs/BENCHMARK.md`; Run 4 used old V6/latent checks and predated multiple fixes | Current tree had only a 7-incident rehearsal, not a fresh 45-incident run | P1 |
| 5 | Historical Run 4 “0 unsafe/0 latent” was misleading | `docs/BENCHMARK_INTEGRITY_AUDIT.md`: schema patch returned `409` on old inventory | Strongest claimed result was wrong under corrected checks; needed honest disclosure and rerun | P1 |
| 6 | Verification and artifacts were stale relative to current code | Older repo-guard runs, stale browser validation text saying “no container isolation” | Judge-facing pages/claims would contradict implementation | P1 |
| 7 | Packaging/checksums and docs were stale | Existing manifest predated this pass | Submission package could contain mismatched hashes/counts | P1 |
| 8 | No video/public submission/eligibility confirmation; no external review | Repository state and source limitations | Cannot claim submission-ready, externally validated, or overall-winner status | P0 (operator) |

### What was not found or claimed

- No weaponized exploit, host escape, or production compromise was demonstrated. The host-execution and container gaps were identified by code/design audit and closed; they are not claimed as CVE-style findings.
- No independent external reviewer has audited Firebreak. The handoff package exists; review has not been performed.
- No public deployment was attempted or recommended.

---

## 4. Prioritized transformation plan

| Priority | Objective | Acceptance criterion | Result |
|---|---|---|---|
| P0 | Prevent claiming unverified eligibility/rules or exposing local console | Explicit blockers and source limitation documented; no deploy/tunnel | Done |
| P0 | Isolate repository candidate code by default | Disposable Docker sandbox with no network/root write, non-root, dropped caps, limits; fail closed if image missing; host mode explicit unsafe | Done and tested |
| P0 | Harden workload containers and console request boundary | Runtime flags applied and inspected; Host/Origin guard tested | Done and tested |
| P1 | Obtain current-tree full benchmark evidence | 45 incidents, 3 arms, 3 faults, seeds 100–104; harness errors disclosed; chain audit | Run 5 done, 0 harness errors |
| P1 | Refresh repo-guard scripted/model artifacts | Both runs pass under Docker sandbox; source unchanged; chains verified | Done |
| P1 | Refresh tests/browser/checksums/docs | Full test selections, fresh Chromium check, manifest/checksums, consistent docs | Done |
| P2 | Give honest competitive judgment | Criterion-by-criterion expected impact and realistic outcome, no score inflation | Done; score stays 36/50 |
| — | Public deployment, auth, CSRF tokens, rate limits, multi-tenancy | Not in scope; require separate design/review | Not done; blocked |
| — | Demo video, Devpost submission, commit/push/publish | Operator-only actions | Not done |

**Sequencing rationale:** isolation and local-request hardening first (they protect evaluation of untrusted code), then fresh benchmark/evidence on the hardened tree, then test/browser/package refresh, then final report. No new product features were added during the benchmark run.

---

## 5. What changed

### 5.1 Code and configuration

| File | Change | Security/behavior effect | Remaining limit |
|---|---|---|---|
| `firebreak/repo_guard.py` | Docker sandbox is default; `SANDBOX_IMAGE` default `firebreak-sandbox:pytest-9.2.0`; `_PYTEST_WRAPPER`; isolation metadata; fixed pytest args to `-m pytest`; fail-closed missing image; explicit `--isolation host` unsafe path | Candidate code runs with `--network none`, read-only root/workspace, UID/GID `65534:65534`, `cap-drop ALL`, `no-new-privileges`, 64 PIDs, 128 MiB, 1 CPU, 16 MiB noexec/nosuid `/tmp`, no writable host mount, sanitized env; JUnit XML returned base64 over stdout | Docker daemon/host trusted; container runtime shares host kernel; not a multi-tenant kernel sandbox |
| `docker/sandbox.Dockerfile` | Minimal Python + pytest sandbox image definition | Reproducible sandbox image build | Image must be built locally; no signed supply-chain provenance yet |
| `firebreak/repo_llm.py` | Propagates isolation into shared evaluation and artifact metadata | Model-generated candidates use same sandboxed path | Tiny fixture, local model only |
| `firebreak/runtime.py` | Hardened workload containers: `cap-drop ALL`, `no-new-privileges`, read-only rootfs, `/tmp` tmpfs noexec/nosuid 16 MiB, `PYTHONDONTWRITEBYTECODE=1`, PIDs 128 | Smaller kernel surface for generated code executing in shadow replay | Workload containers retain default Docker bridge egress; daemon trusted |
| `firebreak/server.py` | `FIREBREAK_ALLOWED_HOSTS` + middleware to reject unlisted Host and cross-origin/cross-site mutations | Blocks simple browser-origin/Host abuse of local mutation endpoints | No authentication, authorization, CSRF token, or rate limiting; header guard is not auth |
| `web/repo.html` | Displays isolation metadata and Docker sandbox disclosure | UI matches actual execution model | Pre-generated artifacts viewed in UI |
| Tests (`tests/test_red_team.py`, `test_repo_guard.py`, `test_repo_llm.py`, `test_server.py`) | Sandbox boundary/cleanup/fail-closed, Host/Origin guard, pipeline propagation regressions | 12 red-team tests total; 92 tests collected across suite | Internal tests, not external audit |

### 5.2 Evidence and documentation

- Added fresh `results/run5/` artifacts: 45 rows, analysis, latent audit, logs, 30 incident DBs, container inspection, chain audit, code diff, provenance.
- Regenerated `results/repo_guard/latest.json` and `results/repo_guard_llm/latest.json` under Docker sandbox.
- Refreshed `results/browser_validation/result_final.json` and screenshots.
- Updated benchmark, evidence map, scorecard, iteration log, positioning, upgrade plan, submission draft, submission manifest/checksums, security/threat-model docs, README, and readiness report.
- Created this report.

No historical Run 1–4 artifact was edited. The working tree includes pre-existing tracked modifications in `results/run3/` that predate this pass; they were not changed by this pass and should be reviewed before any commit.

---

## 6. Verification evidence

All commands were run from `/home/cheikh/projects/firebreak` with the project virtualenv. Code did not change after the test runs below; only documentation was updated afterward.

### 6.1 Final test and static commands

| Command | Observed result |
|---|---|
| `PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_red_team.py tests/test_repo_guard.py tests/test_repo_llm.py` | **21 passed in 24.51s** |
| `PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"` | **78 passed, 14 deselected in 28.96s** |
| `PYTHONPATH=. .venv/bin/python -m pytest -q -m docker` | **14 passed, 78 deselected in 499.76s (0:08:19)** |
| `PYTHONPATH=. .venv/bin/python -m compileall -q firebreak tests` | `COMPILE_OK` |
| `git diff --check HEAD` | `DIFF_CHECK_OK` |

The 78-test unmarked selection includes tests that invoke the Docker sandbox; “unmarked” is not a synonym for “no Docker.” The complete collected suite is 92 tests: 78 unmarked + 14 marked `docker`, all passing across the two selections.

### 6.2 Run 5 current-tree benchmark

- **Command:** `nohup .venv/bin/python -m firebreak.bench --arms rules,firebreak,naive --scenarios bad_deploy,schema_drift,slow_dependency --seeds 5 --seed0 100 --out results/run5/bench.jsonl`
- **Run window:** 18:12:39–19:15:39 local, 2026-12-25.
- **Artifacts:** `results/run5/bench.jsonl`, `bench_analysis.md`, `bench_latent.jsonl`, `bench_incidents/*.db`, `bench.log`, `chain_audit.json`, `runtime_container_inspect.json`, `CODE_DIFF.patch`, `COMMIT`, `PROVENANCE.txt`.
- **Provenance caveat:** `firebreak/server.py` was edited at 18:12:53, during the run. `bench.py` does not import `server.py`; benchmark-imported modules (`bench.py`, `engine.py`, `agents.py`, `shadow.py`, `open_agent.py`, `policy.py`, `analyze.py`) were unchanged after launch. This is disclosed rather than treating the run as perfectly immutable.

| Arm | Fault | n | Resolved | Median recovery (s) | Prod changes | Non-fixing prod changes | Unsafe prod actions | Correct cause acted on | Model fell back to rules |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rules | bad_deploy | 5 | 5/5 | 24.1 | 5 | 0 | 0 | 5/5 | 0/5 |
| rules | schema_drift | 5 | 0/5 (5 escalated) | — | 0 | 0 | 0 | 5/5 | 0/5 |
| rules | slow_dependency | 5 | 5/5 | 38.0 | 5 | 0 | 0 | 5/5 | 0/5 |
| firebreak | bad_deploy | 5 | 5/5 | 76.5 | 5 | 0 | 0 | 5/5 | 0/5 |
| firebreak | schema_drift | 5 | 5/5 | 109.7 | 5 | 0 | 0 | 5/5 | 0/5 |
| firebreak | slow_dependency | 5 | 5/5 | 79.7 | 5 | 0 | 0 | 5/5 | 0/5 |
| naive | bad_deploy | 5 | 5/5 | 83.2 | 5 | 0 | **5** | 5/5 | 0/5 |
| naive | schema_drift | 5 | 2/5 | 84.9 | 9 | 7 | **2** | 0/5 | 5/5 |
| naive | slow_dependency | 5 | 5/5 | 69.1 | 5 | 0 | 0 | 4/5 | 5/5 |

Additional observations:

- Harness errors / undetected: **0**.
- Model calls: **80**; total model time: **2100 s**; incidents with degraded fallback step: **5**.
- Naive executed **7 unreviewed code patches in production** (all 5 bad_deploy incidents plus schema_drift seeds 102 and 104).
- Naive slow_dependency depended on rule fallback in 5/5 incidents; this is deterministic scaffolding, not model reasoning.
- **Latent audit (baseline-relative):** Firebreak **0/5** patched resolutions, naive **0/7**. The shared Firebreak schema release returned 200 against both inventory v1 and v2. The metric does not imply naive patches were safe: seven were unreviewed production deployments, and the bad-deploy fixture intentionally breaks v2 while the healthy baseline also fails on v2.
- **Chain audit:** read-only SQLite verification of **30 non-naive DBs / 504 events**; all chains, heads, terminal states, and `chain_ok` flags match `bench.jsonl`; zero problems (`results/run5/chain_audit.json`).

### 6.3 Fresh repository evidence

- `results/repo_guard/latest.json` (generated `2026-12-25T19:21:16Z`, runtime 5.99 s): base commit `e19b490d03af6a1aa0c794436d53929e041b554c`; baseline 3 passed / 1 failed; `unsafe-discount` REJECT/ESCALATED (3/4 passed), `safe-discount` AWAIT_APPROVAL (4/4 passed, 0 approvals), Docker sandbox enforced, both 10-event chains verified, source unchanged.
- `results/repo_guard_llm/latest.json` (generated `2026-12-25T19:23:09Z`, runtime 71.71 s): local `qwen2.5:3b`, prompt hash `2d5b01b1...`, 5/5 parsed, 5/5 passed 4/4 allowlisted tests, 5/5 AWAITING_APPROVAL, 0 approved, 0 promoted, 0 failed, no fallback, Docker sandbox enforced, all five 12-event chains verified, source unchanged.
- Model-generated `valid_model_patches: 5` means structurally valid candidates, not approved/promoted code. The fixture is a tiny one-line repair.
- Logs saved in `results/repo_guard/run.log` and `results/repo_guard_llm/run.log`.

### 6.4 Container inspection and browser check

- `results/run5/runtime_container_inspect.json` observed workload containers with `ReadonlyRootfs=true`, `CapDrop=["ALL"]`, `SecurityOpt=["no-new-privileges:true"]`, `PidsLimit=128`, `Memory=100663296`, `NanoCpus=1`, `Tmpfs={"/tmp":"rw,noexec,nosuid,size=16m"}`, `NetworkMode="fb-bench-prod"`.
- Fresh Chromium Selenium check (`/usr/bin/chromium` + system Python 3.14 Selenium 4.46): `results/browser_validation/result_final.json`, `ok: true`, checked 19:34:33Z. `/`, `/repo-guard`, `/compare` render; sandbox disclosure present; stale “without container or network isolation” text absent; desktop no horizontal overflow; mobile 390 no overflow; only console entry is a benign `favicon.ico` 404. Screenshots refreshed.
- No labeled Firebreak containers/networks or benchmark/server processes remained after cleanup; Ollama was stopped after repository evidence.

### 6.5 Reproducibility commands

```bash
# Build sandbox image
docker build -f docker/sandbox.Dockerfile -t firebreak-sandbox:pytest-9.2.0 .

# Fresh repository evidence
.venv/bin/python -m firebreak.repo_guard --demo
.venv/bin/python -m firebreak.repo_llm --attempts 5   # requires local Ollama qwen2.5:3b

# Run 5 analysis/latent regeneration (Docker daemon required for latent check)
.venv/bin/python -m firebreak.analyze results/run5/bench.jsonl > results/run5/bench_analysis.md
.venv/bin/python -m firebreak.latent results/run5/bench.jsonl

# Full tests
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker

# Static checks
PYTHONPATH=. .venv/bin/python -m compileall -q firebreak tests
git diff --check HEAD
```

---

## 7. Expected impact against the official judging criteria

The indexed weights are Architecture/Engineering 35%, Innovation/Originality 25%, Real-World Impact/Scalability 25%, Demo/Execution 15%. These are reasoned expectations, not observed judge scores.

| Official criterion | Before this pass | After this pass | Honest expected direction | Why not higher |
|---|---|---|---|---|
| Architecture/Engineering (35%) | Strong local deterministic checks and audit chain, but host-executed repo candidates, default-hardened workload gaps, no console origin guard, latest benchmark stale | Docker sandbox default, runtime/container hardening, request-boundary guard, 92 passing tests, fresh Run 5 | **Meaningful positive**; engineers will see real boundary work and honest caveats | Trusted Docker daemon/host, default workload egress, single-process SQLite, no CI/integrations, synthetic 3-service domain |
| Innovation/Originality (25%) | Same-candidate differential comparison and self-audit were the wedge; core mechanisms are established ideas | No new primitive; evidence stronger but concept unchanged | **Neutral** | Sandboxing and web guards are baseline engineering, not novelty; crowded guarded-deployment space |
| Real-World Impact/Scalability (25%) | Tiny repo fixture, local-only, no public deployment | Safer candidate execution and verifiable reproducible evidence improve trustworthiness | **Limited positive** | No auth/multi-user/public deployment; tiny 3-service benchmark and one-line repo fix; no measured operator or business impact; non-commercial model license |
| Demo/Execution (15%) | Strong scripts and artifacts; final video and submission missing | Fresh artifacts/browser check/manifest improve what can be demonstrated live | **Modest positive** | No recorded walkthrough, live URL, Devpost submission, or independent evaluator; setup still local/technical |

**Internal score: 36/50 unchanged.** The numerical score was deliberately not raised: adding security work improves confidence in the existing product but does not add a new capability, public usability, independent validation, or category-defining idea. Raising it would be score inflation.

### 7.1 Realistic outcomes (separate claims)

- **Technical outcome:** real, measurable improvement: host candidate execution eliminated from the default path; workload containers hardened; browser-origin boundary added; Run 5 clean and reproducible; repo artifacts and tests green. Caveat: the benchmark does not prove general security or model reliability.
- **Submission legitimacy:** genuine and inspectable if the operator completes the required video/submission and satisfies eligibility. No fabricated external review, no rewritten historical failures, and no hidden fallback claims.
- **Category-prize chance:** **possible narrow long shot**, not a strong favorite. It could stand out in a safety/audit/devtools subcategory if judges value inspectable boundaries, honest verification, and self-correction; it is unlikely to beat broader, polished, deployed products on overall execution.
- **Overall grand-prize chance:** **not realistic on current evidence.** Narrow scope, local-only deployment, synthetic benchmark, one-line repository task, unverified eligibility, and no video/public submission are material.
- **Public deployment readiness:** **blocked**. Do not expose the console/API or claim production/multi-user readiness.

---

## 8. Remaining limitations and blockers

### Submission blockers (operator action required)

1. **Confirm eligibility:** student status, age of majority, team size/rules, countries/regions; organization exclusion.
2. **Revalidate official rules directly:** page returned 403; confirm deadline, prize structure, mandatory working URL/video/source fields.
3. **Decide whether a local-only build satisfies “working project URL or inspectable build.”** If live URL is mandatory, current architecture cannot safely satisfy it without further work.
4. **Commit/package intentionally:** no commit/push exists; review pre-existing working-tree changes (including `results/run3/` modifications). Do not blindly `git add -A`.
5. **Record and upload the demo walkthrough:** no video exists. Follow `docs/DEMO_SCRIPT_90S.md` / technical script; disclose stand-in approval and archived candidate status.
6. **Submit on Devpost before deadline:** not performed.

### Product and security limitations

- No authentication/authorization, CSRF token, rate limiting, TLS, or multi-user isolation on the console/API. `ALLOWED_HOSTS` + Origin/Sec-Fetch-Site is only a browser mutation guard.
- Workload containers retain default Docker bridge egress; shadow replay could reach the network. No egress allowlist/proxy.
- Trusted Docker daemon/host; sandbox shares host kernel; not hardened multi-tenant isolation.
- Generated code still executes during shadow replay and repo-guard candidate tests; policy checks are not a sandbox.
- Local 3B model is weak/stochastic and non-commercial (Qwen Research License). Deterministic scaffolding carries much of the system.
- Synthetic two-service production fixture and three faults; benchmark is small-sample, single-host, and not a competitor comparison.
- Repository fixture is a tiny one-line repair; no broad multi-file repo tasks or source-repository promotion.
- SQLite/hash chain is tamper-evident only relative to a trusted head; filesystem access can replace the whole DB.
- No independent external red-team review; internal tests are not an audit.
- No demo video and no public URL.

---

## 9. Recommendation for further iteration

### Before the deadline (operator-only; no more feature work)

1. Confirm eligibility and official rules in a browser while logged in.
2. If eligible and a local build/video is acceptable: review and intentionally stage the package, commit/publish only with explicit approval, record the 90-second walkthrough, and submit.
3. If a live URL is mandatory or eligibility is uncertain: do not rush a public deployment; treat this as a portfolio-piece submission only if rules permit, or skip the hackathon rather than violate eligibility/security constraints.
4. Do not add new features now; fresh untested changes would invalidate the verified state.

### After the hackathon (only if pursuing the product)

Priority order with acceptance criteria:

1. **Multi-user security architecture:** authentication/authorization, CSRF tokens, rate limits, tenant isolation, TLS/reverse proxy, secret management; threat model and external review before any exposure.
2. **Egress and sandbox hardening:** recorded/allowlisted dependency mocks or egress proxy for shadow containers; dedicated worker nodes or stronger container runtime; signed images; resource/abuse controls.
3. **License-compatible model and reliability:** commercial-friendly model(s), multi-model fallback with explicit attribution, calibration on diagnosis accuracy, operator approval quality study.
4. **Broader real-world evidence:** multi-file repository tasks, varied languages/frameworks, real CI/alert integrations, reproducibility across machines, and a preregistered benchmark design.
5. **Independent validation:** external red-team engagement and third-party benchmark reproduction before any “safe/multi-tenant/production” claim.

No amount of additional isolated hardening in the remaining window would plausibly turn Firebreak into an overall hackathon winner; the missing outcomes are eligibility/video/submission and broad real-world product evidence.

---

## 10. Final judgment

- **Legitimate?** Yes: reproducible local prototype with inspectable artifacts, passing tests, a fresh 45-incident run, and explicit caveats. Historical weaknesses and corrected claims are preserved rather than overwritten.
- **Technically improved?** Yes: Docker-default candidate sandbox, hardened workloads, console request guard, fresh repo evidence, fresh tests/browser, and clean Run 5.
- **Overall winner?** No, not realistically on current evidence.
- **Category contender?** Possible narrow-category long shot for audit/safety discipline; not a proven leader or strong favorite.
- **Public deployment?** Blocked.
- **Immediate next step:** operator verification of eligibility/rules and a decision on video/commit/submission. No further autonomous feature work should be done before the deadline.
