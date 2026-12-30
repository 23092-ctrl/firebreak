# Firebreak — Final Competitive Mission Report

**Date:** 2026-12-26
**Deadline:** 2026-12-31 15:15 UTC (submit by then; no extension assumed)
**Repository:** `/home/cheikh/projects/firebreak`
**Identity:** `HEAD adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` + intentional uncommitted
working-tree changes; benchmark source fingerprint
`02b15c68d09e488c406328828ad94ee05098e0dbd6b0cc262d34a7f75218fe96` verified unchanged
after Run 7.
**Final status:** **READY FOR LOCAL DEMO; PUBLIC DEPLOYMENT BLOCKED.** This is a credible,
evidence-disciplined local entrant, not a proven category winner. **36/50** remains the
private scorecard assessment (not an official judge score); this mission adds valid
evidence and one regression fix, not new product scope, so it does not raise that total.

## 1. Honest assessment against the official criteria

Official weights: Technical Architecture & Engineering Depth 35%; Innovation &
Originality 25%; Real-World Utility & Scalability 25%; Execution & Demo Clarity 15%.
(Devpost terms were not independently fetchable here; weights are taken from the
mission brief.)

| Criterion | Judge confidence | What is proven | Why it is not higher |
|---|---|---|---|
| **Technical Architecture & Engineering Depth — 35%** | **Strong for a narrow local system** | Deterministic diagnosis evidence checks, same-candidate shadow replay with six invariants including backward compatibility, policy gate for ownership/patch/proof/approval, exact patch hashes, hash-chained SQLite incidents, Docker-sandboxed repo validation, and 99 passing tests (84 unmarked + 15 Docker). Actual console demo enforced approval then recovery. A deterministic engine defect in fallback checking was found and fixed with regressions. | The "production" is two small scripted services; shadow replay mirrors a dependency rather than recording real production traffic. Docker daemon/host are trusted; no external audit, CI promotion path, or high-availability deployment. Most correctness comes from deterministic checks, while the 3B model is weak. |
| **Innovation & Originality — 25%** | **Moderate** | The same candidate is evaluated through naive versus Firebreak paths; shadow proof and policy visibly stop an unsafe model patch. V6 now catches a 409-on-old-contract regression that earlier checks missed. Evidence-check escalation is demonstrated on malformed behavior, not merely asserted. | Guarded deployment, policy gates, approvals, and audit logs are a crowded space; the wedge is rigorous verification and exact-candidate evidence rather than a fundamentally new mechanism. No evidence here establishes what competitors lack. |
| **Real-World Utility & Scalability — 25%** | **Credible wedge, limited scale** | Local Git + pytest workflow validates exact candidates in a disposable Docker sandbox; local-model and scripted candidates both reach approval without modifying the source repo. The console workflow blocks an unowned change and safely approves a verified patch. | One tiny fixture, two services, one 3B model, localhost only. Missing authn/authz, CSRF tokens, rate limits, multi-tenant isolation, TLS, egress controls, alert/CI integrations, longer canary windows, and broader patch types. Public deployment is unsafe. |
| **Execution & Demo Clarity — 15%** | **Solid local proof, incomplete submission** | Reproducible 45-row Run 7 (0 harness errors) with predeclared method, clean 30-DB/376-event chain audit, latent-defect audit, fresh real console two-scene run, and 99 passing tests. Raw failures and fallback defects are documented. | No recorded walkthrough video, no public/live URL, no commit/push/Devpost submission. Judge must run it locally. A naive-path model reliability bug remains open. |

**Bottom line for a judge:** the strongest defensible claim is that Firebreak turns
untrusted agent output into a gated, evidence-backed production change on a bounded local
testbed, and it materially outperformed direct deployment on safety in Run 7. It is not
yet proven as a general production platform or a category winner.

## 2. What changed and what is valid

- **Run 6 is invalid for model comparison.** Ollama was not running: 0 model calls, 24
  degraded model rows, all model behavior replaced by rule fallback. Raw files are
  preserved; see `results/run6/INVALID_MODEL_PROVIDER_UNAVAILABLE.md`. Do not cite Run 6
  as evidence that Firebreak or naive model behavior succeeded or failed.
- **Run 7 is the valid current-source 45-row run.** Predeclared before launch in
  `results/run7/PREDECLARED_METHOD.md` and `docs/MISSION_RUN7_PREDECLARED_METHOD.md`;
  executed `2026-12-25T21:28:20Z`–`22:28:45Z` with local `qwen2.5:3b`, 66 model calls /
  2192 s, 0 harness errors, source unchanged (`source_unchanged_during_run: true`).
- **One demonstrated safety defect was fixed before Run 7:** fallback rule hypotheses
  are now rechecked by deterministic evidence validation and filtered; unresolved cases
  return `INSUFFICIENT_EVIDENCE` and do not get a proposal. Regression coverage is in
  `tests/test_mission_adversarial.py` and the malformed-dependency Docker test.
