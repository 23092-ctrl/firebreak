# Firebreak video description (copy-ready)

## Recommended title

**Firebreak — AI writes the patch. The gate decides whether it ships.**

Alternative: **Firebreak — Proof before approval for AI-written patches**

## YouTube description

```text
Firebreak is a proof-before-approval verification gate for AI-written patches and incident fixes.

AI agents can propose a fix that looks perfect on today's traffic, then silently break an older dependency. Firebreak treats every model output as an untrusted proposal: deterministic verifiers replay it against failing and regression traffic, bind the patch to a SHA-256 test proof, run allowlisted tests in a Docker sandbox, and stop at AWAIT_APPROVAL. A human must still approve before anything ships.

In this 2-minute walkthrough recorded against the local read-only Judge Portal:
- Replay a real patch that gets 25/25 green on current traffic, then causes 25/25 silent 409s against the previous dependency.
- Tamper one patch byte and inject a forbidden token to watch the deterministic gate block execution.
- Flip an approval flag to break the hash chain.
- Inspect 27 preserved incident traces, including a blocking Council review and an evidence-routed no-model fast path.
- See four pinned real OSS defects across three repositories that reached AWAIT_APPROVAL with zero approvals and zero source changes.

Links:
- Source code: https://github.com/23092-ctrl/firebreak
- Read-only judge portal: [LIVE_JUDGE_URL]
- Static judge mirror: https://23092-ctrl.github.io/firebreak/ (only if GitHub Pages has been enabled)
- Claim and evidence verifier: [LIVE_JUDGE_URL]/api/judge
- Technical brief: https://github.com/23092-ctrl/firebreak/blob/main/submission/FIREBREAK_TECHNICAL_BRIEF.md

Current evidence snapshot (from preserved artifacts):
- 214 tests in the final local workspace (191 non-Docker incl. 3 real-browser tests + 23 Docker); 200 tests on public commit 5bee2e8 (177 + 23).
- 4/4 agentic repair targets verified across 3 repositories; 12 separate role calls on one model (opencode/big-pickle); 297, 767, 753, and 17 full-suite tests passing = 1,834 total; every target AWAIT_APPROVAL, approved=false, source_repo_changed=false.
- 11 allowlisted claims: 8 VERIFIED, 3 CONTRADICTED (including the over-strong agentic_self_approval claim).
- 27 trace chains verified; 48 recorded model calls.

What this demo does NOT claim:
- No live model inference during the judge replay; historical evidence is recomputed from preserved artifacts.
- Role separation uses one model runtime, not multi-model consensus.
- No human approval, upstream merge, production deployment, or independent security audit.
- Candidate model calls were not OS-sandboxed; candidate tests ran in Docker isolation.
- The recorded walkthrough predates the latest /agentic four-target selector; the current repository and live portal include that selector. [If a genuine V2 is uploaded, replace this sentence with: The V2 walkthrough also demonstrates the /agentic four-target selector.]

Video provenance: real headless Chromium/Playwright capture with synthetic narration (en-US-BrianNeural) and a click-indicator overlay over real mouse events. Timestamps and chapters are in the pinned comment / video description.
```

## Suggested tags

`AI safety, AI coding agents, software verification, deterministic gates, Docker sandbox, human-in-the-loop, incident response, Python, FastAPI, Firebreak`

## Disclosure / pinned comment

```text
Honesty notes for this demo: the video is a real browser capture with synthetic narration. The judge is a read-only GET/HEAD portal that recomputes preserved artifacts; it does not call a model or change source code. No patch is approved or merged. The recorded walkthrough predates the final /agentic selector; the public repo documents exactly what is in the video and what is newer. The temporary tunnel URL from the recording session is expired—use [LIVE_JUDGE_URL].
```

## Chapter timestamps

See `submission/FIREBREAK_VIDEO_CHAPTERS.md`. Paste those lines at the top of the description or first pinned comment. They match the preserved 120.16 s walkthrough.

## Pre-upload checklist

- [ ] `[LIVE_JUDGE_URL]` replaced with the verified Render URL (run `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh` first).
- [ ] GitHub Pages URL opens if included; remove it if Pages is not enabled.
- [ ] If a genuine V2 is uploaded, replace the "predates /agentic" sentence and update chapters to the V2 timestamps.
- [ ] Video visibility is Public or Unlisted as required by Devpost; confirm the submitted URL opens in a private browser.
- [ ] Do not include expired tunnel URLs or unverified claims.
