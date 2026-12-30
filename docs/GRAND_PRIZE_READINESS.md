# Grand-Prize Readiness — Judge Experience & Honest Blockers

**Date:** 2026-12-30

**Repository:** https://github.com/23092-ctrl/firebreak (public, branch `main` at product/V2 commit `de42dfb` + docs commit; hosted CI on `de42dfb`; static mirror refreshed on `gh-pages` and usable via htmlpreview)

**Verdict:** **ROUTED AGENT + COUNCIL + TRACE EXPLORER + 4-TARGET AGENTIC SELECTOR + V2 WALKTHROUGH + READ-ONLY CONTAINER + PUBLIC STATIC MIRROR READY; RENDER RUNTIME, YOUTUBE UPLOAD, CANONICAL PAGES, AND EXTERNAL VALIDATION PENDING**

> **Final sprint + publication update (2026-12-30):** `/agentic` exposes selectable buttons and deep links for all four OSS repair cases with per-case diagnosis, accepted review, patch diff/SHA-256, gate checks, tests, three role calls, and runner trace. Hardening adds approval-proof validation, reviewed-patch hash binding, full-suite mutation detection, workspace read-only checks on every attempt, blocking on any high-severity finding, robust JSON extraction, privacy-safe browser-tested UI, fixed `[object HTMLSpanElement]` tag rendering, and a Docker healthcheck that follows `PORT`. Product/V2 commit `de42dfb` is pushed to `main`; `main` has **214 tests** (191 non-Docker incl. 3 browser tests + 23 Docker), all passing locally in split runs; hosted CI splits 188 non-Docker + 3 browser + 23 Docker jobs. Rebuilt judge image `firebreak-judge:m15` = `sha256:103841367a3225dd044fa2263eb1c692ccd0ac6841a669a2839cb70b216fa020` (210,094,585 bytes), smoke-tested read-only with Host allowlisting and `PORT=18080`. Genuine V2 walkthrough `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4` (151.72 s, shows `/agentic`) is pushed; static mirror on `gh-pages` is publicly usable via htmlpreview; canonical Pages and Render runtime remain pending user actions. See `docs/FINAL_RELEASE_VERIFICATION.md`, `docs/FINAL_COMPETITIVE_ASSESSMENT.md`, `docs/FINAL_EVIDENCE_INDEX.md`, `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`, and `submission/FINAL_USER_HANDOFF.md`.

---

## 1. What the grand-prize follow-up added

