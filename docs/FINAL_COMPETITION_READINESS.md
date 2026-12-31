# Final Competition Readiness

**Assessment date:** 2026-12-31
**Deadline:** 2026-12-31 20:45 IST (15:15 UTC)
**Submission state:** the six-target agentic suite, per-role model separation, opt-in bounded live run with quota/fallback/retry handling, optional Docker-backed live test isolation, portable Gate Certificate with offline verifier, 241 tests, final Docker image, and V3 walkthrough are in the **uncommitted working tree**. Public `main` remains at `64c6c1a`; the `gh-pages` static mirror (public via htmlpreview) and hosted CI still reflect the prior 214-test/four-target state. Genuine 216.32 s V3 walkthrough shows the six-target `/agentic` view, archived live history, and a fresh live run. Commit/push + mirror re-export, Render deployment, YouTube upload, canonical Pages enablement, and Devpost submission remain user actions.

## Readiness checklist

| Item | Status | Evidence / remaining action |
|---|---|---|
| Working local judge portal | Ready | `firebreak/judge.py`, `web/` pages, tests in `tests/test_judge.py`; GET/HEAD only unless live mode is explicitly enabled, in which case one bounded `POST /api/live/run` route is added |
| Working local console | Ready | `firebreak/server.py`, loopback-oriented; not a public multi-user service |
| Real OSS repair evidence | Ready (working tree, uncommitted) | Role-separated agentic suite across **6 pinned defects in 4 repos** (`itsdangerous`, `more-itertools`, `tomli`, `markupsafe`): **20 recorded role calls**, **1,886/1,886 full-suite Docker tests**; 2 targets use distinct models per role, 4 share `opencode/big-pickle`; `tomli_hex_escape` has 5 calls after 2 rejected/retried attempts; markupsafe deselects 17 speedup variants (no C compiler), pure-Python 36/36 |
| Multi-repository repair evidence | Ready | Mission 15: 4 targets, 3 repositories, clean-room replay preserved |
| Benchmark and routing evidence | Ready | Run 8, Council, and evidence-routed arm preserved; limits documented |
| Agentic workflow evidence page | Ready (working tree, uncommitted) | `/agentic` has selectable buttons and `?target=` deep links for all 6 cases, showing issue, per-role models, diagnosis, accepted review, patch diff/SHA-256, gate checks, tests, all recorded role calls (including rejected/retried calls), and runner trace; 11 allowlisted claims (8 verify, 3 refuted; `agentic_suite` checks **112 SHA-256 receipts**) |
| Full repository test run | Passed in working tree | Current working tree collects **241 tests** = **218 non-Docker** (incl. 3 browser + 19 live-mode + 3 gate-certificate) + **23 Docker**; final runs on 2026-12-31: non-Docker **218 passed** in 153.83 s, Docker **23 passed** in 597.25 s (see `docs/FINAL_RELEASE_VERIFICATION.md`). Public `main` (`64c6c1a`) has 214 tests with hosted CI 188 + 3 + 23 green in run `52738713799`. `action-self-test` CI job now verifies the Gate Certificate and tamper rejection. `results/` excluded from collection |
| Judge container build/smoke | Passed (working tree) | Final image `firebreak-judge:final-20261231` = `sha256:e16df927c4e036aacdc38ef9b4ee3b9ca9f49affd491d28a56003deff188758b` (377,772,320 bytes); read-only/non-root smoke under strict Host allowlisting and `PORT=18085` passed: all 10 pages `200` incl. `/live`, 11 claims, **6/6 suite `VERIFIED`, 20 calls, 2 multi-model targets, 112 receipts**, 27/27 chains, archived live run `df2c0b485061`, `POST` 405, no host paths, `health=healthy`. Live-enabled smoke passed with invalid key: clean failure on 400, archive preserved, 0 key leaks |
| Live-mode verification | Passed (working tree) | Fresh real archived run `results/live_runs/df2c0b485061` (23.27 s, 5 calls, 2 quota fallbacks, 0 retries, 36/36, `AWAITING_APPROVAL`, `approved=false`); fresh video run `924f4c67c889` (28.35 s, 2 quota fallbacks, 36/36); earlier success `12b614cf23a0` (69.29 s, two 503 fallbacks); failure modes on invalid key and exhausted retries; Docker-isolated labeled stub 297/297 and safe real failure. Default live tests use process isolation (scrubbed env, rlimits, timeout, disposable clone) |
| Checksums refreshed | Done | `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` regenerated after the final edits for tracked package files (excluding large snapshot/candidate checkouts) and verified with `sha256sum -c` |
| Public static mirror | Live via htmlpreview (prior four-target state) | https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html — all 9 pages render and `/agentic` four-target selection works. Re-export after commit/push so it shows six targets and `/live`. Canonical Pages https://23092-ctrl.github.io/firebreak/ still needs Pages enabled from `gh-pages`. |
| Durable live runtime | Pending user | Render deployment needs the user account/credentials; follow `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md` and run `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`. |
| Public repository / commit | Prior commit pushed; current work uncommitted | Public repo https://github.com/23092-ctrl/firebreak (`main` at `64c6c1a`). Commit/push the current six-target/live working tree so public source, CI, and mirror match the local evidence. |
| Hosted walkthrough video | V3 in repo; YouTube upload pending | `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` (216.32 s, shows six targets, archived live history, fresh live run, real browser capture, synthetic narration) is in the working tree; V2 (151.72 s) is public in the GitHub repo; YouTube upload is a user action (`submission/FIREBREAK_VIDEO_*_V3.md`) |
| External independent validation | Not done | Package and guide exist; no independent tester has executed them |
| Human approval / upstream disclosure | Not done | G7 remains `PENDING`; no merge or disclosure claimed |
| Student/team eligibility | Unconfirmed | Verify directly with the official rules before submitting |
| Devpost submission | Not done | Copy-ready `submission/DEVPOST_FINAL_SUBMISSION.md`; user fills live/video URLs and submits after deployment/upload/eligibility |

