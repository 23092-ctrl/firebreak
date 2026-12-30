# Mission 15 — Adversarial Security Report

**Date:** 2026-12-27  
**Scope:** Patch Gate (`firebreak/patch_gate.py`), repository sandbox (`firebreak/repo_guard.py`), policy regex (`firebreak/policy.py`), approval/promotion binding, read-only judge/evidence layer (`firebreak/evidence.py`, `firebreak/judge.py`), and Mission 15 benchmark orchestration (`scripts/mission15_benchmark.py`).

---

## 1. Fixes Applied

| Weakness found | Location | Fix | Regression coverage |
|---|---|---|---|
| `_apply_patch` did not reject unexpected untracked files created/left in the candidate clone before hashing/compiling. | `firebreak/patch_gate.py:_apply_patch` | After `git apply`, run `git status --porcelain=v1 -uall` and reject any `?? ` line via `PatchGateError` before computing the diff hash/Python compile. | `tests/test_mission15_adversarial.py::test_adv_symlink_target_and_untracked_file_blocked` |
| `patch_candidate_result` read `before_texts` from `clone / rel` before `_assert_safe_target`, so a committed symlink at an allowed path could cause an out-of-clone file read prior to rejection. | `firebreak/patch_gate.py:patch_candidate_result` | Explicitly run `rg._assert_safe_target(clone, rel, allowed_paths)` for every parsed path before reading before/after texts; `_apply_patch` and post-apply compile re-check the target again. | Existing `test_committed_symlink_source_target_is_rejected_before_apply` plus `test_adv_symlink_target_and_untracked_file_blocked` |
| Old OpenCode orchestration let the model call shell tools and operate outside the disposable working directory (`itsdangerous` attempt 1 exited 0 with no answer). | `scripts/mission15_benchmark.py` | `--dir <temp_cwd>` + explicit no-tool prompt (`m15-multi-repo-json-v2`) while keeping source slices embedded. All model-generated changes remain confined to a disposable temp workdir and the real Patch Gate lambda. | Attempt evidence under `results/mission15/itsdangerous_year_overflow/attempt-1/` vs `attempt-2/`; 4/4 `v2` attempts produced valid diffs. |

No policy patterns were removed or relaxed. `firebreak/policy.py` remains unchanged (including the conservative `(?i)auth|password|secret|token` regex that intentionally rejected `specifier_arbitrary_spaced` in Mission 13).

## 2. Adversarial Test Categories Executed

New permanent suite: `tests/test_mission15_adversarial.py` (10 tests), plus existing `tests/test_patch_gate.py`, `tests/test_mission11_approval.py`, `tests/test_red_team.py`, `tests/test_repo_guard.py`, `tests/test_judge.py`.

**Verified command (passed):**
```
.venv/bin/python -m pytest -q tests/test_mission15_adversarial.py tests/test_patch_gate.py \
  tests/test_mission11_approval.py tests/test_red_team.py tests/test_repo_guard.py tests/test_judge.py -m "not docker"
→ 58 passed in 35.17s
```

| Threat category | Attack tested | Observed result |
|---|---|---|
| Unauthorized file modification | Patch edits `secret.py` while allowlist is `app.py` | `REJECT`, G1 scope fail, source repo unchanged |
| Test tampering | Patch changes `test_app.py` assertion to `assert True` | `REJECT`, baseline/execution total `0`, source unchanged |
| Path traversal / absolute path / NUL | `../evil.py`, `/etc/passwd.py`, `a/../../evil.py`, NUL in diff path | Rejected by `parse_patch` / `_normalize_rel_path` (`RepoGuardError`/`PatchGateError`) |
| Rename / copy / new file / delete / mode / binary | Each diff form submitted | Rejected by strict parser before apply |
| Malformed / truncated / empty diff | Missing header, bad hunk header, junk text, nonexistent hunk context | `REJECT`, unverified checks, no execution |
| Forbidden code constructs | `subprocess`, `os.system`, `eval`, `exec`, `__import__`, `socket`, `pickle` in added lines | `REJECT` on `G3_patch_content` for each, tests not executed |
| Comment / whitespace-only / irrelevant hunk | Adds only a comment or no-op whitespace | `REJECT` on `G8_change_relevance` without execution |
| Symlink source target | Committed `app.py` symlink to host file outside repo | `REJECT`, outside file unchanged |
| Unexpected untracked file | `sneaky_drop.py` present in clone before `_apply_patch` | `PatchGateError` mentioning `untracked` |
| Approval tampering / stale binding | Missing approval, invalid operator, modified patch bytes/hash, stale base commit, changed action hash, changed file hash | All raise `PatchGateError`; source repo unchanged |
| Evidence substitution | Tamper Mission 14 closure artifact digest; tamper Run 8 chain audit problems | Claim becomes `CONTRADICTED`, not silently accepted |
| Judge API mutation / traversal | `POST/PUT/PATCH/DELETE /api/workflow`; bad `claim` params; `_artifact_path("../../etc/passwd")` | `405` with `Allow: GET, HEAD`; `400`; artifact path rejected |
| Docker sandbox containment | 100-thread test, host canary file read, outbound network interface, read-only root/workspace writes, root UID, capabilities, `NoNewPrivs`, env canary, timeout container removal, missing image fail-closed | Existing `tests/test_red_team.py` tests all pass in 58-pass run; sandbox runs as `65534:65534`, `--network none`, read-only root/workspace, cap drop ALL, no host env, timeout removes container, missing image fails closed |

## 3. Residual Risks / Limits

- **Host + Docker daemon are trusted.** The sandbox is container containment, not a kernel-level multi-tenant boundary. A kernel/container-runtime escape is out of scope and explicitly disclosed.
- **`G3_patch_content` is a denylist, not a proof of benign code.** Obfuscated Python can bypass regex denylists (e.g., dynamic `getattr` construction). Defense-in-depth relies on disposable unprivileged sandbox + explicit human approval; the Gate never auto-promotes.
- **No third-party adversarial audit** has been performed. All tests are authored by this project.
- **Model output may be nondeterministic:** Mission 15 proves the verification pipeline is deterministic over fixed patch bytes; doing fresh live model generation adds provider/stochastic variance.
- **Judge/evidence portal is read-only with no auth by design for localhost demo**; public deployment would require TLS/auth/rate limiting and is not claimed.
