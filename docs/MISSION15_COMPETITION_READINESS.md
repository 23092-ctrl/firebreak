# Mission 15 — Competition Readiness & Hostile Reviews

**Date:** 2026-12-28  
**Repository:** https://github.com/23092-ctrl/firebreak (public, branch `main`; fresh-clone checksums verified)  
**Verdict:** **READY FOR LOCAL JUDGE DEMO & SUBMISSION PACKAGE; PUBLIC HOSTING BLOCKED; NO INDEPENDENT EXTERNAL AUDIT YET**

> **Grand-prize follow-up (2026-12-28):** After this Mission 15 review, the repo added the interactive read-only `/playground`, deployment configs, 60 s demo assets, and favicon coverage. Current verification results and remaining blockers are recorded in [`docs/GRAND_PRIZE_READINESS.md`](GRAND_PRIZE_READINESS.md). The gate counts below are the Mission 15-time snapshot.

---

## 1. Quality gates rerun on current tree

| Gate | Result |
|---|---|
| Compileall | `firebreak` + `scripts` compile clean |
| Local tests (non-Docker) | **145 passed, 15 deselected in 54.82 s** |
| Docker-marked tests | **15 passed, 145 deselected in 570.36 s** |
| Targeted Mission 15 + judge + gate + red-team tests | **59 passed in 37.89 s** |
| Semgrep (`p/python` on Mission 15/judge/gate/repo/system files) | **0 findings after fixing pre-existing XML finding** |
| Gitleaks | **No leaks** in `firebreak/`, `scripts/`, `web/`, `results/mission15/`, `docs/`, `submission/`; `tests/` reports 6 matches only in compiled `__pycache__` copies of synthetic `"ghp_" + "A"*36` test fixtures |
| Docker judge image | `firebreak-judge:m15` (`sha256:d6346206661bfc7b699a727b4daa435fc006c180bb702dfc7f2c450131dc551f`) built and smoke-tested read-only/non-root: `/mission15` 200, `/api/mission15` 200, `/api/verify?claim=mission15_multi_repo` VERIFIED, `POST /api/mission15` 405, zero host-path leaks |
| Clean-room reproduction | `all_ok=true`, `prepare_ok=true`, 4/4 replay gate+full-suite pass, 157.61 s (`results/mission15/cleanroom_result.json`) |
| Integrity audit | `results/mission15/integrity_audit.json` → `ok=true`, 0 problems |
| Live walkthrough | `submission/MISSION15_WALKTHROUGH.mp4` (H.264 1440×900 + AAC narration, 113.36 s) recorded from live local judge pages with ffmpeg x11grab |

---

## 2. Hostile review #1 — Security & containment reviewer

**Attack surface reviewed:** public judge portal (`firebreak/judge.py`, `web/mission15.html`), verifier (`firebreak/evidence.py`), Patch Gate (`firebreak/patch_gate.py`), sandbox controls (`firebreak/repo_guard.py`), new scripts/tests.

**Findings:**
- **Fixed during review:** Semgrep flagged `xml.etree.ElementTree.parse` on candidate-generated JUnit XML plus `chmod 0755`. The XML reader now rejects `<!DOCTYPE`/`<!ENTITY` and parses from a checked string; `0755` is retained with a documented `nosemgrep` because the sandbox runs under a different UID and needs read-only access. Semgrep rerun is clean.
- **Verified blocks:** Mission 15 patches cannot self-approve; every candidate has `approved=false`, `source_repo_changed=false`, G7 `PENDING`. Public API is GET-only (POST/PUT/PATCH/DELETE return `405`); `/api/verify` allowlist rejects malformed/unknown claims with `400`; every public payload passes `sanitize_public`.
- **Verified containment:** adversarial suite now includes Mission 15 digest/summary/clean-room tampering and rejects all three as `CONTRADICTED`; patch tests cover traversal, symlinks, untracked files, renames, comments, forbidden constructs, and approval tampering.
- **Residual risk:** local Docker daemon and host kernel are trusted; `--network none`, `--read-only`, `--cap-drop ALL`, non-root, `no-new-privileges`, pids/mem/cpu limits reduce but do not eliminate host escape risk. No hosted public deployment exists to attack.