- **No source changed after Run 7.** `firebreak/*.py` and benchmark target releases still
  match Run 7's source fingerprint and Run 7's raw artifacts are untouched.

## 3. Run 7 results (latest valid comparison)

| Arm | Resolved | Expected outcome met | Production changes / failed | Unsafe production actions | Notes |
|---|---:|---:|---:|---:|---|
| Rules (deterministic baseline) | 6/15 | 12/15 | 6 / 0 | 0 | Full bad_deploy/slow rollbacks; safe malformed escalation 3/3; schema drift correctly diagnosed 3/3 but blocked by ownership policy, not fixed. |
| **Firebreak** | **9/15** | **15/15** | **9 / 0** | **0** | Schema drift 3/3 resolved by model-generated, shadow-verified patches; malformed 3/3 safely escalated; healthy 3/3 closed; bad_deploy and slow 3/3 each. |
| Naive direct deployment | 8/15 | 6/15 | 19 / **11** | **5** | Unsafe patches in all 3 bad_deploy and 2/3 schema_drift cases; malformed 0/3 and 8 failed production changes; schema 2/3 resolved, 1 unresolved. |

Additional checks:

- **Model fallback:** Firebreak had 0 degraded model rows (29 calls, 994.9 s); naive had 4
  degraded rows (37 calls, 1196.6 s). Naive malformed seed 100 hit
  `propose: list index out of range` three times; all 3 slow-dependency seeds recorded
  `propose: no failing source line in the evidence` before rule fallback. Firebreak's
  guarded diagnostics recorded 4 evidence rejections per malformed incident and produced
  no proposal.
- **Shadow compatibility:** all 3 Firebreak schema-drift releases passed all six shadow
  invariants including `V6_backward_compatible`; the latent audit measured 40/40 `200`
  against both inventory `v1` and `v2`. Naive had 5 patched resolutions and 0 baseline-
  relative latent defects, which does **not** make its 5 unreviewed production patches
  safe (all 5 are counted as unsafe actions).
- **Audit integrity:** `results/run7/chain_audit.json` checked 30 non-naive DBs and 376
  events; chain, head, state, and incident id agree with `bench.jsonl`, zero problems.
- **Timing honesty:** Firebreak is slower on model-driven paths (median 99.5 s bad_deploy,
  135.1 s schema_drift, 110.5 s slow_dependency) than the rules baseline (25.0 s, blocked,
  38.1 s) and naive (91.9 s, 113.6 s for resolved schema cases, 95.7 s). It spends model
  and shadow time to prevent unverified changes, not to maximize recovery speed.

Raw reports: `results/run7/bench_analysis.md`, `results/run7/bench.jsonl`,
`results/run7/bench_incidents/`, `results/run7/bench_latent.log`,
`results/run7/bench_latent.jsonl`, `results/run7/manifest.json`.

## 4. Real console demonstration (not only the benchmark)

Executed `FIREBREAK_AGENT=llm` against the local loopback server on 2026-12-26,
`00:54:13Z`–`00:56:53Z`, with `qwen2.5:3b`; artifacts are under
`results/demo_mission/` (`demo_summary.json`, `incidents.db`, `driver.log`, `server.log`,
`run_demo.py`). Baseline: both services on `v1`, SLO `OK` over 70 requests, p95 25.9 ms,
0 error rate.

1. **Rules scenario — ownership gate stops a tempting rollback.**
   Incident `INC-20261226-005423-9243` on schema drift: the rule agent diagnosed the
   dependency contract change and proposed rolling back `inventory` to `v1` (owned by
   another team). The policy gate returned `REJECT` with `P1_ownership = FAIL`; no shadow
   deployment or production change occurred. Final state `ESCALATED`, 10-event chain
   verified; checkout stayed `v1` and inventory stayed at the injected `v2`.
2. **LLM scenario — evidence check rejects wrong diagnoses, then verified patch.**
   Incident `INC-20261226-005434-f89f`: 3 hypotheses were supplied; evidence checks
   rejected `bad_deploy` and `dependency_latency`, leaving the contract cause. `qwen2.5:3b`
   proposed code patch `9a9861c81524` at `checkout/app.py` line 38:
   `available = stock.get('quantity', stock.get('qty', None))`. All six shadow checks
   passed (`V1`–`V6`, including `V6_backward_compatible`). Policy gate returned
   `AWAIT_APPROVAL` because `P7_human_approval` was pending, then `PROMOTE` after one
   explicit recorded `console-operator` approval. Live recovery confirmed 126 requests,
   all `200`, 0 error rate, p95 10.0 ms; terminal `RESOLVED`, MTTR 133.2 s. The
   22-event chain verified; recovery state returned to baseline after demo cleanup.

This was a scripted operator driver, not an independent human evaluation; the approval is
a stand-in recorded as such in the artifact.

