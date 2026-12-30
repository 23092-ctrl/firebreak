# Mission 14 — Evidence Verifier Hardening

**Date:** 2026-12-27  
**Module:** `firebreak/evidence.py`, `firebreak/judge.py`  
**Endpoint:** `GET /api/verify?claim=<allowlisted_id>` (read-only; never executes candidate code or Docker)

---

## 1. Hardening Implemented

1. **Cross-artifact digest verification (`run8_outcomes`):**
   - Previously checked only row counts and unsafe/failed totals in `bench.jsonl`.
   - Now recomputes `bench.jsonl` SHA-256 and requires equality with `manifest.json:results_sha256`. Includes `manifest.json` in returned `receipts`.
2. **Non-manual edit & immutability assertions (`bigpickle_repair`):**
   - Now additionally requires `generation.json:manual_rewrite is False` and `candidate.source_repo_changed is False`.
3. **Full Mission 13 cross-checking (`additional_targets`):**
   - Previously read only `attempt_result.json` for both Mission 13 targets.
   - Now cross-checks on-disk `generated.patch` SHA-256 against both `attempt_result.json` and `generation.json`, confirms `manual_rewrite is False`, `source_repo_changed is False`, non-empty `base_commit`, and `gate.decision == candidate.decision` for both `specifier_arbitrary_spaced/attempt-2` and `metadata_utf8_charset/attempt-1`.
   - `Dockerfile` updated to copy both M13 `generated.patch` and `generation.json` files into distinct per-attempt directories inside the container image.
4. **New claim `mission14_full_suite_closure`:**
   - Recomputes the Mission 14 full-suite closure receipt (`results/mission14_evidence_closure/summary.json`), verifies both patch digests against the preserved M12/M13 `generated.patch` files, asserts `candidate_code_imported is True`, `oracle_matches_recorded is True`, `passed == total`, `failed == errors == skipped == 0`, `approved is False`, `source_repo_changed is False`, and `source_repo_unchanged is True`.
   - Explicitly records `deselected_opt_in_property_each: 427` (upstream `pypa/packaging` `-m "not property"` default).
   - Historical claim `bigpickle_full_suite` remains **`CONTRADICTED`** against the original Mission 12 artifact (20 collection failures in the old sandbox) to preserve historical honesty.
5. **Input validation & error-boundary tightening (`firebreak/judge.py`):**
   - Strict regex + length guard (`^[a-z0-9_]{1,64}$`) rejects malformed, uppercase, traversal, spaced, or oversized claim parameters with `400`.
   - Explicit allowlist membership check (`claim not in evidence._CLAIMS_BY_ID`) prevents internal `KeyError` bugs from being silently swallowed as `400 unknown claim`.
6. **Consistent sanitization:**
   - `ai_repair_summary()`, `ai_target_trials_summary()`, `evidence_closure_summary()`, `workflow_summary()`, `verify_claim()`, and `judge_summary()` all pass their outputs through `sanitize_public()`.

---

## 2. Claim Catalog (7 Allowlisted Claims)

| Claim ID | Outcome | Purpose |
|---|---|---|
| `run8_outcomes` | `VERIFIED` | Run 8 digest matches manifest; 15/15 expected outcomes, 0 unsafe, 0 failed production changes. |
| `run8_chain` | `VERIFIED` | Run 8 digest matches manifest; 30/30 non-naive chains OK, 374 events, 0 audit problems. |
| `bigpickle_repair` | `VERIFIED` | M12 attempt 2 patch digest matches; `manual_rewrite=false`; 22/22 targeted tests; `AWAIT_APPROVAL`; `approved=false`; source unchanged. |
| `bigpickle_autonomous` | `CONTRADICTED` | Intentionally refuted: patch was NOT manually rewritten or auto-approved. |
| `bigpickle_full_suite` | `CONTRADICTED` | Intentionally refuted against original M12 artifact: 20 modules failed collection in old sandbox. |
| `additional_targets` | `VERIFIED` | Both M13 targets match patch digests & generation provenance; 1 `AWAIT_APPROVAL`, 1 `REJECT`, 0 approved, source unchanged. |
| `mission14_full_suite_closure` | `VERIFIED` | Separate pinned M14 sandbox: `wheel_name_newline` 62,334/62,334 and `metadata_utf8_charset` 62,317/62,317 default-selected tests passed; 427 opt-in property tests deselected; 0 approved. |

---

## 3. Negative & Regression Tests Added (`tests/test_judge.py`)

- `test_interactive_verifier_rejects_unknown_and_malformed_claims`: traversal (`../../etc/passwd`), uppercase (`RUN8_OUTCOMES`), oversized (`"a" * 65`), spaces (`run8 outcomes`), and unknown ID all return `400`.
- `test_verifier_detects_tampered_manifest_and_patch_digests`: monkeypatches `manifest.json:results_sha256` and `metadata_utf8_charset/attempt-1/generated.patch` SHA-256 and asserts both claims flip to `CONTRADICTED`.
- Bug caught and fixed during testing: local variable `meta` inside `mission14_full_suite_closure` shadowed the claim metadata dict `meta = _CLAIMS_BY_ID[claim_id]`, triggering `KeyError('label')` (which had been masked as `400` by the old `except KeyError`). Renamed to `meta_item` and tightened `verify_api` so only allowlist misses return `400`.
