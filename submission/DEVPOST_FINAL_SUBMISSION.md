# Devpost final submission — Firebreak

> **Submission status:** copy-ready except user-reserved Gate Bundle commit/push, live-runtime, and YouTube fields. Public `main` is `7244bf6` and hosted `Firebreak checks` run `52969897767` passed all four jobs; `Publish static judge mirror` succeeded. The portable Gate Bundle, standalone zero-dependency verifier with offline patch replay, clean-room/container evidence, and updated docs are in the local candidate `runtime/exp_next` (246 tests; not yet committed or pushed).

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

1. **Evidence router and role-separated agents.** An evidence router sends clear incidents to a no-model `fast_rollback` or `fast_latency` specialist, while ambiguous cases go to a three-role Council (triage, remediation, adversarial review) sharing one local `qwen2.5:3b` model. Separately, the agentic repair workflow runs diagnosis, repair, and adversarial review as separate OpenCode invocations over read-only snapshots; two targets use a distinct model per role (`google/gemini-3.1-flash-lite`, `github-copilot/auto`, `opencode/big-pickle`) and four use one shared model.
2. **Shadow replay.** A candidate is replayed in an isolated copy against the failing and working traffic, checking recovery, regression, latency, error classes, data integrity, and a previous-dependency compatibility invariant.
3. **Deterministic patch gate.** G1 scope, G2 size, G3 forbidden content, G8 change relevance, G4 exact patch hash binding, G5 base commit, G6 allowlisted Docker tests, and G7 human approval are enforced independently of the model.
4. **Human approval boundary.** Candidate patches stop at `AWAIT_APPROVAL` with `approved=false`; the workflow cannot approve, promote, or modify its source repository. No patch in the public evidence was merged upstream.
5. **Hash-chained evidence and read-only judge.** Every model call, handoff, patch, test result, and gate decision is preserved with SHA-256 receipts. The read-only FastAPI judge recomputes claims from preserved artifacts, verifies trace hash chains, and exposes interactive `/playground`, `/traces`, `/workflow`, `/mission15`, `/agentic`, and `/live` views. The default judge has no mutating routes, model client, Docker access, or secrets; write methods return `405`.
6. **Live bounded run (opt-in).** On a live-enabled deployment, judges click **Run live repair now** on `/live`. The real three-role workflow runs on a bundled pinned target (`pallets/markupsafe` `markupsafe_striptags_spacing`): hosted Gemini models call read-only repository tools (`read_file`, `grep`, `list_files`), return typed handoffs, the orchestrator applies only allowlisted edits to a disposable clone, allowlisted tests run in a scrubbed-env child process, the adversarial reviewer accepts or blocks, and the deterministic Patch Gate stops at `AWAIT_APPROVAL` with `approved=false`. Guardrails: one target, one concurrent run, 8 model calls, 75 s per role, 2 runs/IP/hour, 24 runs/day, bounded retry/fallback chain on 429/503/timeouts, JSON + same-origin check on the single POST route, server-side key that never reaches browser, trace or child process, and explicit disclosure that default live test isolation is a process sandbox, weaker than Docker. On a host with Docker, `FIREBREAK_LIVE_TEST_ISOLATION=docker` runs the live baseline, targeted, Patch Gate, and full-suite tests inside the same network-none, read-only, non-root Docker sandbox used for preserved evidence; the hosted container does not expose a Docker socket. The newest real archived run (`results/live_runs/df2c0b485061`, started 07:15:07Z, finished 07:15:30Z, 5 calls, 2 quota-exhausted fallbacks, full suite 36/36) reached `AWAITING_APPROVAL` with all gate checks PASS except G7 PENDING; a new run during the V3 recording (`924f4c67c889`, 28.35 s, 2 fallbacks, 36/36) did the same. The page shows the newest archived run as clearly labeled history when live mode is off or quota is low.
7. **Portable Gate Certificate and replay-verifiable Gate Bundle.** Every Patch Gate action run writes `gate_certificate.json` and `firebreak-gate-bundle.tar.gz` beside its artifact. The bundle contains the certificate, artifact, incident databases, a manifest, and `verify_gate.py`, a standalone verifier that uses only the Python standard library. An external developer can extract the bundle and run `python3 -I -S verify_gate.py <bundle> --repo <base-repo>` without installing Firebreak, calling a model, or trusting the Judge Portal. The verifier checks the manifest, artifact digest, patch digest, changed-file and base-file digests, gate checks, incident database, and full event hash chain; with `--repo` or `--base-dir`, it also reapplies the patch offline and recomputes patched-file digests, catching a forged digest even when a certificate and bundle were rebuilt consistently. It accepts only `AWAIT_APPROVAL` or `REJECT`, requires `approved=false` and `G7_approval: PENDING`, and rejects tampered members, missing/extra files, symlinks, and unsafe archive paths. It does not rerun tests, digitally sign the bundle, or approve a patch. Local evidence includes clean `python3 -I -S` verification, a read-only network-off container test, and a sample bundle under `results/gate_bundle_evidence/`.

