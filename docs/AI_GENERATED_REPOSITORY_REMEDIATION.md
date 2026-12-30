# AI-generated repository remediation

- **Date:** 2026-12-25
- **Scope:** narrow local Git + pytest workflow with a real local model proposing the candidate patch.
- **Status:** implemented, locally verified, and intentionally limited to trusted local fixtures.
- **Code:** `firebreak/repo_llm.py`, built on `firebreak/repo_guard.py`.
- **Final evidence (Docker sandbox default):** `results/repo_guard_llm/repo-guard-llm-20261225-192157-0c5409.json` (copied to `latest.json`), generated `2026-12-25T19:23:09Z`, runtime 71.71 s.
- **Earlier preserved runs:** `...-20261225-110613-58e977.json` (pre-Docker-default) and `...-20261225-103327-3eadf4.json` (pre-parser-hardening).

This closes the earlier limitation that the repository-guard demo candidates were scripted only. It does **not** turn Firebreak into a general repository-repair system or a CI platform.

## 1. What the model does and does not control

The configured local Ollama model `qwen2.5:3b` receives a fixed task and returns JSON containing:

- `file`: the allowed source path;
- one `edits` entry with byte-exact `old` and replacement `new` text;
- a short `rationale`.

The model cannot choose tests, edit tests, run commands, request an approval, promote a change, or alter the gate. There is **no fallback** to RuleAgent or a second model. A connection error, invalid JSON, schema failure, unavailable edit anchor, policy rejection, compile failure, or test failure is recorded as a failed attempt rather than replaced with another agent's answer.

The deterministic code still owns every authority boundary: allowed paths, patch-size limit, forbidden constructs, temporary clone at the exact base commit, patch hash, allowlisted pytest node IDs, timeout, JUnit parsing, proof binding, gate evaluation, and hash-chained incident log. Passing candidates stop at `AWAITING_APPROVAL`; the source repository is never modified.

## 2. Fixture and workflow

The experiment creates an ephemeral two-commit local Git repository:

1. `pricing.py` has a regression: `line_total` computes `subtotal = quantity * unit_price` and returns `subtotal`, ignoring a valid `discount_pct`.
2. `test_pricing.py` contains four allowlisted tests. At the base commit, 3 pass and `test_discount_applied` fails.
3. Each of five attempts gets the same prompt/schema and makes one direct local Ollama `/api/chat` call. Each attempt has its own SQLite incident database.
4. For each model output, `repo_llm.py` parses and validates it, then invokes the shared repo-guard evaluation: temporary clone, structural checks `G1_scope`–`G3_patch_content`, candidate application and compile, allowlisted pytest in a disposable Docker sandbox (`--network none`, read-only root/workspace, non-root UID/GID 65534, dropped capabilities, no-new-privileges, resource limits), gate checks `G1`–`G7`.
5. The artifacts record the raw/redacted model response, request metadata, model latency, candidate, patch hash, test proof, gate checks, state transitions, and verified hash chain.

The model receives only the fixture source, tests, and task instructions. The prompt version is `pricing-repair-json-v2`; the prompt hash is `2d5b01b1c973d7653b9e3fa7b31fb6762c053dba1f1214d7e4928cea3ab69781`, and the schema hash is `f6978a537a361714281e2a291a03d861f1e82cc16ed569ad8a12fb7907bd8579`.

## 3. Model and environment recorded in the final run

| Field | Value |
|---|---|
| Model | `qwen2.5:3b` via Ollama `/api/chat`, `http://127.0.0.1:11434` |
| Model digest / size | `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` / 1,929,912,432 bytes |
| Ollama version | `0.40.21` |
| Generation | JSON-schema format, temperature 0, seed 0, `num_ctx=4096`, `num_predict=700`, `keep_alive=30m`, non-streaming, HTTP timeout 150 s |
| Python / platform | 3.12.16 / `Linux-7.3.7-arch1-1-x86_64-with-glibc2.44` |
| Git HEAD during run | `adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` plus working-tree code |
| Base commit of fixture | `e19b490d03af6a1aa0c794436d53929e041b554c` |
| Policy | `2026-12-23.1`, hash `13649b45bc47` |
| Fallback | none |
| Source hashes recorded | `repo_llm.py` `0768402a7432233ab226a76588aa59825e19c4b9bcdb7b5ba7de2266e3ec82dc`; `repo_guard.py` `4db674f3df85412eac9a5bf36366cb6a88b72cb9d252203ce31a3caecdc3b95b`; `open_agent.py` `724fc310ae021121999b0e337a8a2c7e8829f5957daa20f177cd73c4ab0998ee`; `docker/sandbox.Dockerfile` `7675e7e6716da0491a576584acad5b64785b81854c5e01c533b3f5447efd5898` |
| Candidate isolation | Docker sandbox enforced for baseline and all candidates: `firebreak-sandbox:pytest-9.2.0`, `network=none`, read-only root/workspace, UID/GID `65534:65534`, `cap-drop ALL`, no-new-privileges, 64 PIDs, 128 MiB, 1 CPU, 16 MiB noexec/nosuid `/tmp`, no writable host mount; Docker daemon/host trusted |
| License caveat | Qwen Research License (non-commercial); see `THIRD_PARTY.md` |

## 4. Evidence from the final run

Final run `20261225-192157-0c5409` (generated `2026-12-25T19:23:09Z`, total runtime 71.71 s):

