# Final competitive assessment

**Assessment date:** 2026-12-30  
**Deadline:** 2026-12-31 20:45 IST (15:15 UTC)  
**Submission:** Firebreak — a proof-before-approval verification gate for AI-written patches.

## Executive assessment

| Measure | Estimate |
|---|---:|
| Current submission package strength (pushed `de42dfb` + final docs, V2 video, working public static mirror) | **~74 / 100** |
| Honest range | **71–77** |
| Expected with Render live judge + YouTube V2 + canonical GitHub Pages | **~77–79 / 100** |
| Realistic ceiling with independent third-party reproduction / human security review | **~79–81 / 100** |
| Confidence | Medium; based on rubric mapping, not judge feedback |

This is an internal, non-official estimate and must not be presented to judges as a score. Earlier drafts estimated ~78 local and an ~84–87 ceiling; that was optimistic given the absence of independent validation, production users, and live hosted runtime. The score was revised downward to match the evidence.

## What changed since the earlier assessment

- The final workspace was committed and pushed to `main` (`de42dfb`), including the selectable `/agentic` UI, hardening, portable Playwright/Chromium tests, and browser-test CI job.
- A genuine 151.72 s V2 walkthrough (`submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4`) was recorded with real Playwright/Chromium interaction and now demonstrates the `/agentic` four-target selector.
- The static judge mirror on `gh-pages` was verified live through htmlpreview: all 9 pages load, the four `/agentic` target buttons work, and the playground renders. Canonical GitHub Pages is still disabled.
- Still missing: Render live runtime with a real hostname/smoke run, YouTube upload, canonical Pages URL, independent reproduction, any human approval/merge, and production usage.

## Rubric mapping

| Criterion | Weight | Estimated score | Rationale |
|---|---:|---:|---|
| Technical architecture and engineering depth | 35% | **26 / 35** | Typed role-separated workflow, read-only snapshots, allowlisted patch identity, Docker-backed pytest gates, human-approval boundary, deterministic evidence receipts, trace hash chains, strict-CSP browser tests, and a tested FastAPI judge portal with offline static export. Limits: compact benchmark, one shared model runtime across roles, no distributed/multi-tenant infrastructure. |
| Innovation and originality | 25% | **18.5 / 25** | The core idea is sharp: AI may propose patches, but it does not self-approve just because tests pass. The immutable `AWAIT_APPROVAL` gate, evidence router, and claim verifier that deliberately contradicts over-strong claims are distinctive. The AI code-review/agentic-repair field is crowded, so this is a focused verification control rather than a new foundation model or general agent platform. |
| Real-world utility and scalability | 25% | **16.5 / 25** | Directly relevant to teams adopting coding agents safely. Runs locally or as a read-only judge, covers 4 pinned defects across 3 OSS repositories with 1,834 full-suite Docker tests, includes a reusable GitHub Action wrapper, and has a publicly reachable static mirror. Limits: no production teams, no live Render runtime or canonical Pages URL yet, no durable telemetry, and the proactive scanner still runs locally. |
| Execution and demo clarity | 15% | **13 / 15** | Reproducible tests (214 total; hosted CI jobs 188 non-Docker + 3 browser + 23 Docker), 11 claim checks, 27 trace chains, strict-CSP browser tests, a genuine V2 video covering the `/agentic` selector, and a functional public static mirror. Missing: YouTube-hosted video and canonical Pages/Render URL; static mirror depends on htmlpreview. |

**Weighted total:** 26 + 18.5 + 16.5 + 13 = **74 / 100**.

## Strongest evidence to show judges

1. **One real defect, three separate role calls** — diagnosis, repair, and review handoffs over a read-only snapshot; patch digest matched; 7/7 targeted and 297/297 full-suite Docker tests; final state `AWAIT_APPROVAL`, `approved=false`, zero source changes.
2. **Four-target breadth** — 4/4 verified targets across 3 repositories (`pallets/itsdangerous`, `more-itertools`, `hukkin/tomli`), 12 role invocations, 1,834 passing full-suite tests in aggregate, still zero approvals or source repository changes.
3. **Claims that can fail verification** — 11 allowlisted claims, with 3 explicitly `CONTRADICTED` rather than hidden. This is a stronger integrity signal than a dashboard of only green checks.
4. **Read-only judge design and working public mirror** — write methods return 405, read-only non-root container smoke passed, API is checked for host-path leakage, and the 9-page static export works publicly via htmlpreview without Pages enablement.
5. **Traceability and honest failure preservation** — 27 traces, 48 model calls, 27/27 valid hash chains; Gemini timeout/quota and an initial PID-limit failure remain visible.

## Main weaknesses and likely judge questions

| Weakness | Honest answer | Mitigation before submission |
|---|---|---|
| No live Render runtime | Static mirror works, but no live FastAPI judge URL exists. | Deploy the read-only judge on Render, set `FIREBREAK_JUDGE_ALLOWED_HOSTS`, run the smoke script. |
| Video is not on YouTube yet | V2 walkthrough is genuine and in the repo, but Devpost may require a video-host URL. | Upload `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4` with the prepared description/chapters. |
| Canonical Pages URL is 404 | `gh-pages` exists and works through htmlpreview; Pages setting is off. | Enable Pages from `gh-pages`, or rely on the htmlpreview mirror and Render. |
| One model, not consensus | Roles are separate calls with separate prompts and typed handoffs, using `opencode/big-pickle`. | Describe as role separation and independent review stage, not multi-model consensus. |
| No human approval or upstream merge | Gate demonstrates the control; no human approved and no source repo changed. | Frame as proof of enforced stop, not proof of deployment readiness. |
| Judge recomputes from preserved files | No live LLM inference during historical review; static mirror uses export-time recomputation. | Say "recomputed from preserved artifacts" explicitly. |
| No independent validation | All validation is local or self-hosted CI. | Do not claim external audit or production readiness; seek reproduction if time allows. |

## Recommendation

1. Upload the genuine V2 walkthrough to YouTube and paste its URL into Devpost.
2. Deploy the isolated read-only Judge Portal to Render; set `FIREBREAK_JUDGE_ALLOWED_HOSTS` to the assigned hostname and run `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`.
3. Optionally enable GitHub Pages from `gh-pages` for the canonical URL; the htmlpreview mirror already works.
4. Keep the V2 video, htmlpreview mirror, and honest limitations in the submission; mention the earlier 120.16 s fallback only as preserved provenance.
5. Submit by the deadline and verify every published link in a private browser.