### How we built it

Python control plane; deterministic evidence, shadow, policy, and approval modules; a multi-file unified-diff Patch Gate with Docker-sandboxed test execution; a role-separated agentic repair workflow with typed handoffs and allowlisted patch checks; a GitHub Action wrapper (`scripts/action_gate.py`) that emits a portable Gate Certificate, an offline verifier (`scripts/verify_gate.py`), a hash-chained SQLite event store; a FastAPI read-only judge portal with a deterministic static-mirror exporter; and a Playwright/Chromium-tested browser UI.

### Challenges we ran into

- A real 3B model patch looked perfect on current traffic (25/25 HTTP 200) and returned 25/25 HTTP 409 against the previous dependency. That failure became the central proof in `/playground` and led to the backward-compatibility invariant in the shadow verifier.
- Binding approval and test proof to exact hashes so changing one byte, a test, or an approval flag invalidates the chain.
- Making real open-source results reproducible in clean-room replay while keeping every patch at `AWAIT_APPROVAL` — we deliberately did not auto-approve or claim upstream merges.
- Keeping the public demo safe while still letting judges run real agents: live runs are opt-in, bounded by per-IP and daily quotas, single-active-run, JSON + same-origin on the only POST, no key in browser/trace/child process, and a clear disclosure that live tests use weaker process isolation.
- Hosted free-tier model quota is small and variable: primary role models returned 503/high-demand and 429s during development. We added a fallback chain that records every switch as a `model_fallback` trace event and reported configured vs effective role models honestly; when quota is exhausted the run fails clearly and approves nothing.
- Preserving honest negative results: `agentic_self_approval` is recorded as `CONTRADICTED`, `bigpickle_autonomous` and `bigpickle_full_suite` are contradicted, and Gemini timeout/quota and initial PID-limit failures are preserved rather than hidden.
- Routing was not uniformly faster: on the single seed-300 comparison, `schema_drift` was slower through Council routing (159.4 s vs 120.7 s) because of local 3B-model variance, even though total model calls fell from 14 to 6.

### Accomplishments we are proud of

