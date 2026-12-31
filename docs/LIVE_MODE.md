# Live bounded agent run

Firebreak's public portal is read-only by default. When a deploy explicitly opts in, it
also exposes one bounded, judge-triggerable **live run**: the real three-role repair
workflow executes against a pinned open-source defect using hosted models over HTTPS,
and stops at the deterministic Patch Gate with `approved=false`.

## What happens when a judge clicks "Run live repair now"

1. The server copies a bundled, pinned snapshot of the target repository (base commit
   plus the upstream regression test overlay) into a disposable temporary Git clone and
   commits it. The bundled snapshot is never modified.
2. The baseline allowlisted tests run in a child process to reproduce the failure.
3. **Diagnosis** calls a hosted model with three read-only tools (`read_file`, `grep`,
   `list_files`) against the read-only snapshot, and must return a typed JSON handoff.
4. **Repair** calls another model, which returns typed edits for the allowlisted
   production file only. The orchestrator applies them, then the targeted allowlisted
   tests run in the disposable clone.
5. **Adversarial review** calls a third model on the patched snapshot and must return
   ACCEPT or REVISE with typed findings. High-severity findings send the workflow back
   to repair (at most two rounds).
6. The deterministic Patch Gate checks scope, size, forbidden content, change relevance,
   exact patch-hash binding, base commit, and allowlisted tests (G1-G6); G7 stays
   PENDING. The full suite runs on the accepted candidate. Nothing is approved, merged,
   or written to any source repository.

## Guardrails

| Control | Value (default) | Env var |
|---|---|---|
| Live mode | off | `FIREBREAK_LIVE_ENABLED=1` |
| Model key (server side only) | none | `FIREBREAK_LIVE_API_KEY` or `GEMINI_API_KEY` |
| Target | `markupsafe_striptags_spacing` | `FIREBREAK_LIVE_TARGET` |
| Per-role models | `gemini-3.1-flash-lite` diagnosis, `gemini-3.5-flash` repair, `gemini-3.6-flash` review | `FIREBREAK_LIVE_MODEL_DIAGNOSIS` / `_REPAIR` / `_REVIEW` |
| Fallback chain on quota/503 | `gemini-3.1-flash-lite`, `gemini-3.5-flash`, `gemini-3.6-flash`, `gemini-flash-latest` | `FIREBREAK_LIVE_MODEL_FALLBACKS` |
| Model-call budget per run | 8 | `FIREBREAK_LIVE_QUOTA` |
| Per-role timeout | 75 s | `FIREBREAK_LIVE_ROLE_TIMEOUT` |
| Read-only tool rounds per call | 6 | `FIREBREAK_LIVE_TOOL_ROUNDS` |
| Concurrent live runs | 1 | fixed |
| Runs per client IP per hour | 2 | `FIREBREAK_LIVE_RUNS_PER_IP_HOUR` |
| Global daily cap | 24 | `FIREBREAK_LIVE_DAILY_RUNS` |
| Live tests isolation | child process, scrubbed env, rlimits, timeout, disposable clone (`process`) | `FIREBREAK_LIVE_TEST_ISOLATION` = `process` (default), `docker`, or `auto` |
| Live test sandbox image (Docker mode) | `firebreak-sandbox:m15-multi` (network none, read-only, non-root, caps dropped, PIDs/memory/CPU limits) | `FIREBREAK_LIVE_SANDBOX_IMAGE` |

Additional request controls: the only non-GET route is `POST /api/live/run`. It
requires an enabled live deployment, `Content-Type: application/json`, a same-origin
`Origin` header when present, and the normal host allowlist and rate limiter. The
model key never reaches the browser, the trace, or the test child process. The live
route is not part of the static mirror; the static `/live` page shows that live runs
are disabled.

## Isolation honest limit

By default, live-mode tests use **process isolation** (`isolation="process"`): the
candidate is applied only to a disposable clone after static scope/policy checks, and
pytest runs in a child process with a scrubbed environment (no host secrets),
CPU/file/memory rlimits and a hard timeout. It has no network namespace and no
container filesystem boundary, so it is **weaker than the Docker sandbox** used for all
preserved evidence. This is the safe default for hosted containers such as Render,
which do not expose a Docker socket; the portal states this limit next to every live
result.

