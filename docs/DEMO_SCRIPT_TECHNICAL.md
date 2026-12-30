# Technical demo script (2–4 minutes)

**Audience:** technical judges and reviewers.  
**Claim demonstrated:** Firebreak binds a proposal to its exact candidate, replays it against captured traffic in an isolated copy, enforces a deterministic gate outside the model, and records the path in a hash chain.  
**Caveat:** local single-user demo; synthetic two-service environment; the live model is local `qwen2.5:3b` on CPU; comparison approvals are disclosed stand-ins; repo-guard shows scripted Evidence set A and model-generated Evidence set B on a tiny fixture; candidates execute in a default Docker sandbox (network disabled, read-only, resource limited) with the Docker daemon trusted.

## 1. What is on screen

- **Console:** `http://127.0.0.1:8080/` — production state, chaos controls, incident timeline, shadow checks, gate/approval state, audit chain.
- **Comparison:** `http://127.0.0.1:8080/compare` — the same candidate applied to naive direct deployment and the Firebreak path, in fresh isolated environments.
- **Repository proof:** `http://127.0.0.1:8080/repo-guard` — real local Git + pytest candidate validation with scripted Evidence set A (`results/repo_guard/latest.json`, `/api/repo-guard`) and model-generated Evidence set B (`results/repo_guard_llm/latest.json`, `/api/repo-guard-llm`).
- **Raw artifacts:** `results/compare/latest.json`, `results/repo_guard/latest.json`, `results/repo_guard_llm/latest.json`, `results/final_competitive_rehearsal/rehearsal.json`, `results/run5/bench_analysis.md`, `results/browser_validation/result_final.json`.

Start the console only on loopback:

```bash
FIREBREAK_AGENT=llm .venv/bin/python -m firebreak.server
```

The comparison can be regenerated offline from the demo console with:

```bash
.venv/bin/python -m firebreak.compare --candidate both
```

Throughput: the final both-candidate run took 170.2s on the local machine. It starts loopback fixture/arm containers, destroys them, and leaves no Firebreak comparison containers or networks.

Generate the scripted repository proof (Evidence set A) with:

```bash
.venv/bin/python -m firebreak.repo_guard --demo
```

Generate the model-generated repository proof (Evidence set B, requires local Ollama) with:

```bash
.venv/bin/python -m firebreak.repo_llm --attempts 5
```

The fresh Evidence set B artifact is `results/repo_guard_llm/repo-guard-llm-20261225-192157-0c5409.json` (`latest.json`), so no rerun is needed for a demo; it runs in the default Docker sandbox.

## 2. Walkthrough (technical)

### A. Mechanism and fixture

1. Show `firebreak/compare.py`: both arms receive identical initial production specs and captured failure logs from the same fixture; isolated clones are used so one arm cannot influence the other.
2. Show isolated environments and ports in the artifact:
   - fixture `127.0.0.1:18812`
   - naive arm `127.0.0.1:18810`
   - Firebreak arm `127.0.0.1:18811`
3. Explain why a 200 on current traffic is insufficient: the old dependency contract may return later.

### B. Archived Run 4 candidate (`d37bf8795e8b`)

1. Candidate: `checkout/app.py` line 38, `available = stock.get('quantity', 0)`.
2. Naive arm: one direct production change; current-traffic probe `25/25` 200; post-hoc old-inventory `v1` probe `0/25` success (`25 × 409`).
3. Firebreak arm:
   - evidence check rejects nothing, but shadow replay fails `V6_backward_compatible`;
   - deterministic gate decision `REJECT`;
   - production changes `0`, approvals `0`, incident state `ESCALATED`;
   - hash chain verifies.
4. Explain the why: baseline compatibility `200`, candidate compatibility `409`. The old check looked only for 5xx, so this was a real missed regression, now fixed.

### C. Live local candidate (`1910450d34c0`)

1. Show candidate line 38 ternary that preserves `quantity` and `qty` paths.
2. Naive arm: direct deploy, current `25/25`, old dependency `25/25`, no shadow/gate/approval/audit record.
3. Firebreak arm: evidence check, shadow replay all six invariants PASS (including backward compatibility), gate `AWAIT_APPROVAL` then `PROMOTE`, one disclosed stand-in approval, one production change, live recovery confirmed, hash chain verified (19 events).
4. Explain what approval does and does not mean: stand-in auto-operator approves only after shadow PASS; this demonstrates gate mechanics, not human review quality.

### D. Real local Git + pytest validation (two evidence sets)