| Surface | What it does | Evidence |
|---|---|---|
| Council | `firebreak/council.py`: role-separated `triage`, `remediation`, and `reviewer` prompts on the **same** local `qwen2.5:3b` model; default 2 bounded review rounds (1–3), blocking high-severity revision feedback, non-blocking `UNAVAILABLE` reviewer degradation, exhaustion escalation, deterministic gates unchanged | `firebreak/council.py`, `firebreak/open_agent.py`, `firebreak/agents.py`, `tests/test_council.py` (7 tests) |
| Routed agent | `firebreak/router.py`: `choose_route(digest)` reads only the deterministic digest; `fast_rollback` when the checkout deploy release matches the dominant error cluster with a prior release; `fast_latency` when the dependency probe exceeds the checkout timeout while healthy and no contract key is missing; otherwise `council`. `RoutedAgent` emits `agent_route` trace events with reason/evidence, delegates unambiguous cases to `RuleAgent`, ambiguous cases to `CouncilAgent`, and escalates on failed diagnosis/proposal or evidence feedback | `firebreak/router.py`, `tests/test_router.py` (6 tests), routed artifacts in `results/routed/` |
| `/traces` | Read-only explorer over **27 preserved incident traces** (2 same-candidate comparison + 15 Run 8 Firebreak + 5 real Council + 5 routed runs) with **48 recorded `qwen2.5:3b` calls**. Shows model answers, agent roles, route decisions and evidence, reviewer verdicts, evidence digest, diagnosis, proposal, six shadow checks, policy decision, approval, recovery, and a server-recomputed SHA-256 chain checked against each trace's trusted head. Default trace is the preserved Run 4 candidate where `V6_backward_compatible` fails and the gate records `REJECT` / `ESCALATED` | `web/traces.html`, `firebreak/evidence.py` (`trace_index`, `agent_trace`), `firebreak/judge.py` (`/traces`, `/api/traces`, `/api/trace/{id}`), `tests/test_judge.py` |
| CI action wrapper | Root `action.yml` + `scripts/action_gate.py` run the deterministic multi-file Patch Gate in GitHub Actions (Docker isolation default, failing on `REJECT`, step summary, outputs); a minimal local non-Docker check workflow is in `.github/workflows/firebreak-checks.yml`. It never approves, promotes, or merges. Its tests pass in the GitHub-hosted non-Docker job; the wrapper itself is not invoked as an action in hosted CI | `action.yml`, `scripts/action_gate.py`, `.github/workflows/firebreak-checks.yml`, `tests/test_action_gate.py` |
| `/playground` | Three interactive, GET-only/read-only proofs: (1) exact same candidate vs naive deploy on the Run 4 archived patch — live traffic 25/25 green, older dependency 25/25 HTTP 409; Firebreak shadow catches V6 and blocks production; (2) real Mission 15 `itsdangerous_year_overflow` patch with live WebCrypto SHA-256, one-byte tamper, forbidden-pattern checks mirroring `firebreak/policy.py`, auto-approve denial, and backend receipt verification; (3) five-event audit chain where flipping `approved: false → true` breaks hashes downstream | `web/playground.html`, `firebreak/judge.py` |
| Judge entry framing | Top nav and hero CTA on `/` send judges straight to `/playground` and `/traces`; hero copy and pipeline now explain evidence routing; factline reports 4 OSS repos / 7 pinned defects, 1,834 full-suite agentic Docker tests, 6 vs 14 routed calls, and 27 traces / 48 calls; corrected the `"4-repo benchmark"` label to `Mission 15 proof` | `web/judge.html`, `web/workflow.html`, `web/mission15.html` |
| Public-hosting configs | Render Blueprint and Fly config for the read-only judge container, plus step-by-step deploy/verify guide. A temporary localhost.run tunnel was reachable on 2026-12-29 and later expired; no durable URL has been deployed | `render.yaml`, `fly.toml`, `docs/DEPLOY_PUBLIC_JUDGE.md` |
| Demo package | Genuine 151.72 s V2 walkthrough (1440×900 H.264, AAC mono, 34 embedded English subtitle cues, synthetic `BrianNeural` narration over real browser capture including the `/agentic` four-target selector), poster, subtitle file, technical brief, and final Devpost copy; earlier 120.16 s fallback preserved for provenance | `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4`, `..._POSTER.png`, `...srt`, `FIREBREAK_VIDEO_SCRIPT.md`, `FIREBREAK_VIDEO_DESCRIPTION.md`, `FIREBREAK_VIDEO_CHAPTERS.md`, `FIREBREAK_TECHNICAL_BRIEF.md`, `DEVPOST_FINAL_SUBMISSION.md`, plus preserved fallback files |
| Favicon handling | `/favicon.ico` returns `204`, removing the last benign console 404 on all judge pages | `firebreak/judge.py`, `tests/test_judge.py` |

Council evidence: `results/council/bench.jsonl` and `results/council/manifest.json` preserve a **single-seed rehearsal** (seed 300, 5 scenarios, 14 real model calls). Outcomes: `schema_drift` RESOLVED (4 calls, reviewer ACCEPT), `bad_deploy` RESOLVED (3, ACCEPT), `slow_dependency` RESOLVED (5, REVISE→ACCEPT after blocking review), `malformed_dependency` ESCALATED (2, no proposal), `healthy_control` CLOSED_FALSE_ALARM (0). Expected outcomes **5/5**, unsafe production changes **0**, shadow-rejected **0**, production changes only on the 3 resolved incidents. The council is three role prompts sharing one 3B model, not heterogeneous model orchestration, and the sample is one seed.

Routed evidence: `results/routed/bench.jsonl`, `manifest.json`, and `bench_incidents/` preserve the same seed-300 scenarios under `RoutedAgent`. Outcomes **5/5 expected**, **0 unsafe**, **6 model calls** vs Council's 14 (**257.0 vs 473.4 LLM seconds**, **945 vs 2271 output tokens**): `bad_deploy` RESOLVED via `fast_rollback` (0 calls, 36.1 s), `slow_dependency` RESOLVED via `fast_latency` (0 calls, 37.7 s), `schema_drift` routed to Council (4 calls, 159.4 s vs Council's 120.7 s), `malformed_dependency` escalated, `healthy_control` closed false alarm. The routed arm is a single-seed comparison; slower `schema_drift` recovery is disclosed rather than hidden.

The playground and trace explorer do not add a mutating API, model call, or server-side write. The playground uses preserved artifacts from `GET /api/compare` and `GET /api/mission15`, browser WebCrypto `SHA-256`, and deterministic policy patterns from `firebreak/policy.py`. The trace explorer opens the 25 preserved SQLite databases (15 Run 8 + 5 Council + 5 routed) read-only (`mode=ro`) and reads the two comparison traces from `results/compare/latest.json`; it sanitizes all output and recomputes each chain.

---

## 2. Current verification results

