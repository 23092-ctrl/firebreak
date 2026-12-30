# Mission 15 — Baseline & Risk Assessment

**Date:** 2026-12-27  
**Repository:** `/home/cheikh/projects/firebreak`  
**Git HEAD:** `adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` (+ 163 modified/untracked working-tree paths preserved from Missions 1–14)  
**Environment verified:** `opencode 1.19.6` (`opencode/big-pickle` listed and active), `Docker 29.10.1`, `Python 3.14` (sandbox) / `.venv` Python 3.12, `node v26.14.0`, `ffmpeg`, `espeak`/`espeak-ng`, outbound GitHub HTTPS reachable; Ollama not running locally.

---

## 1. What Is Genuinely Demonstrated (Verified from Code & Artifacts)

| Area | Evidence | Exact Scope |
|---|---|---|
| Core incident safety loop (synthetic) | `results/run8/bench.jsonl`, `manifest.json`, `chain_audit.json` | 45 incidents: Firebreak 15/15 expected outcomes, 0 unsafe actions, 0 failed prod changes; naive 6/15 with 6 unsafe/failed; 30 non-naive DBs / 374 hash-chained events verified. |
| Same-candidate comparison | `results/compare/latest.json` | Archived candidate blocked by Firebreak (`REJECT`, 0 prod changes) vs naive deploy; live candidate promoted via disclosed stand-in approver. |
| Real AI repair (single repo) | `results/mission12_big_pickle_trial/`, `results/mission13_big_pickle_targets/`, `results/mission14_evidence_closure/` | `opencode/big-pickle` on `pypa/packaging`: 3 targets, 5 attempts, 2 verified `AWAIT_APPROVAL` repairs (`wheel_name_newline` 62,334/62,334 default tests; `metadata_utf8_charset` 62,317/62,317 default tests; 427 opt-in property tests deselected), 1 timed out then rejected by `G3_patch_content` (`token` identifier). 0 approved, 0 promoted, source unchanged. |
| Read-only judge portal & verifier | `firebreak/judge.py`, `firebreak/evidence.py`, `web/workflow.html`, `firebreak-judge:m14` | Non-root `65534:65534`, `--read-only`, `Health=healthy`, 7 allowlisted GET-only claims (`5 VERIFIED`, `2 CONTRADICTED`), strict claim validation, rate limiting, Host allowlist, `sanitize_public()`, `405` on mutations. |
| Existing unit/security tests | `.venv/bin/python -m pytest -q -m "not docker"` | `134 passed, 15 deselected` (149 collected; `tests/test_judge.py`: 14 passed). |

## 2. What Is Only Claimed or Incomplete

- **Generalization beyond `pypa/packaging`:** **Not demonstrated.** All 3 AI repair targets are in `pypa/packaging` (single repo, single license, single maintainer style).
- **Live narrated demonstration video:** **Not yet produced.** `submission/MISSION14_WALKTHROUGH.mp4` is a silent screenshot-sequenced slideshow.
- **Clean-room reproduction script:** **Not yet automated and verified from a fresh container/directory.**
- **Docker-marked pytest suite (15 tests):** **Not re-run in Mission 14.**
- **Patch Gate adversarial coverage:** Existing `tests/test_patch_gate.py` / `tests/test_red_team.py` cover core cases, but we have not run a comprehensive Mission 15 adversarial matrix covering untracked generated files, symlink swaps, stale/mismatched commits, malformed hunk counts, binary/mode/rename headers, evidence substitution, and API mutation/traversal in one reproducible harness.
- **Human approval & independent validation:** Zero human approvals of AI patches; zero independent external testers or third-party security audits.
- **Public hosting:** Blocked — no hosting credentials, domain, or deployment authorization.

## 3. Code Audit Findings Guiding Mission 15

1. **`firebreak/patch_gate.py:294-322` (`_apply_patch`)**: Checks `git diff --name-only` after applying a patch, but does not inspect `git status --porcelain` for unexpected untracked files or verify `target.is_symlink()` is still `False` right before hashing/compiling.
2. **`firebreak/policy.py:20` (`forbidden_patch_patterns`)**: Raw substring match `(?i)auth|password|secret|token` caused the false-positive rejection of `specifier_arbitrary_spaced` attempt 2 on Python identifier `token.text`. **Do NOT weaken during benchmark comparisons**; document clearly and evaluate whether word/assignment-scoped hardening can avoid false positives without reducing secret detection.
3. **`scripts/mission12_big_pickle_trial.py:171-191`**: `opencode run --pure --agent plan --model opencode/big-pickle` still allowed read-only workspace exploration inside the host filesystem (disclosed limitation). Mission 15 should capture tighter orchestration telemetry, structured failure classification (model reasoning vs orchestration vs timeout vs policy vs environment), and bounded retries in a new parameterized multi-repo runner without modifying Mission 12/13 scripts or historical artifacts.
4. **`firebreak/evidence.py`**: Currently loads only `pypa/packaging` M12/M13/M14 targets into `/workflow`. Needs an additive multi-repo Mission 15 section driven strictly from `results/mission15/` JSON artifacts.

## 4. Mission 15 Priorities

1. **Priority 1 (Highest):** Run genuine `opencode/big-pickle` repair attempts on **multiple independent open-source repositories** outside `pypa/packaging` (`pallets/itsdangerous`, `pallets/markupsafe`, `python-semver/semver` or similar), each with pinned commit SHA, license, baseline reproduction, isolated Docker sandbox testing (targeted + full suite), G1–G8, and immutable evidence under `results/mission15/`.
2. **Priority 2:** Audit real failure modes across M12/M13/M15 and implement evidence-backed, bounded orchestration improvements (`scripts/mission15_benchmark.py` + reusable failure classifier / JSON-escaping diagnostics) without weakening gates.
3. **Priority 3:** Build and execute a comprehensive adversarial security test suite against the real `firebreak.patch_gate`, `firebreak.evidence`, and `firebreak.judge`; fix any confirmed flaws and add permanent regression tests.
4. **Priority 4:** Build a clean-room reproduction script and verify it in a fresh temporary directory / container.
5. **Priority 5 & 6:** Surface real Mission 15 multi-repo evidence in `/workflow` (and verifier) without hiding failures; produce a narrated walkthrough video (`espeak-ng` + real live browser interaction/terminal recording via Playwright + `ffmpeg`).
6. **Priority 7:** Run all applicable quality gates (including the 15 Docker-marked pytest tests!), conduct 3 independent hostile reviews, update manifest/checksums preserving M1–M14, and write `docs/MISSION15_FINAL_REPORT.md`.