## Submission package assets

- Primary video: `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` (216.32 s, six targets, archived live history, fresh live run). V2 and the older 120.16 s fallback are preserved for provenance.
- Technical brief: `submission/FIREBREAK_TECHNICAL_BRIEF.md`.
- Devpost copy: `submission/DEVPOST_FINAL_SUBMISSION.md` (supersedes `submission/DEVPOST_SUBMISSION_DRAFT.md`).
- Judge guide: `docs/JUDGE_GUIDE.md`.
- Reproduction and evidence map: `docs/FINAL_REPRODUCTION_GUIDE.md`, `docs/FINAL_EVIDENCE_INDEX.md`.
- Render deployment: `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`, `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`.
- Final assessment/verification/handoff: `docs/FINAL_COMPETITIVE_ASSESSMENT.md`, `docs/FINAL_RELEASE_VERIFICATION.md`, `submission/FINAL_USER_HANDOFF.md`.
- Final architecture and limits: `docs/FINAL_AGENTIC_ARCHITECTURE.md`, `docs/FINAL_SECURITY_STATUS.md`, `docs/FINAL_DEPLOYMENT_STATUS.md`.
- Evidence: `results/agentic_repair/`, `results/mission15/`, `results/run8/`, `results/council/`, `results/routed/`, and the read-only API/UI.

## Remaining steps before submission

1. Commit and push the current tree; confirm `Firebreak checks` (including `action-self-test`) and mirror export pass.
2. Deploy the Judge Portal on Render (optionally live-enabled), set `FIREBREAK_JUDGE_ALLOWED_HOSTS`, and run the post-deployment smoke script.
3. Upload the genuine V3 walkthrough to YouTube and replace `[YOUTUBE_VIDEO_URL]` in the Devpost copy.
4. Optional: enable GitHub Pages from `gh-pages` for https://23092-ctrl.github.io/firebreak/; the htmlpreview static mirror already works.
5. Confirm student/team eligibility and submission requirements directly from the official source.
6. Submit on Devpost before the deadline only with live, verified links and claims matching preserved artifacts.

## Claim discipline

Every public statement must stay within the evidence:

- Say **“four targets used one shared model; two targets used distinct models per role through the same OpenCode harness”**, not independent-model consensus or third-party audit.
- Say **“AWAITING_APPROVAL”**, not approved, promoted, merged, or production-ready.
- Say **“no-network Docker validation”** for candidate tests; do not claim the model process itself was OS-sandboxed.
- Include the Gemini helium timeout/quota fallback, the prior PID-limit failure, the failed markupsafe node-ID attempt, the failed tomli source-label attempt, and the markupsafe speedup-variant deselection (no C compiler) when relevant.
- Do not claim a live public URL, third-party audit, upstream acceptance, a second live model provider, or a real-model Docker-isolated live run unless it actually occurs.
