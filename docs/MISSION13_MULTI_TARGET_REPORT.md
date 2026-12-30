# Mission 13: Big Pickle on two more pinned packaging targets

This is a follow-up to the Mission 12 trial, run on 2026-12-27 against the same local `opencode/big-pickle` model (`opencode` provider, OpenCode 1.19.6), the same pinned `pypa/packaging` repository, and the same Firebreak Patch Gate. It is read as a small robustness probe, not a broad capability benchmark.

## Results

| Target | Attempts | Result | Targeted tests | Broader tests |
|---|---|---|---|---|
| `specifier_arbitrary_spaced` (`pypa/packaging` PR #1531) | 2 | Attempt 1 timed out at 300 s; attempt 2 produced a 3-line patch but the gate returned `REJECT` (`ESCALATED`) on a conservative content check | Not run (candidate rejected before application) | Not run |
| `metadata_utf8_charset` (`pypa/packaging` PR #1330) | 1 | `AWAIT_APPROVAL` (`AWAITING_APPROVAL`), `approved=false`, source unchanged | 22/22 passed | 319/319 passed |

Additional target summary: **2 targets, 3 attempts, 1 reached AWAIT_APPROVAL, 1 rejected/unvalidated, 0 approved, 1 timeout.** Combined with Mission 12, there are **3 pinned targets in one repository**: 2 produced verified repairs stopped at `AWAIT_APPROVAL` (Mission 12 required 2 attempts; Mission 13 metadata needed 1) and 1 was rejected/unvalidated.

## Target details

### `specifier_arbitrary_spaced`

- Parent: `a00861f4cb12f5705a95e277862cdcd7387abfde`
- Upstream fix oracle: `5a7d3386d2777180a381eb947f21293124ce8df5` (PR #1531)
- Allowed production file: `src/packaging/_parser.py`
- Oracle commit: `323cd38d7ee6beb41b1478982b630c3b85517c82`, with only upstream test changes overlaid; baseline fails the selected regression and the upstream fix passes it.
- Attempt 1: OpenCode timed out after 300 s while exploring the local workspace with read-only shell tools; 59 raw events, no final text, no generated patch.
- Attempt 2: generated a 3-line diff removing the `or "===" in token.text` exclusion in `_try_parse_specifier_set` (patch SHA-256 `e7a94934543fa785d420c42addade67d9536799a8d5564870946a1e673627083`; model response 1053 chars; no timeout).
- Gate: `REJECT`, state `ESCALATED`, `G3_patch_content` `FAIL` because the added line contains the identifier `token`, matching the conservative forbidden-secret pattern `(?i)auth|password|secret|token`. The candidate was not applied and tests were not run. This is a conservative false positive on a code identifier, not evidence that the patch fails tests; it also means no capability claim is made for this target.
- Attempt 2 validation was resumed with the saved model output after fixing an evidence-candidate ID length overflow (`>40` chars) in the trial script; no model call or patch edit occurred during resume (`resumed_deterministic_validation=true`).

### `metadata_utf8_charset`

- Parent: `58c6cd700bdfd33cb3ebfbb9ad5d8cfde4e82f08`
- Upstream fix oracle: `abf000549c2ec5b31357046498d6e4f0f9d7d743` (PR #1330)
- Allowed production file: `src/packaging/metadata.py`
- Oracle commit: `56f60d6dc11aea4cec366a43d66350b74e62d930`, with only upstream test changes overlaid; baseline fails the selected regressions and the upstream fix passes them.
- Attempt 1: generated a one-line change `if charset != "UTF-8":` → `if charset.upper() != "UTF-8":` (patch SHA-256 `f6f1889766384a92449c226e3a2a5ba7b05320213bce4fd676a7257b7e09ec00`; model response 951 chars; no timeout).
- Gate: `AWAIT_APPROVAL`, state `AWAITING_APPROVAL`, `approved=false`, `source_repo_changed=false`; targeted tests 22/22, broader tests 319/319 in the Docker sandbox (network disabled, read-only root/workspace, non-root, resource limits).
- Full-suite collection failed for 20 modules before execution because optional dependencies (`hypothesis`, `pretend`) are absent from the sandbox. This is the same environment limitation disclosed for Mission 12, not a proven patch regression.
- No human approval, merge, promotion, upstream disclosure, or independent review occurred.

## Limitations

- Small sample: two additional targets in one repository with one model; useful as a robustness signal, not general repair capability.
- One timeout means attempt counts are not uniform; attempt 2 for `specifier_arbitrary_spaced` was allowed 600 s while its timed-out attempt 1 used 300 s.
- The gate's forbidden-content policy over-blocks the common identifier `token`; this is disclosed rather than weakened or bypassed.
- OpenCode used read-only workspace tools despite the temporary working directory; harness isolation remains a disclosed limitation.
- Full package-suite collection is unavailable in the sandbox because optional dependencies are missing.
- The trial used automatic test feedback only where applicable and no human edited either candidate patch. The gate's `AWAIT_APPROVAL` is an evidence status, not approval.

## Reproduce and inspect

Artifacts are under `results/mission13_big_pickle_targets/<target>/attempt-<n>/`: `request.json`, `prompt.txt`, `raw_opencode_stdout.jsonl`, `raw_model_response.txt`, `model_edits.json`, `generated.patch`, `generation.json`, `gate_result.json`, `attempt_result.json`, and test logs for executed candidates. The public portal reads the compact evidence via `/api/ai-targets` and renders it on `/ai-repair`.

```bash
# Re-run the published evidence tests (no network or Docker needed)
.venv/bin/python -m pytest -q tests/test_judge.py
```

Model trial commands (new output directories; do not overwrite preserved evidence):

```bash
.venv/bin/python scripts/mission12_big_pickle_trial.py inventory \
  --out results/mission13_big_pickle_targets/metadata_utf8_charset
.venv/bin/python scripts/mission12_big_pickle_trial.py attempt 1 \
  --target metadata_utf8_charset \
  --out results/mission13_big_pickle_targets/metadata_utf8_charset --timeout 300
```
