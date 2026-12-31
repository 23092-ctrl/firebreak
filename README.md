# Firebreak

**AI proposes the patch. Deterministic verifiers prove it. Humans retain approval.**

Firebreak is a proof-before-approval verification gate for AI-written patches and incident fixes. It combines deterministic evidence checks, shadow replay, a multi-file unified-diff Patch Gate, Docker-sandboxed tests, a role-separated agentic repair workflow, a read-only Judge Portal that recomputes claims from preserved artifacts, and an opt-in **live bounded run** that executes the real three-role workflow on demand from the hosted portal.

```text
candidate patch / incident fix
        │
        ▼
evidence checks ──► shadow replay ──► allowlisted Docker tests (G1–G6)
        │
        ▼
AWAIT_APPROVAL (G7 pending)  or  REJECT
        │
        ▼
human approval boundary — no agent self-approval, no source repository changes
```

The privileged live console (`firebreak.server`) is local and loopback-oriented. The public surface is the separate Judge Portal (`firebreak.judge`), which is read-only (GET/HEAD only, no model client, no Docker access, no secrets) unless the deployment explicitly sets the live-mode env vars; see [Live bounded run](#live-bounded-run).

Every Patch Gate run can emit a **portable Gate Certificate** (`gate_certificate.json`) and a **Gate Bundle** (`firebreak-gate-bundle.tar.gz`) beside its artifact. The bundle contains the certificate, artifact, incident databases, a manifest, and a standalone standard-library verifier (`verify_gate.py`). Verify it offline with `firebreak-verify-gate <bundle>`, or extract the bundle and run `python3 -I -S verify_gate.py <bundle> --repo <base-repo>`. With `--repo` or `--base-dir`, the verifier also reapplies the patch offline and recomputes patched-file digests. It does not rerun tests, digitally sign the bundle, or approve a patch. See [`docs/GATE_CERTIFICATE.md`](docs/GATE_CERTIFICATE.md).

A preserved sample Gate Bundle, its base file, and judge reproduction commands are in [`results/gate_bundle_evidence/`](results/gate_bundle_evidence/). After release, download it from `https://raw.githubusercontent.com/23092-ctrl/firebreak/main/results/gate_bundle_evidence/firebreak-gate-bundle.tar.gz` and verify it with the bundled `verify_gate.py`.

## Live bounded run

When a deployment sets `FIREBREAK_LIVE_ENABLED=1` and a server-side model key (`FIREBREAK_LIVE_API_KEY` or `GEMINI_API_KEY`), the `/live` page can start one real run of the three-role workflow on a bundled pinned target (`pallets/markupsafe` `markupsafe_striptags_spacing` by default). The agents call hosted Gemini models over HTTPS with read-only repository tools (`read_file`, `grep`, `list_files`), apply typed edits only to the allowlisted file, run allowlisted tests in a disposable clone, and stop at the deterministic Patch Gate with `approved=false`. Controls: one target, one concurrent run, 8 model calls per run, 75 s per role, 2 runs per IP per hour, 24 runs per day, 6 tool rounds per call, model-fallback chain on 429/503, `Content-Type: application/json` plus same-origin check on the only POST route, and scrubbed environment/rlimits in the test child process. The model key never reaches the browser, the trace, or the child process. Default live tests use **process isolation** (scrubbed env, rlimits, timeout, disposable clone), which is weaker than the Docker sandbox used for preserved evidence; the page states that next to every result. On a host with Docker, `FIREBREAK_LIVE_TEST_ISOLATION=docker` runs live baseline, targeted, Patch Gate, and full-suite tests in the same network-none, read-only, non-root Docker sandbox (`firebreak-sandbox:m15-multi`); `auto` uses Docker when available and falls back to process isolation. Full details: [`docs/LIVE_MODE.md`](docs/LIVE_MODE.md).

- **Newest preserved real live run:** `results/live_runs/df2c0b485061/` — started `2026-12-31T07:15:07Z`, finished `07:15:30Z` (23.27 s), 5 model calls, typed diagnosis, exact accepted patch, ACCEPT review, gate checks PASS with G7 PENDING, full suite 36/36, state `AWAITING_APPROVAL`, `approved=false`, source unchanged. Repair (`gemini-3.5-flash`) and review (`gemini-3.6-flash`) each returned quota-exhausted 429 and moved directly to `gemini-3.1-flash-lite` (2 fallbacks, 0 same-model retries). The Docker image copies its `public.json`/`case.json` so `/live` shows clearly labeled archived history when live mode is off or quota is low.
- **Earlier preserved real live run:** `results/live_runs/12b614cf23a0/` — 5 calls, 69.29 s, two primary role models returned 503 and fell back, 36/36, `AWAITING_APPROVAL`. A fresh run during the V3 recording (`924f4c67c889`) also recovered via two quota fallbacks in 28.35 s and reached `AWAITING_APPROVAL` with 36/36 (temporary archive, not committed).
- **Preserved live failure:** `results/live_runs/bd2a9bea67db/` shows the guardrail path: diagnosis, repair, and targeted tests completed, then the review role timed out at 75 s on every fallback model and the run failed after 8 calls with nothing approved.
- **Live caveat:** hosted free-tier model quota is small and variable. During development, real runs also failed on quota, 503s, model schema/apply errors, and a wrong model patch (rejected by the targeted tests and full suite). The runner separates quota exhaustion (429 daily quota: move to the next model) from rate limiting (429 per-minute: bounded retry with backoff and `Retry-After`, then fallback), and also retries 503 and timeouts with bounded backoff and cooldowns so retries cannot storm. When every model is unavailable, the run fails clearly, approves nothing, preserves the previous successful archive, and the page shows a clearly marked historical archived run plus paid-key guidance. Deterministic stub runs (`scripts/live_run_local.py --fake`) always reach `AWAITING_APPROVAL` offline and are clearly marked `stub=true`, `live=false`; they are never cached as a real success.

## Current evidence

- **Agentic repair suite (included in public `main` `7244bf6`; Gate Bundle candidate in `runtime/exp_next`):** **6/6** pinned OSS defects verified across **4 repositories** (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`, `pallets/markupsafe`), using **20 recorded role calls** (diagnosis → repair → adversarial review). Four targets used one shared model (`opencode/big-pickle`); two targets (`tomli_hex_escape`, `markupsafe_striptags_spacing`) used three distinct models per role (`google/gemini-3.1-flash-lite` diagnosis, `github-copilot/auto` repair, `opencode/big-pickle` review). `tomli_hex_escape` took five calls because one repair apply and one review handoff were rejected and retried. All six allowlisted patches passed targeted and full-suite Docker tests — **297 + 767 + 753 + 17 + 36 + 16 = 1,886 passing** — and stopped at `AWAIT_APPROVAL` with `approved=false` and zero source-repository changes. The `markupsafe` full suite deselected 17 speedup-parametrized variants because the sandbox image has no C compiler; the pure-Python implementation passed 36/36. Per-role distinct models reduce single-model bias but are not an independent audit.
- **Claims:** 11 allowlisted claims recomputed from preserved artifacts — **8 VERIFIED, 3 CONTRADICTED** (`bigpickle_autonomous`, `bigpickle_full_suite`, `agentic_self_approval`). `agentic_suite` now verifies 112 SHA-256 receipts. Refuted claims stay visible rather than hidden.
- **Traces:** 27 preserved incident traces, 48 recorded model calls, 27/27 hash chains valid.
- **Tests:** current local Gate Bundle candidate collects **246 tests** = **222 non-Docker** (including 3 real Chromium/Playwright browser tests, 19 live-mode tests, 10 action/gate-certificate tests, and 5 gate-bundle tests) + **24 Docker** (including 1 clean-container Gate Bundle test). Candidate local runs on 2026-12-31: non-browser non-Docker **219 passed** (138.98 s); browser **3 passed** (41.07 s); Docker **24 passed** (651.93 s); clean Python 3.12 venv non-browser non-Docker **219 passed** (137.65 s); post-CI-fix focused action + bundle tests **14 passed** (33.14 s); clean-room sample bundle `ok=true`, `replay_checked=true`. Public `main` is `7244bf6`; hosted `Firebreak checks` run `52969897767` passed all four jobs. The Gate Bundle candidate is verified locally but is **not yet pushed**.
- **Container:** final image rebuilt from this tree as `firebreak-judge:final-20261231` = `sha256:e16df927c4e036aacdc38ef9b4ee3b9ca9f49affd491d28a56003deff188758b` (377,772,320 bytes), smoke-tested read-only/non-root (`user=65534:65534`, read-only `/app`, caps dropped, no-new-privileges; all 10 pages `200`, archived live run present, `POST` `405`, no host-path leaks in API JSON) and live-enabled with an invalid key (`/api/live` enabled with archived `df2c0b485061`; non-JSON `415`, cross-origin `403`, run failed cleanly on `400 API key invalid`, archive preserved, 0 key leaks). Image scan found 0 secret patterns; host paths remain only in two checksummed internal provenance files identical to the public repo and absent from all HTTP responses. Public `main` is still `64c6c1a`; Render will build the tree you commit/push.
- **Public state:** pushed to `main` at `7244bf6b1353cd955aecc6a49a57470b35b4ca34`; hosted `Firebreak checks` run `52969897767` passed `non-docker-tests`, `browser-tests`, `action-self-test`, and `docker-tests`; `Publish static judge mirror` run `52969897893` succeeded (`gh-pages` `00238ef566a41ceef99c5d984a2dbbd15ebe9aa9`; build-info source commit `7244bf6`). The Gate Bundle candidate in `runtime/exp_next` is not yet public. The static mirror is usable through htmlpreview: https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html. Canonical GitHub Pages (https://23092-ctrl.github.io/firebreak/) is still disabled and Render is not deployed.

## Judge Portal

Run locally:

```bash
.venv/bin/python -m firebreak.judge          # http://127.0.0.1:7860
```

Pages: `/` (also `/judge`), `/workflow`, `/mission15`, `/agentic`, `/playground`, `/traces`, `/ai-repair`, `/compare`, `/repo-guard`, `/live`.

- **`/agentic`** has selectable buttons and `?target=<id>` deep links for all six OSS repair targets. Each selection renders the issue, per-role models, diagnosis, accepted review, patch diff and SHA-256, gate checks, tests, recorded role calls (including rejected/retried calls when present), and runner trace from `/api/agentic-repair`. The V3 walkthrough shows all six targets; V2 is preserved for provenance.
- **`/playground`** replays the silent-409 outage, tampers a real patch byte-for-byte with browser WebCrypto SHA-256, and breaks the audit hash chain — all read-only.
- **`/traces`** exposes raw model calls, roles, route reasons, reviewer verdicts, gates, approvals, recovery, and recomputed chain verification.
- **`/live`** starts a real, bounded three-role run when live mode is enabled (one fixed target, quotas, bounded retry/fallback chain); it shows archived history when disabled or quota is low, and when disabled the only POST route returns `405`.
- APIs are GET/HEAD-only except `POST /api/live/run` when live mode is enabled; all other write methods return `405`. See [`docs/JUDGE_GUIDE.md`](docs/JUDGE_GUIDE.md).

## Tests and checks

```bash
# Current local candidate: 246 tests (Docker required for the 24 Docker-marked tests)
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker and not browser"   # 219 passed
PYTHONPATH=. .venv/bin/python -m pytest -q -m browser                        # 3 passed
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker                         # 24 passed

# Focused
PYTHONPATH=. .venv/bin/python -m pytest -q \
  tests/test_judge.py tests/test_static_judge.py tests/test_browser_judge.py

# Static checks
.venv/bin/python -m compileall -q firebreak tests scripts
git diff --check
sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt
```

Browser tests skip automatically when `/usr/bin/chromium` or system Playwright is unavailable. See [`docs/FINAL_REPRODUCTION_GUIDE.md`](docs/FINAL_REPRODUCTION_GUIDE.md) for pinned prerequisites, container commands, static export, and optional model rerun limits.

Build and run the read-only judge container:

```bash
docker build -t firebreak-judge:live .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -p 7860:7860 firebreak-judge:live   # add FIREBREAK_LIVE_ENABLED=1 and FIREBREAK_LIVE_API_KEY for live runs
```

## Deploy the read-only Judge Portal

Follow [`deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`](deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md):

1. Review and authorize commit/push of the Gate Bundle candidate (246 tests) to `main`, then verify hosted CI and re-export the mirror. Public `main` is `7244bf6` with green hosted CI.
2. Deploy `render.yaml` on Render (Docker service, free plan, `/healthz`) or configure the service manually with `PORT=7860`, `FIREBREAK_JUDGE_HOST=0.0.0.0`, `FIREBREAK_JUDGE_RATE_LIMIT=120`.
3. Set `FIREBREAK_JUDGE_ALLOWED_HOSTS` to the assigned Render hostname (comma-separate any custom domain).
4. Verify the deployment:

```bash
deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh https://YOUR-ASSIGNED-HOSTNAME.onrender.com
```

The smoke script checks health, all pages including `/live`, 11 claims, 6/6 agentic evidence (20 calls), 27 traces/chains, the archived live run, read-only POST rejection, and host-path leakage.

For a live-enabled deployment also set `FIREBREAK_LIVE_ENABLED=1`, `FIREBREAK_LIVE_API_KEY` (server-side only), and optional quota/fallback env vars from [`docs/LIVE_MODE.md`](docs/LIVE_MODE.md). The hosted image defaults to process-isolated live tests; Docker live isolation is a host-only option and needs the separately built `firebreak-sandbox:m15-multi` image. Live mode needs `git`, `pytest` and `freezegun` in the judge image, which the Dockerfile installs.

The static mirror is exported by `scripts/export_static_judge.py` (10 pages, 13 API + 11 verify + 27 trace JSON plus build info), published to `gh-pages` on every `main` push, and is publicly usable right now via htmlpreview at https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html. Canonical GitHub Pages at https://23092-ctrl.github.io/firebreak/ still requires the repository owner to enable Pages from `gh-pages`. The static mirror recomputes claims at export time, not per request; raw JSON is directly readable under https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/api/.

## Submission assets

- [`submission/DEVPOST_FINAL_SUBMISSION.md`](submission/DEVPOST_FINAL_SUBMISSION.md) — copy-ready Devpost text with the remaining live-runtime/YouTube placeholders.
- [`submission/FIREBREAK_VIDEO_SCRIPT_V3.md`](submission/FIREBREAK_VIDEO_SCRIPT_V3.md), [`FIREBREAK_VIDEO_DESCRIPTION_V3.md`](submission/FIREBREAK_VIDEO_DESCRIPTION_V3.md), [`FIREBREAK_VIDEO_CHAPTERS_V3.md`](submission/FIREBREAK_VIDEO_CHAPTERS_V3.md) — metadata for the genuine V3 walkthrough.
- `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` — genuine 216.32 s browser-captured walkthrough (H.264 1440×900 25 fps, AAC stereo, English `.srt` sidecar) showing the six-target `/agentic` suite, G1–G8 gate, approval boundary, archived historical live run with quota fallbacks, and a fresh live run; poster and `.srt` alongside.
- `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4` (151.72 s, four-target view) and `FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` (120.16 s) are preserved unchanged for provenance.
- [`submission/FINAL_USER_HANDOFF.md`](submission/FINAL_USER_HANDOFF.md) — exact remaining user actions for Render, optional Pages, YouTube, and Devpost.
- [`docs/GATE_BUNDLE_REASSESSMENT.md`](docs/GATE_BUNDLE_REASSESSMENT.md) — current rubric reassessment for the Gate Bundle candidate: options assessed, eliminated and remaining weaknesses, local/clean-room/container evidence, honest ~77/100 estimate.
- [`docs/FINAL_COMPETITIVE_ASSESSMENT.md`](docs/FINAL_COMPETITIVE_ASSESSMENT.md) — prior internal rubric estimate and remaining gaps (not judge feedback).
- [`docs/FINAL_RELEASE_VERIFICATION.md`](docs/FINAL_RELEASE_VERIFICATION.md) — final validation commands, results, and container digest.
- [`docs/FINAL_EVIDENCE_INDEX.md`](docs/FINAL_EVIDENCE_INDEX.md) — claim-to-artifact map and verification commands.
- [`docs/FINAL_SECURITY_STATUS.md`](docs/FINAL_SECURITY_STATUS.md) — security properties, disclosures, and residual risk.
- [`submission/FIREBREAK_TECHNICAL_BRIEF.md`](submission/FIREBREAK_TECHNICAL_BRIEF.md) — deeper architecture and evidence notes.

## Honest limits

- No Render deployment, canonical GitHub Pages URL, YouTube upload, or Devpost publication exists yet; those are reserved user actions. The public static mirror via htmlpreview works but is a third-party proxy and does not recompute per request.
- No human approval, upstream merge, independent security audit, third-party reproduction, or production telemetry exists.
- Agentic roles are separate calls; four targets shared `opencode/big-pickle` and two used three distinct model IDs per role through the same OpenCode harness (not independent-model consensus or third-party audit). Model calls were not OS-sandboxed, while candidate tests ran in network-disabled Docker with read-only workspaces, non-root users, dropped capabilities, and pids/memory/CPU limits. The `markupsafe` full-suite run deselected 17 speedup-parametrized variants because the sandbox has no C compiler (pure-Python 36/36 passed).
- Judge pages and APIs recompute preserved evidence; they do not call models or execute candidate code.
- The V3 walkthrough shows the six-target `/agentic` selector and live `/live` page; V2 (four-target view) and the 120.16 s fallback are preserved for provenance only.
- Render free tier may spin down and has no SLA. Deploy only the Judge Portal, never the privileged local console.
- Live-mode model calls depend on hosted free-tier quota; runs can fail on quota/503. The fallback chain and quotas are guardrails, not a guarantee that every live click succeeds. Live test execution uses process isolation (scrubbed env, rlimits, timeout, disposable clone), not the Docker sandbox.
- The 246-test Gate Bundle candidate includes the live-mode, action/gate-certificate, and gate-bundle tests; public `main` is at `7244bf6` and hosted CI is green. The Gate Bundle is local until the owner authorizes commit/push, deployment, and mirror re-export.

Third-party components and licenses: [`THIRD_PARTY.md`](THIRD_PARTY.md).
