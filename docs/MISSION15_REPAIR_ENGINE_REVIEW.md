# Mission 15 — Autonomous Repair Engine Review & Improvements

**Date:** 2026-12-27

---

## 1. Failure Taxonomy Across Missions 12–15

| Mission / Target / Attempt | Failure Observed | Root Cause Category | Root Cause Evidence |
|---|---|---|---|
| M12 `wheel_name_newline` / a1 | `13/22` tests failed (`r"^[\w._]+\\Z"`) | **Model reasoning** (JSON escaping) | Over-escaped `\Z` emitted as literal `\\Z`; resolved automatically on a2 via test-failure feedback. |
| M13 `specifier_arbitrary_spaced` / a1 | Timed out at 300 s, 0 text | **Agent orchestration** | OpenCode spent 59 events exploring the local workspace via shell tools despite embedded source. |
| M13 `specifier_arbitrary_spaced` / a2 | `REJECT` on `G3_patch_content` | **Security policy** (conservative FP) | Regex `(?i)auth\|password\|secret\|token` matched Python identifier `token.text`. Policy preserved unchanged. |
| M12 & M13 full suites | 20 modules aborted collection | **Sandbox environment** | `docker/sandbox.Dockerfile` lacked `hypothesis`, `pretend`, etc. Closed in M14 with `docker/sandbox-pypa.Dockerfile`. |
| M15 `itsdangerous_year_overflow` / a1 | Exit 0, 0 text (`orchestration_or_provider_failure`) | **Agent orchestration** | OpenCode ran 3 `bash` tool calls against `/home/cheikh/projects/firebreak/tests/...` (wrong repo) and tried `cat > /tmp/fix.json`, triggering `external_directory (/tmp/*); auto-rejecting` and finishing with `reason=tool-calls` and no text part. |
| M15 `more_itertools_*` / a1 | 1 full-suite failure (`TestConcurrentTee`) | **Sandbox resource limit** | `--pids-limit 64` capped threads below the test's 100-thread requirement. Proven on unpatched parent commit (`results/mission15/more_itertools_pids_check.json`). |

## 2. Evidence-Backed Improvements Implemented in Mission 15

1. **Workspace isolation flag & zero-tool prompt (`m15-multi-repo-json-v2`):**
   - Passed `--dir <temp_cwd>` to `opencode run` instead of only subprocess `cwd=`, and explicitly forbade tool invocation when all required source and failure output are embedded.
   - **Measured effect:** Dropped attempts from `114.36 s` failed tool-loop (`itsdangerous` a1) to `48.00–95.81 s` clean first-shot JSON edits (`itsdangerous` a2, `more_itertools_falsy_exc`, `tomli_key_recursion`), with **4/4 valid diffs generated and 0 timeouts**.
2. **Structured failure classification (`_classify_failure` in `scripts/mission15_benchmark.py`):**
   - Separates `timeout`, `orchestration_or_provider_failure`, `orchestration_json_extraction`, `model_edit_mismatch`, `policy_gate_conservative_keyword`, `policy_gate_content_reject`, `model_reasoning_test_failure`, `regression_in_full_suite`, and `await_approval_verified`.
3. **Full-suite sandbox resource separation:**
   - Documented that `TestConcurrentTee` requires `pids_limit >= 256` while preserving the stricter `pids_limit=64` default for normal Patch Gate execution.
4. **Patch Gate hardening (Phase E):**
   - Hardened `firebreak/patch_gate.py:_apply_patch` to verify zero unexpected untracked files (`git status --porcelain`) and re-check non-symlink targets immediately before hashing/compiling.

## 3. Known Limitations Remaining

- **No open-ended multi-file repo retrieval engine yet:** `v2` embeds exact relevant source slices in the prompt. For large monorepos or cross-module bugs, Firebreak would need a deterministic, read-only AST/symbol retriever inside the disposable clone (not host shell access).
- **Conservative `G3_patch_content` false positive (`token`):** Left intentionally untouched in `firebreak/policy.py` per Mission 15 rules so security policy is never weakened to inflate scores. A future version could adopt AST-aware secret-literal detection reviewed independently.
- **No autonomous promotion loop:** Intentionally omitted. Every attempt is strictly bounded (max 2 attempts, explicit timeout, immutable provenance, human approval required).
