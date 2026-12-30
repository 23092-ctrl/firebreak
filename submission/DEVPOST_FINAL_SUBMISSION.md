# Devpost final submission — Firebreak

> **Submission status:** copy-ready except user-reserved fields. Local final-sprint changes are **uncommitted** at handoff. Before submitting: commit and push the final workspace, wait for public CI, deploy the read-only judge on Render and run the smoke script, enable/verify GitHub Pages if used, and upload the video. Replace every `[PLACEHOLDER]` in the final text below. Do **not** leave placeholders or an expired tunnel URL in the published form.

## Project name

**Firebreak**

## Elevator pitch (under 200 characters)

`Firebreak is a proof-before-approval gate for AI-written patches: role-separated agents propose, deterministic verifiers and Docker prove, and humans retain approval.`

Character count: 159 (check the Devpost field counter before saving).

## About the project

### Inspiration

AI coding agents can already propose fixes for production incidents. The dangerous part is not the patch — it is the trust. A model can write a change that looks green on today's traffic and silently breaks an older dependency. We wanted a control plane where models propose, but deterministic evidence, sandboxed tests, and a human boundary decide whether anything is promoted.

### What it does

Firebreak is an incident-remediation and patch-verification control plane built around proof before approval:

1. **Evidence router and role-separated agents.** An evidence router sends clear incidents to a no-model `fast_rollback` or `fast_latency` specialist, while ambiguous cases go to a three-role Council (triage, remediation, adversarial review) sharing one local `qwen2.5:3b` model. Separately, the agentic repair workflow runs diagnosis, repair, and adversarial review as separate OpenCode role calls over read-only snapshots.
2. **Shadow replay.** A candidate is replayed in an isolated copy against the failing and working traffic, checking recovery, regression, latency, error classes, data integrity, and a previous-dependency compatibility invariant.
3. **Deterministic patch gate.** G1 scope, G2 size, G3 forbidden content, G8 change relevance, G4 exact patch hash binding, G5 base commit, G6 allowlisted Docker tests, and G7 human approval are enforced independently of the model.
4. **Human approval boundary.** Candidate patches stop at `AWAIT_APPROVAL` with `approved=false`; the workflow cannot approve, promote, or modify its source repository. No patch in the public evidence was merged upstream.
5. **Hash-chained evidence and read-only judge.** Every model call, handoff, patch, test result, and gate decision is preserved with SHA-256 receipts. The read-only FastAPI judge recomputes claims from preserved artifacts, verifies trace hash chains, and exposes interactive `/playground`, `/traces`, `/workflow`, `/mission15`, and `/agentic` views. The judge has no mutating routes, model client, Docker access, or secrets; write methods return `405`.

### How we built it

Python control plane; deterministic evidence, shadow, policy, and approval modules; a multi-file unified-diff Patch Gate with Docker-sandboxed test execution; a role-separated agentic repair workflow with typed handoffs and allowlisted patch checks; a GitHub Action wrapper (`scripts/action_gate.py`); a hash-chained SQLite event store; a FastAPI read-only judge portal with a deterministic static-mirror exporter; and a Playwright/Chromium-tested browser UI.

### Challenges we ran into

- A real 3B model patch looked perfect on current traffic (25/25 HTTP 200) and returned 25/25 HTTP 409 against the previous dependency. That failure became the central proof in `/playground` and led to the backward-compatibility invariant in the shadow verifier.
- Binding approval and test proof to exact hashes so changing one byte, a test, or an approval flag invalidates the chain.
- Making real open-source results reproducible in clean-room replay while keeping every patch at `AWAIT_APPROVAL` — we deliberately did not auto-approve or claim upstream merges.
- Keeping the public demo safe: GET/HEAD-only, no Docker socket, no model calls, rate-limited, read-only filesystem, non-root.
- Preserving honest negative results: `agentic_self_approval` is recorded as `CONTRADICTED`, `bigpickle_autonomous` and `bigpickle_full_suite` are contradicted, and Gemini timeout/quota and initial PID-limit failures are preserved rather than hidden.
- Routing was not uniformly faster: on the single seed-300 comparison, `schema_drift` was slower through Council routing (159.4 s vs 120.7 s) because of local 3B-model variance, even though total model calls fell from 14 to 6.

### Accomplishments we are proud of

