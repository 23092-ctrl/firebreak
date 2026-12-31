# Final competitive assessment

> **Gate Bundle update (2026-12-31):** See [`docs/GATE_BUNDLE_REASSESSMENT.md`](GATE_BUNDLE_REASSESSMENT.md) for the current local-candidate reassessment (~77/100 local; ~80-81 after publish) and the list of eliminated versus remaining weaknesses. Public `main` `7244bf6` has green hosted CI; the Gate Bundle candidate is in `runtime/exp_next` and is not yet committed or pushed. The sections below are retained as an audit trail.

**Assessment date:** 2026-12-31
**Deadline:** 2026-12-31 20:45 IST (15:15 UTC)
**Submission:** Firebreak — a proof-before-approval verification gate for AI-written patches.

## Executive assessment

| Measure | Estimate |
|---|---:|
| Current working-tree strength (six targets, 20 calls, 1,886 full-suite tests, bounded live run + archived failure history, optional Docker live isolation, portable Gate Certificate with offline verifier, 241-test workspace; **uncommitted**) | **~74 / 100** |
| Honest range | **71–77** |
| Expected after commit/push + mirror re-export + Render live judge + YouTube V3 + canonical GitHub Pages | **~78 / 100** (75–81) |
| Realistic ceiling with independent third-party reproduction / human security review / second live model provider | **~82–84 / 100** |
| Confidence | Medium; based on rubric mapping, not judge feedback |

This is an internal, non-official estimate and must not be presented to judges as a score. It separates local working-tree evidence from what is actually pushed, deployed, and independently validated. A defensible above-90 score is not available before the deadline because independent validation, production usage, a second live model provider, and hosted public evidence are still missing.

## What changed since the prior assessment

- The working tree now expands the role-separated agentic workflow to **6 pinned defects across 4 repositories**: the preserved four-target suite plus `tomli_hex_escape` (`hukkin/tomli`) and `markupsafe_striptags_spacing` (`pallets/markupsafe`). All 6 reach `AWAIT_APPROVAL` with `approved=false` and zero source changes; full-suite Docker tests total **1,886** (`297 + 767 + 753 + 17 + 36 + 16`).
- Two targets use **three distinct model IDs per role**: `google/gemini-3.1-flash-lite` diagnosis, `github-copilot/auto` repair, `opencode/big-pickle` adversarial review. `tomli_hex_escape` required 5 calls because one repair edit and one review handoff were rejected and retried. Four targets still share `opencode/big-pickle` across all roles.
- The evidence verifier generalizes to retries and accepted repair rounds, validates per-role model attribution, failed-call trace consistency, and read-only workspace preservation on every recorded call, and recomputes **112 SHA-256 receipts** for `agentic_suite`.
- The repo-guard allowlist now accepts dotted pytest parameter IDs such as `[markupsafe._native]` while still rejecting spaces/semicolons; the failed pre-fix attempt is preserved.
- A deterministic fixture now exercises the `action.yml` Patch Gate entry point locally and in a new hosted CI self-test job; it asserts `AWAIT_APPROVAL`, source unchanged, and no accidental approval.
- The working tree now adds an opt-in bounded live run (`/live`): quota-exhausted 429s fall back to the next model, rate limits/503/timeouts get bounded retries with backoff/`Retry-After`, fallback provenance is recorded, stub runs are labeled `stub=true`, and archived last-success history is kept separate from new runs. Fresh real runs `df2c0b485061` (23.27 s, 2 quota fallbacks, 36/36) and `924f4c67c889` (28.35 s, 2 quota fallbacks, 36/36) reached `AWAIT_APPROVAL` with `approved=false`.
- Optional Docker-backed live test isolation (`FIREBREAK_LIVE_TEST_ISOLATION=docker`, image `firebreak-sandbox:m15-multi`) was verified with a labeled stub run (`297/297`, `isolation.backend=docker`) and with a real run that failed safely on provider 429/503; hosted containers still default to process isolation because they have no Docker socket.
- Prior flake fixed: the live wrapper and workflow now share one completion timestamp; targeted tests passed 3/3 and the affected suites passed 23/23.
- The Patch Gate action now emits a **portable Gate Certificate** (`gate_certificate.json`) and the repo includes an offline verifier (`scripts/verify_gate.py` / `firebreak-verify-gate`). It recomputes the artifact digest, patch digests, changed-file metadata, gate checks, incident database digest, and full event hash chain; it rejects tampered artifacts/databases and refuses `PROMOTE`. A latent CI bug was also fixed: the workflow expected a non-existent `gate_result.json` and now uses the action's actual artifact output and verifies the certificate, including a tamper-failure check. Tests now total **241** (218 non-Docker).
- Still missing: the changes are **uncommitted**, the public `main`/CI/static mirror remain at the four-target `64c6c1a` state, Render is not deployed, YouTube has no uploaded video, canonical Pages is disabled, live model calls use one provider, and there is no independent reproduction or human approval/merge.

