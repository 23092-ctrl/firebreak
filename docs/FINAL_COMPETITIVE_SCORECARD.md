# Final Competitive Scorecard

**Assessment date:** 2026-12-30  
**Submission deadline:** 2026-12-31 20:45 IST (15:15 UTC)  
**Status:** internal, non-official self-assessment; no judge or organizer has scored this project.

## Weighted rubric estimate

The official rubric weights are Technical Architecture & Engineering Depth (35%), Innovation & Originality (25%), Real-World Utility & Scalability (25%), and Execution & Demo Clarity (15%). The estimates below are a planning aid, not a claim of official scoring.

| Criterion | Weight | Current evidence | Current estimate | If deployment/public links are added |
|---|---:|---|---:|---:|
| Technical Architecture & Engineering Depth | 35% | Deterministic Patch Gate (G1–G8), 4-target/3-repo role-separated agentic workflow (12 calls, 1,834 full-suite Docker tests), hash-chain proof, read-only judge (11 live claims, 72 receipts on `agentic_suite`), Mission 15 clean-room replay | 26–27 | 27–28 |
| Innovation & Originality | 25% | Agentic diagnosis → proposal → adversarial review separated from deterministic gates; evidence-routed model use; preserved traces and live claim verifier with 3 intentionally refuted claims; structural non-self-approval boundary | 19–20 | 19–21 |
| Real-World Utility & Scalability | 25% | Repaired 4 real pinned defects across 3 OSS repos (`pallets/itsdangerous`, `more-itertools`, `hukkin/tomli`), 1,834/1,834 full-suite Docker tests; reusable scripts and containers; still single-file defects, no durable deployment, no production user | 16–18 | 19–21 |
| Execution & Demo Clarity | 15% | Public repo with verified checksums, GitHub-hosted CI green for 177 non-Docker + 23 Docker tests, working local console + read-only public-safe judge (silent `renderRepo` / `#agentic-proof` JS bug fixed), static mirror published to `gh-pages`, 120 s walkthrough video in repo, judge guide, Mission 15 + 4-target agentic pages | 12–13 | 13–14 |
| **Total** | **100%** | | **73–78 / 100** | **78–84 / 100** |

The earlier pre-agentic estimate was about **66/100**, and the single-defect agentic slice was **68–72/100**. Expanding the agentic workflow to 4 pinned defects across 3 independent repositories (12 verified read-only role calls, 1,834 passing full-suite Docker tests), adding the 72-receipt `agentic_suite` verifier claim, and fixing the silent `web/judge.html` card rendering bug raise the technical and utility scores. The missing durable judge URL, separate video-platform host, independent execution, and human approval remain the primary discounts keeping this below a finished grand-prize submission; the public repo and repo-hosted video are now in place.

## What is strongest

1. **Four real, pinned OSS repairs across three repositories with an explicit non-approval boundary.** `opencode/big-pickle` repaired `itsdangerous_year_overflow`, `more_itertools_replace_empty`, `more_itertools_falsy_exc`, and `tomli_key_recursion` across 12 separate role invocations. All 4 passed targeted and full-suite Docker tests (297, 767, 753, and 17 tests = 1,834 total); every gate ends at `AWAIT_APPROVAL`, `approved=false`, source unchanged.
2. **Deterministic verification around stochastic agents.** The model proposes typed edits; the orchestrator applies only allowlisted changes; Docker is `--network none`, read-only root/workspace, non-root, caps dropped, memory/CPU limited (64 PIDs targeted, 128 PIDs full suite); G1–G8 and 10-event hash chains are independently recomputed.
3. **Read-only judge with live claim recomputation.** The portal serves preserved evidence and rejects all non-GET methods. **11 allowlisted claims** are recomputed from artifacts (**8 verify, 3 intentionally refuted**: `bigpickle_autonomous`, `bigpickle_full_suite`, `agentic_self_approval`). `agentic_suite` alone checks 72 SHA-256 receipts.
4. **Honest failure preservation.** Gemini helium timeouts, the Gemini 3.6 quota failure (`results/agentic_repair_gemini_attempt1/`), and the initial 64-PID `more-itertools` thread-limit failure (`results/agentic_repair_suite_attempt1/`) are preserved and disclosed rather than hidden.

## What keeps the score below a finished grand-prize submission

- No durable live public judge URL: the static mirror is pushed to `gh-pages`, but Pages is not enabled; Render/Fly needs hosting credentials. No separate video-platform hosting; repo-hosted walkthrough video exists at https://github.com/23092-ctrl/firebreak.
- No human approval, upstream disclosure, merge, or independent security audit.
- The agentic workflow covers 4 single-file defects and uses one model for all three roles; role separation is not independent-model validation.
- The agent process is constrained by read-only snapshots and post-call fingerprints, not an OS-level sandbox.
- Student/team eligibility and exact submission requirements are unconfirmed.
- Mission 15 and earlier benchmarks are bounded; small synthetic or single-seed evidence is not a general capability claim.

## Scoring guidance for the final submission text

Lead with the verified workflow and evidence digests, not adjectives. State the exact model fallback and limits. Never write “approved,” “merged,” “independently audited,” or “production-ready.” If deployment is completed before the deadline, replace the deployment estimate with the live URL, HTTP check results, and container digest; otherwise keep the blocked status explicit.