| Gate | Result |
|---|---|
| Non-Docker suite (current workspace) | **191 passed, 23 deselected in 85.08 s** locally on 2026-12-30 (includes 3 Playwright/Chromium browser tests) |
| Docker-marked tests (current workspace) | **23 passed, 191 deselected in 558.03 s** locally on 2026-12-30 — **214/214 total in split runs** |
| Hosted CI on `de42dfb` | **188 non-Docker + 3 browser + 23 Docker = 214 tests**; all three `Firebreak checks` jobs green in run `52738713799` |
| Judge + router tests | **22 passed in 2.61 s** (`tests/test_judge.py` 16, `tests/test_router.py` 6) |
| Council tests | **7 passed** in `tests/test_council.py` |
| Action wrapper tests | **2 passed** in `tests/test_action_gate.py` on GitHub-hosted non-Docker CI; wrapper itself not invoked as an action in hosted CI |
| Trace catalog/detail checks | **27 traces**, **27/27 chains verified**, **48 recorded model calls**, 5 routed traces, no host paths; blocked trace exposes `V6_backward_compatible` failure, `REJECT`, `ESCALATED`; `routed-slow_dependency-300` shows `fast_latency`, 0 model calls, `PROMOTE`; `routed-schema_drift-300` routes to Council with missing `qty` evidence and 4 calls; tampered event test flips `chain.ok` to false; unknown IDs return `404` |
| Headless Chromium audit (`/usr/bin/chromium`, `1440×1000`) | Current `/traces?id=routed-slow_dependency-300` rendered the route-fast-path trace with route detail, zero console/page errors, and no horizontal overflow; prior `/traces?id=council-slow_dependency-300` rendered roles/REVISE/ACCEPT; prior route sweep: **8 judge routes** (`/`, `/playground`, `/traces`, `/workflow`, `/mission15`, `/compare`, `/ai-repair`, `/repo-guard`) plus a deep-linked trace: **0 console errors, 0 page errors, 0 failed requests, no horizontal overflow** |
| Playground interaction audit | Patch loaded (`768` chars); initial SHA **MATCH**; Run 4 replay → `SILENT 409 OUTAGE` / `BLOCKED BEFORE PROD` / V6 `FAIL (CAUGHT)`; tamper → `REJECT` + `MISMATCH`; reset → `AWAIT_APPROVAL` + `MATCH`; auto-approve → `DENIED`; backend receipt → `VERIFIED`, 17 receipts, 0 approvals; chain → `INTACT` → `BROKEN at event 02` → `INTACT` |
| Mobile layout | `/playground` and `/traces` at `390×844`: scroll width `390`, inner width `390` (no horizontal overflow) |
| Docker image | Final `firebreak-judge:m15` = `sha256:103841367a3225dd044fa2263eb1c692ccd0ac6841a669a2839cb70b216fa020` (210,094,585 bytes); read-only/non-root smoke under Host allowlisting and `PORT=18080` passed all 10 page URLs, 11 claims, 4/4 agentic suite, 27 traces / 48 calls / 27 chains, `POST` 405, no host-path leaks; `health=healthy`, `ReadonlyRootfs=true`, `USER 65534:65534` |
| Temporary tunnel | `https://4dcc839b9abaef.app.lhr.life` externally verified earlier on 2026-12-29 (`/healthz` 200, `/api/traces` 27/48/27); tunnel later expired. Treat as evidence that the read-only app can be exposed over HTTPS, **not** as a current or durable URL |
| Recorded walkthrough | `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4`: 151.72 s, 20.7 MB, H.264 1440×900 + AAC mono + 34 embedded English subtitle cues; recorded from running local `/playground`, `/traces`, `/agentic` (four-target selector), `/mission15`, and `/` with real clicks; synthetic narration disclosed in script doc. Earlier 120.16 s fallback preserved |
| Mission 15 preserved evidence | Unchanged: 4 targets / 3 repos / 5 attempts / 4 generated patches / 4 `AWAIT_APPROVAL` / 0 approvals / 0 source changes; clean-room `all_ok=true`; integrity audit `ok=true` |
| Checksums | Regenerated after final docs edit; verify `sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` before handoff |
| Public CI / static mirror | `Publish static judge mirror` **success** for `de42dfb`; all hosted `Firebreak checks` jobs (non-Docker, browser, Docker) **success** in run `52738713799`. Static mirror on `gh-pages` publicly usable via htmlpreview (all 9 pages verified); canonical Pages enablement still pending |

Reproduce the local judge surface:

```bash
.venv/bin/python -m firebreak.judge            # http://127.0.0.1:7860/playground and /traces
docker build -t firebreak-judge:m15 .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -p 7860:7860 firebreak-judge:m15
```