## Rubric mapping

| Criterion | Weight | Estimated score | Rationale |
|---|---:|---:|---|
| Technical architecture and engineering depth | 35% | **27.5 / 35** | Typed role-separated workflow with per-role model support, read-only snapshots, allowlisted patch identity, Docker-backed pytest gates, human-approval boundary, deterministic evidence receipts with retry/per-role-model verification, trace hash chains, strict-CSP browser tests, tested FastAPI judge portal with offline static export, CI fixture exercising the GitHub Action, a portable Gate Certificate with offline tamper-rejecting verifier, and an opt-in bounded live run with quota/fallback/retry classification and optional Docker-backed live test isolation. Limits: compact single-file benchmark, four targets still use one shared model, live calls use one provider, hosted live tests default to process isolation, certificate is hash-bound not digitally signed, no distributed/multi-tenant infrastructure, uncommitted state. |
| Innovation and originality | 25% | **18 / 25** | The core idea is sharp: AI may propose patches, but it does not self-approve just because tests pass. The immutable `AWAIT_APPROVAL` gate, evidence router, per-role distinct-model separation on two targets, adversarial review that rejects weak handoffs, live execution with explicit quota/provenance handling, a portable proof-carrying gate certificate, and a claim verifier that deliberately contradicts over-strong claims are distinctive. The AI code-review/agentic-repair field is crowded; role separation through one OpenCode harness is not a new foundation model or independent multi-model consensus. |
| Real-world utility and scalability | 25% | **16.5 / 25** | Directly relevant to teams adopting coding agents safely. Runs locally, as a read-only judge, or with an opt-in live judge mode; covers 6 pinned defects across 4 OSS repositories with 1,886 full-suite Docker tests; includes a reusable tested GitHub Action wrapper that emits a certificate any CI job can verify offline, and a publicly reachable static mirror. Limits: single-file defects, markupsafe speedup tests deselected without a compiler, no production teams, no live Render runtime or canonical Pages URL yet, no durable telemetry, one live provider, and the proactive scanner still runs locally. |
| Execution and demo clarity | 15% | **12 / 15** | Reproducible tests (241 collected: 218 non-Docker incl. 3 browser + 19 live-mode + 3 gate-certificate, 23 Docker; final runs 218 and 23), 11 claim checks, 27 trace chains, strict-CSP browser tests, a genuine 216.32 s V3 video showing six targets and live history, final Docker image digest, and a functional public static mirror. The audit also found and fixed a stale workflow assertion (`gate_result.json`) that would have failed the hosted `action-self-test`; the workflow now uses the real artifact output and verifies the certificate plus a tamper failure. Missing: the six-target/live work is uncommitted; public state/CI/mirror still show the 214-test four-target state; YouTube-hosted video, canonical Pages, and Render URL are absent; static mirror depends on htmlpreview. |

**Weighted total:** 27.5 + 18 + 16.5 + 12 = **74 / 100**.

## Strongest evidence to show judges

1. **One real defect, three separate role calls** — diagnosis, repair, and review handoffs over a read-only snapshot; patch digest matched; 7/7 targeted and 297/297 full-suite Docker tests; final state `AWAIT_APPROVAL`, `approved=false`, zero source changes.
2. **Six-target breadth with honest retries and model separation** — 6/6 verified targets across 4 repositories (`pallets/itsdangerous`, `more-itertools`, `hukkin/tomli`, `pallets/markupsafe`), 20 recorded role invocations, 1,886 passing full-suite tests in aggregate, per-role distinct models on two targets, still zero approvals or source repository changes.
3. **Claims that can fail verification** — 11 allowlisted claims, with 3 explicitly `CONTRADICTED` rather than hidden. This is a stronger integrity signal than a dashboard of only green checks.
4. **Read-only judge design and working public mirror** — write methods return 405 (except the explicitly enabled live POST), read-only non-root container smoke passed, API is checked for host-path leakage, and the 10-page static export works publicly via htmlpreview without Pages enablement.
5. **Traceability and honest failure preservation** — 27 traces, 48 model calls, 27/27 valid hash chains; Gemini timeout/quota, initial PID-limit, markupsafe node-ID, and tomli source-label failures remain visible.

## Main weaknesses and likely judge questions

