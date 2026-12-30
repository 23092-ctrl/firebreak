# Final Competition Readiness

**Assessment date:** 2026-12-29  
**Deadline:** 2026-12-31 20:45 IST (15:15 UTC)  
**Submission state:** technically ready for local demonstration; public source repository published; public judge deployment and submission mechanics remain open.

## Readiness checklist

| Item | Status | Evidence / remaining action |
|---|---|---|
| Working local judge portal | Ready | `firebreak/judge.py`, `web/` pages, tests in `tests/test_judge.py`; GET-only + HEAD only |
| Working local console | Ready | `firebreak/server.py`, loopback-oriented; not a public multi-user service |
| Real OSS repair evidence | Ready | Three-role agentic suite across 4 pinned defects in 3 repos (`itsdangerous`, `more-itertools`, `tomli`): 12 role calls, 1,834/1,834 full-suite Docker tests |
| Multi-repository repair evidence | Ready | Mission 15: 4 targets, 3 repositories, clean-room replay preserved |
| Benchmark and routing evidence | Ready | Run 8, Council, and evidence-routed arm preserved; limits documented |
| Agentic workflow evidence page | Ready | `/agentic` and `/api/agentic-repair`; `/` overview cards fixed (`renderRepo` + `#agentic-proof`); 11 allowlisted claims (8 verify, 3 refuted; `agentic_suite` checks 72 SHA-256 receipts) |
| Full repository test run | Passed | **197/197 passed in 590.19 s**; 182 non-Docker in 68.37 s; judge + agentic 36/36; `results/` excluded from collection |
| Judge container build/smoke | Passed | `firebreak-judge:m15` digest `sha256:2aff0c0129ec193a60ea05321e434a4fe4febea4d7cffb8daae7c752660f349d` (210 MB); read-only/non-root smoke passed; all 10 pages `200`, 11 claims, canonical + 4/4 suite `VERIFIED` |
| Checksums refreshed | Done | `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` regenerated for the tracked package files (excluding large snapshot/candidate checkouts) and verified with `sha256sum -c` |
| Durable public URL | Blocked | No credentials/deployment authorized; earlier localhost.run tunnel expired |
| Public repository / commit | Done | Public repo https://github.com/23092-ctrl/firebreak (`main`); fresh clone verified `sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` (1,153 files) |
| Hosted walkthrough video | In repo | `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` is public in the GitHub repo; no separate video-platform host |
| External independent validation | Not done | Package and guide exist; no independent tester has executed them |
| Human approval / upstream disclosure | Not done | G7 remains `PENDING`; no merge or disclosure claimed |
| Student/team eligibility | Unconfirmed | Verify directly with the official rules before submitting |
| Devpost submission | Not done | Submit after deployment, links, and eligibility are settled |

## Submission package assets

- Primary video: `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` (120.16 s, public in the GitHub repo).
- Technical brief: `submission/FIREBREAK_TECHNICAL_BRIEF.md`.
- Devpost draft: `submission/DEVPOST_SUBMISSION_DRAFT.md`.
- Judge guide: `docs/JUDGE_GUIDE.md`.
- Final architecture and limits: `docs/FINAL_AGENTIC_ARCHITECTURE.md`, `docs/FINAL_SECURITY_STATUS.md`, `docs/FINAL_DEPLOYMENT_STATUS.md`.
- Evidence: `results/agentic_repair/`, `results/mission15/`, `results/run8/`, `results/council/`, `results/routed/`, and the read-only API/UI.

## Hard blockers before submission

1. Confirm whether a live judge URL is mandatory and obtain hosting credentials/authorization if so.
2. Confirm whether a separate video-platform host is required beyond the public repo-hosted walkthrough video.
3. Confirm student eligibility and team rules directly from the official source.
4. Re-run the full test suite and judge-container smoke after final edits, then refresh checksums.
5. Submit on Devpost before the deadline only with claims that match the preserved artifacts.

## Claim discipline

Every public statement must stay within the evidence:

- Say **“role-separated invocations of one model”**, not independent models.
- Say **“AWAITING_APPROVAL”**, not approved, promoted, merged, or production-ready.
- Say **“no-network Docker validation”** for candidate tests; do not claim the model process itself was OS-sandboxed.
- Include the Gemini helium timeout and Gemini 3.6 quota fallback when describing model selection.
- Do not claim a live public URL, third-party audit, or upstream acceptance unless it actually occurs.
