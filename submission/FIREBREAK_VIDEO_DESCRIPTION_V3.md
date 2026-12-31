# Firebreak V3 video description (YouTube / Devpost)

**Video:** `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` — 3:36.32, 1440×900, synthetic narration, real headless Chromium capture, English subtitle sidecar `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.srt`.

## Description

AI coding agents can propose a fix that looks perfect on today's traffic and silently breaks an older dependency. Firebreak is a proof-before-approval control plane for AI-written patches: role-separated agents propose, deterministic verifiers and sandboxed tests prove, and humans keep the approval boundary.

In this 3.5-minute walkthrough recorded against the local read-only Judge Portal on 2026-12-31:

- Replay the preserved silent-409 outage: the same model patch passes 25/25 current requests and causes 25/25 failures against the previous dependency; Firebreak's shadow sandbox blocks it before production.
- Inspect the six-target `/agentic` repair suite across four OSS repositories: separate diagnosis, repair, and adversarial-review calls, typed handoffs, hash-bound patches, gate checks G1–G8, and full-suite Docker evidence. Every target stops at `AWAIT_APPROVAL` with zero approvals and zero source changes.
- See the adversarial reviewer reject and force retries on the tomli hex-escape target.
- Open `/live`: quota guidance, bounded quotas, and the archived real run `df2c0b485061` with two quota-exhausted fallbacks that still reached `AWAIT_APPROVAL` with 36/36 tests passing.
- Watch a fresh live run `924f4c67c889` over HTTPS, again with fallbacks, completing in 28 s and stopping at the gate with `approved=false`.

Honesty notes: preserved `/agentic` results are stored model runs, not live inference during the video. The archived `/live` block is clearly labeled history, not a new execution. The fresh run in scene 9 is a real live call made during recording; no stub run is shown. Live test isolation in the recording is process isolation (scrubbed env, rlimits, timeout, disposable clone), which is weaker than the Docker sandbox used for preserved evidence; the page states this. Four agentic targets share one model; two use three distinct models per role through the same OpenCode harness and orchestrator, not independent multi-model consensus or third-party audit. No patch is human-approved, merged, or deployed. No independent audit or production SLA is claimed.

Links: source code, technical brief, judge guide, reproduction guide, and evidence index are in `submission/DEVPOST_FINAL_SUBMISSION.md`.

## Upload checklist (user)

- [ ] Upload `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4`; confirm visibility and playback.
- [ ] Paste the public/unlisted URL into Devpost and replace `[YOUTUBE_VIDEO_URL]`.
- [ ] Use `submission/FIREBREAK_FINAL_WALKTHROUGH_V3_POSTER.png` as the thumbnail.
