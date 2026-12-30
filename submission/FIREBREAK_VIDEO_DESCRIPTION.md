# Firebreak video description (copy-ready)

## Recommended title

**Firebreak — AI writes the patch. The gate decides whether it ships.**

Alternative: **Firebreak — Proof before approval for AI-written patches**

## YouTube description

```text
Firebreak is a proof-before-approval verification gate for AI-written patches and incident fixes.

AI agents can propose a fix that looks perfect on today's traffic, then silently break an older dependency. Firebreak treats every model output as an untrusted proposal: deterministic verifiers replay it against failing and regression traffic, bind the patch to a SHA-256 test proof, run allowlisted tests in a Docker sandbox, and stop at AWAIT_APPROVAL. A human must still approve before anything ships.

In this 2.5-minute V2 walkthrough recorded against the local read-only Judge Portal on 2026-12-30:
- Replay a real patch that gets 25/25 green on current traffic, then causes 25/25 silent 409s against the previous dependency.
- Tamper one patch byte and inject a forbidden token to watch the deterministic gate block execution.
- Flip an approval flag to break the hash chain.
- Inspect 27 preserved incident traces, including a blocking Council review and an evidence-routed no-model fast path.
- Open the /agentic four-target suite and click each pinned real OSS defect across three repositories, inspecting diagnosis, accepted adversarial review, patch diff, gate checks, and full-suite evidence: 1,834 passing tests, every patch stopped at AWAIT_APPROVAL with zero approvals and zero source changes.

Links:
- Source code: https://github.com/23092-ctrl/firebreak
- Public static judge mirror (works today, no Pages setting needed): https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html
- Canonical GitHub Pages URL (only if the repository owner enables Pages): https://23092-ctrl.github.io/firebreak/
- Live read-only judge runtime: [LIVE_JUDGE_URL] (Render deployment pending; omit until verified)
- Claim and evidence JSON: https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/api/judge.json
- Technical brief: https://github.com/23092-ctrl/firebreak/blob/main/submission/FIREBREAK_TECHNICAL_BRIEF.md

Current evidence snapshot (from preserved artifacts, commit de42dfb on main):
- 214 tests (191 non-Docker incl. 3 real-browser tests + 23 Docker); GitHub Actions runs 188 non-Docker, 3 browser, and 23 Docker tests.
- 4/4 agentic repair targets verified across 3 repositories; 12 separate role calls on one model (opencode/big-pickle); 297, 767, 753, and 17 full-suite tests passing = 1,834 total; every target AWAIT_APPROVAL, approved=false, source_repo_changed=false.
- 11 allowlisted claims: 8 VERIFIED, 3 CONTRADICTED (including the over-strong agentic_self_approval claim).
- 27 trace chains verified; 48 recorded model calls.

What this demo does NOT claim:
- No live model inference during the judge replay; historical evidence is recomputed from preserved artifacts.
- Role separation uses one model runtime, not multi-model consensus.
- No human approval, upstream merge, production deployment, or independent security audit.
- Candidate model calls were not OS-sandboxed; candidate tests ran in Docker isolation.
- No independent external reproduction or judge score exists.

Video provenance: real headless Chromium/Playwright capture with synthetic narration (en-US-BrianNeural), embedded English subtitles, and a click-indicator overlay over real mouse events. Timestamps and chapters are in the pinned comment / video description.
```

## Suggested tags

`AI safety, AI coding agents, software verification, deterministic gates, Docker sandbox, human-in-the-loop, incident response, Python, FastAPI, Firebreak`

## Disclosure / pinned comment

```text
Honesty notes for this demo: the V2 video is a real browser capture with synthetic narration and embedded English subtitles. The judge is a read-only GET/HEAD portal that recomputes preserved artifacts; it does not call a model or change source code. No patch is approved or merged. Role separation uses one model across separate calls, not multi-model consensus. The temporary tunnel URL from earlier recording notes is expired—use the static mirror or verified live judge URL.
```

## Chapter timestamps

See `submission/FIREBREAK_VIDEO_CHAPTERS.md`. Paste those lines at the top of the description or first pinned comment. They match the 151.72 s V2 walkthrough.

## Pre-upload checklist

- [ ] Upload `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4` (151.72 s) and paste its public/unlisted URL into Devpost.
- [ ] Replace `[LIVE_JUDGE_URL]` only after Render is deployed and `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh` passes; otherwise omit that line.
- [ ] Keep the htmlpreview static mirror link (verified functional) and omit the GitHub Pages link unless Pages is enabled.
- [ ] Video visibility is Public or Unlisted as required by Devpost; confirm the submitted URL opens in a private browser.
- [ ] Do not include expired tunnel URLs or unverified claims.