On a host that can run Docker, an operator can set
`FIREBREAK_LIVE_TEST_ISOLATION=docker` (or `auto` to use Docker when available and fall
back to process isolation). Docker mode runs the live baseline, targeted, Patch Gate,
and full-suite tests inside the same disposable sandbox used for preserved evidence:
`--network none`, read-only root filesystem and read-only workspace mount, non-root user
`65534:65534`, all capabilities dropped, `no-new-privileges`, PIDs/memory/CPU limits,
and a hard timeout (`FIREBREAK_LIVE_SANDBOX_IMAGE`, default
`firebreak-sandbox:m15-multi`). If `docker` is requested but unavailable, the run fails
safely before any model call instead of silently weakening isolation. The Docker sandbox
image is built separately from `docker/sandbox-m15.Dockerfile`; the judge image does not
expose the Docker socket.

## Low quota and paid-key setup

A free-tier Gemini key has a small quota. Repeat live runs can hit HTTP 429/503 or
role timeouts even when the fallback chain tries several models. The `/live` page
keeps a **cached last successful run** (read from the archive directory, or from the
last completed run in memory) and shows it below the run panel. It stays visible when
live runs are disabled or when the quota is low. If `FIREBREAK_LIVE_ARCHIVE_DIR` is
not set, the page looks for the bundled preserved archive in `results/live_runs/`.

The `/live` page also shows a **low quota or shared key** note. For reliable live runs,
set `FIREBREAK_LIVE_API_KEY` to a paid key or a higher-quota key from Google AI Studio
(with billing enabled), then restart the server. The key stays on the server and never
reaches the browser, the trace, or the test child process. You can also change the
fallback chain with `FIREBREAK_LIVE_MODEL_FALLBACKS`.

## Model-fallback behaviour

Hosted free-tier quotas are small and vary by model. The runner classifies provider
failures before it acts:

- **429 quota exhausted** (for example a daily `PerDay`/`FreeTier` quota violation):
  retrying the same model will not help, so the role moves directly to the next untried
  model in the fallback chain, with no sleep.
- **429 rate limited** (for example a `PerMinute` quota): the same model gets at most
  one bounded retry with exponential backoff and `Retry-After` when the provider sends
  it (header or error message). If `Retry-After` is longer than the bounded wait
  (`FIREBREAK_LIVE_RETRY_MAX_WAIT`, default 15 s), the runner does not sleep; it puts
  that model in cooldown and moves to the next model.
- **503 / high demand / server errors**: bounded retry with backoff, then fallback.
- **Timeouts**: treated as a distinct failure kind, retried with backoff, then fallback.
- **Auth / invalid request**: fail clearly without retrying or falling back to the same
  key.

Each model has a small retry cap (`FIREBREAK_LIVE_RETRIES_PER_MODEL`, default 1) and
the per-run model-call quota still caps total calls, so retries cannot storm. A cooldown
recorded from one role's `Retry-After` also prevents another role from calling that
model too soon. Every `model_call` event records the model that actually served it and
a `failure_kind`; `model_retry` and `model_fallback` events record the delay, kind,
status, and `Retry-After`. Live results show configured role models, the model that
actually served each role, the ordered models tried per role, fallback count, and retry
count. When all models are unavailable, the run fails clearly (for example
`provider quota exhausted` or `provider rate limited`) and approves nothing.

## Deterministic stub runs are never real model runs

`scripts/live_run_local.py --fake` and the test stub are deterministic and use no
network. They are marked `stub=true`, `live=false`,
`execution.mode="stub-deterministic"`, with `effective_models={}` and a warning in the
script output. A stub run is never cached as the last successful run. The live server
never falls back to a stub: if the model key or target snapshot is missing, live mode
is disabled and `/api/live/run` returns `403/503`.

## Archived runs are history

