# Final Competitive Scorecard

**Assessment date:** 2026-12-30  
**Submission deadline:** 2026-12-31 20:45 IST (15:15 UTC)  
**Status:** internal, non-official self-assessment; no judge or organizer has scored this project.

## Weighted rubric estimate

The official rubric weights are Technical Architecture & Engineering Depth (35%), Innovation & Originality (25%), Real-World Utility & Scalability (25%), and Execution & Demo Clarity (15%). The estimates below are a planning aid, not a claim of official scoring.

| Criterion | Weight | Current evidence | Current estimate | If Render + YouTube + Pages are live |
|---|---:|---|---:|---:|
| Technical Architecture & Engineering Depth | 35% | Deterministic Patch Gate (G1–G8), 4-target/3-repo role-separated agentic workflow (12 calls, 1,834 full-suite Docker tests), hash-chain proof, read-only judge (11 claims, 72 receipts on `agentic_suite`), Mission 15 clean-room replay, final hardening, 3 real-browser tests, strict-CSP route tests | 26 | 26–27 |
| Innovation & Originality | 25% | Agentic diagnosis → proposal → adversarial review separated from deterministic gates; evidence-routed model use; preserved traces and live claim verifier with 3 intentionally refuted claims; structural non-self-approval boundary | 18.5 | 19–20 |
| Real-World Utility & Scalability | 25% | Repaired 4 real pinned defects across 3 OSS repos (`pallets/itsdangerous`, `more-itertools`, `hukkin/tomli`), 1,834/1,834 full-suite Docker tests; reusable action/container; public static mirror live via htmlpreview; still single-file defects, no live Render runtime, no production users | 16.5 | 18–19 |
| Execution & Demo Clarity | 15% | Pushed `main` (`de42dfb`) with 214 tests (hosted CI jobs 188 non-Docker + 3 browser + 23 Docker), selectable 4-target `/agentic` selector, hardened read-only judge, working public `gh-pages` mirror via htmlpreview, genuine 151.72 s V2 walkthrough showing `/agentic`, docs + smoke script | 13 | 14 |
| **Total** | **100%** | | **~74 / 100** (71–77) | **~77–79 / 100**; ceiling ~79–81 with independent validation |

Earlier estimates of ~78/100 and an 84–87 ceiling were optimistic. They are revised down to reflect the missing independent validation, production usage, live hosted runtime, and the single-model role separation. The static mirror via htmlpreview and the genuine V2 video improve the package but do not substitute for a live runtime or external reproduction. This is an internal planning estimate; see `docs/FINAL_COMPETITIVE_ASSESSMENT.md` for criterion-by-criterion rationale.

## What is strongest

1. **Four real, pinned OSS repairs across three repositories with an explicit non-approval boundary.** `opencode/big-pickle` repaired `itsdangerous_year_overflow`, `more_itertools_replace_empty`, `more_itertools_falsy_exc`, and `tomli_key_recursion` across 12 separate role invocations. All 4 passed targeted and full-suite Docker tests (297, 767, 753, and 17 tests = 1,834 total); every gate ends at `AWAIT_APPROVAL`, `approved=false`, source unchanged.
2. **Deterministic verification around stochastic agents.** The model proposes typed edits; the orchestrator applies only allowlisted changes; Docker is `--network none`, read-only root/workspace, non-root, caps dropped, memory/CPU limited. G1–G8 and 10-event hash chains are independently recomputed.
3. **Read-only judge with live claim recomputation.** The portal serves preserved evidence and rejects all non-GET methods. **11 allowlisted claims** are recomputed from artifacts (**8 verify, 3 intentionally refuted**: `bigpickle_autonomous`, `bigpickle_full_suite`, `agentic_self_approval`). `agentic_suite` alone checks 72 SHA-256 receipts.
4. **Honest failure preservation.** Gemini helium timeouts, the Gemini 3.6 quota failure (`results/agentic_repair_gemini_attempt1/`), and the initial 64-PID `more-itertools` thread-limit failure (`results/agentic_repair_suite_attempt1/`) are preserved and disclosed rather than hidden.

## What keeps the score below a finished grand-prize submission

- No live Render runtime: the static mirror is usable via htmlpreview, but canonical GitHub Pages is not enabled and Render needs the user account/credentials. The V2 video is not uploaded to YouTube yet. Final local edits are pushed and hosted CI on `de42dfb` is green; a final docs/checksum commit follows.
- No human approval, upstream disclosure, merge, or independent security audit.
- The agentic workflow covers 4 single-file defects and uses one model for all three roles; role separation is not independent-model validation.
- The agent process is constrained by read-only snapshots and post-call fingerprints, not an OS-level sandbox.
- Student/team eligibility and exact submission requirements are unconfirmed.
- Mission 15 and earlier benchmarks are bounded; small synthetic or single-seed evidence is not a general capability claim.

## Scoring guidance for the final submission text

Lead with the verified workflow and evidence digests, not adjectives. State the exact model fallback and limits. Never write “approved,” “merged,” “independently audited,” or “production-ready.” If deployment is completed before the deadline, replace the deployment estimate with the live URL, HTTP check results, and container digest; otherwise keep the blocked status explicit.