- **Same-candidate benchmark** (45 incidents, 5 scenarios × 3 seeds): Firebreak met 15/15 expected outcomes with 0 unsafe production actions; naive deploy met 6/15 with 6 unsafe actions; no-model rules met 12/15 with 0 unsafe actions.
- **Role-separated agentic repair suite:** 6/6 pinned defects across 4 OSS repositories (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`, `pallets/markupsafe`) produced allowlisted patches that passed targeted and full-suite Docker tests (`297`, `767`, `753`, `17`, `36`, `16` = **1,886 passing tests**), using **20 recorded role calls**. Four targets used `opencode/big-pickle` for all three roles; two targets used three distinct models per role (`google/gemini-3.1-flash-lite` diagnosis, `github-copilot/auto` repair, `opencode/big-pickle` review). `tomli_hex_escape` took 5 calls after one repair edit and one review handoff were rejected and retried. Every target reached `AWAIT_APPROVAL` with `approved=false` and zero source-repository changes. Per-role distinct models on two targets reduce single-model bias but all calls ran through the same OpenCode harness and orchestrator — not independent multi-model consensus or third-party audit. The markupsafe full suite deselected 17 speedup-parametrized variants because the sandbox has no C compiler; the pure-Python implementation passed 36/36.
- **Verifiable claims:** 11 allowlisted claims — 8 `VERIFIED`, 3 `CONTRADICTED` — with receipt counts including 19 for `agentic_repair`, **112** for `agentic_suite`, 17 for `mission15_multi_repo`, and 2 for `agentic_self_approval`. Failed attempts (Gemini timeout/quota, prior PID-limit, invalid parametrized node ID, overlong gate source label) are preserved rather than hidden.
- **Traceability:** 27 preserved victim/agent traces, 48 recorded model calls, 27/27 valid hash chains.
- **Real browser coverage, CI fixture, Gate Certificate, and Gate Bundle:** 3 Playwright/Chromium browser tests cover desktop/mobile route rendering, all six `/agentic` target selections, and playground/trace interactions under the strict CSP. The local candidate `runtime/exp_next` collects **246 tests** (222 non-Docker incl. 3 browser, 19 live-mode, 10 action/gate-certificate, and 5 gate-bundle tests + 24 Docker). Local candidate runs on 2026-12-31 passed 219 non-browser non-Docker (138.98 s), 3 browser (41.07 s), 24 Docker (651.93 s), and 219 non-browser non-Docker in a fresh Python 3.12 environment (137.65 s); see `docs/GATE_BUNDLE_REASSESSMENT.md` and `docs/FINAL_RELEASE_VERIFICATION.md`. Public `main` is `d159975` (241 tests) and hosted `Firebreak checks` run `52945505224` failed `non-docker-tests` and `action-self-test`; the candidate fixes are verified locally but not pushed. Live mode was exercised end-to-end through the HTTP API, browser UI, and real hosted calls: a fresh real run (`df2c0b485061`) recovered from two real quota-exhausted 429s via fallback in 23.27 s; a fresh run during the V3 recording (`924f4c67c889`) recovered via two fallbacks in 28.35 s; an all-models-unavailable run failed safely and preserved the prior archive; and the Docker image was smoke-tested read-only and live-enabled. The CI fixture job invokes the included `action.yml` Patch Gate action on a deterministic repo, asserts `AWAIT_APPROVAL` and unchanged source, verifies the emitted Gate Certificate and Gate Bundle offline, checks replay, and confirms tampered copies fail. Clean `python3 -I -S` and read-only network-off container verification are preserved under `results/gate_bundle_evidence/`.
- **Read-only public judge design:** non-root, read-only container, GET/HEAD-only by default, Host allowlist support, rate limiting, sanitized evidence, plus deterministic static export to `gh-pages` that is publicly usable through htmlpreview and works on any static host.
- **Live autonomous execution with a human boundary:** a judge can trigger the real orchestrated workflow from the deployed portal and watch it diagnose, repair, be adversarially reviewed, pass or fail allowlisted tests, and stop at the gate with `approved=false`.

### What we learned

Guardrails, not a smarter model, changed the outcome. A model-generated fix should be treated as an untrusted proposal; deterministic verification, exact-proof binding, and a human boundary are what make autonomy defensible. Claims that can fail verification are more trustworthy than a dashboard that only shows green.

### What's next

Commit and push the six-target/live working tree and re-export the public static mirror; run the new `action-self-test` CI job on hosted runners; add organization-owned policy packs, a second independent model provider for live role calls, evaluate on more repositories and real telemetry, and commission independent security review. The current system is a local demonstration and read-only judge portal — not a production service, and it has no human approval, upstream merge, or independent audit.

## Built with

Python, FastAPI, SQLite, Docker, pytest, Ollama (`qwen2.5:3b`), OpenCode (`opencode/big-pickle`), Google (`gemini-3.1-flash-lite`), GitHub Copilot (`auto`), Playwright, Chromium, WebCrypto SHA-256, HTML/CSS/JS, ffmpeg.

## Links to fill in the Devpost form

- **Live judge portal:** `[RENDER_URL]` — deploy per `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`, then verify with `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh [RENDER_URL]`
- **Static judge mirror (works now):** https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html — serves the 10-page read-only mirror from `gh-pages` with 13 API files, 11 claim checks, and 27 trace chains; build-info reports source commit `7244bf6`; claim JSON is recomputed at export time, not per request. The Gate Bundle candidate is not yet in the public mirror until its release is pushed and the mirror is re-exported.
- **Canonical GitHub Pages URL:** https://23092-ctrl.github.io/firebreak/ — only after GitHub Pages is enabled from `gh-pages` and the URL opens; otherwise leave this out
- **Static API JSON:** https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/api/judge.json
- **Video:** `[YOUTUBE_VIDEO_URL]` — upload the genuine V3 walkthrough `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` (216.32 s, six-target `/agentic` view, archived-history `/live` page, and a fresh live run), then paste its public/unlisted URL; repo fallback URL: https://github.com/23092-ctrl/firebreak/raw/main/submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4. V2 (151.72 s, four-target view) remains in the repository for provenance only.
- **Source code:** https://github.com/23092-ctrl/firebreak
- **Technical brief:** https://github.com/23092-ctrl/firebreak/blob/main/submission/FIREBREAK_TECHNICAL_BRIEF.md
- **Judge guide:** https://github.com/23092-ctrl/firebreak/blob/main/docs/JUDGE_GUIDE.md
- **Reproduction guide:** https://github.com/23092-ctrl/firebreak/blob/main/docs/FINAL_REPRODUCTION_GUIDE.md
- **Evidence index:** https://github.com/23092-ctrl/firebreak/blob/main/docs/FINAL_EVIDENCE_INDEX.md
- **Render deployment guide:** https://github.com/23092-ctrl/firebreak/blob/main/deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md

## Suggested Devpost image order

1. `submission/FIREBREAK_FINAL_WALKTHROUGH_V3_POSTER.png` — V3 walkthrough / gate-checks poster
2. `submission/traces_silent_409.png` — preserved trace where V6 catches the silent 409 and the gate rejects
3. `submission/traces_routed_fastpath.png` — routed fast path with zero model calls
4. `submission/playground_tamper.png` — one-byte patch tamper proof
5. `submission/playground_409.png` — silent-409 replay
6. `submission/hero_judge.png` — judge overview

## Honest disclosure text (include in the submission if a notes field exists)

Firebreak's preserved public evidence is recomputed from preserved artifacts; it does not modify source code or auto-approve anything. On a live-enabled deployment, `/live` runs the real three-role workflow with hosted models over HTTPS; default live test execution uses process isolation (scrubbed env, rlimits, timeout, disposable clone), which is weaker than the Docker sandbox used for preserved evidence. On hosts with Docker, `FIREBREAK_LIVE_TEST_ISOLATION=docker` runs live baseline, targeted, Patch Gate, and full-suite tests in the same network-none, read-only, non-root Docker sandbox; the hosted container does not expose a Docker socket. Live runs depend on hosted free-tier quota and can fail on 429/503/timeouts or model errors; quota exhaustion moves to the next fallback model, rate limits and 503s get bounded retries with backoff/`Retry-After`, every switch is recorded, and a failed run approves nothing and preserves the last successful archive. Deterministic stub runs are labeled `stub=true`, `live=false` and never shown as real. Four preserved agentic targets used one shared model (`opencode/big-pickle`) for all roles; two targets used three distinct model IDs per role through the same OpenCode harness and orchestrator — not independent multi-model consensus or third-party audit. No patch is human-approved or merged. Preserved-evidence model calls were not OS-sandboxed; candidate tests ran in Docker isolation. `markupsafe_striptags_spacing` full-suite verification deselected 17 speedup-parametrized variants because the sandbox has no C compiler; the pure-Python implementation passed 36/36. The V3 walkthrough (216.32 s) is a real browser capture with synthetic narration showing the six-target `/agentic` view, a clearly labeled archived historical live run, and a fresh real live run; V2 (151.72 s, four-target view) is preserved for provenance. No independent audit, production SLA, or external validation is claimed.

## Pre-submit checklist (user actions)

- [ ] Commit and push the current six-target working tree to `main`; confirm `Firebreak checks` (including the new `action-self-test` job) and static-mirror publish succeed on that commit.
- [ ] Re-export/verify `gh-pages` (usable via htmlpreview) now shows six targets, 20 calls, 1,886 full-suite tests, ten pages, and `/live` with the archived historical run.
- [x] Public `main` `7244bf6` has the six-target/live state, CI fixes, and a successful static mirror on `gh-pages`; hosted `Firebreak checks` run `52969897767` passed all four jobs.
- [ ] Gate Bundle candidate `runtime/exp_next` (246 tests) is not yet committed or pushed; hosted Gate Bundle verification is pending this release.
- [ ] Optionally enable GitHub Pages from `gh-pages` and verify https://23092-ctrl.github.io/firebreak/ opens; otherwise omit that URL.
- [ ] Deploy the Judge Portal to Render; set `FIREBREAK_JUDGE_ALLOWED_HOSTS`; the image now needs `git` + `pytest` + `freezegun` for live mode (Dockerfile installs them). For live clicks set `FIREBREAK_LIVE_ENABLED=1` and `FIREBREAK_LIVE_API_KEY` (server-side only), optionally `FIREBREAK_LIVE_QUOTA`, `FIREBREAK_LIVE_DAILY_RUNS`, `FIREBREAK_LIVE_RUNS_PER_IP_HOUR`. A generous key improves live reliability because hosted free-tier quota is small. Run the post-deployment smoke script and confirm PASS, then confirm `/live` shows live enabled.
- [ ] Upload the V3 video `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4`, confirm visibility and playback, and replace `[YOUTUBE_VIDEO_URL]`. Use the V3 poster as the thumbnail.
- [ ] Replace `[RENDER_URL]`, remove any unfilled optional URL, and re-read the form for placeholders.
- [ ] Confirm deadline: **2026-12-31 20:45 IST / 15:15 UTC**.
