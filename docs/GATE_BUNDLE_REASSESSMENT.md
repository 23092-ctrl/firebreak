# Gate Bundle reassessment

**Assessment date:** 2026-12-31
**Deadline:** 2026-12-31 20:45 IST (15:15 UTC)
**Status:** internal, non-official reassessment; no judge or organizer has scored this project.
**Candidate:** isolated copy `runtime/exp_next`; **not committed, pushed, deployed, uploaded, or submitted**.
**Public state:** `main` is `7244bf6b1353cd955aecc6a49a57470b35b4ca34`; hosted `Firebreak checks` run `52969897767` passed all four jobs. `Publish static judge mirror` run `52969897893` succeeded (`gh-pages` `00238ef566a41ceef99c5d984a2dbbd15ebe9aa9`). The Gate Bundle candidate is not yet public.

## 1. Option assessment and selection

| Option | Rubric impact | Differentiation | Feasibility | Regression risk | Evidence needed | Decision |
|---|---|---|---|---|---|---|
| **A. Independent proof verification** — portable Gate Bundle, zero-dependency standalone verifier, offline patch replay, deterministic manifest | High (Technical Depth, Utility) | High: external reviewer can verify without Firebreak install, portal, model, or API keys; replay recomputes patched digests from base files | High: Python stdlib only | Medium: changes action outputs and certificate fields; covered by focused, bundle, Docker, and full regression tests | Clean-room verifier, tamper tests, replay-forgery test, clean-container test, full non-Docker and Docker suites | **Selected** |
| **B. Reusable CI/CD integration** — GitHub Action outputs certificate and bundle, least-privilege permissions, no secrets | Medium-high (Utility, Execution) | Medium: Action already existed; the new bundle output makes the result portable | High | Low | Action fixture self-test, output assertions, tamper failure, container verifier | **Included as delivery surface for A**; no new marketplace or third-party hosted run claimed |
| **C. Agent independence** — stronger separation between diagnosis, repair, and review | Medium (Innovation, Technical Depth) | Medium: current roles are separate calls, but four targets share one model and all use the same OpenCode harness | Low within this session: changing workflow risks the preserved six-target evidence and needs live provider calls to re-validate | High | New live provider runs and an independence proof not yet available | **Not selected**; documented as a remaining weakness |

The highest-impact feasible improvement is **A**, delivered through the existing **B** Action surface. We did not add a digital signature or attestation because no trusted signing identity, key management, or external trust anchor exists. The bundle uses SHA-256 integrity binding, not a signature.

## 2. Implemented capability

- `firebreak/certificate.py` now uses only the Python standard library and includes:
  - certificate building and verification as before;
  - `base_file_sha256` binding for each changed file, recorded by `firebreak/patch_gate.py`;
  - a strict pure-Python unified-diff applier for offline replay;
  - `--repo` replay with `git show` and `--base-dir` replay with unmodified files;
  - deterministic `firebreak-gate-bundle.tar.gz` creation;
  - bundle verification for both directories and `.tar.gz` archives, with manifest file-set, size, digest, certificate, artifact, verifier, and incident-DB checks;
  - safe archive extraction that rejects absolute paths, `..`, duplicates, symlinks, and non-regular members.
- `scripts/action_gate.py` and `action.yml` now emit `bundle` and `bundle_sha256` outputs and include the bundle path in the step summary.
- The workflow `action-self-test` now extracts the standalone verifier from the bundle, runs it with `python3 -I -S` in a clean environment with `--repo`, verifies `replay_checked`, and confirms a tampered bundle copy fails.
- CI-install and path bugs found on `d159975` are fixed in the candidate: `freezegun==1.5.5` is installed for non-Docker tests; fixture roots, out-dir artifacts, and incident DB paths resolve from the working directory; archive newest-selection uses `finished_at` before mtime.
- New evidence: `results/gate_bundle_evidence/` with a sample bundle, base file, clean-room verification JSON, clean-container verification JSON, tamper JSON, and reproduction commands.

## 3. Verification evidence

| Check | Result |
|---|---|
| Test collection | **246 tests** = **222 non-Docker** (3 browser, 19 live-mode, 10 action/gate-certificate, 5 gate-bundle) + **24 Docker** |
| Local non-Docker non-browser suite | **219 passed, 27 deselected** in 138.98 s |
| Local browser suite | **3 passed** in 41.07 s |
| Local Docker suite | **24 passed, 222 deselected** in 651.93 s |
| Fresh Python 3.12 environment (`pip install -e . pytest httpx freezegun==1.5.5`) | **219 passed, 27 deselected** in 137.65 s |
| Action + bundle + Patch Gate focused tests | **24 passed, 1 deselected** in 41.03 s |
| Gate Bundle adversarial tests | **4 passed**: tampered artifact/DB/verifier/extra file/missing file/tar traversal; base-dir tamper; forged patched digest with rebuilt certificate; deterministic bundle |
| Clean-container test | **1 passed**: `python:3.14-slim`, `--network none`, `--read-only`, UID 65534, read-only base-dir; `ok=true`, `replay_checked=true` |
| Sample evidence bundle | `results/gate_bundle_evidence/firebreak-gate-bundle.tar.gz`; SHA-256 `9e7ea8db9045035f8f8700492b8103107ae5022827a1a23f8788318c3fd71dbf`; clean-room and Docker verification both `ok=true`, `replay_checked=true` |
| Checksums | Regenerated and verified after all candidate files were added |
| Hosted CI on public `7244bf6` | **Success**: `non-docker-tests`, `browser-tests`, `action-self-test`, and `docker-tests` passed (run `52969897767`); hosted Gate Bundle verification awaits candidate publication |