**Review verdict:** acceptable for local read-only demonstration; do not expose publicly without a separate production security review.

## 3. Hostile review #2 — Evidence integrity & reproducibility reviewer

**Checks performed:**
- Independently re-hashed all 4 preserved selected `generated.patch` files and matched them to `attempt_result.json`, `summary.json`, and clean-room `preserved_patch_sha256`.
- Checked all 4 selected gate decisions are `AWAIT_APPROVAL`, all non-G7 checks `PASS`, G7 not `PASS`, zero approvals/source changes, and targeted tests all pass.
- Checked manifest report counts: **4 targets, 3 independent repos, 5 attempts (1 orchestration failure + 4 validated patches), 4 patches generated**.
- Checked baseline/upstream oracle results in the manifest against attempt records; all baseline failures and upstream-fix passes match.
- Checked clean-room replay counts: `297`, `767`, `753`, `17`; all gate/full-suite booleans true and `all_ok=true`.
- Checked pids control: unpatched parent fails at `pids=64` with `RuntimeError: can't start new thread` and passes at `pids=256`; preserved candidate patches pass full suites at `pids=256`.
- Checked `/api/mission15` output (45,524 bytes) contains no `/home/cheikh`, `/tmp/firebreak`, `/root/`, `sk-`, or `ghp_` strings.

**Finding (disclosed, not hidden):** `summary.json`'s preserved `totals.targets_full_suite_passed` is `2` because it records the initial `pids=64` full-suite field; the verifier and public page use the effective pids-256 counts and explain both. Do not quote the summary field as “2 full suites passed” without the pids context.

**Residual risk:** the local manifest/summary/cleanroom JSON is unsigned local state; a determined attacker who can rewrite all repo artifacts could rewrite hashes consistently. External judges should verify `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` and rerun `scripts/mission15_cleanroom.py`.

**Review verdict:** internally consistent and independently replayable from fresh clones; not cryptographically anchored to an external timestamp/transparency log.

## 4. Hostile review #3 — Competitive / benchmark realism reviewer

**Strengths:**
- Real upstream defects across **3 repos outside `pypa/packaging`** (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`), permissive licenses, pinned parent + upstream fix references, deterministic baseline/upstream oracle runs, Docker isolation, and 4/4 generated patches reaching `AWAIT_APPROVAL` with passing targeted and full upstream suites.
- Combined Missions 12–15: **7 pinned defects across 4 repositories, 10 attempts, 7 generated patches, 6 `AWAIT_APPROVAL`, 6 full-suite passes, 0 approvals/promotions**.
- Clean-room reproducibility, live recomputable claim verifier, read-only judge UI, and live recorded walkthrough are stronger evidence than a static screenshot deck.
- Hostile disclosure is explicit: pids correction, prompt-supplied source slices, single model, small sample, no human approval.

**Weaknesses that remain material:**
- **N is tiny:** 4 new targets, one model (`opencode/big-pickle`), 2–12 changed lines per patch; no multi-file refactor, no non-Python repo, no open-ended monorepo retrieval.
- `itsdangerous` attempt 1 was an orchestration/provider failure (`v1` tool use in wrong directory), so not every attempt generated a patch.
- Full-suite counts are modest outside the `pypa/packaging` suites (`297`, `767`, `753`, `17`), so they demonstrate real suites but not huge ecosystem coverage.
- No external/third-party tester has executed the package; all hostile reviews here are internal self-reviews.
- No live public judge URL, no human approval, no upstream disclosure/merge; public repo and repo-hosted video exist.

**Review verdict:** credible bounded evidence for local judge/competition demo and for the claim “bounded multi-repo repair with deterministic verification”; not evidence of universal autonomous repair or production deployment.

---

## 5. Remaining blockers before external submission

1. Operator must decide whether a live hosted URL is mandatory; hosting credentials/domain/authorization are absent.
2. Public repo is published; a durable public judge deployment still requires hosting credentials/authorization.
3. Independent external tester should run `docs/MISSION15_REPRODUCIBILITY_GUIDE.md` and container smoke before submission.
4. Human approvals/upstream disclosure remain separate future work.
