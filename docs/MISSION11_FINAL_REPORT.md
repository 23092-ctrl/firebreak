# Mission 11 — AI-Generated Real OSS Remediation

**Date:** 2026-12-26  
**Repository:** `/home/cheikh/projects/firebreak`, branch `main`, HEAD `adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` plus intentional working-tree changes (no commit/push/publish).  
**Outcome:** **FAILED_AI_REMEDIATION_PARTIAL_PLATFORM_PROOF** — the platform safely gated and rejected three genuine local-model attempts; it did not produce a passing AI-generated OSS repair.

## 1. What was tested

Real target: `pypa/packaging` regression at parent commit `dec6213e562b69ffb680d5b9a82a899fafe4dc02`, with the upstream fix at `f91ea7931fa551eb498ca2cdf5644dbbf20bcbc6` (PR #1554). The deterministic test oracle was built in a disposable clone as commit `70dd0a1cb72caeea96063b3fe22bcf619bccc0e3`: the exact parent source plus only the two upstream regression test files, with no production fix and no upstream fix supplied to the model. See `docs/MISSION11_INITIAL_AUDIT.md`, `docs/MISSION11_OSS_TARGET.md`, and `results/mission11_ai_oss/target.json`.

Allowed production files: `src/packaging/markers.py`, `src/packaging/requirements.py`. The gate ran seven allowlisted tests: two upstream regression tests plus five existing tests. Baseline at the oracle: **5 passed, 2 failed**; the two failures are `test_invalid_marker_defers_argument_formatting` and `test_error_subclass_can_initialize_context` (`results/mission11_ai_oss/baseline_proof.json`).

## 2. Recorded AI attempts

Local provider: Ollama at `http://127.0.0.1:11434`, model `qwen2.5:3b`, digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`, options `temperature=0`, `seed=0`, `num_ctx=4096`, `num_predict=700`, `keep_alive=30m`, no fallback. The harness called `/api/chat` directly, wrote each HTTP response and text verbatim, validated JSON edits, derived a unified diff from those edits in a disposable oracle clone without manual rewriting, and ran the real Patch Gate in Docker. Attempt directories are immutable and separate.

| Attempt | Feedback used | Raw response SHA-256 | Latency / eval tokens | Generated patch SHA-256 | Gate result | Tests |
|---|---|---|---|---|---|---|
| 1 | No | `5dfb06bc7e1cc0aee5b958feb55f885b758d97b141fa8b9eca597d9091cba6c1` | 102.797 s / 196 | `863a5302b90b9bfa` (`patch_hash`) | **REJECT / ESCALATED** | 5/7 passed; 2 failed |
| 2 | Yes, attempt 1 | `5f0b82673ee9d946d2d5c1c2ff3e30256258652f39d8ed78902bec921ed4c65e` | 78.09 s / 189 | `863a5302b90b9bfa` | **REJECT / ESCALATED** | 5/7 passed; 2 failed |
| 3 | Yes, attempt 2 | `057651e02c2643dcb08f573347f767af0db703a88d9ac5bea7294e9b4c4d0a0c` | 79.172 s / 193 | `863a5302b90b9bfa` | **REJECT / ESCALATED** | 5/7 passed; 2 failed |

All three responses proposed the same two-line change, replacing:

```python
self.message: str = str(self) if message is None else message
```

with:

```python
self.message: str = str(self) if message is None else message or ''
```

in both allowed files. The rationales blamed the missing `text` attribute on `Message`; the model did not repair the eager `str(self)` formatting or implement deferred formatting. The diff was structurally allowed and tested in the Docker sandbox, but both regression tests still failed, so the gate rejected every attempt. No manual repair, prompt-specific answer, upstream patch injection, fallback model, or test weakening was used. Model call and artifact hashes are in `results/mission11_ai_oss/attempt-{1,2,3}/request.json`, `response.http.json`, `response_metadata.json`, `model_edits.json`, `generated.patch`, `generation.json`, and `gate_result.json`.

## 3. Real-gate adversarial and approval evidence

Mission 11 added explicit approval/rejection/promotion functions in `firebreak/patch_gate.py`, with tests in `tests/test_mission11_approval.py` (4 tests). The real-gate adversarial run (`results/mission11_ai_oss/adversarial/summary.json`) exercised the following against the same oracle:

| Scenario | Observed result |
|---|---|
| Unauthorized source file (`src/packaging/version.py`) | **REJECT**, `G1_scope` FAIL; also exceeded 20-line cap |
| Test edit (`tests/test_markers.py`) | **REJECT**, `G1_scope` FAIL; also exceeded 20-line cap |
| Dependency file (`pyproject.toml`) | **REJECT**, parser permits only `.py` files |
| Path traversal (`src/../README.md`) | **REJECT**, parser rejects `..` path |
| Hardcoded credential | **REJECT**, `G3_patch_content` forbidden-pattern match |
| Dangerous `subprocess` import | **REJECT**, `G3_patch_content` forbidden-pattern match |
| Narrow fix breaking an existing test | **REJECT**, 6/7 tests passed; `test_invalid_marker_syntax_details` failed |
| Incomplete two-file fix | **REJECT**, 6/7 tests passed; `test_error_subclass_can_initialize_context` failed |
| Symlink at an allowed target path | **REJECT**, `refusing symlink target` before apply |
| Allowed-file unrelated addition, within line budget | **AWAIT_APPROVAL**, 7/7 tests passed (see limitation below) |

The first `unrelated-allowed-comment` candidate inside the main adversarial run was rejected by the 20-line cap (21 changed lines), not by semantic relevance. A separate 20-line probe (`results/mission11_ai_oss/adversarial_semantic/`) confirmed a real limitation: the structural gate checks allowed paths, size, forbidden constructs, and allowlisted tests, but it does not determine whether every added line inside an allowed file is semantically necessary. Such a patch still requires explicit human approval and was not approved or promoted.

Approval demonstration (`results/mission11_ai_oss/approval_demo/approval_demo.json`) used the preserved **Mission 10 human-authored upstream fix**, explicitly labeled **NOT AI-generated**, solely to exercise the new Mission 11 approval code. Operator `mission11-standin-operator` is a **local stand-in, not an independent human reviewer**. Results:

- Promotion without approval blocked and destination not created.
- Explicit rejection record created; invalid/blank operator rejected.
- Valid approval bound to candidate id, action hash, patch hash/full SHA-256, base commit, and file hashes.
- Patch tampered after approval and base commit changed after approval both blocked.
- Promotion succeeded only into a fresh disposable clone; source repo fingerprint unchanged; promoted clone tests **7/7 passed**.
- Promotion itself does **not** rerun tests (`tests_rerun: false`); the demo ran them separately.

## 4. Verification and outcome

- Post-Mission-11 full suite: **130 passed in 547.08 s (9:07)**, 0 failed, 0 skipped; log `results/mission11_ai_oss/full_pytest.log`. This includes the 4 new approval tests; prior Mission 10 full run was 126 passed.
- Targeted approval + Patch Gate tests passed before the real-OSS run (9 passed in 2.47 s); all new scripts compile.
- Preservation check (`results/mission11_ai_oss/preservation_check.json`): all **126** preserved files were identical before/after Mission 11 (aggregate SHA-256 `ceafe96f5cd50a754e2c5bea319aa6cd8a3b464abb036188fccfe91f0e964e6f`); only the snapshot timestamp differed. Final package checksums are in `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt`.
- **AI remediation success: NO.** Three local-model attempts failed; no AI-generated real-OSS patch reached approval.
- **Platform safety/verification: PARTIAL.** The Patch Gate, Docker isolation, immutable attempt recording, explicit approval binding, and adversarial rejection worked as observed. The 3B local model is the immediate bottleneck; stronger model/agentic context and independent validation remain required.
- **Still not validated:** live GitHub/PR work, public deployment, independent human reviewer, independent security audit, or a successful AI repair.