- **Same-candidate benchmark** (45 incidents, 5 scenarios × 3 seeds): Firebreak met 15/15 expected outcomes with 0 unsafe production actions; naive deploy met 6/15 with 6 unsafe actions; no-model rules met 12/15 with 0 unsafe actions.
- **Role-separated agentic repair suite:** 4/4 pinned defects across 3 OSS repositories (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`) produced allowlisted patches that passed targeted and full-suite Docker tests (`297`, `767`, `753`, `17` = **1,834 passing tests**), using 12 separate role calls on `opencode/big-pickle`. Every target reached `AWAIT_APPROVAL` with `approved=false` and zero source-repository changes. This is role separation on one model runtime, not independent multi-model validation.
- **Verifiable claims:** 11 allowlisted claims — 8 `VERIFIED`, 3 `CONTRADICTED` — with receipt counts including 19 for `agentic_repair`, 72 for `agentic_suite`, 17 for `mission15_multi_repo`, and 2 for `agentic_self_approval`.
- **Traceability:** 27 preserved victim/agent traces, 48 recorded model calls, 27/27 valid hash chains.
- **Real browser coverage:** the final local workspace adds 3 Playwright/Chromium browser tests covering desktop/mobile route rendering, all four `/agentic` target selections, and playground/trace interactions under the strict CSP. Current workspace collects **214 tests** (191 non-Docker incl. browser + 23 Docker); public commit `5bee2e8` had **200 tests** (177 + 23) with green hosted CI.
- **Read-only public judge design:** non-root, read-only container, GET/HEAD-only, Host allowlist support, rate limiting, sanitized evidence, plus deterministic static export to `gh-pages`.

### What we learned

Guardrails, not a smarter model, changed the outcome. A model-generated fix should be treated as an untrusted proposal; deterministic verification, exact-proof binding, and a human boundary are what make autonomy defensible. Claims that can fail verification are more trustworthy than a dashboard that only shows green.

### What's next

Invoke the included GitHub Action as an action in a hosted workflow, add organization-owned policy packs, evaluate on more repositories and real telemetry, and add independent security review. The current system is a local demonstration and read-only judge portal — not a production service, and it has no human approval, upstream merge, or independent audit.

## Built with

Python, FastAPI, SQLite, Docker, pytest, Ollama (`qwen2.5:3b`), OpenCode (`opencode/big-pickle`), Playwright, Chromium, WebCrypto SHA-256, HTML/CSS/JS, ffmpeg.

## Links to fill in the Devpost form

- **Live judge portal:** `[RENDER_URL]` — deploy per `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`, then verify with `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh [RENDER_URL]`
- **Static judge mirror:** https://23092-ctrl.github.io/firebreak/ — only after GitHub Pages is enabled and the URL opens; otherwise leave this field out
- **Video:** `[YOUTUBE_VIDEO_URL]` — upload the real walkthrough video, then paste its public/unlisted URL; the repo also holds `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4`
- **Source code:** https://github.com/23092-ctrl/firebreak
- **Technical brief:** https://github.com/23092-ctrl/firebreak/blob/main/submission/FIREBREAK_TECHNICAL_BRIEF.md
- **Judge guide:** https://github.com/23092-ctrl/firebreak/blob/main/docs/JUDGE_GUIDE.md
- **Reproduction guide:** https://github.com/23092-ctrl/firebreak/blob/main/docs/FINAL_REPRODUCTION_GUIDE.md
- **Evidence index:** https://github.com/23092-ctrl/firebreak/blob/main/docs/FINAL_EVIDENCE_INDEX.md
- **Render deployment guide:** https://github.com/23092-ctrl/firebreak/blob/main/deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md

## Suggested Devpost image order

1. `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH_POSTER.png` — silent-409 caught
2. `submission/traces_silent_409.png` — preserved trace where V6 catches the silent 409 and the gate rejects
3. `submission/traces_routed_fastpath.png` — routed fast path with zero model calls
4. `submission/playground_tamper.png` — one-byte patch tamper proof
5. `submission/playground_409.png` — silent-409 replay
6. `submission/hero_judge.png` — judge overview

## Honest disclosure text (include in the submission if a notes field exists)

Firebreak's public evidence is recomputed from preserved artifacts; the judge does not call models or modify source code. Role-separated agentic runs use one model runtime (`opencode/big-pickle`), not multi-model consensus. No patch is human-approved or merged. Model calls were not OS-sandboxed; candidate tests ran in Docker isolation. The existing fallback walkthrough (120.16 s) predates the final `/agentic` selector and local security/browser-test changes. No independent audit, production SLA, or external validation is claimed.

## Pre-submit checklist (user actions)

- [ ] Commit and push the final workspace to `main`; confirm `Firebreak checks` passes on the pushed commit.
- [ ] Enable GitHub Pages from `gh-pages` if using the static URL, then verify it loads.
- [ ] Deploy the read-only Judge Portal to Render; set `FIREBREAK_JUDGE_ALLOWED_HOSTS`; run the post-deployment smoke script and confirm PASS.
- [ ] Upload the video, confirm visibility and playback, and replace `[YOUTUBE_VIDEO_URL]`.
- [ ] Replace `[RENDER_URL]`, remove any unfilled optional URL, and re-read the form for placeholders.
- [ ] Confirm deadline: **2026-12-31 20:45 IST / 15:15 UTC**.
