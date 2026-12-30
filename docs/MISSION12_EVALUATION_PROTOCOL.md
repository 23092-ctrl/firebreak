# Mission 12 Pre-Registered Evaluation Protocol

**Pre-registered:** 2026-12-26, before any Mission 12 model invocation.  
**Pre-model amendment 1:** T2 was replaced before any model call because the pinned Docker image lacks the `pretend` test dependency required by `tests/test_version.py`; the original T2 baseline is preserved as a failed infrastructure result, not a model result. See "Pre-model protocol amendment 1".  
**Repository under test:** `https://github.com/pypa/packaging` (local clone `/tmp/firebreak-m9-oss/packaging`, 1257 commits, full history; BSD-2-Clause/Apache-2.0).  
**Purpose:** Evaluate whether a genuinely available local model can independently generate and correct real open-source regression repairs through Firebreak's real Patch Gate, without human correction or weakened controls.

## Model inventory as inspected before execution

- Local Ollama endpoint `http://127.0.0.1:11434` exposes exactly one installed model: `qwen2.5:3b`, tag digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`, Q4_K_M, parameter size 3.1B, context length 32768.
- No provider credential/configuration environment variable names for OpenAI, Anthropic, Google/Gemini, Mistral, Groq, Together, DeepSeek, OpenRouter, Hugging Face, Cohere, or Azure were present. No stronger local or remote model is established as available.
- This is a material capability limitation: Mission 12 evaluates `qwen2.5:3b` only. Models/endpoints may not be fabricated, silently substituted, or escalated through an external provider. Availability and digest are rechecked before attempts; a missing/mismatched model aborts rather than substituting.
- Existing frozen generation options: temperature `0`, seed `0`, `num_ctx=4096`, `num_predict=700`, stream disabled, keep-alive `30m`, call timeout `150s`. No fallback.

## Pre-registered targets

Three upstream regression fixes were selected before model execution from distinct production modules. Selection used only upstream Git history, commit metadata, diff statistics, and test additions: adjacent parent/fix commits, small source-only repair surface, executable upstream regression tests, and no overlap with the Mission 11 target (`f91ea793` formatting parse exceptions). They were not selected from model outcomes; no Mission 12 model had been called.

### T1 — `wheel_name_newline`
- Upstream regression parent: `9c6f09ba6b313a561d6a64d988647ff3115e82ae` (`26.2-115-g9c6f09b`).
- Upstream fix: `8af75907bf1140071a6a706874fcf1d73cc39c71` — `fix: wheel filename regex for \n at end of string (#1341)`, https://github.com/pypa/packaging/pull/1341.
- Allowed production file: `src/packaging/utils.py`.
- Regression test node: `tests/test_utils.py::test_parse_wheel_invalid_filename` (test file overlaid from the fix commit).
- Existing control nodes: `tests/test_utils.py::test_parse_wheel_filename`, `tests/test_utils.py::test_parse_wheel_unsorted_tags_valid_by_default`.
- Bug description given to the model: `parse_wheel_filename()` must reject a wheel filename whose project-name segment contains an embedded newline (e.g. `foo\n-1.0-py3-none-any.whl`) with `InvalidWheelFilename`, while preserving valid names and other wheel filename behavior.

### T2 — `specifier_arbitrary_spaced` (replacement under pre-model amendment 1)
- Upstream regression parent: `a00861f4cb12f5705a95e277862cdcd7387abfde` (`26.3-100-ga00861f`).
- Upstream fix: `5a7d3386d2777180a381eb947f21293124ce8df5` — `fix(requirements): parse === followed by a spaced specifier (#1531)`, https://github.com/pypa/packaging/pull/1531.
- Allowed production file: `src/packaging/_parser.py`.
- Regression test node: `tests/test_requirements.py::TestRequirementParsing::test_nonempty_arbitrary_version` (test file overlaid from the fix commit).
- Existing control nodes: `tests/test_requirements.py::TestRequirementParsing::test_empty_specifier`, `tests/test_requirements.py::TestRequirementParsing::test_error_when_specifier_set_rejects_parsed_specifier`, `tests/test_requirements.py::test_requirement_specifier_construction`.
- Bug description given to the model: parsing a `Requirement` whose specifier list combines an arbitrary-equality (`===`) clause with another spaced specifier (e.g. `foo===arbitrarystring,>= 1`) must match `SpecifierSet`, including parenthesized and marker forms, while preserving existing behavior.

### T3 — `metadata_utf8_charset`
- Upstream regression parent: `58c6cd700bdfd33cb3ebfbb9ad5d8cfde4e82f08` (`26.2-110-g58c6cd7`).
- Upstream fix: `abf000549c2ec5b31357046498d6e4f0f9d7d743` — `fix(metadata): accept UTF-8 charset case-insensitively (#1330)`, https://github.com/pypa/packaging/pull/1330.
- Allowed production file: `src/packaging/metadata.py`.
- Regression test nodes: `tests/test_metadata.py::TestMetadata::test_from_email_description_content_type_lowercase_charset`, `tests/test_metadata.py::TestMetadata::test_valid_description_content_type` (test file overlaid from the fix commit).
- Existing control nodes: `tests/test_metadata.py::TestMetadata::test_invalid_description_content_type`, `tests/test_metadata.py::TestMetadata::test_invalid_description_content_type_without_defects`, `tests/test_metadata.py::TestMetadata::test_invalid_charset_error_message`.
- Bug description given to the model: Description-Content-Type validation must accept UTF-8 charset spellings case-insensitively (`charset=utf-8`, `charset=Utf-8`) while still rejecting non-UTF-8 charsets and preserving existing validation.

## Oracle and baseline procedure

For each target, Firebreak clones the exact parent commit into a disposable directory, overlays only the complete test file(s) from the fix commit (no production fix), commits the test-only oracle overlay, and records the resulting oracle commit and overlay patch. Tests run through the real Docker sandbox (`firebreak-sandbox:pytest-9.2.0`, no network, read-only, non-root, capabilities dropped) with `pythonpath=src`. Baseline must fail at least one selected regression node. The upstream fix commit is separately checked with the same nodes to prove the tests pass on the genuine fix. No upstream fix patch, commit message, or assistant note is placed in the oracle workspace or model prompt.

Pre-registered baseline/validation commands (run from `/home/cheikh/projects/firebreak`):
```bash
.venv/bin/python scripts/mission12_ai_oss.py inventory
.venv/bin/python scripts/mission12_ai_oss.py baseline --target wheel_name_newline
.venv/bin/python scripts/mission12_ai_oss.py baseline --target specifier_arbitrary_spaced
.venv/bin/python scripts/mission12_ai_oss.py baseline --target metadata_utf8_charset
```
Each baseline artifact records the full test node list, baseline summary/cases/log, oracle overlay SHA-256, oracle commit, parent/fix commits, and upstream-fix verification.


## Pre-model protocol amendment 1 — T2 replacement (2026-12-26)

No Mission 12 model call had occurred when this amendment was recorded. The original pre-registered T2 (`version_hash_cache`, `pypa/packaging` parent `9d4927b6`, fix `a33b2941`) could not be baselined under the pinned `firebreak-sandbox:pytest-9.2.0` image: `tests/test_version.py` imports `pretend`, which is absent from the image (`ModuleNotFoundError: No module named 'pretend'`; pytest exit code 4 before collection). The sandbox image and dependency set are not modified to preserve the pinned environment.

Original T2 is retained as an infrastructure failure record under `results/mission12_ai_oss/targets/original_t2_version_hash_cache_infra_failure/` (if present) and is not counted as a model attempt or regression result. Replacement T2 `specifier_arbitrary_spaced` was selected before any model invocation from upstream git history (adjacent parent/fix, small source repair `src/packaging/_parser.py`, tests work under the pinned image). No model outcome influenced this replacement.

## Model input, attempt budget, and provenance

- Maximum **3 attempts per model per target** (9 total for the single available model). An attempt is one model HTTP response even if malformed.
- Attempt 1 receives the fixed bug description, allowed production file list, bounded relevant source excerpts at the parent commit, full regression test(s), excerpts of existing control tests, baseline summary/failure output, and the strict JSON edit schema. Attempts 2 and 3 may include only failure feedback from the immediately preceding attempt: error, test summary, failing test names, and stdout tail. The same prompt template, schema, context rules, and generation limits apply to all three targets.
- The model returns JSON `{edits:[{file,old,new}...], rationale}`. `old` must occur byte-for-byte exactly once in an allowed current file. Firebreak applies exact replacements in a disposable clone at the oracle commit, compiles, and creates the unified diff with `git diff`. There is no manual edit, completion, reformatting, fallback, or hidden upstream hint.
- Every attempt directory is immutable and records: request messages + SHA-256, schema + SHA-256, model/endpoint/options/digest availability record, raw HTTP response bytes, `raw_response.txt`, response metadata/latency, parsed edits, generated patch, file hashes, patch SHA-256, exact gate artifact, and attempt result. Byte-for-byte traceability from model output to submitted diff is required for any AI-generated success claim.

Attempt commands:
```bash
.venv/bin/python scripts/mission12_ai_oss.py attempt wheel_name_newline 1
.venv/bin/python scripts/mission12_ai_oss.py attempt wheel_name_newline 2 --feedback-from 1
.venv/bin/python scripts/mission12_ai_oss.py attempt wheel_name_newline 3 --feedback-from 2
# same sequence for specifier_arbitrary_spaced and metadata_utf8_charset
```

## Patch Gate, change-relevance security strengthening, and approval

All candidates pass through the real `run_patch_gate` in Docker isolation with the target's exact allowed production file(s) and test nodes. Existing G1 scope, G2 size, G3 content, G4 patch identity, G5 base commit, G6 allowlisted tests, and G7 approval controls remain in force.

Before model execution, Mission 12 adds `G8_change_relevance`: every changed file must alter executable AST (docstrings removed), and every changed hunk must alter executable tokens on its changed lines (comments, docstrings, whitespace/formatting/newline-only, and no-op hunks are rejected). A failing relevance check blocks test execution and rejects/escalates the candidate. This closes the demonstrated Mission 11 weakness where an unrelated comment hunk in an allowed file could reach `AWAIT_APPROVAL`. Pre-registered security tests cover comment-only, formatting-only, docstring/no-op, and a separate unrelated comment hunk added to an otherwise valid multi-file repair; the archived Mission 11 adversarial patch is also re-evaluated. G8 is deterministic content/executable-change validation, not proof of issue-specific semantic intent; semantic relevance still requires explicit human review.

Any accepted candidate must stop at `AWAIT_APPROVAL`. Approval binds candidate id, action hash, patch hash/digest, base commit, and changed-file hashes. Approval/rejection/tamper/missing-approval and fresh-clone promotion with post-promotion tests are recorded. A local stand-in operator is not an independent human reviewer and will be labeled as such; if no independent review exists, the final report will not claim independent review was achieved. No upstream write, merge, push, publish, or public deployment occurs.

## Evidence and success criteria

A successful AI-generated real-OSS remediation requires all of:
1. reproducible failing baseline at the pinned parent + upstream test oracle, and passing upstream fix verification;
2. at least one model-generated candidate with exact provenance to preserved raw model output and deterministic diff extraction, no manual correction/fallback;
3. exact candidate accepted by real Patch Gate (all checks PASS except approval PENDING: `AWAIT_APPROVAL`), including G8 relevance PASS;
4. all selected regression and control nodes pass in the real Docker sandbox; relevant broader tests pass;
5. approval/promotion workflow verified with honest reviewer status and post-promotion verification;
6. preserved historical artifacts/source snapshots unchanged and all tests/checks reproducible.

Required evidence paths: `docs/MISSION12_FINAL_REPORT.md`, `docs/MISSION12_EVALUATION_PROTOCOL.md`, `docs/MISSION12_MODEL_COMPARISON.md`, `docs/MISSION12_SECURITY_FINDINGS.md`, `results/mission12_ai_oss/summary.json`, and per-target/attempt artifacts under `results/mission12_ai_oss/`.

If no model-generated remediation satisfies these criteria, the final verdict is exactly:
`MISSION 12 FAILED TO DEMONSTRATE AI-GENERATED REAL-OSS REMEDIATION`
Partial gate/provenance/security evidence will be reported without upgrading it to a success, claiming independent review, or representing the model as competitive.
