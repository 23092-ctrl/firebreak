# Firebreak — Grand-Prize Walkthrough Script & Provenance

> **Superseded for submission:** use `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4` (151.72 s, includes `/agentic` selector; see `FIREBREAK_VIDEO_SCRIPT.md`). This file documents the preserved earlier 120.16 s fallback.

**Video:** `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4`  
**Length:** 120.16 s · H.264 1440×900 · AAC mono · English soft subtitles embedded (28 cues)  
**Poster:** `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH_POSTER.png`  
**Subtitles:** `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.srt`  
**Recorded:** 2026-12-29 against the local read-only judge portal at `http://127.0.0.1:7860`.

> **Disclosure:** This is a real browser-interaction capture of the running judge portal, not a slideshow. The narration is synthetic (`en-US-BrianNeural` via `edge-tts`). Because headless Chromium does not capture the OS pointer, a small click-indicator overlay follows the real Playwright mouse events. No state is faked: every result shown is computed by the portal from preserved artifacts or live browser WebCrypto. The video says “the live judge link in the submission” rather than baking in the temporary localhost.run URL.

## Scenes

| Spoken time | Page / interaction | Narration |
|---|---|---|
| 0:00–0:14 | `/playground`, Tab 01. Click **Replay 25 requests**, scroll to the verdict and KPIs | "AI agents can write patches, but they do not get to deploy on trust. Take this real model patch. On current traffic, it looks perfect: twenty-five for twenty-five green. Then the previous dependency returns: twenty-five silent four-oh-nine outages." |
| 0:14–0:24 | Same tab, replay the **exact same candidate** again; Firebreak side catches V6 and blocks | "Replay that exact same candidate through Firebreak. The shadow sandbox catches the backward-compatibility failure and returns reject. Production changes: zero." |
| 0:24–0:37 | Tab 02. Tamper one byte → `G5_proof_binding FAIL`; reset; **Add "token" identifier** → `G3_patch_content FAIL` + `BLOCKED BY GATE` | "Every patch is bound by SHA-256 to its test proof and human approval. Change one byte, and the proof is invalidated. Inject a forbidden identifier, and the deterministic policy gate blocks it before the model can argue." |
| 0:37–0:44 | Tab 03. **Flip approved → true** breaks the downstream chain; restore intact chain | "Every state transition is hash-chained. Flip one approval from false to true, and every downstream hash breaks immediately." |
| 0:44–0:56 | `/traces?id=council-slow_dependency-300`. Scroll the reconstructed trace and five real model calls | "Firebreak records every agent decision in a hash-chained trace. On the Council trace, five real model calls show triage, remediation, and a blocking review that forces one revision. Then the reviewer accepts." |
| 0:56–1:10 | `/traces?id=routed-slow_dependency-300`. Route tag `fast_latency`; zero model calls; 38 s recovery | "But not every incident needs the Council. An evidence router reads the deterministic digest. On this slow-dependency trace, it proves the fault, routes to a no-model specialist, resolves it in thirty-eight seconds, and records zero model calls." |
| 1:10–1:26 | `/traces?id=routed-schema_drift-300`. Route `council`, missing `qty` evidence, four model calls; routed-arm 6-vs-14 comparison | "When evidence is incomplete, it routes back to the Council. On schema drift, a missing quantity key is detected by the shadow replay, and four bounded calls produce the fix. Across the routed arm, six model calls replace fourteen, with zero unsafe actions." |
| 1:26–1:40 | `/mission15`. Claim verifier, then pinned-targets table | "This is not a toy fixture. Across four pinned real defects in three open-source repositories, Firebreak produced patches that passed their full upstream suites, verified clean-room in Docker, and still waited for a human approval on every one." |
| 1:40–1:49 | `/` benchmark table (`Run 8`) | "In a forty-five incident benchmark, Firebreak met every expected outcome with zero unsafe actions, while naive deployment broke production six times." |
| 1:49–1:59 | `/` hero, pipeline rail, and updated factline | "AI proposes. Deterministic verifiers prove it. Humans approve it. Inspect every trace and try to break it yourself at the live judge link in the submission." |

## Recording notes

- Browser: `/usr/bin/chromium` driven by Playwright, viewport `1440×900`, device scale factor `1`, local-only requests.
- Capture: Playwright WebM screencast; no cutaway frames or simulated text. Audio generated per scene with `edge-tts`, concatenated, then encoded to AAC; captions derived from the actual narration.
- The page still carries its **Honesty contract**: the public judge server is GET/HEAD-only and read-only; replays use preserved artifacts; live browser WebCrypto SHA-256; no server writes, model calls, or simulated victories.
- The temporary tunnel URL verified on 2026-12-29 was `https://4dcc839b9abaef.app.lhr.life`. It is machine-dependent; use a durable Render/Fly URL in the final submission if available, and update the Devpost field accordingly.

## Claims not made

- Not a claim of universal autonomous repair, production readiness, independent audit, or upstream merges.
- The Mission 15 patches remain `AWAIT_APPROVAL`; 0 approvals and 0 source-repo changes.
- The benchmark is a two-service synthetic fixture with a local 3B model, not a competitor benchmark.
