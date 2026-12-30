# Final Competition Readiness

**Assessment date:** 2026-12-30  
**Deadline:** 2026-12-31 20:45 IST (15:15 UTC)  
**Submission state:** technically ready for local demonstration and final packaging in the current workspace; public source repository published; GitHub Actions green on public `5bee2e8`; static judge mirror published to `gh-pages`; final local edits remain **uncommitted**; durable public URL, video upload, and Devpost submission remain open user actions.

## Readiness checklist

| Item | Status | Evidence / remaining action |
|---|---|---|
| Working local judge portal | Ready | `firebreak/judge.py`, `web/` pages, tests in `tests/test_judge.py`; GET-only + HEAD only |
| Working local console | Ready | `firebreak/server.py`, loopback-oriented; not a public multi-user service |
| Real OSS repair evidence | Ready | Three-role agentic suite across 4 pinned defects in 3 repos (`itsdangerous`, `more-itertools`, `tomli`): 12 role calls, 1,834/1,834 full-suite Docker tests |
| Multi-repository repair evidence | Ready | Mission 15: 4 targets, 3 repositories, clean-room replay preserved |
| Benchmark and routing evidence | Ready | Run 8, Council, and evidence-routed arm preserved; limits documented |
| Agentic workflow evidence page | Ready | `/agentic` now has selectable buttons and `?target=` deep links for all 4 cases, showing issue, diagnosis, accepted review, patch diff/SHA-256, gate checks, tests, three role calls, and runner trace; `/` overview cards fixed; 11 allowlisted claims (8 verify, 3 refuted; `agentic_suite` checks 72 SHA-256 receipts) |
| Full repository test run | Passed | Current workspace: **214 tests** = 191 non-Docker (incl. 3 Playwright/Chromium browser tests) + 23 Docker; local split runs passed (191 in 85.08 s; 23 in 558.03 s). Public `5bee2e8`: **200 tests** (177 + 23) green on GitHub-hosted Actions. `results/` excluded from collection |
| Judge container build/smoke | Passed | `firebreak-judge:m15` digest `sha256:103841367a3225dd044fa2263eb1c692ccd0ac6841a669a2839cb70b216fa020` (210,094,585 bytes); read-only/non-root smoke under strict Host allowlisting and `PORT=18080` passed; all 10 page URLs `200`, 11 claims, 4/4 suite `VERIFIED`, 27/27 chains, `POST` 405, no host paths, `health=healthy` |
| Checksums refreshed | Done | `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` regenerated after the final edits for tracked package files (excluding large snapshot/candidate checkouts) and verified with `sha256sum -c` |
| Durable public URL | Pending user | Static judge mirror is published to `gh-pages`; enable Pages (Deploy from a branch → `gh-pages` / root) to serve https://23092-ctrl.github.io/firebreak/. Render deployment needs the user account/credentials; follow `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md` and run `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`. No live URL yet. |
| Public repository / commit | Done for `5bee2e8` | Public repo https://github.com/23092-ctrl/firebreak (`main`); GitHub Actions checks and static mirror publish are green for `5bee2e8`; final local changes/new docs/checksums are **uncommitted** and not yet in a fresh clone until the user pushes |
| Hosted walkthrough video | In repo; upload pending | `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` (120.16 s fallback, predates `/agentic` selector) is public in the GitHub repo; YouTube upload and metadata are user actions (`submission/FIREBREAK_VIDEO_*.md`) |
| External independent validation | Not done | Package and guide exist; no independent tester has executed them |
| Human approval / upstream disclosure | Not done | G7 remains `PENDING`; no merge or disclosure claimed |
| Student/team eligibility | Unconfirmed | Verify directly with the official rules before submitting |
| Devpost submission | Not done | Copy-ready `submission/DEVPOST_FINAL_SUBMISSION.md`; user fills live/video URLs and submits after deployment/upload/eligibility |

## Submission package assets

- Primary video: `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` (120.16 s, public in the GitHub repo).
- Technical brief: `submission/FIREBREAK_TECHNICAL_BRIEF.md`.
- Devpost copy: `submission/DEVPOST_FINAL_SUBMISSION.md` (supersedes `submission/DEVPOST_SUBMISSION_DRAFT.md`).
- Judge guide: `docs/JUDGE_GUIDE.md`.
- Reproduction and evidence map: `docs/FINAL_REPRODUCTION_GUIDE.md`, `docs/FINAL_EVIDENCE_INDEX.md`.
- Render deployment: `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`, `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`.
- Final assessment/verification/handoff: `docs/FINAL_COMPETITIVE_ASSESSMENT.md`, `docs/FINAL_RELEASE_VERIFICATION.md`, `submission/FINAL_USER_HANDOFF.md`.
- Final architecture and limits: `docs/FINAL_AGENTIC_ARCHITECTURE.md`, `docs/FINAL_SECURITY_STATUS.md`, `docs/FINAL_DEPLOYMENT_STATUS.md`.
- Evidence: `results/agentic_repair/`, `results/mission15/`, `results/run8/`, `results/council/`, `results/routed/`, and the read-only API/UI.

## Hard blockers before submission

1. Commit and push the final workspace (`5bee2e8` does not include the final selector, hardening, browser tests, docs, or refreshed checksums); wait for public CI to pass.
2. Enable GitHub Pages from `gh-pages` for https://23092-ctrl.github.io/firebreak/ if using the static mirror.
3. Deploy the read-only Judge Portal on Render, set `FIREBREAK_JUDGE_ALLOWED_HOSTS`, and run the post-deployment smoke script.
4. Upload the walkthrough video (existing fallback or genuine current capture) and replace `[YOUTUBE_VIDEO_URL]` in the Devpost copy.
5. Confirm student/team eligibility and submission requirements directly from the official source.
6. Submit on Devpost before the deadline only with live, verified links and claims matching preserved artifacts.

## Claim discipline

Every public statement must stay within the evidence:

- Say **“role-separated invocations of one model”**, not independent models.
- Say **“AWAITING_APPROVAL”**, not approved, promoted, merged, or production-ready.
- Say **“no-network Docker validation”** for candidate tests; do not claim the model process itself was OS-sandboxed.
- Include the Gemini helium timeout and Gemini 3.6 quota fallback when describing model selection.
- Do not claim a live public URL, third-party audit, or upstream acceptance unless it actually occurs.
