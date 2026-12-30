# Mission 11 — Initial Repository Audit

**Date:** 2026-12-26  
**Repository:** `/home/cheikh/projects/firebreak`  
**Git HEAD:** `adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` (working tree intentionally dirty: 133 modified/untracked entries, including all Mission 9/10 work; no reset, stash, or cleanup performed).

## Existing Mission 9/10 state

- **Mission 9** added signed GitHub check-event/replay protection, console hardening, an adversarial harness, and an OSS capability probe. It did not demonstrate multi-file OSS remediation.
- **Mission 10** added `firebreak/patch_gate.py` for strict multi-file unified diffs (existing `.py` files only) and validated it on `pypa/packaging` fix `f91ea793` (parent `dec6213e`, test oracle `70dd0a1c`).
  - Complete two-file upstream diff: `AWAIT_APPROVAL`, 2/2 allowlisted regression tests passed.
  - One-file partial upstream diff: `REJECT`, 1/2 passed.
  - Candidate origin: **human-authored upstream fix**, explicitly not model output.
  - Artifact `results/real_oss_patch_gate/latest.json` SHA-256 `fcc16d2a8834799bcf906058b62be4fc14534fda467b7611504fdcf589a77b78`.
- **Known Mission 10 limits:** only existing `.py` source files; one repository; oracle tests overlaid on parent; human fix not AI-generated; no approval/promotion implementation in Patch Gate; no live GitHub, deployment, independent audit, or current-source benchmark.

## Current source fingerprints (pre-Mission 11)

| File | SHA-256 |
|---|---|
| `firebreak/patch_gate.py` | `a0aaa44aa80b06879525f373ddd08a510b018d2b3a9d2bb2e9cbdfc3a323d281` |
| `firebreak/repo_guard.py` | `a11bfeac32e671cfdba741b66940989f6edfeb50c3b73d1772a3f23e61f66a6e` |
| `firebreak/repo_llm.py` | `0768402a7432233ab226a76588aa59825e19c4b9bcdb7b5ba7de2266e3ec82dc` |
| `scripts/real_oss_patch_gate.py` | `21f3972fc498c35115174f50f7ed5f2ada9bdeafe9d8161572dc231c05633a55` |
| `tests/test_patch_gate.py` | `e667a7f77b2b9c5ee2c62b26dd22aa38cd79d3e72e4014e1b2e542b393b72343` |

## Current tests

- `PYTHONPATH=. .venv/bin/python -m pytest --collect-only -q` → **126 tests collected**.
- Last full run (Mission 10): **126 passed in 613.53 s** (111 unmarked + 15 Docker); log `results/real_oss_patch_gate/mission10_pytest.log`.
- Patch Gate tests: `tests/test_patch_gate.py` (5 tests).

## Model/provider configuration

- Provider: local Ollama (`http://127.0.0.1:11434`).
- Model: `qwen2.5:3b` (`MODEL_DEFAULT`/`FIREBREAK_LLM_MODEL`), digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`, Q4_K_M.
- Existing generation options in `firebreak/repo_llm.py`: `temperature=0`, `seed=0`, `num_ctx=4096`, `num_predict=700`, `keep_alive="30m"`, timeout 150 s.
- No fallback model or provider; model availability confirmed through `/api/tags`.
- Existing `firebreak/repo_llm.py` is single-file (`pricing.py`) only and does not generate multi-file unified diffs. Mission 11 requires a separate harness that calls the same local model/provider, preserves raw output, derives a multi-file diff without manually repairing it, and passes that diff through the real Patch Gate.

## Patch Gate behavior confirmed

- Strictly parses git unified diffs for existing `.py` files only; rejects new files, deletes, renames, copies, mode changes, binary patches, quoted/unsafe paths, path traversal, duplicate blocks, and test edits outside `allowed_paths`.
- Enforces explicit `allowed_paths`, `max_patch_changed_lines` (20), forbidden added-line patterns, and optional `pythonpath`.
- Clones exact base commit, applies diff only inside a disposable clone, compiles modified files, runs allowlisted pytest nodes in Docker with `--network none`, read-only root/workspace, `65534:65534`, all caps dropped, no-new-privileges, pids 64, memory 128m, cpus 1.0, no host env.
- Records hash-chained incident and stops at `AWAIT_APPROVAL` or `REJECT`; never writes to the source repository.
- **Missing for Mission 11:** explicit human approval record bound to exact patch hash + base commit, promotion-after-approval demonstration in a disposable workspace, and approval invalidation when the patch changes. These will be added without weakening the gate.

## Preservation rule

All historical Mission 9/10 artifacts and Run 6/7/8 evidence remain untouched. Mission 11 writes only new `results/mission11_ai_oss/`, new Mission 11 docs/tests, and the minimal approval/promotion functions needed for Mission 11; final checksums will cover the updated package.
