# Firebreak

**AI proposes the patch. Deterministic verifiers prove it. Humans retain approval.**

Firebreak is a proof-before-approval verification gate for AI-written patches and incident fixes. It combines deterministic evidence checks, shadow replay, a multi-file unified-diff Patch Gate, Docker-sandboxed tests, a role-separated agentic repair workflow, and a read-only Judge Portal that recomputes claims from preserved artifacts.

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

The privileged live console (`firebreak.server`) is local and loopback-oriented. The public surface is the separate read-only Judge Portal (`firebreak.judge`), which has GET/HEAD routes only, no model client, no Docker access, and no secrets.

## Current evidence

- **Agentic repair suite:** 4/4 pinned OSS defects verified across 3 repositories (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`), using 12 separate role calls on `opencode/big-pickle` (diagnosis → repair → adversarial review). All four allowlisted patches passed Docker tests — full suites **297 + 767 + 753 + 17 = 1,834 passing** — and stopped at `AWAIT_APPROVAL` with `approved=false` and zero source-repository changes. Roles share one model runtime; this is role separation, not multi-model consensus.
- **Claims:** 11 allowlisted claims recomputed from preserved artifacts — **8 VERIFIED, 3 CONTRADICTED** (`bigpickle_autonomous`, `bigpickle_full_suite`, `agentic_self_approval`). Refuted claims stay visible rather than hidden.
- **Traces:** 27 preserved incident traces, 48 recorded model calls, 27/27 hash chains valid.
- **Tests:** final local workspace collects **214 tests** = **191 non-Docker** (including 3 real Chromium/Playwright browser tests) + **23 Docker**. Public commit `5bee2e8` collected **200 tests** (177 non-Docker + 23 Docker) with green hosted workflows `Firebreak checks` and `Publish static judge mirror`.
- **Container:** final `firebreak-judge:m15` digest `sha256:103841367a3225dd044fa2263eb1c692ccd0ac6841a669a2839cb70b216fa020` (210,094,585 bytes), verified read-only, non-root (`65534:65534`), Host-allowlisted, dynamic-`PORT` smoke-tested.
- **Public state:** final local sprint changes, new documents, and refreshed checksums are **uncommitted** at handoff. Public `main` is `5bee2e8fc450b459bf626617518477fddd8921cf`. No durable public judge URL is live yet: GitHub Pages is not enabled and Render has not been deployed.

## Judge Portal

Run locally:

```bash
.venv/bin/python -m firebreak.judge          # http://127.0.0.1:7860
```

Pages: `/` (also `/judge`), `/workflow`, `/mission15`, `/agentic`, `/playground`, `/traces`, `/ai-repair`, `/compare`, `/repo-guard`.

- **`/agentic`** has selectable buttons and `?target=<id>` deep links for all four OSS repair targets. Each selection renders the issue, diagnosis, accepted review, patch diff and SHA-256, gate checks, tests, three role calls, and runner trace from `/api/agentic-repair`.
- **`/playground`** replays the silent-409 outage, tampers a real patch byte-for-byte with browser WebCrypto SHA-256, and breaks the audit hash chain — all read-only.
- **`/traces`** exposes raw model calls, roles, route reasons, reviewer verdicts, gates, approvals, recovery, and recomputed chain verification.
- APIs are GET/HEAD-only; write methods return `405`. See [`docs/JUDGE_GUIDE.md`](docs/JUDGE_GUIDE.md).

## Tests and checks

```bash
# Current workspace: 214 tests (Docker required for the 23 Docker-marked tests)
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"   # 191 passed
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker          # 23 passed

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
docker build -t firebreak-judge:m15 .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -p 7860:7860 firebreak-judge:m15
```

## Deploy the read-only Judge Portal

Follow [`deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`](deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md):

1. Commit and push the final workspace first — Render builds from GitHub and will otherwise serve the older public `5bee2e8`.
2. Deploy `render.yaml` on Render (Docker service, free plan, `/healthz`) or configure the service manually with `PORT=7860`, `FIREBREAK_JUDGE_HOST=0.0.0.0`, `FIREBREAK_JUDGE_RATE_LIMIT=120`.
3. Set `FIREBREAK_JUDGE_ALLOWED_HOSTS` to the assigned Render hostname (comma-separate any custom domain).
4. Verify the deployment:

```bash
deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh https://YOUR-ASSIGNED-HOSTNAME.onrender.com
```

The smoke script checks health, all pages, 11 claims, 4/4 agentic evidence, 27 traces/chains, read-only POST rejection, and host-path leakage.

The static mirror is exported by `scripts/export_static_judge.py` (9 pages, 12 API + 11 verify + 27 trace JSON plus build info) and published to `gh-pages`; it is not publicly served until the repository owner enables GitHub Pages at https://23092-ctrl.github.io/firebreak/. The static mirror recomputes at export time, not per request.

## Submission assets

- [`submission/DEVPOST_FINAL_SUBMISSION.md`](submission/DEVPOST_FINAL_SUBMISSION.md) — copy-ready Devpost text with pending URL placeholders.
- [`submission/FIREBREAK_VIDEO_SCRIPT.md`](submission/FIREBREAK_VIDEO_SCRIPT.md), [`FIREBREAK_VIDEO_DESCRIPTION.md`](submission/FIREBREAK_VIDEO_DESCRIPTION.md), [`FIREBREAK_VIDEO_CHAPTERS.md`](submission/FIREBREAK_VIDEO_CHAPTERS.md) — metadata for the preserved 120.16 s walkthrough.
- `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` — existing fallback video (H.264 1440×900, AAC, subtitle track, 120.16 s); it predates the `/agentic` selector and must be described honestly.
- [`submission/FINAL_USER_HANDOFF.md`](submission/FINAL_USER_HANDOFF.md) — exact remaining user actions for commit/push, Pages, Render, YouTube, and Devpost.
- [`docs/FINAL_COMPETITIVE_ASSESSMENT.md`](docs/FINAL_COMPETITIVE_ASSESSMENT.md) — internal rubric estimate (~78/100; not judge feedback).
- [`docs/FINAL_RELEASE_VERIFICATION.md`](docs/FINAL_RELEASE_VERIFICATION.md) — final validation commands, results, and container digest.
- [`docs/FINAL_EVIDENCE_INDEX.md`](docs/FINAL_EVIDENCE_INDEX.md) — claim-to-artifact map and verification commands.
- [`docs/FINAL_SECURITY_STATUS.md`](docs/FINAL_SECURITY_STATUS.md) — security properties, disclosures, and residual risk.
- [`submission/FIREBREAK_TECHNICAL_BRIEF.md`](submission/FIREBREAK_TECHNICAL_BRIEF.md) — deeper architecture and evidence notes.

## Honest limits

- No live Render deployment, public Pages URL, YouTube upload, or Devpost publication exists yet; those are reserved user actions.
- No human approval, upstream merge, independent security audit, third-party reproduction, or production telemetry exists.
- Agentic roles are separate calls on one model runtime; model calls were not OS-sandboxed, while candidate tests ran in network-disabled Docker with read-only workspaces, non-root users, dropped capabilities, and pids/memory/CPU limits.
- Judge pages and APIs recompute preserved evidence; they do not call models or execute candidate code.
- The recorded fallback video predates the final `/agentic` selector; do not claim the selector appears in it.
- Render free tier may spin down and has no SLA. Deploy only the read-only Judge Portal, never the privileged local console.

Third-party components and licenses: [`THIRD_PARTY.md`](THIRD_PARTY.md).