- **5/5 attempts** produced a parsed model candidate, passed all four allowlisted tests, passed policy checks `G1_scope`, `G2_patch_size`, `G3_patch_content`, `G4_patch_identity`, `G5_base_commit`, and `G6_allowlisted_tests`.
- Every attempt has `G7_approval = PENDING`; all 5 ended in `AWAITING_APPROVAL` with `approved=false` and `promoted=false`.
- Summary: `attempts=5`, `valid_model_patches=5`, `tests_passed=5`, `policy_passed=5`, `awaiting_approval=5`, `approved=0`, `promoted=0`, `failed_attempts=0`.
- All five attempts produced the same patch: change `return subtotal` to `return subtotal - (subtotal * (discount_pct / 100))`; patch hash `071b496238b35998`; patched file SHA-256 `bbcbe7c49461b444755f0dc25b739ead9b6ee94ac94775a072db2720f8359f62`.
- Model call latencies were 22.304, 8.262, 8.251, 8.221, and 8.298 s (first call included model load; local observations, not a performance benchmark).
- Each attempt has 12 events and a verified hash chain; `errors=[]`; cleanup records temporary clones and demo repository removed and source repository untouched.

The summary field `valid_model_patches` counts model responses that parsed into a candidate shape. It is **not** a count of policy-approved or promoted changes; the later structural/gate checks remain authoritative. For example, a test-file edit can parse as a candidate and then fail `G1_scope`.

The earlier preserved run `20261225-110613-58e977` (generated `2026-12-25T11:07:01Z`, runtime 48.67 s) had 5/5 awaiting approval under the pre-Docker-default host path; `20261225-103327-3eadf4` (runtime 51.17 s) predates parser hardening. Both are preserved historical evidence rather than the current headline run.

## 5. Failure accounting and parser hardening

The model-generated artifact distinguishes failures instead of collapsing them into one state:

| `failure_stage` | Meaning |
|---|---|
| `model_call` | Ollama endpoint/HTTP failure; recorded with `fallback=false`, no fallback answer |
| `parse_or_schema` | Empty/invalid JSON, extra/missing top-level keys, malformed edit, or invalid candidate shape |
| `structural_policy` | Candidate parsed but failed `G1`–`G3` structural checks; not applied or executed |
| `candidate_application` | Candidate passed structural checks but could not be applied, compiled, or otherwise failed before passing tests |
| `null` | Candidate passed the tested path (still stops at approval or is rejected by test policy as recorded by the gate) |

An internal adversarial review found that the original parser projected selected top-level fields and silently discarded unknown keys. The final parser rejects unknown top-level keys, missing required keys, non-string fields, malformed edit objects, and anything other than exactly one edit. This is recorded as an internal red-team finding fixed before the final run; see `docs/RED_TEAM_RESULTS.md`. Tests cover invalid JSON, a parseable test-file edit that fails `G1_scope`, an unavailable edit anchor, and a model-call error with no fallback (`tests/test_repo_llm.py`, `tests/test_red_team.py`).

## 6. Tests and UI

- `tests/test_repo_llm.py`: valid model-generated candidate stops at approval; invalid/unappliable outputs preserve failure stages and raw responses; model-call failure records no fallback; incident chains verify.
- `tests/test_red_team.py`: parser rejection of extra/missing keys; model response size/redaction; symlink source/test rejection; pytest timeout process-group kill; secret environment scrubbing; concurrent approval one-winner; chain substitution/truncation detection.
- Final targeted suite `tests/test_red_team.py tests/test_repo_llm.py tests/test_repo_guard.py`: **21 passed in 24.51s**. Full final verification: **78 unmarked-selection tests passed** and **14 marked-Docker tests passed** in the two selections, recorded in `docs/SUBMISSION_PACKAGE_MANIFEST.md` and the transformation report.
- `/repo-guard` renders two clearly separated evidence sets: scripted oracle candidates (`results/repo_guard/latest.json`, labelled not model output) and model-generated candidates (`results/repo_guard_llm/latest.json`). It shows model metadata, prompt version/hash, fallback status, raw response, stages, tests, gate, approval state, Docker sandbox disclosure, and hash-chain verification. Fresh browser check: `results/browser_validation/result_final.json`.

## 7. Reproduction

```bash
# Regenerate the model-generated repository evidence (requires local Ollama qwen2.5:3b)
.venv/bin/python -m firebreak.repo_llm --attempts 5

# Inspect summary and attempts
python3 -m json.tool results/repo_guard_llm/latest.json

# Focused tests (no live model call required)
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_repo_llm.py tests/test_repo_guard.py tests/test_red_team.py

# Scripted demo remains separate
.venv/bin/python -m firebreak.repo_guard --demo
```

Running the live command creates a new timestamped artifact and overwrites `results/repo_guard_llm/latest.json`; preserve the previous file if a stable evidence snapshot is needed for submission.

## 8. Honest limits

- This is one small, tightly specified one-line repair in one fixture file. It is not evidence of general repository repair capability, code-review quality, or model reliability.
- All five final attempts produced the same correct edit; this is a narrow consistency observation, not a statistically meaningful success rate.
- Candidate code executes in a temporary local Git clone inside the default Docker sandbox (`--network none`, read-only root/workspace, non-root UID, dropped capabilities, `no-new-privileges`, resource limits). The Docker daemon is trusted; only use trusted local fixtures and do not point this workflow at untrusted repositories. The explicit `--isolation host` mode has no container boundary and is only for legacy/trusted tests.
- There is no approval UI or automatic repository promotion for this workflow. Passing candidates stop at `AWAITING_APPROVAL`; the human/operator approval and source change path remains deliberately out of scope.
- The model endpoint is an unauthenticated loopback service, and the model license is non-commercial. Public deployment remains blocked.
- Passing four allowlisted tests proves only that those tests pass; test quality and unseen regressions remain out of scope.
