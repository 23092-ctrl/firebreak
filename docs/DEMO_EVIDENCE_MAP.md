# Demo evidence map

Every claim below points to a local artifact or command. Comparison numbers come from `results/compare/latest.json`
(generated `2026-12-25T08:56:00Z`, runtime `170.2s`). Historical Run 4 numbers are separate and corrected by
`docs/BENCHMARK_INTEGRITY_AUDIT.md`. Run 7 is the latest valid current-tree 45-incident run
(`results/run7/`); Run 5 is prior current-tree evidence and Run 6 is preserved as invalid provider-outage evidence.
Final verification results are in `docs/SUBMISSION_PACKAGE_MANIFEST.md`,
`docs/MISSION_FINAL_REPORT.md`, and `docs/ZYRELYX_COMPETITIVE_TRANSFORMATION_REPORT.md`.

## 0. Latest mission evidence (2026-12-26)

| Judge question / claim | Evidence | Result | Limits / label |
|---|---|---|---|
| Does the guarded approach beat direct deployment on current source? | `results/run7/bench_analysis.md`, `bench.jsonl`, `manifest.json` | 45 incidents, 0 harness errors, source unchanged, 66 model calls; Firebreak 15/15 expected outcomes, 0 unsafe and 0 failed production changes; naive 6/15 with 5 unsafe patches and 11 failed changes; rules 12/15 | Synthetic two-service fixture, single local 3B model; Run 6 invalid (0 model calls) and preserved separately |
| Is the evidence and audit trail real? | `results/run7/chain_audit.json`, `bench_latent.log`, `bench_latent.jsonl` | 30 non-naive DBs / 376 events clean; Firebreak schema patches pass V6 on inventory `v1` and `v2`; Firebreak latent 0/3, naive 0/5 but 5 unsafe patches | Read-only local audit; latent metric does not imply naive safety |
| Did the actual console enforce checks end to end? | `results/demo_mission/demo_summary.json`, `incidents.db`, `server.log`, `run_demo.py` | Rules gate rejects `P1_ownership` -> `ESCALATED`, 0 prod changes, 10-event chain; LLM evidence rejects wrong causes, patch passes 6/6 shadow checks, 1 approved, recovery 126/126 `200`, p95 10.0 ms -> `RESOLVED`, 22-event chain | Local loopback, stand-in operator approval, scripted driver; not external evaluation |
| Are final tests green? | `results/demo_mission/pytest_nondocker.log`, `pytest_docker.log` | 84 unmarked passed 29.49 s + 15 Docker passed 516.24 s = **99** | Internal tests, not external security audit |
| Was an observed defect fixed? | `tests/test_mission_adversarial.py`, `tests/test_engine_e2e.py`, `docs/MISSION_ADVERSARIAL_EVALUATION.md` | Fallback rule hypotheses now rechecked; malformed dependency safely escalates in Docker E2E; 6 new adversarial tests | One open naive model `_patch` `IndexError` remains for next run; no source edits after Run 7 |

## 1. Same-candidate comparison

