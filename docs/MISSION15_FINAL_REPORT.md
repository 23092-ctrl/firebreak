# Mission 15 — Final Report

**Date:** 2026-12-28  
**Repository:** `/home/cheikh/projects/firebreak` (`HEAD adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` + preserved uncommitted tree; **no commit or push performed**)  
**Classification:** **READY FOR LOCAL JUDGE DEMO & CONTAINERIZED SELF-HOSTING; PUBLIC HOSTING BLOCKED (NO CREDENTIALS/AUTHORIZATION); NO EXTERNAL AUDIT YET**

---

## 1. Deliverables produced

| Deliverable | Path | Status |
|---|---|---|
| Baseline & benchmark specification | `docs/MISSION15_BASELINE.md`, `docs/MISSION15_REPAIR_BENCHMARK.md`, `scripts/mission15_benchmark.py`, `docker/sandbox-m15.Dockerfile` | Complete |
| Multi-repo repair results | `results/mission15/`, `docs/MISSION15_REPAIR_RESULTS.md`, `docs/MISSION15_REPAIR_ENGINE_REVIEW.md` | Complete (4 targets / 3 repos / 5 attempts / 4 patches) |
| Adversarial hardening | `firebreak/patch_gate.py`, `firebreak/repo_guard.py`, `tests/test_mission15_adversarial.py`, `docs/MISSION15_ADVERSARIAL_SECURITY_REPORT.md` | Complete (11 adversarial tests; XML finding fixed) |
| Clean-room reproducibility | `scripts/mission15_cleanroom.py`, `results/mission15/cleanroom_result.json`, `docs/MISSION15_REPRODUCIBILITY_GUIDE.md` | Complete (`all_ok=true`, 157.61 s) |
| Mission 15 judge experience | `firebreak/evidence.py` (`mission15_summary`, `mission15_multi_repo` claim), `firebreak/judge.py` (`/mission15`, `/api/mission15`), `web/mission15.html`, links in `web/workflow.html` & `web/judge.html`, `docs/MISSION15_JUDGE_EXPERIENCE.md`, `docs/JUDGE_GUIDE.md` | Complete |
| Live recorded walkthrough | `submission/MISSION15_WALKTHROUGH.mp4` (3.6 MiB, 113.36 s, H.264 1440×900 + AAC narration), `submission/MISSION15_WALKTHROUGH_SCRIPT.md` | Complete (real-time Xvfb Chromium capture; synthesized narration) |
| Hostile reviews & readiness | `docs/MISSION15_COMPETITION_READINESS.md` | Complete (3 internal hostile reviews; not external audit) |
| Container & tests | `Dockerfile`, `firebreak-judge:m15` (`sha256:d6346206661bfc7b699a727b4daa435fc006c180bb702dfc7f2c450131dc551f`), `tests/test_judge.py` | Rebuilt & smoke-tested read-only/non-root |
| Checksums | `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt`, `docs/SUBMISSION_PACKAGE_MANIFEST.md` | Regenerated at Phase I |

---

## 2. Key measured results

### Mission 15 repair outcomes

| Target (repo) | Attempt | Outcome | Targeted | Full suite effective | Patch SHA-256 prefix | Approved / source changed |
|---|---|---|---|---|---|---|
| `itsdangerous_year_overflow` (`pallets/itsdangerous`) | 2 (attempt 1 orchestration failure) | `AWAIT_APPROVAL` | 7/7 | 297/297 | `29a59d848ced0f96` | false / false |
| `more_itertools_replace_empty` (`more-itertools/more-itertools`) | 1 | `AWAIT_APPROVAL` | 6/6 | 766/767 at pids=64 → **767/767** at pids=256 (`+21,197` subtests) | `7b9eeff007dc1705` | false / false |
| `more_itertools_falsy_exc` (`more-itertools/more-itertools`) | 1 | `AWAIT_APPROVAL` | 10/10 | 752/753 at pids=64 → **753/753** at pids=256 (`+21,169` subtests) | `0c69e8abaa8640b1` | false / false |
| `tomli_key_recursion` (`hukkin/tomli`) | 1 | `AWAIT_APPROVAL` | 5/5 | 17/17 | `a9016ddbb3a30ecb` | false / false |