1. Open `/repo-guard`. **Evidence set A (scripted oracle)** comes from `results/repo_guard/latest.json`: base commit `e19b490d03af`, baseline 3 passed / 1 failed (`test_discount_applied`), two labelled scripted candidates.
2. `unsafe-discount` patch `e33e9ae6e43bfed9`: 3/4 tests pass, `test_discount_over_100_rejected` fails → gate `REJECT`, state `ESCALATED`, source unchanged, chain verified.
3. `safe-discount` patch `883772132396022c`: 4/4 tests pass, 0 skipped → gate `AWAIT_APPROVAL`, state `AWAITING_APPROVAL`, `approved=false`, source unchanged, chain verified.
4. **Evidence set B (model-generated)** comes from `results/repo_guard_llm/latest.json`: local `qwen2.5:3b` via fixed prompt `pricing-repair-json-v2` and strict schema; 5/5 attempts parsed, 5/5 passed 4/4 allowlisted tests, 5/5 stopped at `AWAITING_APPROVAL`, 0 approved, 0 promoted, no fallback, all 12-event chains verified, source untouched, temp clones removed. Show model digest, prompt hash, per-attempt stage and raw-response/redaction fields.
5. Explain exact binding: temporary clone at exact base commit, patch/diff hash bound to test proof, allowlisted pytest node IDs only, deterministic gates, no fabricated approval, source-repo fingerprint unchanged. State clearly that set A is scripted, set B is model-generated on one tiny fixture, `valid_model_patches` means structurally valid (not approved/promoted), and candidate code executes in the default Docker sandbox (not in host mode).

### E. Audit and boundaries

- Show hash-chain verification fields/events and `incident_db` path.
- Mention Run 4 audit: `results/benchmark_audit/run4_schema_latent_audit.json`; historical artifacts preserved. Then cite current-tree Run 5 (`results/run5/`): Firebreak 15/15, naive 12/15 with 7 unreviewed production code patches, 0 harness errors, 30 verified non-naive chains; note the server.py-during-run provenance caveat.
- Mention limits: Docker containers execute model-generated shadow code with hardened ordinary container isolation; no auth, CSRF token, or rate limits (only Host/Origin browser-mutation hardening); do not expose the console; Qwen license is non-commercial; repo-guard executes scripted and model-generated candidate code in the default Docker sandbox inside a trusted local clone, and does not protect against a malicious Docker daemon or untrusted repositories.
- Mention attribution fix: internal RuleAgent fallbacks are now recorded as `rules(fallback)` on diagnosis/proposal events, not as model output; old artifacts are unchanged because old events lacked that provenance.
- Mention clean current-tree default-Ollama rehearsal: `results/final_competitive_rehearsal/rehearsal.json` — 7/7 RESOLVED, no fallback, all recovery/chain checks verified (136 events). Mention internal red-team tests and that independent external review is still **not performed** (`docs/EXTERNAL_RED_TEAM_REVIEW_PACKAGE.md`).

## 3. Verification commands

```bash
# Unit/comparator tests
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_compare.py

# Current non-Docker suite (74 passed, 14 deselected in final verification)
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"

# Full Docker integration suite (slow)
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker

# Repository guard demo/tests (scripted set A and model-generated set B)
.venv/bin/python -m firebreak.repo_guard --demo
.venv/bin/python -m firebreak.repo_llm --attempts 5
.venv/bin/python -m pytest -q tests/test_repo_guard.py tests/test_repo_llm.py tests/test_red_team.py
.venv/bin/python -m pytest -q tests/test_attribution.py tests/test_approval.py tests/test_store.py

# New comparison (Docker, local Ollama for live; preserve archived candidate)
.venv/bin/python -m firebreak.compare --candidate both

# Inspect key fields
python3 -m json.tool results/compare/latest.json | less

# Historical latent audit artifact
python3 -m json.tool results/benchmark_audit/run4_schema_latent_audit.json
```

## 4. Question prompts and precise answers

- **“Did Firebreak really solve all 15 Run 4 incidents?”** Raw Run 4 resolution was 15/15 under the old checks. The integrity audit shows all five Firebreak schema-drift patches return 409 against inventory v1; corrected V6 would reject them. Do not present Run 4 as 15/15 safe under corrected policy.
- **“Is this just a rejection demo?”** No: the live candidate passes shadow, promotion, and recovery in the same comparison; the archived candidate is blocked. Firebreak can both allow and stop.
- **“What is actually deterministic?”** Status/evidence collection, policy gate, shadow replay checks, baseline validation, and hash-chain verification. Model diagnosis and patch text are stochastic.
- **“Why use the archived Run 4 candidate?”** It is an exact recorded model output, not a hand-crafted failure; it lets us reproduce the verification gap and verify the fix without retraining or cherry-picking a new prompt.
- **“Does the repo guard prove the model can fix a real repo?”** Only for one tiny proof-of-mechanism fixture. Evidence set A is scripted; Evidence set B is model-generated by local `qwen2.5:3b`: 5/5 parsed, passed 4/4 allowlisted tests, and stopped at approval with 0 approved/promoted and no fallback. It proves the exact-candidate binding, allowlisted test execution, rejection/approval stop, and model provenance for a narrow trusted local repository; it does not prove general repo-repair ability, untrusted-repository isolation, CI, or promotion. `valid_model_patches: 5` counts structurally valid candidates, not policy-approved changes.
- **“What did the fallback attribution fix change?”** Internal LLM failures that return RuleAgent output are now recorded as `rules(fallback)` with requested model and reason, rather than as model output. Historical artifacts are not retroactively relabeled.
- **“Is this production-ready?”** No. Local single-user demo only; blocked for public deployment.