The `/live` page shows the cached last successful run with a clear historical label,
started and finished timestamps, run ID, final status, gate decision, the models that
actually served each role, and `not a new live run`. A failed run never replaces the
previous successful archive. `results/live_runs/bd2a9bea67db/` has no `public.json`, so it cannot be selected
as the last success.

## Preserved live runs

`results/live_runs/df2c0b485061/` is the newest complete real live run on
`pallets/markupsafe` (`markupsafe_striptags_spacing`):

- Started `2026-12-31T07:15:07Z`, finished `2026-12-31T07:15:30Z` (23.27 s); 5 model
  calls recorded (diagnosis, repair, review, with two quota fallbacks).
- Diagnosis used `gemini-3.1-flash-lite`. Repair (`gemini-3.5-flash`) and review
  (`gemini-3.6-flash`) each returned quota-exhausted 429 and moved directly to
  `gemini-3.1-flash-lite` through the fallback guardrail (2 fallbacks, 0 same-model
  retries). Configured role models were distinct; effective served model was
  `gemini-3.1-flash-lite` for all three roles.
- Typed diagnosis, exact repair edits, ACCEPT review, all gate checks PASS except
  G7 PENDING, full suite 36/36 (pure Python), state `AWAITING_APPROVAL`,
  `approved=false`, source repository unchanged.
- The archive holds the sanitized case, workflow artifacts, and runner calls. The
  Docker image copies its `public.json` and `case.json` so the deployed `/live` page
  shows this clearly labeled archived history when live mode is off or quota is low.

`results/live_runs/12b614cf23a0/` is an earlier complete real live run on the same
target: 5 model calls, 69.29 s, two primary role models returned 503 and fell back to
`gemini-3.1-flash-lite`, full suite 36/36, `AWAITING_APPROVAL`, `approved=false`.

A separate host test with `FIREBREAK_LIVE_TEST_ISOLATION=docker` ran the same live
workflow end-to-end against the Docker sandbox: baseline and targeted markupsafe tests
ran with `isolation.backend=docker`, then the review fallback chain was exhausted by
real provider 429/503/timeouts and the run failed safely after 8 calls with no
`public.json` and nothing approved. A clearly marked deterministic stub run on the
`itsdangerous_year_overflow` target with Docker isolation passed 297/297 tests in the
sandbox and reported `isolation.backend=docker` in its public result. The default
hosted configuration remains process isolation.

`results/live_runs/bd2a9bea67db/` is one preserved real live **failure** on the same
target (kept locally in the working tree; not copied into the Docker image): diagnosis, repair, and targeted tests completed, then the review role timed out
at 75 s on every model in the fallback chain and the run ended `failed` after 8 model
calls (185 s) with nothing approved. This shows the timeout/fallback guardrail and the
honest failure path. Other development attempts (quota 429, model apply error, wrong
model patch rejected by tests) were discarded to limit repository size.

## Local reproduction

```bash
# 1) No model, deterministic stub (proves the whole pipeline offline)
PYTHONPATH=. .venv/bin/python scripts/live_run_local.py --fake

# 2) Real hosted models (needs a Gemini API key with quota)
PYTHONPATH=. GEMINI_API_KEY=... \
  FIREBREAK_LIVE_ARCHIVE_DIR=results/live_runs \
  .venv/bin/python scripts/live_run_local.py --timeout 600

# 2b) Same, with Docker-sandboxed live tests (host with Docker + sandbox image)
PYTHONPATH=. GEMINI_API_KEY=... FIREBREAK_LIVE_TEST_ISOLATION=docker \
  FIREBREAK_LIVE_ARCHIVE_DIR=/tmp/fb-live-docker \
  .venv/bin/python scripts/live_run_local.py --timeout 600

# 3) Serve the portal with live mode enabled
PYTHONPATH=. FIREBREAK_LIVE_ENABLED=1 GEMINI_API_KEY=... \
  .venv/bin/python -m firebreak.judge      # http://127.0.0.1:7860/live
```

Live tests need `freezegun` plus `pytest` because the pinned markupsafe regression
tests import it; the Docker image installs both.