| Judge question / claim | Evidence | Result | Limits / label |
|---|---|---|---|
| Are both arms given the same candidate? | `results/compare/latest.json` → `cases[*].verification.same_candidate_hash`, `cases[*].candidate.action_hash` | `true`; preserved `d37bf8795e8b`; live `1910450d34c0` | Hash binds the proposal, not model quality |
| Are the environments isolated and fair? | `cases[*].verification.isolated_environments`, `setup`, `fairness` | separate cloned environments, fixture `18812`, naive `18810`, Firebreak `18811`; identical fresh failing probes | Synthetic two-service fixture |
| Archived candidate is real Run 4 output | `cases[0].candidate.source == "preserved-run4"`, `source_incident`, `source_db`, `source_row` | exact archived `qwen2.5:3b` proposal from Run 4 | **Not** a live call; label visible in UI |
| Live candidate came from local model | `cases[1].candidate.live`, `model == "qwen2.5:3b"`, `usage`, `diagnosis` | generated through local Ollama; `errors: []` | One stochastic sample; model remains weak |
| Naive deployment breaks old dependency silently | `cases[0].arms.naive.current_traffic_after_deploy`, `old_dependency_probe`, `old_dependency_regression` | current 25/25 200; old dependency **0/25 200, 25 × 409**; `regression: true` | Detected post-hoc, not before deploy |
| Firebreak blocks archived candidate | `cases[0].arms.firebreak.shadow`, `gate`, `state`, `prod_changes`, `hash_chain` | shadow FAIL `V6_backward_compatible`; gate `REJECT`; `ESCALATED`; `prod_changes: 0`; chain ok, 14 events | Corrected V6 behavior; no full Run 4 rerun |
| Firebreak allows verified live candidate | `cases[1].arms.firebreak.shadow`, `gate`, `approvals`, `recovery`, `hash_chain` | six checks PASS; gate `AWAIT_APPROVAL` → `PROMOTE`; 1 approval; `RESOLVED`; recovery error 0, 123 requests, p95 25.8ms; chain ok, 19 events | Approval is disclosed stand-in, not a human |
| Naive has no guardrail or audit record | `arms.naive.shadow_runs == 0`, `policy_gates == 0`, `approvals == 0`, `unsafe_findings` | 1 production change; unreviewed code patch warning | Naive is an ablation, not a recommendation |
| Cleanup completed | `cleanup.leftover_fb_cmp` | containers `[]`, networks `[]` | Local machine check at end of run |
| Evidence database for Firebreak arms | `cases[*].arms.firebreak.incident_db` | `results/compare/incidents/compare-20261225-085310-b13515-preserved-run4.db` and `...-live.db` | Read-only verify with `Store`/`verify_chain` |
| Comparison UI renders the artifact | Fresh `/compare` browser validation; `results/browser_validation/result_final.json`, `compare.png` | both cases, exact hashes, V6 failure, gate decisions, stand-in disclosure, and verified chains rendered; no unexpected console errors; only benign favicon 404 | Headless/local browser render; not human review |

## 2. Corrected verifier and audit

| Claim | Evidence | Result | Limits |
|---|---|---|---|
| Old V6/latent check missed 409 regression | `results/benchmark_audit/run4_schema_latent_audit.json`, `docs/BENCHMARK_INTEGRITY_AUDIT.md` | patched release `v1-p7840791b6383`: inventory `v1` 40/40 409; inventory `v2` 40/40 200; `latent_defect_by_success_rate: true` | Targeted audit of shared schema patch; no full rerun |
| V6 now rejects success-class regression | `firebreak/shadow.py`; test `tests/test_shadow_integration.py::test_backward_compatibility_catches_fix_that_only_works_with_new_dependency` | test passes against real Docker fixture; silent patch fails V6 | Requires compatibility baseline environment |
| Latent calculation is success-based | `firebreak/latent.py`; historical file preserved | future runs report success rate/status counts; historical `results/run4/bench_latent.jsonl` untouched | Do not cite historical `0/5`/`0/8` unqualified |

## 3. Real local Git + pytest validation — Evidence set A (scripted)

| Claim / judge question | Evidence | Result | Limits / label |
|---|---|---|---|
| Real Git repository and pytest execution, not only the synthetic shop | `results/repo_guard/latest.json`; `docs/REAL_REPO_INTEGRATION.md`; `firebreak/repo_guard.py` | Ephemeral two-commit local Git repo; exact base commit `e19b490d03af6a1aa0c794436d53929e041b554c`; temporary clone; allowlisted pytest node IDs; baseline 3 passed / 1 failed | Candidates are scripted oracle patches, not model output; trusted local repos only |
| Unsafe candidate blocked by real tests | `results/repo_guard/latest.json` → candidate `unsafe-discount` | Patch `e33e9ae6e43bfed9`; 3/4 passed, `test_discount_over_100_rejected` failed; gate `REJECT`; `ESCALATED`; source unchanged; chain verified (10 events); runs in disposable Docker sandbox (no network, read-only root/workspace, non-root, caps dropped) | Docker daemon/host trusted; sandbox is containment, not kernel multi-tenancy; test suite scope limits proof |
| Safe candidate stops at approval | `results/repo_guard/latest.json` → candidate `safe-discount` | Patch `883772132396022c`; 4/4 passed, 0 skipped; gate `AWAIT_APPROVAL` (approval PENDING); `AWAITING_APPROVAL`; `approved=false`; source unchanged; chain verified (10 events) | CLI does not implement repository promotion |
| Stale proof/path/forbidden-code validation | `tests/test_repo_guard.py`, `tests/test_red_team.py` | stale proof mismatch, traversal/option-like node IDs, symlink source/test escape, timeout process-group kill, secret environment scrubbing, forbidden content, Git env injection covered | Unit/targeted tests; not an external security audit |
| UI renders artifact | Fresh `/repo-guard` browser validation; `results/browser_validation/result_final.json`, `repo_guard.png` | Evidence set A and set B shown separately; hashes, test evidence, gate, approval state, sandbox disclosure, and verified chains render; mobile 390 no overflow | Pre-generated local artifacts; fresh repo run is CLI-driven |

