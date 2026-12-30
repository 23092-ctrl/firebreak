# Competitive upgrade plan

- **Date:** 2026-12-25
- **Scope:** focused post-Run-4 upgrade for the **2026-12-31 15:15 UTC** competition deadline.
- **Hardware/security boundary:** trusted local machine only; loopback bindings; no commit, push, deployment, tunnel, or video recording in this pass.
- **Status (final transformation pass):** Run 5 complete; Docker candidate sandbox, hardened containers, console Host/Origin guard, fresh repo artifacts, targeted/full tests, fresh browser check, and manifest/checksums current; see `docs/ZYRELYX_COMPETITIVE_TRANSFORMATION_REPORT.md`; **READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED**.

## 1. Core decision

The strongest judge-facing artifact is not a larger benchmark table. It is a **same-incident, same-candidate comparison** that holds the initial state and model proposal constant and changes only the control path:

1. A fixture production environment starts healthy, then receives `inventory v2` while `checkout v1` expects `qty`, producing real failures.
2. One captured proposal is sent unchanged to both arms.
3. The naive arm deploys it directly and checks only current traffic.
4. The Firebreak arm runs evidence checks, shadow replay, deterministic gate checks, approval handling, promotion, live recovery confirmation, and hash-chain verification.

The demonstration must show both a **blocked unsafe candidate** and an **allowed verified candidate**, using the real default local model where possible. Archived model output must be labeled as archived, not live.

## 2. Priority order

| Priority | Work | Acceptance | Current state |
|---|---|---|---|
| P0 | Correct backward-compatibility verification | A patch returning semantic errors (e.g. 409) against the old dependency must fail V6, not pass because it avoided 5xx | Implemented in `firebreak/shadow.py`; regression test added |
| P0 | Correct latent-defect interpretation | Historical 5xx-only claims audited without overwriting Run 4 evidence | Audit JSON generated; interpretation documented in `docs/BENCHMARK_INTEGRITY_AUDIT.md` |
| P0 | Reproducible same-candidate comparison | One command produces naive and Firebreak results from isolated copies of the same fixture and exact action hash | `python -m firebreak.compare --candidate both` completes with no leftover containers/networks |
| P1 | Judge-accessible comparison page | `/compare` renders both cases, exact candidate, naive regression, Firebreak checks/gate/approval/chain, and disclosures | `web/compare.html` and `/api/compare` implemented; fresh Chromium check in `results/browser_validation/result_final.json` passes with no unexpected errors |
| P1 | Demo and submission material | A 90-second script, technical script, evidence map, and updated submission/readiness docs agree with corrected metrics | Docs updated for comparison, scripted and model-generated repo evidence, clean rehearsal, internal red team, and browser validation; final consistency pass recorded in iteration log |
| P2 | Narrow local Git + pytest integration (implemented after plan) | Explicit allowlisted tests, temporary clone, exact patch/base binding, source untouched, stop at approval | Implemented and tested in `firebreak/repo_guard.py`, `tests/test_repo_guard.py`, `docs/REAL_REPO_INTEGRATION.md`; scripted Evidence set A plus model-generated Evidence set B; Docker sandbox became the default in the later transformation pass |
| P3 | Model-generated repository remediation (implemented after plan) | Local model output parsed under strict schema, candidate evaluated by shared repo guard, failure stages preserved, no fallback/approval/promotion | `firebreak/repo_llm.py`, `tests/test_repo_llm.py`, `results/repo_guard_llm/latest.json`, `docs/AI_GENERATED_REPOSITORY_REMEDIATION.md`; 5/5 parsed/4-of-4 tests/awaiting approval, 0 approved, tiny one-line fixture |
| P4 | Adversarial review and current-tree verification | Threat model, adversarial regressions, fresh default-Ollama rehearsal, refreshed browser validation, fresh 45-incident run, independent-review handoff | Internal 12-test red-team suite, clean 7/7 rehearsal, Run 5 Firebreak 15/15 vs naive 12/15 with 7 naive unsafe patches, fresh Chromium evidence, external-review package; **no independent external review performed** |

## 3. Explicit non-goals

- No broad framework rewrite, new cloud dependency, authentication system, or multi-tenant deployment.
- No falsified model output, hidden fallback, or selective reporting of failing runs.
- No change to fault definitions, seeds, scenario selection, or benchmark success definitions to improve a headline number. The latent/V6 change is a **correctness correction** and is reported as such.
- No overwrite of historical `results/run1`–`results/run4` artifacts. Corrections are additive and labeled.
- No claim that archived outputs are live model calls. Run 5 is a fresh current-tree 45-incident run, with the `server.py`-edited-during-run provenance caveat recorded explicitly; its benchmark-imported modules were unchanged.

## 4. Deliverables

- Code/tests: `firebreak/shadow.py`, `firebreak/latent.py`, `firebreak/compare.py`, `web/compare.html`, `firebreak/repo_guard.py`, `firebreak/repo_llm.py`, `firebreak/runtime.py`, `firebreak/server.py`, `docker/sandbox.Dockerfile`, and new/updated tests.
- Evidence: `results/compare/latest.json`, timestamped comparison artifacts, per-arm incident databases, `results/benchmark_audit/run4_schema_latent_audit.json`, scripted and model-generated repo artifacts under `results/repo_guard*`, clean rehearsal under `results/final_competitive_rehearsal/`, Run 5 under `results/run5/`, fresh repo artifacts under `results/repo_guard*`, and browser evidence under `results/browser_validation/result_final.json`.
- Documentation: `docs/BENCHMARK_INTEGRITY_AUDIT.md`, `docs/DEMO_SCRIPT_90S.md`, `docs/DEMO_SCRIPT_TECHNICAL.md`, `docs/DEMO_EVIDENCE_MAP.md`, `docs/AI_GENERATED_REPOSITORY_REMEDIATION.md`, `docs/RED_TEAM_THREAT_MODEL.md`, `docs/RED_TEAM_RESULTS.md`, `docs/EXTERNAL_RED_TEAM_REVIEW_PACKAGE.md`, `docs/SUBMISSION_PACKAGE_MANIFEST.md`, `docs/ZYRELYX_COMPETITIVE_TRANSFORMATION_REPORT.md`, this plan, and updates to README/submission/readiness/positioning/demo docs.

## 5. Final gate

Deliver only claims backed by an artifact and a command in `docs/DEMO_EVIDENCE_MAP.md`. Keep the final status **READY FOR LOCAL DEMO, PUBLIC DEPLOYMENT BLOCKED** unless new evidence and a separate security review justify more.