| Weakness | Honest answer | Mitigation before submission |
|---|---|---|
| Six-target work is uncommitted | The improvements are local only; public mirror/CI are still four-target until pushed. | Commit and push, regenerate checksums and static mirror, then verify hosted CI. |
| No live Render runtime | Static mirror works, but no live FastAPI judge URL exists. | Deploy the read-only judge on Render, set `FIREBREAK_JUDGE_ALLOWED_HOSTS`, run the smoke script. |
| Video is not on YouTube yet | V3 walkthrough is genuine and in the repo (216.32 s, six targets + live history), but Devpost may require a video-host URL. | Upload `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` with the prepared V3 description/chapters, disclosing recording date and synthetic narration. |
| Canonical Pages URL is 404 | `gh-pages` exists and works through htmlpreview; Pages setting is off. | Enable Pages from `gh-pages`, or rely on the htmlpreview mirror and Render. |
| Limited model diversity, not consensus | Two targets use distinct models per role, but all calls go through the same OpenCode harness and orchestrator; four targets share one model. | Describe per-role model separation accurately; do not call it consensus or independent audit. |
| No human approval or upstream merge | Gate demonstrates the control; no human approved and no source repo changed. | Frame as proof of enforced stop, not proof of deployment readiness. |
| Judge recomputes from preserved files | No live LLM inference during historical review; static mirror uses export-time recomputation. | Say "recomputed from preserved artifacts" explicitly. |
| No independent validation | All validation is local or self-hosted CI. | Do not claim external audit or production readiness; seek reproduction if time allows. |

## Recommendation

1. Commit and push the current work, regenerate `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` and the `gh-pages` mirror, and confirm hosted CI (including the new action self-test job).
2. Upload the genuine V3 walkthrough to YouTube, disclosing that narration is synthetic and live runs are clearly labeled.
3. Deploy the isolated read-only Judge Portal to Render; set `FIREBREAK_JUDGE_ALLOWED_HOSTS` to the assigned hostname and run `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`.
4. Optionally enable GitHub Pages from `gh-pages` for the canonical URL; the htmlpreview mirror already works.
5. Keep the htmlpreview mirror and honest limitations in the submission; submit by the deadline and verify every published link in a private browser.

## Live-mode update (2026-12-31, final)

This adds a materially stronger capability: an opt-in **live bounded run** at `/live` where a judge triggers the real three-role workflow, watches hosted models use read-only repository tools, and sees the deterministic gate stop at `AWAIT_APPROVAL`. Verified end-to-end: fresh real runs `df2c0b485061` (23.27 s, 5 calls, two quota-exhausted fallbacks, 36/36) and `924f4c67c889` (28.35 s, two quota fallbacks, 36/36), earlier archived success `12b614cf23a0` (69.29 s, two 503 fallbacks), failure handling on expired keys and exhausted retries, HTTP API polling, the browser page in headless Chromium, and the final Docker image in both read-only and live-enabled modes. Default live tests use process isolation (scrubbed env, rlimits, timeout, disposable clone); an optional Docker mode was verified with a labeled stub run (`297/297`, `isolation.backend=docker`) and with a real run that failed safely on provider 429/503. The V3 walkthrough (216.32 s) records the six-target view, archived historical run with fallbacks, and a fresh live run; V2 is preserved.

Honest effect on the rubric, as an internal estimate only (not judge feedback):

- **Technical Architecture & Engineering Depth (35%)** improves because the system executes the bounded orchestration live, classifies quota exhaustion vs rate limits, records fallback provenance, offers optional Docker-backed live tests, and discloses process isolation where Docker is unavailable. Estimated **27 / 35** in the working tree, 28 after deployment.
- **Innovation (25%)** moves slightly: live execution plus explicit non-approval and fallback handling is a capability, not a new foundation-model pattern. Estimated **18 / 25**.
- **Real-World Utility & Scalability (25%)** moves little: still no independent validation, real customer, production security, or reliable paid model quota; hosted live tests default to process isolation. Estimated **16 / 25** (18 after deploy).
- **Execution & Demo Clarity (15%)** improves with the V3 video and fresh real runs, but remains limited until the tree is pushed, the video is on YouTube, and a Render URL is live. Estimated **12 / 15** (14 after deployment).

That gives roughly **74/100 in the current working tree** and **78/100 after push, live deploy, YouTube, and Pages** (honest range 75–81). The Gate Certificate and fixed CI workflow add about one point; they do not remove the external-validation and deployment gaps. Reaching a defensible 90+ requires independent reproduction or audit, real-world adoption evidence, a second live model provider, Docker-backed live execution on the hosted runtime, and a live demo that succeeds reliably for every judge (which needs provisioned model quota). Those are not achievable with local code changes alone before the deadline.