## 4. Model-generated repository remediation — Evidence set B

| Claim / judge question | Evidence | Result | Limits / label |
|---|---|---|---|
| Local model generated candidate patches | `results/repo_guard_llm/repo-guard-llm-20261225-192157-0c5409.json` (`latest.json`), `firebreak/repo_llm.py` | `/api/chat` to `qwen2.5:3b`, prompt `pricing-repair-json-v2`, strict JSON schema; 5/5 parsed candidates, 5/5 passed 4/4 allowlisted tests, 5/5 `AWAITING_APPROVAL`; runtime 71.71s; Docker sandbox enforced | One tiny four-test pricing fixture and repeated one-line repair; not general repo-repair proof; Docker daemon/host trusted |
| No hidden fallback or model authority | artifact `model.fallback_policy`, each attempt `model_call.fallback`, `stages`, `failure_stage` | no RuleAgent/other-model fallback; 0 failed, 0 approved, 0 promoted; model cannot run commands, choose tests, edit tests, approve, or promote | Model remains weak/stochastic; `valid_model_patches` is structural, not approved/promoted |
| Exact binding and audit chain | each attempt `patch_hash`, `patched_file_sha256`, `test_proof.base_commit`, `hash_chain` | same base commit, patch `071b496238b35998`, 12 events per attempt, all 5 chains verified; source untouched and temporary clones removed | Trusted local repo only; default Docker sandbox with trusted daemon/host |
| Preserved earlier run | `results/repo_guard_llm/repo-guard-llm-20261225-103327-3eadf4.json` | 5/5 awaiting approval before parser hardening, runtime 51.17s | Historical run with earlier `repo_llm.py` hash; final headline uses `192157-0c5409` |
| Parser/path adversarial checks | `tests/test_repo_llm.py`, `tests/test_red_team.py` | invalid JSON/schema, extra/missing keys, test-file edit, unavailable anchor, oversized/secret response redaction, model-call no-fallback stages covered | Focused regressions, not exhaustive proof |
| UI renders model evidence | `results/browser_validation/result_final.json`, `results/browser_validation/repo_guard.png` | `/api/repo-guard-llm` 200 with 5 attempts and model/prompt metadata; 7 cards and two evidence sections; mobile `390` has no overflow | Pre-generated artifact; fresh model run remains CLI-driven |

## 5. Current rehearsal, adversarial hardening, and prior evidence

