> **Superseded for final submission:** use [`DEVPOST_FINAL_SUBMISSION.md`](DEVPOST_FINAL_SUBMISSION.md), which has current numbers and the Render/video fields. This draft is retained for history. Final local workspace has **214 tests** (191 non-Docker incl. 3 browser tests + 23 Docker); public commit `5bee2e8` has 200 (177 + 23). Final local changes are uncommitted at handoff.

# Devpost Submission Draft — Firebreak

> **Status:** copy ready except `[LIVE_URL]` and Devpost-required fields. Public repo, public video, green hosted CI, and a static mirror on `gh-pages` are in place. Replace `[LIVE_URL]` only after enabling GitHub Pages from `gh-pages` (expected URL: https://23092-ctrl.github.io/firebreak/) or deploying the Docker judge with credentials; do not use the expired localhost.run tunnel or placeholders.

## Project name

Firebreak

## Elevator pitch (≤ 200 chars)

An evidence router sends clear incidents to fast no-model paths and ambiguous ones to a role-separated agent council; shadow replay and human approval gate every fix.

## About the project

### Inspiration

AI agents can already propose fixes for production incidents. The dangerous part is not the patch — it is the trust. A model can write a change that looks green on today's traffic and silently breaks an older dependency. We wanted a control plane where the model proposes, but a deterministic system proves the patch before production.

### What it does

Firebreak is an incident-remediation control plane with a proof-before-production gate. It first runs an **evidence router** over the deterministic digest: clear signatures take a no-model `fast_rollback` or `fast_latency` specialist, while ambiguous cases go to a three-role **Firebreak Council** (triage, remediation, adversarial reviewer) on a local `qwen2.5:3b` model. Triage diagnoses from the digest, remediation proposes one typed action, and the reviewer can force a bounded revision. Every route decision records its evidence. The candidate then has to survive:

1. an evidence check that rejects hypotheses contradicting recorded telemetry;
2. shadow replay against the exact failing and working traffic in an isolated copy, including a previous-dependency compatibility invariant;
3. a deterministic policy gate with eight checks (diff parsing, allowed files, patch size, forbidden constructs, SHA-256 proof binding, attempt budget, ownership, approval);
4. a human approval boundary for code changes;
5. post-promotion recovery verification and a SHA-256 hash chain of every decision.

The model never touches production. The public judge portal is a separate read-only evidence viewer: judges can replay a real silent-409 outage, tamper a real patch byte-for-byte with WebCrypto SHA-256, try to skip approval, break the audit chain, and inspect 27 preserved incident traces — including raw `qwen2.5:3b` calls, route decisions with evidence, agent roles, reviewer verdicts, evidence digests, shadow verdicts, gate decisions, approvals, recovery, and recomputed hash chains.

### How we built it

Python control plane with a deterministic evidence router, a three-role Council on a local `qwen2.5:3b` model, a single-model agent, and a no-model rules fallback; deterministic evidence, shadow, policy, and approval modules; a multi-file unified-diff Patch Gate with Docker sandboxed test execution; a GitHub Action wrapper (its tests pass in hosted CI; the wrapper itself is not invoked as an action in hosted CI); a benchmark harness comparing naive deploy vs Firebreak vs rules baseline; a hash-chained SQLite event store; and a FastAPI read-only judge portal served from a non-root, read-only Docker image.

### Challenges we ran into

- A real 3B model patch looked perfect on current traffic (25/25 HTTP 200) and returned 25/25 HTTP 409 against the previous dependency. We turned that failure into the central proof in the live playground and added the backward-compatibility invariant to the shadow verifier.
- Binding approval and proof to exact hashes so changing one byte, a test, or an approval flag invalidates the chain.
- Making real open-source results reproducible in clean-room replay while keeping every patch at `AWAIT_APPROVAL` — we deliberately did not auto-approve or claim upstream merges.
- Keeping the public demo safe: GET/HEAD-only, no Docker socket, no model calls, no write routes, rate-limited, read-only filesystem, non-root.
- Routing was not uniformly faster: on the single seed-300 comparison, `schema_drift` was slower through Council routing (159.4 s vs 120.7 s) because of local 3B-model variance, even though the routed arm cut total model calls from 14 to 6.

### Accomplishments we are proud of

- Same-candidate benchmark (45 incidents, 5 scenarios × 3 seeds): Firebreak met 15/15 expected outcomes with 0 unsafe production actions; naive deploy met 6/15 with 6 unsafe actions; no-model rules met 12/15 with 0 unsafe actions.
- A Council rehearsal over 5 scenarios (single seed 300, 14 real local model calls) met 5/5 expected outcomes with 0 unsafe production changes and 0 shadow rejections; `slow_dependency` exercised a blocking reviewer `REVISE` followed by revision and `ACCEPT`.
- The evidence-routed arm on the same seed met 5/5 expected outcomes with 0 unsafe actions using **6 model calls vs Council's 14** (257.0 vs 473.4 LLM seconds; 945 vs 2271 output tokens): `bad_deploy` resolved via `fast_rollback` and `slow_dependency` via `fast_latency`, both with 0 model calls; `schema_drift` still routed to Council with 4 calls.
- Four pinned real defects across three repositories outside `pypa/packaging` produced four patches that matched recorded digests, passed full upstream suites, verified clean-room, and stopped at `AWAIT_APPROVAL` with 0 approvals and 0 source changes.
- Across **4 pinned OSS defects in 3 independent repositories** (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`), three separate role invocations of `opencode/big-pickle` (diagnosis, repair proposal, adversarial review; 12 completed calls) produced 4 typed, allowlisted patches that passed targeted and full-suite Docker tests (`297`, `767`, `753`, `17` = **1,834 passing**), reached `AWAIT_APPROVAL`, and left every source repository unchanged (`approved=false`). This is role separation over one model, not independent-model validation; Gemini helium/flash failures and the initial 64-PID `more-itertools` thread-limit attempt are preserved and disclosed.
- The final local workspace collects **214 tests** (191 non-Docker incl. 3 Playwright/Chromium browser tests + 23 Docker; local split runs passed). Public commit `5bee2e8` collects **200 tests** (177 non-Docker + 23 Docker), with both split jobs passing on GitHub-hosted Actions (the Docker job builds the sandbox image and runs the 23 Docker-marked tests), including agentic-workflow, judge (with 11 allowlisted claims, 72 receipts on `agentic_suite`), router, Council, Patch Gate, and Docker integration tests; `/traces` contains 27/27 verified hash chains, 48 recorded model calls, and 5 routed traces; `/agentic` now presents the selectable 4-target role-separated repair suite and per-case evidence (final local change, uncommitted until pushed).
- A 120-second technical walkthrough and a live judge playground let anyone try to break the claims themselves; `/traces` exposes the actual recorded agent calls, route decisions, and reviewer revision rather than a replay animation.

### What we learned

Guardrails, not a smarter model, changed the outcome. A model-generated fix should be treated as an untrusted proposal; deterministic verification, exact-proof binding, and a human boundary are what make autonomy defensible.

### What's next

Invoke the included GitHub Action as an action in a hosted workflow, add organization-owned policy packs, and evaluate with real production telemetry. The current system is a local demonstration and read-only judge portal — not a production service.

## Built with

Python, FastAPI, SQLite, Docker, Ollama (`qwen2.5:3b`), Playwright/Chromium, WebCrypto SHA-256, HTML/CSS/JS, ffmpeg.

## Links

- Live demo: `[LIVE_URL]` (unfilled until GitHub Pages is enabled from `gh-pages` or the Docker judge is deployed; static mirror limitation: API/claim JSON is recomputed at export time)
- Video: https://github.com/23092-ctrl/firebreak/raw/main/submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4 — also in `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4`
- Source: https://github.com/23092-ctrl/firebreak
- Technical brief: `submission/FIREBREAK_TECHNICAL_BRIEF.md`
- Judge guide: `docs/JUDGE_GUIDE.md`

## Suggested Devpost image order

1. `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH_POSTER.png` (silent-409 caught)
2. `submission/traces_silent_409.png` (preserved trace where V6 catches the silent 409 and the gate rejects)
3. `submission/traces_routed_fastpath.png` (routed fast path with 0 model calls)
4. `submission/playground_tamper.png`
5. `submission/playground_409.png`
6. `submission/hero_judge.png`
