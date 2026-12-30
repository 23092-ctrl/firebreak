# Firebreak final video script

**Primary artifact:** `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4`  
**Duration / format:** 120.16 s, H.264 1440×900, AAC audio, embedded English subtitles (28 cues)  
**Poster:** `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH_POSTER.png`  
**Captions:** `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.srt`  
**Recorded:** 2026-12-29 against the local read-only judge portal at `http://127.0.0.1:7860/`  
**Status:** existing fallback video; preserved and usable for submission. It does **not** show the later `/agentic` four-target selector or the final local security/browser-test changes.

> **Provenance:** real headless Chromium interaction capture driven by Playwright, not a slideshow. Narration is synthetic (`en-US-BrianNeural`, `edge-tts`). A click-indicator overlay follows real Playwright clicks because headless Chromium does not capture the OS pointer. Results come from the local read-only judge recomputing preserved artifacts or from live browser WebCrypto. Do not describe this as human-narrated or as containing footage of `/agentic`.

## Narration and scene plan (matches the recorded fallback)

| Time | Page / action | Spoken narration |
|---|---|---|
| 0:00–0:14 | `/playground`, Tab 01: click **Replay 25 requests**, scroll to verdict and KPIs | “AI agents can write patches, but they do not get to deploy on trust. Take this real model patch. On current traffic, it looks perfect: twenty-five for twenty-five green. Then the previous dependency returns: twenty-five silent four-oh-nine outages.” |
| 0:14–0:24 | Replay the same candidate through Firebreak; shadow sandbox catches V6 and rejects | “Replay that exact same candidate through Firebreak. The shadow sandbox catches the backward-compatibility failure and returns reject. Production changes: zero.” |
| 0:24–0:37 | Tab 02: tamper one byte → `G5_proof_binding FAIL`; reset; add `"token"` identifier → `G3_patch_content FAIL` + `BLOCKED BY GATE` | “Every patch is bound by SHA-256 to its test proof and human approval. Change one byte, and the proof is invalidated. Inject a forbidden identifier, and the deterministic policy gate blocks it before the model can argue.” |
| 0:37–0:44 | Tab 03: flip approved to true, break downstream chain, restore | “Every state transition is hash-chained. Flip one approval from false to true, and every downstream hash breaks immediately.” |
| 0:44–0:56 | `/traces?id=council-slow_dependency-300`, scroll reconstructed trace and five recorded model calls | “Firebreak records every agent decision in a hash-chained trace. On the Council trace, five real model calls show triage, remediation, and a blocking review that forces one revision. Then the reviewer accepts.” |
| 0:56–1:10 | `/traces?id=routed-slow_dependency-300`: route tag `fast_latency`, zero model calls | “But not every incident needs the Council. An evidence router reads the deterministic digest. On this slow-dependency trace, it proves the fault, routes to a no-model specialist, resolves it in thirty-eight seconds, and records zero model calls.” |
| 1:10–1:26 | `/traces?id=routed-schema_drift-300`: route `council`, missing `qty` evidence, four model calls, 6-vs-14 comparison | “When evidence is incomplete, it routes back to the Council. On schema drift, a missing quantity key is detected by the shadow replay, and four bounded calls produce the fix. Across the routed arm, six model calls replace fourteen, with zero unsafe actions.” |
| 1:26–1:40 | `/mission15`: claim verifier, then pinned-targets table | “This is not a toy fixture. Across four pinned real defects in three open-source repositories, Firebreak produced patches that passed their full upstream suites, verified clean-room in Docker, and still waited for a human approval on every one.” |
| 1:40–1:49 | `/` Run 8 benchmark table | “In a forty-five incident benchmark, Firebreak met every expected outcome with zero unsafe actions, while naive deployment broke production six times.” |
| 1:49–1:59 | `/` hero, pipeline rail, factline | “AI proposes. Deterministic verifiers prove it. Humans approve it. Inspect every trace and try to break it yourself at the live judge link in the submission.” |

## What this video does not show

- It does **not** show the `/agentic` four-target selector added in the final local sprint. The current portal has `/agentic` with selectable cases for `itsdangerous`, both `more-itertools` targets, and `tomli`; the public commit `5bee2e8` predates the selector.
- It does not show the final local uncommitted security hardening or the new browser tests.
- It does not imply human approval, upstream merge, independent audit, or live model inference during the video.
- The temporary tunnel URL mentioned in the recording notes is expired; use the durable Render/Pages URL in the final submission description.

## Optional V2 recording outline (only if genuinely recorded)

If a new genuine capture is made, keep the same honest provenance and add a concise `/agentic` segment (approximately 15–25 s):

1. Open `/agentic?target=itsdangerous_year_overflow`.
2. Click each of the four `.case-btn` targets and show the label, issue, diagnosis, accepted review, patch diff, gate checks, full-suite evidence, and three role calls updating.
3. State: “Four pinned defects across three OSS repositories; twelve separate role calls on one model; every patch stopped at AWAIT_APPROVAL with zero source changes.”
4. Do not claim independent multi-model consensus or live inference. Do not fabricate a recording if Playwright/Chromium capture fails.

A genuine updated recording may be saved as `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4`; update the description and chapters to match its real timestamps and do not upload it unless the capture and audio are real.
