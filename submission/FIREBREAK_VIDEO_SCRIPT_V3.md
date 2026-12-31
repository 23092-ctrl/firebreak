# Firebreak final video script — V3

**Primary artifact:** `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4`

**Duration / format:** 216.32 s (3:36.32), H.264 1440×900 25 fps, AAC stereo 44.1 kHz, English subtitle sidecar (9 scene cues)

**Poster:** `submission/FIREBREAK_FINAL_WALKTHROUGH_V3_POSTER.png`

**Captions:** `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.srt`

**Recorded:** 2026-12-31 (07:39–07:43 UTC) against the local portal at `http://127.0.0.1:18084/` from the current six-target working tree, before the optional Docker live-test-isolation setting was added. The default hosted live isolation in the video is therefore process isolation, and the page states that limit.

**Status:** genuine headless Chromium capture driven by Playwright, not a slideshow. Narration is synthetic (`en-US-BrianNeural`, `edge-tts`). A click-indicator overlay follows real Playwright clicks. V2 (151.72 s, four-target `/agentic` view) and the 120.16 s fallback remain unchanged for provenance.

> **Provenance and honesty:** the video shows three clearly different kinds of evidence. Preserved `/agentic` results are stored model runs, not live inference. The `/live` archive block is a saved historical run (`df2c0b485061`, started 2026-12-31T07:15:07Z, finished 07:15:30Z) and is labeled “archived history, not a new live run”. Scene 9 starts a fresh real live run (`924f4c67c889`) through the local live-enabled server; it used repaired/review fallbacks and is not copied into the repository archive. No deterministic stub run is shown or presented as real. `approved=false`, source unchanged, and G7 PENDING throughout.

## Scenes

| Time | Page / action | Spoken narration |
|---|---|---|
| 0:00–0:19 | `/playground`, click **Replay 25 requests**, show silent 409 replay and stopped production change | “AI can write a patch that looks perfect on today's traffic. In this preserved replay, the same model patch passes twenty-five current requests, then causes twenty-five silent four-oh-nine outages against the previous dependency. Firebreak turns an AI proposal into proof before any human approves it.” |
| 0:19–0:43 | `/agentic`: six selectable targets; select `markupsafe_striptags_spacing`; show approval box, target role models, and role call table | “Firebreak separates work into three agent roles: diagnosis, repair, and adversarial review. Each role runs as a separate invocation over a read-only snapshot, with typed handoffs. Here, six real open-source defects were repaired; on this target, diagnosis, repair, and review used three different models across two providers. The model proposes edits only.” |
| 0:43–1:04 | Same target: diagnosis handoff, review handoff, unified patch diff, test evidence | “This is the real diagnosis and repair handoff from a preserved run. The diagnosis names the root cause and the exact file. The repair role returns minimal typed edits. The orchestrator applies only allowlisted edits to a disposable clone, then runs the allowlisted tests. The patch is hash-bound to its proof.” |
| 1:04–1:23 | Select `tomli_hex_escape`; show review handoff and five recorded calls including rejected/retried rounds | “An adversarial reviewer tries to block the patch. It checks scope, safety, and whether the change matches the stated root cause. It can force another round. On the tomli hex-escape target, the first repair edit and the first review handoff were rejected and retried. Round two passed with five recorded calls.” |
| 1:23–1:46 | `/agentic`, `markupsafe_striptags_spacing`: G1–G8 gate checks table | “Before anything is promoted, eight deterministic checks run outside the model. G1 scope, G2 size, G3 forbidden content, G8 change relevance, G4 exact patch hash, G5 base commit, G6 allowlisted tests, and G7 human approval. Every patch stops at await approval. No agent can approve its own work.” |
| 1:46–2:06 | Same page: approval boundary and hash verification | “The human approval boundary is absolute. The workflow cannot approve, merge, or write back to the source repository. Across all six verified targets, approved is false, source changed is false, and G7 remains pending. The judge portal is read-only by default, so write methods return method not allowed.” |
| 2:06–2:28 | `/live`: quota guidance, configuration and limits, start-a-run card | “On a live-enabled deployment, judges open the live page and start the same three-role workflow on one pinned target. Guardrails are: one run at a time, a bounded number of model calls, per-IP and daily quotas, same-origin JSON only, and the API key stays on the server. A stub run is always labeled and is never shown as a real model run.” |
| 2:28–2:55 | `/live`: archived historical run `df2c0b485061`; models and disclosure with two quota fallbacks | “Quota failures are handled honestly. If a model returns a quota-exhausted four-two-nine, Firebreak records a fallback event and moves to the next model without retrying the same exhausted model. In this archived real run, repair and review both fell back after quota exhaustion, yet the run still reached await approval with thirty-six of thirty-six tests passing. If every model fails, the run fails safely and the last successful archive stays intact.” |
| 2:55–3:36 | `/live`: click **Run live repair now**; fresh real run `924f4c67c889` completes with two quota fallbacks, 36/36 tests, result models and disclosure | “Now a fresh live run against the same pinned target. Hosted models diagnose, repair, and are adversarially reviewed over HTTPS. Again, repair and review fall back after quota exhaustion. The run completes in twenty-eight seconds, with thirty-six of thirty-six tests passing. The result stops at the gate with approved false. Nothing here is merged or auto-approved. Firebreak: proof before approval.” |

## What the video does not show

- It does not show a human approval, upstream merge, independent audit, or production deployment.
- It does not show a successful real-model live run in Docker isolation. The optional Docker live-test-isolation setting was added after this recording; on a host with the sandbox image it runs baseline, targeted, Patch Gate, and full-suite tests inside the disposable Docker sandbox. The default hosted setting in the recording is process isolation and is disclosed on screen.
- No Render URL, GitHub Pages URL, or YouTube URL existed at recording time; those remain user actions.