## 4. Rubric reassessment

Weights match the official rubric. Points are internal planning estimates, not official scores.

| Criterion | Weight | Prior estimate | New estimate | Evidence for any increase | Remaining gap |
|---|---:|---:|---:|---|---|
| Technical Architecture & Engineering Depth | 35% | 27.5 | **28.5** | Zero-dependency standalone verifier; deterministic bundle; offline replay from base files; manifest/tar hardening; 24 Docker tests including clean-container verification; 219-test clean Python 3.12 run | No digital signature or trusted external timestamp; replay checks changed-file digests but does not rerun tests; single live provider; hosted live tests default to process isolation; no external security audit |
| Innovation & Originality | 25% | 18 | **19** | Portable proof-carrying bundle with replay recomputation and explicit refusal of consistent forged changed-file claims; verifier runs without Firebreak, portal, model, or keys | Core idea still typed agents plus deterministic gates; four targets share one model and all use one harness; no independent multi-model consensus or third-party validation |
| Real-World Utility & Scalability | 25% | 16.5 | **17.5** | One-file CI output any downstream job or developer can verify offline; `--repo`/`--base-dir` replay; failure on tamper; no secrets or extra permissions | No production users, hosted deployment, canonical Pages URL, or Render runtime; no second provider; single-file benchmark; Gate Bundle candidate not yet public |
| Execution & Demo Clarity | 15% | 12 | **12.5** | 246 tests; clean-room and read-only container evidence; preserved sample bundle; CI fixes reproduced and locally verified; clearer outputs and docs | Candidate is not yet committed/pushed; public `main` CI is green; YouTube, Render, and Pages are still absent; browser/demo pages do not yet show the new bundle |
| **Total** | **100%** | **74** | **~77.5 / 100** | | |

**Honest local-candidate estimate: ~77 / 100 (range 74-80).**
**If the candidate is committed/pushed, hosted CI turns green, mirror is re-exported, and Render/YouTube/Pages are live: ~80-81 / 100.**
**Ceiling with independent third-party reproduction, security review, real adoption, a second live provider, and reliable hosted live execution: ~85-87 / 100.** A defensible **90/100 is still not available** with available resources. The new capability removes a verification-usability gap; it does not manufacture independent validation or production adoption.

## 5. Weaknesses eliminated versus remaining

**Eliminated or materially reduced in the local candidate**

1. Verifier required a Firebreak install and `PYTHONPATH`; it now runs with `python3 -I -S` and stdlib only.
2. Reviewers had to assemble certificate, artifact, and incident DB files manually; the bundle packages and binds them with a manifest.
3. A recipient could not independently recompute patched-file digests from base files; replay now does so and detects a consistent forged digest even after rebuilding the certificate and bundle.
4. Bundle members and archives had no manifest/traversal checks; verification now rejects modified, missing, extra, symlinked, and unsafe tar members.
5. The action exposed only certificate paths; it now exposes `bundle` and `bundle_sha256` and the workflow self-test exercises the standalone verifier.
6. Hosted CI failure causes on `d159975` were fixed publicly in `55939ba` and `7244bf6`; the candidate includes the same fixes plus the separate-step summary assertion fix.

**Still open**

1. The Gate Bundle candidate is not yet public; public `main` `7244bf6` has green hosted CI, but hosted Gate Bundle verification awaits publication.
2. No digital signature, trusted identity, or external timestamp; a party that controls every file can still create a self-consistent forged bundle.
3. Replay proves patch-to-file mapping, not that tests actually passed; test re-execution is not performed by the verifier.
4. No independent third-party reproduction, security audit, production users, or upstream merge.
5. No live Render runtime, canonical Pages URL, YouTube upload, or Devpost submission yet.
6. One live model provider; four targets share one model; all roles use the same OpenCode harness; agent independence remains limited.
7. Hosted live tests default to process isolation; a real-model Docker-isolated live run is not verified.
8. Judge image and V3 video predate the Gate Bundle; they were not rebuilt/re-recorded for this candidate.

## 6. Release protection and next step

- `runtime/release_baseline_20261231/` and `runtime/release_candidate_20261231/` were not modified.
- The main Git index and staged release were not modified; all work is in `runtime/exp_next`.
- No commit, push, deploy, upload, or submission was performed for this candidate.
- If validation fails, discard `runtime/exp_next` and keep the verified candidate. If authorized, commit only the reviewed candidate files, push without amend/rebase/force-push, and confirm all four hosted jobs and the mirror.
