# Final Competitive Scorecard

> **Gate Bundle update (2026-12-31):** See [`docs/GATE_BUNDLE_REASSESSMENT.md`](GATE_BUNDLE_REASSESSMENT.md) for the current local-candidate reassessment (~77/100 local; ~80-81 after publish). Public `main` `7244bf6` has green hosted CI; the Gate Bundle candidate is in `runtime/exp_next` and is not yet committed or pushed. The tables below are retained as an audit trail.

**Assessment date:** 2026-12-31
**Submission deadline:** 2026-12-31 20:45 IST (15:15 UTC)
**Status:** internal, non-official self-assessment; no judge or organizer has scored this project.

## Weighted rubric estimate

The official rubric weights are Technical Architecture & Engineering Depth (35%), Innovation & Originality (25%), Real-World Utility & Scalability (25%), and Execution & Demo Clarity (15%). The estimates below are a planning aid, not a claim of official scoring.

| Criterion | Weight | Current evidence (uncommitted working tree) | Current estimate | If committed/pushed, re-exported, and Render + YouTube + Pages are live |
|---|---:|---|---:|---:|
| Technical Architecture & Engineering Depth | 35% | Deterministic Patch Gate (G1–G8), 6-target/4-repo role-separated agentic workflow (20 recorded calls, 1,886 full-suite Docker tests), per-role model separation on 2 targets, retry/read-only verification, hash-chain proof, read-only judge (11 claims, 112 receipts on `agentic_suite`), opt-in bounded live run with quota-exhaustion vs rate-limit classification, bounded retry/backoff/Retry-After, fallback provenance, archived historical fallback, stub labeling, optional Docker-backed live tests, CI fixture exercising `action.yml` with a portable Gate Certificate and offline tamper-rejecting verifier, 3 real-browser tests | 27.5 | 28.5 |
| Innovation & Originality | 25% | Agentic diagnosis → proposal → adversarial review separated from deterministic gates; distinct models per role on two targets (still one OpenCode harness, not independent audit); evidence-routed model use; live three-role execution with explicit quota/provenance handling; preserved traces and live claim verifier with 3 intentionally refuted claims; structural non-self-approval boundary; proof-carrying gate artifact with offline verifier (hash-bound, not a digital signature) | 18 | 19 |
| Real-World Utility & Scalability | 25% | Repaired 6 real pinned single-file defects across 4 OSS repos (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`, `pallets/markupsafe`), 1,886/1,886 full-suite Docker tests; reusable action/container with local fixture test; action emits a portable Gate Certificate that a CI job can verify offline; live `/live` mode for judges; public static mirror currently still at public `64c6c1a`/four-target state; no live Render runtime or production users | 16.5 | 18 |
| Execution & Demo Clarity | 15% | Current workspace: 241 tests (218 non-Docker incl. 3 browser + 19 live-mode + 3 gate-certificate passed locally; 23 Docker passed). The stale workflow `gate_result.json` assertion was found and fixed to use the action artifact output; certificate tamper checks pass. Public `main` (`64c6c1a`) still has 214 tests and the 4-target `/agentic` page; the six-target/live data and docs are **uncommitted**; V3 walkthrough (216.32 s) shows six targets, archived live history, and a fresh live run; htmlpreview mirror works for the prior state | 12 | 14 |
| **Total** | **100%** | | **~74 / 100** (71–77) | **~78 / 100** (75–81); ceiling ~82–84 with independent validation |

This estimate separates the uncommitted six-target/live work from what is actually pushed and deployed. The Gate Certificate adds real CI utility and independent verification, but the missing independent validation, production usage, live hosted runtime, committed/re-exported public evidence, and a second live model provider remain the main gaps; 90/100 is not defensible until those are closed. This is an internal planning estimate; see `docs/FINAL_COMPETITIVE_ASSESSMENT.md` for rationale.

## What is strongest

1. **Six real, pinned OSS repairs across four repositories with an explicit non-approval boundary.** Four targets used `opencode/big-pickle` for all three roles; `markupsafe_striptags_spacing` used three calls with distinct per-role models; `tomli_hex_escape` used the same per-role models and 5 calls because one repair edit and one review handoff were rejected and retried. All 6 passed targeted and full-suite Docker tests (297, 767, 753, 17, 36, 16 = 1,886 total); every gate ends at `AWAIT_APPROVAL`, `approved=false`, source unchanged. The markupsafe full-suite count deselects 17 speedup-parametrized variants because the sandbox has no C compiler; pure-Python passed 36/36.
2. **Deterministic verification around stochastic agents.** The model proposes typed edits; the orchestrator applies only allowlisted changes; Docker is `--network none`, read-only root/workspace, non-root, caps dropped, memory/CPU limited. G1–G8 and 10-event hash chains are independently recomputed. The evidence verifier checks per-role model matching, retry accounting, and read-only workspace preservation on every recorded call.
3. **Read-only judge with live claim recomputation.** The portal serves preserved evidence and rejects all non-GET methods. **11 allowlisted claims** are recomputed from artifacts (**8 verify, 3 intentionally refuted**: `bigpickle_autonomous`, `bigpickle_full_suite`, `agentic_self_approval`). `agentic_suite` alone checks **112 SHA-256 receipts**.
4. **Honest failure preservation.** Gemini helium timeouts, the Gemini 3.6 quota failure (`results/agentic_repair_gemini_attempt1/`), the initial 64-PID `more-itertools` thread-limit failure (`results/agentic_repair_suite_attempt1/`), the failed markupsafe attempt with an invalid parametrized node ID, and the failed tomli attempt with an overlong gate source label are preserved and disclosed rather than hidden.
5. **Reusable GitHub Action with a local fixture.** `action.yml` remains fail-closed on Docker by default; a CI self-test job and local test exercise the action entry point on a deterministic fixture, asserting `AWAIT_APPROVAL`, source unchanged, and no accidental approval.
6. **Bounded live judge mode with honest fallback.** `/live` runs the real three-role workflow with quotas, quota-exhaustion vs rate-limit classification, bounded retries/backoff/`Retry-After`, fallback provenance, labeled stub exclusion, archived last-success history, and safe failure when all models are unavailable. A fresh real run (`df2c0b485061`, 23.27 s, 2 quota fallbacks, 36/36) and a fresh run in the V3 video (`924f4c67c889`, 28.35 s) reached `AWAIT_APPROVAL` with `approved=false`. Default live tests use process isolation (weaker than Docker); optional Docker-backed live tests were verified with a labeled stub run (`297/297`, `isolation.backend=docker`) and a real run that failed safely on provider 429/503.

## What keeps the score below a finished grand-prize submission

- The six-target expansion, live mode, new tests, and updated docs are **uncommitted**; public `main`/CI/static mirror still show the 214-test, four-target state until the owner commits/pushes and re-exports `gh-pages`.
- No live Render runtime: the static mirror is usable via htmlpreview, but canonical GitHub Pages is not enabled and Render needs the user account/credentials. The V3 video is not uploaded to YouTube yet.
- Live role calls use one provider (Google Gemini); there is no second provider for live resilience, and the hosted container defaults to process-isolated live tests rather than Docker.
- No successful real-model Docker-isolated live run is claimed; the Docker live path was verified end-to-end only with a labeled deterministic stub, plus a real run that failed safely on provider quota/503.
- No human approval, upstream disclosure, merge, or independent security audit.
- Four targets still share one model; two targets use distinct per-role models but all calls go through the same OpenCode harness and orchestrator. This is not independent-model consensus or third-party validation.
- The agent process is constrained by read-only snapshots and post-call fingerprints, not an OS-level sandbox.
- The agentic workflow covers 6 single-file defects across 4 repositories; it is not a general monorepo benchmark.
- Student/team eligibility and exact submission requirements are unconfirmed.

## Scoring guidance for the final submission text

Lead with the verified workflow and evidence digests, not adjectives. State the exact model fallback/role assignment and limits. Never write “approved,” “merged,” “independently audited,” or “production-ready.” If commit/push, mirror re-export, or deployment complete before the deadline, update the score and replace the blocked status with verified URLs/HTTP checks; otherwise keep the blocked status explicit.
