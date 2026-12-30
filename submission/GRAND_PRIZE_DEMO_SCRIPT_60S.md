# Firebreak — 60-Second Grand-Prize Demo Script (Human Voiceover)

**Status:** planning script retained for a human-voiced or live-URL re-record. The primary recorded walkthrough is now `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` (120.16 s, synthetic narration over real browser interaction including Council and routed traces; see `FIREBREAK_GRAND_PRIZE_WALKTHROUGH_SCRIPT.md`). This 60-second script remains an optional human-voiceover plan.

Record your own screen + voice (do **not** use `espeak`) against the deployed HTTPS URL (or local `PORT=7860 .venv/bin/python -m firebreak.judge`). Total: **60 seconds**. Open straight into the failure — no logo intro, no "Hi my name is…".

| Time | What's on screen | Exact voiceover (~145 words total) |
|---|---|---|
| **0:00–0:10** | `/playground` → Tab 01 (`d37bf8795e8b`), click **Replay 25 requests** | "Watch what happens when an AI agent deploys its own patch. On live traffic it's 25 for 25 green. The moment it hits the older dependency — 25 silent 409 outages." |
| **0:10–0:20** | Right panel turns `BLOCKED BEFORE PROD` (`V6_backward_compatible FAIL`) | "Now run that exact same patch through Firebreak. Shadow replay catches the 409 regression before production ever changes. Zero outages. Zero overrides." |
| **0:20–0:32** | Switch to Tab 02 (**Break the Patch Gate**), click **Tamper 1 byte**, then **Add `token`**, then **Reset**, then **Verify real backend receipts** | "Every patch is bound by SHA-256 to its test proof and human approval. Change one byte — proof invalidated. Slip in a forbidden construct — blocked. Hit the backend and it re-hashes real files live." |
| **0:32–0:44** | Click `/mission15` → show 4 targets, 3 repos, clean-room `all_ok: true` | "This isn't a toy fixture. Across four real open-source repos — packaging, itsdangerous, more-itertools, and tomli — six of seven real defects passed full upstream suites in Docker sandboxes, reproduced clean-room, and still waited for a human." |
| **0:44–0:53** | Click `/` → Run 8 table (`15/15`, `0 unsafe` vs naive `6/15`, `6 unsafe`) & `CONTRADICTED` claim | "In our 45-incident benchmark: Firebreak hit 15/15 with zero unsafe actions; naive deploy broke production six times. Even our verifier refuses to lie — it flags contradicted claims right next to verified ones." |
| **0:53–1:00** | Back to `/playground` hero or live URL | "AI proposes. Deterministic verifiers prove it. Humans approve it. Try to break it yourself at the link below." |

## Quick recording checklist
- Browser zoom `100%`, window `1440×900`, hide bookmarks bar and notifications.
- Speak slightly slower than normal; keep room quiet; trim dead air at start/end.
- Put the **live public HTTPS URL** on screen and as the first line of the submission description.
