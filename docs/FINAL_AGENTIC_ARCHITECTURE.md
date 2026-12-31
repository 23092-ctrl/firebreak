# Final Agentic Architecture

**Date:** 2026-12-31
**Scope:** role-separated diagnosis → repair → adversarial review workflow implemented in `firebreak/agentic_workflow.py` and driven by `scripts/agentic_repair.py`.

## Purpose

The workflow demonstrates that a tool-using agent can diagnose and repair real pinned OSS defects while remaining subordinate to deterministic validation and human approval. The current uncommitted working tree covers a **6-target suite across 4 real OSS repositories** (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`, `pallets/markupsafe`), still a bounded single-file benchmark rather than a general autonomous-maintenance claim.

## Pipeline

1. **Pinned target and oracle.** Each target pins a parent commit, an upstream fix commit, an oracle commit, allowlisted source file(s), and allowlisted pytest node IDs. The canonical target is `pallets/itsdangerous` at parent `3b762645dab2250933311f8612989a4075100659`, fix `37f09970fa32a330a6660ded3abdb264086531b5`, oracle `b56ee639d0d67717477eb1b5e5a8a8c3d6f49969`, with allowlisted file `src/itsdangerous/timed.py`.
2. **Baseline validation.** The ancestor must fail the expected regression tests; the upstream fix must pass them. The canonical target reproduces 6/7 passed, 1 expected failure (`test_malformed_future_timestamp`).
3. **Diagnosis role.** A separate read-only OpenCode invocation receives a plan-mode prompt and returns a typed diagnosis handoff (`ROOT_CAUSE_IDENTIFIED`).
4. **Repair role.** A separate proposal-only invocation returns typed file edits and rationale. The orchestrator checks the allowlist, applies edits to a candidate copy, rejects invalid or non-compiling content, and computes a unified patch. A rejected request can be retried within the call quota.
5. **Adversarial review role.** After candidate tests pass, a separate read-only invocation audits the diagnosis/patch/test proof and returns `ACCEPT` or `REVISE`. A blocking `REVISE` can trigger another repair round; a rejection stops before approval. Schema-invalid review output is rejected and retried.
6. **Deterministic validation.** Candidate code runs in the existing no-network Docker sandbox (`firebreak-sandbox:m15-multi`, digest `sha256:f3425e2c4dfc7e013d6354bffdf0cd7cc955897bc8669ae58b4db461c3c155e9`): read-only root and workspace, non-root `65534:65534`, all capabilities dropped, `no-new-privileges`, memory/CPU limits. Targeted runs use `--pids-limit 64`; full-suite verification uses `full_pids_limit=128` so `more-itertools`'s 100-thread `TestConcurrentTee.test_concurrent_consumers` can spawn threads (the canonical `itsdangerous` run used `64`).
7. **Patch Gate.** G1 scope, G2 patch size, G3 patch content, G8 change relevance, G4 patch identity, G5 base commit, and G6 allowlisted tests are checked. G7 approval remains `PENDING`. The candidate ends at `AWAIT_APPROVAL`; the source repository is unchanged.

Per-role model assignment is supported by `OpenCodeRunner(role_models=...)` and `scripts/agentic_repair.py --role-model ROLE=MODEL`. Every handoff, trace event, state file, and runner request records the model actually invoked for that role.

## Canonical run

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

## Six-target verified suite

Three additional Mission 15 targets and two additional targets (`markupsafe_striptags_spacing`, `tomli_hex_escape`) were executed through `scripts/agentic_repair.py --out-root results/agentic_repair_suite/<target>`. Four targets used `opencode/big-pickle` for all three roles. Two targets used one distinct model per role: `google/gemini-3.1-flash-lite` for diagnosis, `github-copilot/auto` for repair, and `opencode/big-pickle` for adversarial review.

| Target | Repository | Baseline | Targeted | Full suite | Calls | Role models (D / R / V) | Patch SHA-256 | Runtime | Gate |
|---|---|---:|---:|---:|---:|---|---|---:|---|
| `itsdangerous_year_overflow` (canonical) | `pallets/itsdangerous` | 6/7 | 7/7 | 297/297 | 3 | big-pickle / big-pickle / big-pickle | `c31b853644c9e6e82512eed6628f868d21b49f38aa22b57337f1134437a0e7af` | 253.44 s | `AWAIT_APPROVAL` |
| `more_itertools_replace_empty` | `more-itertools/more-itertools` | 4/6 | 6/6 | 767/767 | 3 | big-pickle / big-pickle / big-pickle | `dc92bc3e55bcd3d699187ccd9fa898189458a287aae4d90ab96b4fee7ae69755` | 326.57 s | `AWAIT_APPROVAL` |
| `more_itertools_falsy_exc` | `more-itertools/more-itertools` | 6/10 | 10/10 | 753/753 | 3 | big-pickle / big-pickle / big-pickle | `0c69e8abaa8640b17135dffa49ef69c2304754bdb243467d39a95d43190e8bca` | 246.49 s | `AWAIT_APPROVAL` |
| `tomli_key_recursion` | `hukkin/tomli` | 4/5 | 5/5 | 17/17 | 3 | big-pickle / big-pickle / big-pickle | `a9016ddbb3a30ecb1432eecc4a805c95d040046310fdf05d9551b74d1d3126b2` | 150.19 s | `AWAIT_APPROVAL` |
| `markupsafe_striptags_spacing` | `pallets/markupsafe` | 4/5 | 5/5 | 36/36 | 3 | gemini-3.1-flash-lite / copilot-auto / big-pickle | `64ed3aee9092205bb482411a1dd3c64e707b09ae93ebd0cfc10c0b78d5b8d1ad` | 112.82 s | `AWAIT_APPROVAL` |
| `tomli_hex_escape` | `hukkin/tomli` | 2/3 | 3/3 | 16/16 | 5 | gemini-3.1-flash-lite / copilot-auto / big-pickle | `76b1218728401ae2bfbe81bf293bf4db934c23f61c851f8644c040df51922bb6` | 174.98 s | `AWAIT_APPROVAL` |

Totals: **6/6 targets verified, 4 independent repos, 20 recorded read-only role calls, 1,886 full-suite Docker tests passing, 0 approved, 0 source repos changed**.

`tomli_hex_escape` used five calls because the first repair edit did not match the source (rejected by the orchestrator) and the first review response failed schema validation; both were retried and accepted in round 2. For `markupsafe_striptags_spacing`, the sandbox image has no C compiler, so the optional C speedup extension is unavailable; the full-suite command deselected 17 speedup-parametrized variants and the speedups-only leak test (`pytest -k "not None and not test_markup_leaks"`), with the pure-Python implementation passing 36/36.

## Failed attempts and model disclosure

- `google/gemini-helium` produced no output within 90 s and 45 s probe timeouts.
- `google/gemini-3.6-flash` completed one real diagnosis, then hit the provider's free-tier daily request quota (429) in the earlier unfinished attempt.
- That failed attempt is preserved at `results/agentic_repair_gemini_attempt1/`.
- The first `more_itertools_replace_empty` suite attempt passed 6/6 targeted tests and adversarial review (`ACCEPT`), reached `AWAIT_APPROVAL` at the Patch Gate, and failed only `TestConcurrentTee.test_concurrent_consumers` (`RuntimeError: can't start new thread`) because `--pids-limit 64` capped thread creation. That failed attempt is preserved at `results/agentic_repair_suite_attempt1/`; the single test passed cleanly when re-run at `--pids-limit 128`.
- The first `markupsafe_striptags_spacing` multi-model run failed after diagnosis and repair because the allowlisted parametrized node ID `tests/test_markupsafe.py::test_escaping[markupsafe._native]` was rejected by the repo-guard regex (dots inside bracket parameters were not permitted). The regex was relaxed to allow dots in node parameters not spaces/semicolons, a test was added, and the failed attempt is preserved at `results/agentic_repair_suite_attempts/markupsafe_striptags_spacing_gate_node_id_attempt1/`.
- An earlier `tomli_hex_escape` attempt failed before the gate because the patch-gate `source` label exceeded 160 characters; the label was shortened and the attempt is preserved at `results/agentic_repair_suite_attempts/tomli_hex_escape_source_limit_attempt1/`.
- Per-role distinct models reduce single-model bias on two targets but all calls ran through the same OpenCode harness and orchestrator; this is not an independent audit or multi-model consensus claim.

## Evidence and verification

- `/agentic` renders the canonical run and the 6-target verified suite, including per-role models, accepted round, and all recorded calls.
- `/api/agentic-repair` returns the sanitized summary including `suite` and `model_calls`.
- `firebreak.evidence.verify_claim("agentic_repair")` recomputes the canonical run and returns `VERIFIED`.
- `firebreak.evidence.verify_claim("agentic_suite")` recomputes all 6 suite runs (**112 SHA-256 receipts**) and returns `VERIFIED`.
- `verify_claim("agentic_self_approval")` returns `CONTRADICTED`: no self-approval or source change occurred.
- `firebreak/evidence.py` replays hashes for the workflow state, trace, handoffs, patches, test results, gate result, and role responses, and checks trace/response consistency, per-role model matching, retry accounting, and read-only workspace preservation on every recorded call.

## Security boundaries and limits

- The model process is not OS-sandboxed. It runs locally through OpenCode against read-only snapshots with post-call tree fingerprints. The orchestrator applies typed edits; candidate execution is Docker-sandboxed.
- The workflow covers 6 pinned single-file defects across 4 repos; it is not a general monorepo or open-ended retrieval benchmark.
- No upstream merge, human approval, independent audit, or production use occurred.
- G7 remains pending; the portal and scripts do not authorize promotion.
