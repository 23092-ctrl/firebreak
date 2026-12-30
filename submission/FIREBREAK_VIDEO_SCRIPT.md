# Firebreak final video script

**Primary artifact:** `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4`

**Duration / format:** 151.72 s (2:31.72), H.264 1440×900, AAC mono 24 kHz, embedded English subtitles (34 cues)

**Poster:** `submission/FIREBREAK_FINAL_WALKTHROUGH_V2_POSTER.png`

**Captions:** `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.srt`

**Recorded:** 2026-12-30 against the local read-only judge portal at `http://127.0.0.1:17870/` from the final workspace now published as commit `de42dfb` on `main`

**Status:** genuine V2 capture; supersedes the earlier 120.16 s fallback (`submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4`), which is preserved unchanged. The V2 shows the selectable four-target `/agentic` evidence page.

> **Provenance:** real headless Chromium interaction capture driven by Playwright, not a slideshow. Narration is synthetic (`en-US-BrianNeural`, `edge-tts`). A click-indicator overlay follows real Playwright clicks because headless Chromium does not capture the OS pointer. Results come from the local read-only judge recomputing preserved artifacts or from live browser WebCrypto. Do not describe this as human-narrated.

## Narration and scene plan (matches the recorded V2)

| Time | Page / action | Spoken narration |
|---|---|---|
| 0:00–0:15 | `/playground`, Tab 01: click **Replay 25 requests**, scroll to verdict and KPIs | “AI agents can write patches, but they do not get to deploy on trust. Take this real model patch. On current traffic, it looks perfect: twenty-five for twenty-five green. Then the previous dependency returns: twenty-five silent four-oh-nine outages.” |
| 0:15–0:24 | Replay the same candidate through Firebreak; shadow sandbox catches V6 and rejects | “Replay that exact same candidate through Firebreak. The shadow sandbox catches the backward-compatibility failure and returns reject. Production changes: zero.” |
| 0:24–0:38 | Tab 02: tamper one byte → `G5_proof_binding FAIL`; reset; add `"token"` identifier → `G3_patch_content FAIL` + `BLOCKED BY GATE` | “Every patch is bound by SHA-256 to its test proof and human approval. Change one byte, and the proof is invalidated. Inject a forbidden identifier, and the deterministic policy gate blocks it before the model can argue.” |
| 0:38–0:44 | Tab 03: flip approved to true, break downstream chain, restore | “Every state transition is hash-chained. Flip one approval from false to true, and every downstream hash breaks immediately.” |
| 0:44–0:57 | `/traces?id=council-slow_dependency-300`, scroll reconstructed trace and five recorded model calls | “Firebreak records every agent decision in a hash-chained trace. On the Council trace, five real model calls show triage, remediation, and a blocking review that forces one revision. Then the reviewer accepts.” |
| 0:57–1:11 | `/traces?id=routed-slow_dependency-300`: route tag `fast_latency`, zero model calls | “But not every incident needs the Council. An evidence router reads the deterministic digest. On this slow-dependency trace, it proves the fault, routes to a no-model specialist, resolves it in thirty-eight seconds, and records zero model calls.” |
| 1:11–1:26 | `/traces?id=routed-schema_drift-300`: route `council`, missing `qty` evidence, four model calls, 6-vs-14 comparison | “When evidence is incomplete, it routes back to the Council. On schema drift, a missing quantity key is detected by the shadow replay, and four bounded calls produce the fix. Across the routed arm, six model calls replace fourteen, with zero unsafe actions.” |
| 1:26–1:58 | `/agentic`: four selectable `.case-btn` targets (`itsdangerous_year_overflow`, `more_itertools_replace_empty`, `more_itertools_falsy_exc`, `tomli_key_recursion`); scrolls through approval boundary, gate checks, diagnosis, accepted review, patch diff, full-suite evidence, runner trace, and suite table | “Now open the agentic repair suite. Four pinned bugs across three real repositories: itsdangerous, more-itertools, and tomli. Click each target to inspect its diagnosis, accepted adversarial review, exact patch, and deterministic gate checks. All four patches pass their full Docker suites: one thousand eight hundred thirty-four tests. Twelve separate role calls, every patch stopped at await approval, with zero approvals and zero source changes. This is role separation on one model runtime, not multi-model consensus.” |
| 1:58–2:13 | `/mission15`: claim verifier and pinned-targets table | “Every target is pinned to its parent commit, oracle test commit, and approved patch digest. The full suite ran in Docker against a read-only workspace that stayed unchanged, and every receipt is reproducible from the preserved artifacts in the repository.” |
| 2:13–2:22 | `/` Run 8 benchmark table | “In a forty-five incident benchmark, Firebreak met every expected outcome with zero unsafe actions, while naive deployment broke production six times.” |
| 2:22–2:32 | `/` hero, pipeline rail, factline | “AI proposes. Deterministic verifiers prove it. Humans approve it. Inspect every trace and try to break it yourself at the live judge link in the submission.” |

Exact scene boundaries are 0.6 s after each scene start because of a leading silence: s1 0.6 s, s2 14.9 s, s3 24.4 s, s4 37.7 s, s5 44.5 s, s6 56.9 s, s7 70.7 s, s8 86.4 s, s9 117.7 s, s10 132.7 s, s11 141.9 s; total 151.72 s including tail.

## What this video does and does not show

- It **does** show the `/agentic` four-target selector, clicking each target and inspecting per-case diagnosis, accepted review, patch diff, gate checks, and full-suite evidence.
- It shows the final local security/browser-test workspace as published in commit `de42dfb`.
- It does **not** imply human approval, upstream merge, independent audit, or live model inference during the video.
- The role separation uses one model runtime (`opencode/big-pickle`) across separate calls, not multi-model consensus.
- The temporary tunnel URL mentioned in earlier recording notes is expired; use the durable static mirror or Render URL in the final submission description.

## Earlier fallback

The prior 120.16 s fallback (`submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4`) is preserved unchanged for provenance but is superseded by V2 for submission.