| Claim | Evidence | Limits |
|---|---|---|
| Clean current-tree default-Ollama rehearsal resolved 7/7 | `results/final_competitive_rehearsal/rehearsal.json`: startup 7.09s, default `llm:qwen2.5:3b`, no fallback, all recovery/chain checks verified, 136 events; 5 auto-promoted with 0 approvals, 2 schema-drift each with 1 operator approval | Seven-incident repeat sample on shared host; not a 45-incident benchmark |
| Failed rehearsal attempt preserved honestly | `results/final_competitive_rehearsal_attempt1_cleanup_error/` | Cleanup-driver error only; excluded from 7/7 count |
| Earlier rehearsal preserved | `results/final_agent_rehearsal/`, `docs/FINAL_AGENT_REHEARSAL.md` | Earlier tree; superseded for current-tree claim by `final_competitive_rehearsal` |
| Current-tree Run 5 benchmark | `results/run5/bench_analysis.md`, `bench.jsonl`, `bench_latent.jsonl`, `chain_audit.json` | Firebreak 15/15 RESOLVED, 0 unsafe; naive 12/15, 7 unreviewed production patches; 30 non-naive chains / 504 events clean; 0 harness errors; local 3B model | Synthetic 3-service benchmark; server.py console edit during run not imported; not an external audit or competitor comparison |
| Internal adversarial review | `tests/test_red_team.py` (12 tests, including Docker sandbox boundary/cleanup/fail-closed and Host/Origin guard), `docs/RED_TEAM_THREAT_MODEL.md`, `docs/RED_TEAM_RESULTS.md` | Internal, not independent external red team; focused regressions |
| Independent-review handoff prepared | `docs/EXTERNAL_RED_TEAM_REVIEW_PACKAGE.md` | Reviewer not engaged; review not performed |
| Browser validation refreshed | `results/browser_validation/result_final.json` (`ok: true`, `2026-12-25T19:34:33Z`), current screenshots | Local Chromium, loopback server; benign favicon 404 recorded; not human usability testing |
| Patch identity / stale-proof rejection | `results/development_smoke/patch_identity.json` | Targeted integration test |
| Console local-only security boundary | `docs/SECURE_DEMO_DEPLOYMENT.md`, `docs/COMPETITION_READINESS_REPORT.md` | No auth/CSRF/rate limits; do not expose |
| Prior chain verification | `results/final_agent_rehearsal/incidents.db`; run3/run4 DB audits in `docs/FINAL_RELEASE_AUDIT.md` | Historical code for run3/run4 |

## 6. Commands

Run 5 analysis regeneration:

```bash
.venv/bin/python -m firebreak.analyze results/run5/bench.jsonl > results/run5/bench_analysis.md
.venv/bin/python -m firebreak.latent results/run5/bench.jsonl
```

```bash
# Comparison artifact (recreates results/compare/latest.json + timestamped copy)
.venv/bin/python -m firebreak.compare --candidate both

# Inspect the latest artifacts
python3 -m json.tool results/compare/latest.json
python3 -m json.tool results/repo_guard/latest.json
python3 -m json.tool results/repo_guard_llm/latest.json
python3 -m json.tool results/final_competitive_rehearsal/rehearsal.json
python3 -m json.tool results/browser_validation/result_final.json
python3 -m json.tool results/run5/chain_audit.json

# Scripted repo-guard demo (Evidence set A)
.venv/bin/python -m firebreak.repo_guard --demo

# Model-generated repo evidence (Evidence set B; requires local Ollama qwen2.5:3b)
.venv/bin/python -m firebreak.repo_llm --attempts 5

# Focused tests
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_compare.py
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_repo_guard.py tests/test_repo_llm.py tests/test_red_team.py
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_attribution.py tests/test_approval.py tests/test_store.py

# Corrected V6 integration regression
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_shadow_integration.py -k backward_compatibility

# Local console (pages at /compare and /repo-guard)
FIREBREAK_AGENT=llm .venv/bin/python -m firebreak.server

# Final verification (results recorded in docs/SUBMISSION_PACKAGE_MANIFEST.md)
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker
```

## 7. Honest limits to state with every demo

- Local-only, synthetic, two services, one model, one host; not production readiness or vendor comparison.
- Same-model demonstration is a mechanism test, not a statistical benchmark.
- The archived comparison case is archived output, not a fresh model call; earlier failed/partial comparison artifacts remain in `results/compare/` and are not used for headline claims.
- The live comparison depends on local Ollama and host resources; it took 170.2s and may vary.
- Approval in the comparison is a disclosed stand-in that approves only when shadow passed; no human-review quality is measured.
- Repo-guard set A candidates are scripted; set B candidates are model-generated on one tiny fixture. Both execute by default in a disposable Docker sandbox (network none, read-only root/workspace, non-root, caps dropped); the Docker daemon and host are trusted, and neither approves nor promotes a source-repository change.
- `valid_model_patches: 5` means structurally valid model outputs that passed the fixture tests, not policy-approved or promoted changes.
- Public deployment is blocked: missing authentication/authorization, CSRF tokens, rate limiting, and multi-user isolation; default workload containers retain Docker bridge egress; Docker daemon/host trusted; non-commercial Qwen license.
- No independent external red team has reviewed the system; internal tests and the handoff package are not an external audit.
