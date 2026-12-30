# Final Agentic Architecture

**Date:** 2026-12-29  
**Scope:** role-separated diagnosis → repair → adversarial review workflow implemented in `firebreak/agentic_workflow.py` and driven by `scripts/agentic_repair.py`.

## Purpose

The workflow demonstrates that a tool-using agent can diagnose and repair real pinned OSS defects while remaining subordinate to deterministic validation and human approval. It now covers a **4-target suite across 3 real OSS repositories** (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`), still a bounded single-file benchmark rather than a general autonomous-maintenance claim.

## Pipeline

1. **Pinned target and oracle.** The target is `pallets/itsdangerous` at parent `3b762645dab2250933311f8612989a4075100659`, fix `37f09970fa32a330a6660ded3abdb264086531b5`, oracle `b56ee639d0d67717477eb1b5e5a8a8c3d6f49969`, with the allowlisted file `src/itsdangerous/timed.py`.
2. **Baseline validation.** The ancestor fails exactly the expected regression test: 7 allowlisted tests collected, 6 passed, 1 failed (`test_malformed_future_timestamp`).
3. **Diagnosis role.** A separate read-only OpenCode invocation receives a plan-mode prompt and returns a typed diagnosis handoff (`ROOT_CAUSE_IDENTIFIED`).
4. **Repair role.** A separate proposal-only invocation returns typed file edits and rationale. The orchestrator checks the allowlist, applies edits to a candidate copy, rejects invalid or non-compiling content, and computes a unified patch.
5. **Adversarial review role.** After candidate tests pass, a separate read-only invocation audits the diagnosis/patch/test proof and returns an `ACCEPT` or `REVISE` decision. A blocking `REVISE` can trigger another repair round; a rejection stops before approval.
6. **Deterministic validation.** Candidate code runs in the existing no-network Docker sandbox (`firebreak-sandbox:m15-multi`, digest `sha256:f3425e2c4dfc7e013d6354bffdf0cd7cc955897bc8669ae58b4db461c3c155e9`): read-only root and workspace, non-root `65534:65534`, all capabilities dropped, `no-new-privileges`, memory/CPU limits. Targeted runs use `--pids-limit 64`; full-suite verification in the suite runs uses `full_pids_limit=128` so `more-itertools`'s 100-thread `TestConcurrentTee.test_concurrent_consumers` can spawn threads (the canonical `itsdangerous` run used `64`). Targeted tests and the full suite run only after the patch is fixed.
7. **Patch Gate.** G1 scope, G2 patch size, G3 patch content, G8 change relevance, G4 patch identity, G5 base commit, and G6 allowlisted tests are checked. G7 approval remains `PENDING`. The candidate ends at `AWAIT_APPROVAL`; the source repository is unchanged.

## Completed run

Recorded artifacts are under `results/agentic_repair/`. The completed run used `opencode/big-pickle` for all three roles; requested `google/gemini-helium` was unavailable and is recorded in the model metadata.

| Fact | Result |
|---|---|
| Model calls | 3 distinct role invocations: diagnosis, repair, review |
| Runtime | 253.44 s total |
| Baseline | 6/7 passed, 1 expected failure |
| Targeted tests | 7/7 passed |
| Full upstream suite | 297/297 passed |
| Changed file | `src/itsdangerous/timed.py` |
| Patch SHA-256 | `c31b853644c9e6e82512eed6628f868d21b49f38aa22b57337f1134437a0e7af` |
| Review | `ACCEPT`, zero high-severity findings |
| Patch Gate | `AWAIT_APPROVAL`; all non-G7 checks PASS; G7 `PENDING`; 10-event hash chain valid (`head e32516d9987464d953247ba40537de0fdb0c7b042e9a4a69d31f15f551216fe6`) |
| Approval/source | `approved=false`; no source-repository change |

The full run details, typed handoffs, candidate snapshots, call metadata, raw responses, and test results are preserved under `results/agentic_repair/`.

## Four-target verified suite

Three additional pinned Mission 15 targets were executed through `scripts/agentic_repair.py --out-root results/agentic_repair_suite/<target>` using the same `opencode/big-pickle` model for all three roles (12 completed role calls total across the 4 targets):

| Target | Repository | Baseline | Targeted | Full suite | Full PIDs | Patch SHA-256 | Chain head | Runtime | Gate |
|---|---|---:|---:|---:|---:|---|---|---:|---|
| `itsdangerous_year_overflow` (canonical) | `pallets/itsdangerous` | 6/7 | 7/7 | 297/297 | 64 | `c31b853644c9e6e82512eed6628f868d21b49f38aa22b57337f1134437a0e7af` | `e32516d9987464d953247ba40537de0fdb0c7b042e9a4a69d31f15f551216fe6` | 253.44 s | `AWAIT_APPROVAL` |
| `more_itertools_replace_empty` | `more-itertools/more-itertools` | 4/6 | 6/6 | 767/767 | 128 | `dc92bc3e55bcd3d699187ccd9fa898189458a287aae4d90ab96b4fee7ae69755` | `26c0338c40b92821ee6eb06d5045e072578d294ef6a390dbe04207f93235ca74` | 326.57 s | `AWAIT_APPROVAL` |
| `more_itertools_falsy_exc` | `more-itertools/more-itertools` | 6/10 | 10/10 | 753/753 | 128 | `0c69e8abaa8640b17135dffa49ef69c2304754bdb243467d39a95d43190e8bca` | `d4132ffdf5c65b125b06deb1d18f8804e3e617b43048c426a0d2902b048f2731` | 246.49 s | `AWAIT_APPROVAL` |
| `tomli_key_recursion` | `hukkin/tomli` | 4/5 | 5/5 | 17/17 | 128 | `a9016ddbb3a30ecb1432eecc4a805c95d040046310fdf05d9551b74d1d3126b2` | `d1f685981444b12bc20024c82820e87fbae2cc3a844ad7e4fbbc8251d984006a` | 150.19 s | `AWAIT_APPROVAL` |

Totals: **4/4 targets verified, 3 independent repos, 12 read-only role calls, 1,834 full-suite Docker tests passing, 0 approved, 0 source repos changed**.

## Failed attempts and model disclosure

- `google/gemini-helium` produced no output within 90 s and 45 s probe timeouts.
- `google/gemini-3.6-flash` completed one real diagnosis, then hit the provider's free-tier daily request quota (429) in the earlier unfinished attempt.
- That failed attempt is preserved at `results/agentic_repair_gemini_attempt1/`.
- The first `more_itertools_replace_empty` suite attempt passed 6/6 targeted tests and adversarial review (`ACCEPT`), reached `AWAIT_APPROVAL` at the Patch Gate, and failed only `TestConcurrentTee.test_concurrent_consumers` (`RuntimeError: can't start new thread`) because `--pids-limit 64` capped thread creation. That failed attempt is preserved at `results/agentic_repair_suite_attempt1/`; the single test passed cleanly when re-run at `--pids-limit 128`.
- All completed runs used `opencode/big-pickle` for diagnosis, repair, and review. These are separate role invocations of one model, not independent-model validation.

## Evidence and verification

- `/agentic` renders both the canonical run and the 4-target verified suite; `/api/agentic-repair` returns the sanitized summary including `suite`.
- `firebreak.evidence.verify_claim("agentic_repair")` recomputes the canonical run and returns `VERIFIED`.
- `firebreak.evidence.verify_claim("agentic_suite")` recomputes all 4 suite runs (**72 SHA-256 receipts**) and returns `VERIFIED`.
- `verify_claim("agentic_self_approval")` returns `CONTRADICTED`: no self-approval or source change occurred.
- `firebreak/evidence.py` replays hashes for the workflow state, trace, handoffs, patches, test results, gate result, and role responses, and checks trace/response consistency.

## Security boundaries and limits

- The model process is not OS-sandboxed. It runs locally through OpenCode against read-only snapshots with post-call tree fingerprints. The orchestrator applies typed edits; candidate execution is Docker-sandboxed.
- The workflow covers 4 pinned single-file defects across 3 repos; it is not a general monorepo or open-ended retrieval benchmark.
- No upstream merge, human approval, independent audit, or production use occurred.
- G7 remains pending; the portal and scripts do not authorize promotion.