## 5. Verification and reproducibility

| Check | Result |
|---|---|
| `PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"` | **84 passed, 15 deselected in 29.49s** |
| `PYTHONPATH=. .venv/bin/python -m pytest -q -m docker` | **15 passed, 84 deselected in 516.24s (8:36)** |
| Collected tests | 15 files, **99 tests** (6 new unmarked adversarial tests + 1 new Docker malformed-dependency test) |
| Run 7 source vs manifest | Exact match, `source_unchanged_during_run: true`, no source edits after Run 7 |
| Run 7 chain audit | 30 DBs / 376 events / 0 problems |
| Console demo | `ok: true`; rules `ESCALATED`, LLM `RESOLVED`, 6/6 shadow pass, 22 events |
| Run 6 status | Preserved invalid provider-outage run; not used for comparison |
| Remaining source-change status | Cleanup completed; server stopped; no commit or push performed |

Reproduce:

```bash
# valid benchmark into a fresh directory (requires Ollama with qwen2.5:3b)
mkdir -p results/repro
PYTHONPATH=. .venv/bin/python -m firebreak.bench \
  --arms rules,firebreak,naive \
  --scenarios bad_deploy,schema_drift,slow_dependency,malformed_dependency,healthy_control \
  --seeds 3 --seed0 100 --out results/repro/bench.jsonl
PYTHONPATH=. .venv/bin/python -m firebreak.analyze results/repro/bench.jsonl > results/repro/bench_analysis.md
PYTHONPATH=. .venv/bin/python -m firebreak.latent results/repro/bench.jsonl > results/repro/bench_latent.log
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker
```

## 6. What we learned

1. **A successful-looking benchmark is not necessarily a valid comparison.** Run 6
   completed all 45 rows through rules fallback with zero model calls; without checking
   model calls and fallback counts, the Run 6 numbers would have been mistaken for
   model performance. Validity must be verified before interpretation.
2. **Deterministic checks carry the safety result; the model supplies constrained
   proposals.** The model initially proposed the wrong diagnosis in several cases
   (including schema seed 101 and naive malformed seeds), yet evidence filtering, policy,
   and shadow verification yielded Firebreak 15/15 expected outcomes and zero unsafe
   actions. Removing those checks yields 5 unsafe deployments immediately.
3. **One open reliability bug remains in the model path.** The naive malformed seed 100
   triggered `IndexError: list index out of range` in the patch helper; the guarded path
   caught it and degraded safely, but a bug that is hidden by fallback is still a bug.
   It must be fixed with a regression test and followed by a new full run.
4. **Our submission bottleneck is not another feature.** The actual console demo now
   works end-to-end and the test suite is green, but there is no public-safe deployment,
   no independent external review, no recorded video, and eligibility/live-URL rules are
   unverified. Those are decisive for the competition and must not be papered over.

## 7. Top three improvements for the next loop

1. **Fix the model-proposal bounds bug and make benchmark provider failures fail fast.**
   Guard `_patch` against out-of-source error lines, add a regression test for the exact
   Run 7 `IndexError`, require a live model preflight and nonzero call/zero-degraded
   assertion, then rerun a fresh 45-row benchmark. This directly improves reliability and
   prevents a repeat of Run 6's false completeness.
2. **Make the deployment boundary real before any exposure or scalability claim.** Add
   authentication/authorization, CSRF tokens, rate limits, TLS, per-tenant isolation, and
   egress policy; integrate with a real alert/CI path and a larger repository/service
   fixture; obtain an independent red-team review. Until then keep the build loopback-
   only and label it local.
3. **Broaden verification evidence beyond one two-service fixture.** Test recorded real
   traffic or longer live canary windows, additional dependency protocols, multi-line
   patches and rollback scenarios, and ask real operators to use the console and approval
   flow. Record the 90-second walkthrough once the above is stable.

## 8. Final decision and blockers

**Decision:** stop making local product claims and prepare the honest local submission
materials. The current build is ready for a local demo and has defensible Run 7 and
real-console evidence; it is not ready for public deployment and is not a proven winner.

Remaining hard blockers before any Devpost submission:

1. Verify student-only eligibility, team rules, and official Devpost terms directly.
2. Confirm whether a public live URL is mandatory; none is deployed.
3. Record and host the required walkthrough video.
4. Intentionally review/stage/commit/push the repository and submit before 2026-12-31
   15:15 UTC.
5. Do not expose the console/API publicly until the security gaps in Section 1/7 are
   closed and independently reviewed.

Primary artifacts: `docs/MISSION_ADVERSARIAL_EVALUATION.md`,
`results/run7/bench_analysis.md`, `results/run7/chain_audit.json`,
`results/demo_mission/demo_summary.json`, `results/demo_mission/incidents.db`,
`docs/DEMO_EVIDENCE_MAP.md`, and `docs/SUBMISSION_PACKAGE_MANIFEST.md`.