Initial `pids=64` full-suite runs for the two `more-itertools` targets failed only on `TestConcurrentTee.test_concurrent_consumers` with `RuntimeError: can't start new thread` at `Thread-64`. The control run on the unpatched parent fails at 64 and passes at 256; at 256 the same preserved patches pass 767 and 753 tests. Zero approvals, zero promotions, zero source changes.

### Cross-mission generalization

Combined Missions 12–15: **4 independent OSS repos, 7 pinned defects, 10 attempts, 7 generated patches, 6 `AWAIT_APPROVAL`, 6 full-suite passes, 1 policy rejection, 2 failures/timeouts, 0 approvals/promotions**.

### Verification commands and results

```text
compileall -q firebreak scripts                                  OK
pytest -q -m "not docker"                                        145 passed, 15 deselected in 54.82s
pytest -q -m docker                                              15 passed, 145 deselected in 570.36s
pytest -q tests/test_judge.py tests/test_mission15_adversarial.py   tests/test_patch_gate.py tests/test_red_team.py   tests/test_repo_guard.py tests/test_mission11_approval.py      59 passed in 37.89s
semgrep scan --config p/python <M15-related files>               0 findings
gitleaks detect --no-git --source <dirs>                         no leaks (tests: only synthetic fixture copies in __pycache__)
scripts/mission15_cleanroom.py                                   prepare_ok=true, all_ok=true, 4/4 replays, 157.61s
docker build -t firebreak-judge:m15 .                            OK
read-only container smoke                                        /mission15 200, /api/mission15 200, verify VERIFIED, POST 405
results/mission15/integrity_audit.json                           ok=true, problems=[]
```

---

## 3. Bugs caught and fixed during Mission 15

- **Untracked patch side files:** `patch_gate._apply_patch` now rejects unexpected untracked files before hashing/applying.
- **Out-of-clone symlink read:** `patch_candidate_result` validates every parsed path with `rg._assert_safe_target()` before reading `before_texts`.
- **Sandbox pid limit:** diagnosed via controlled unpatched-parent experiment; runner now supports `pids_limit` override and clean-room/follow-up runs use 256 for `more-itertools`.
- **Verifier XML hardening:** rejected DOCTYPE/ENTITY before JUnit XML parsing; documented required `0755` sandbox-read permission.
- **Judge page JS duplicate declaration** caught during live recording and fixed; final video was re-recorded and visually inspected.
- **False doc statement** caught during review (cleanroom output flag); guide corrected to match script.

---

## 4. Honest limits and blockers

- Small sample: 4 targets, 3 repos, 1 model (`opencode/big-pickle`), single-file Python patches (4–12 changed lines). Prompt supplied relevant source slices and upstream test failure output; open-ended repo navigation is not tested.
- Clean-room replay validates preserved patches/environment/oracles/full suites deterministically; it does not rerun the stochastic model call.
- No human approval, promotion, upstream merge, disclosure, commit, or push exists.
- All hostile reviews and adversarial tests are internal; no independent external tester has run the package yet.
- Public hosting remains **blocked**: no domain, credentials, or authorization; no live public URL exists.
- Local Docker daemon/kernel are trusted; container isolation reduces but does not eliminate host escape risk.
- `summary.json` preserves `targets_full_suite_passed=2` from the initial pids=64 field; effective 4/4 requires the pids-256 proof and is what the verifier/UI displays.

---

## 5. Next operator steps

1. Optional independent validation: run `docs/MISSION15_REPRODUCIBILITY_GUIDE.md` and the Docker container smoke.
2. Decide whether a hosted URL is required; obtain credentials/authorization before any deployment.
3. Review and intentionally stage/commit/push the working tree (no commit/push has been performed).
4. Submit package with `submission/MISSION15_WALKTHROUGH.mp4`, reports, and checksum verification.