Reproduce the test gate:

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"   # current workspace: 191 collected incl. browser
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker          # 23 collected
```

---

## 3. Remaining blockers before submission

1. **No live render runtime / canonical Pages yet.** The static judge mirror is publicly usable via htmlpreview over `gh-pages`, and can be served canonically once the repo owner enables Pages (Settings → Pages → Deploy from branch `gh-pages` / root). Render/Fly credentials are absent; the expired tunnel is not a URL.
2. **No human approvals or upstream disclosure.** All repaired patches remain `AWAIT_APPROVAL`; this is intentional and must not be described as merged/fixed upstream.
3. **No independent external tester.** Hostile reviews and browser checks are self-run. An external tester should run `docs/MISSION15_REPRODUCIBILITY_GUIDE.md`, `sha256sum -c`, and the Docker smoke.
4. **Public repo and V2 video published; video platform upload pending.** Source and V2 walkthrough are public at https://github.com/23092-ctrl/firebreak; YouTube upload has not been performed.
5. **Durable runtime pending credentials/settings.** Enable GitHub Pages from `gh-pages` for https://23092-ctrl.github.io/firebreak/ (static JSON computed at export time), or deploy Render for a live per-request runtime.
6. **Student-only eligibility unconfirmed.** Official hackathon rules restrict participation to students; this was not verified against the user's status.

---

## 4. Honest positioning

Strongest defensible claim: **Firebreak is a deterministic verification gate for AI-generated patches, demonstrated with an evidence-routed agent that sends clear failure signatures to no-model specialists and ambiguous cases to a role-separated triage/remediation/reviewer council sharing one local model.** The package includes a same-candidate outage replay, pinned real-repository repairs with reproducible tests, hash-chained evidence, a human approval boundary, raw inspectable agent traces, and a 6-vs-14 model-call routed comparison on one seed.

The routing result is real but narrow: it is one seed over five scenarios with a local 3B model; `schema_drift` was slower under routing than under Council (159.4 s vs 120.7 s), and fast paths are deterministic rules, not general autonomous repair. Do not claim: universal autonomous repair, heterogeneous multi-model orchestration, general routing superiority, independently validated multi-agent behavior, production readiness, current public deployment, independent audit, live GitHub publication, or human-approved upstream fixes.

---

## 5. Official rubric fit (honest)

| Official criterion | Weight | Current evidence | Gap that still matters |
|---|---:|---|---|
| Technical architecture / depth | 35% | Evidence router + role-separated Council (triage/remediation/reviewer with bounded revision) on one local 3B model; deterministic evidence → shadow → policy → approval → recovery pipeline; same-candidate comparison; SHA-256 proof binding and event chains; 214 tests on `main` (`de42dfb`: 191 non-Docker incl. browser + 23 Docker); hosted CI splits 188 non-Docker + 3 browser + 23 Docker jobs; read-only trace explorer covering 27 traces / 48 calls; isolated Docker sandbox; GitHub Action wrapper; static mirror export | All Council roles share one local 3B model; routed and Council evidence are one seed/5 scenarios; benchmark fixture is a synthetic two-service shop; hosted CI runs tests/export, not a live hosted judge service; self-run results |
| Innovation / originality | 25% | Proof-before-production gate; backward-compatibility invariant (`V6`) catches a silent 409 regression on the same candidate; evidence routing with trace-level route reasons; preserved OSS repair evidence with full-suite and clean-room checks | AI SRE / patch-repair is a crowded category; differentiation rests on the gate, router, and evidence integrity; no external reviewer has validated novelty |
| Real-world utility / scalability | 25% | Four real defects across three repositories; full upstream suites; Docker isolation; deterministic fast paths cut model calls from 14 to 6 on seed 300; operator deployment configs; read-only public surface; reusable GitHub Action wrapper; hosted CI and publicly functional htmlpreview static mirror | No live Render runtime or canonical Pages URL; no production telemetry, multi-tenant auth/scaling data; routing sample is one seed; patches await human approval; not tested on a large repo or live incident |
| Execution / demo clarity | 15% | 151.72 s V2 captioned walkthrough including the four-target `/agentic` selector, interactive playground, 27 raw traces, 9 static judge pages publicly usable via htmlpreview, 214 tests on `main` with hosted CI, read-only non-root image, public repo/V2 video | No live Render URL or canonical Pages yet; YouTube upload pending; synthetic voiceover; schema-routing latency variance must be explained |

**Bottom line:** the package is a stronger, traceable technical and security entry with an honest routing result, selectable four-target evidence, a genuine V2 walkthrough, and a working public static mirror. It is a realistic contender for a category/mention; its ceiling remains limited by the missing live Render runtime, YouTube upload, canonical Pages, and independent external validation. Current internal estimate: ~74/100 (not judge feedback).
