# Read-only judge portal and deployment guide

## What this is

`firebreak.judge` is a separate public-safe FastAPI app that serves preserved Firebreak evidence. It is not the live demo console. It imports only `firebreak.evidence` and its pure-Python `analyze.outcome_metrics` helper; it does not import `firebreak.server`, Docker tooling, model clients, or credentials.

- `/` and `/judge`: judge overview with Run 8 benchmark, same-candidate card, Big Pickle repair card, repository-gate card, agentic-repair card, an interactive allowlisted claim verifier, architecture, commands, and disclosure limits.
- `/workflow`: Mission 14 unified 7-screen judge workflow covering Problem → Target & Provenance → Candidate Diff → Isolated Sandbox (including M14 full-suite closure) → Policy Gate (G1–G8) → Evidence & Live Verifier → Approval & Promotion Boundary across all 3 pinned targets (5 attempts); it also carries the Mission 15 summary.
- `/mission15`: Mission 15 multi-repository benchmark page for 4 pinned defects across 3 repositories outside pypa/packaging; renders the per-target table, thread-limit control, clean-room replay, patch diffs, disclosed limits, and the recomputed claim result directly from `/api/mission15`.
- `/agentic`: role-separated agentic repair evidence across **4 pinned OSS defects in 3 repositories** (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`) — selectable per-target buttons (with `?target=<id>` deep links) render the selected issue, diagnosis, accepted review, exact patch diff and SHA-256, Docker targeted/full-suite results (1,834 tests passing), gate checks, three read-only role calls, runner trace, suite claim verification (72 receipts), and limits from `/api/agentic-repair`.
- `/compare`: same-candidate comparison UI (existing page, linked to the new navigation).
- `/repo-guard`: scripted and model-generated Git + pytest UI (existing page, linked to the new navigation).
- `/ai-repair`: Mission 12 Big Pickle repair trial with both patches, test counts, gate checks, provenance, and limits, plus the Mission 13 additional-target summary table.
- `/traces`: read-only explorer over 27 preserved incident traces — 2 same-candidate comparison traces, 15 Run 8 Firebreak traces, 5 real Firebreak Council traces, and 5 evidence-router runs (48 recorded `qwen2.5:3b` calls). Shows raw agent calls, roles, route decisions with evidence, reviewer verdicts, evidence digests, diagnoses, proposals, shadow checks, gate decisions, approvals, recovery, and a recomputed SHA-256 chain against each trace's trusted head. Calls no model and executes no candidate code.
- `/api/judge`, `/api/workflow`, `/api/traces`, `/api/trace/<id>`, `/api/evidence-closure`, `/api/mission15`, `/api/agentic-repair`, `/api/ai-repair`, `/api/ai-targets`, `/api/verify?claim=<id>`, `/api/compare`, `/api/repo-guard`, `/api/repo-guard-llm`: read-only JSON evidence. Trace IDs are allowlisted by regex (`compare-*`, `firebreak-<scenario>-<seed>`, `council-<scenario>-<seed>`, or `routed-<scenario>-<seed>`); unknown IDs return `404`. `/api/verify` accepts only **eleven** allowlisted IDs (`run8_outcomes`, `run8_chain`, `bigpickle_repair`, `bigpickle_autonomous`, `bigpickle_full_suite`, `additional_targets`, `mission14_full_suite_closure`, `mission15_multi_repo`, `agentic_repair`, `agentic_suite`, `agentic_self_approval`) and returns `400` for any other or malformed value.
- The interactive verifier is GET-only and recomputes assertions from preserved files (counts, manifest digests, patch SHA-256 hashes, gate state, pids control artifact, clean-room result, agentic handoffs/trace/gate/suite). **Eight claims verify and three remain intentionally refuted** (manual rewrite/auto-approval, the original Mission 12 full-suite sandbox gap, and `agentic_self_approval`).
- `/healthz`: liveness JSON (`{"ok": true, "mode": "read-only"}`).
- `/static/*`: the existing console JavaScript asset; no privileged route depends on it.

Hardening controls: optional `FIREBREAK_JUDGE_ALLOWED_HOSTS` allowlist (malformed Host headers are always rejected; `/healthz` bypasses it for platform probes), bounded in-memory sliding-window rate limiter on `/api/*` (`FIREBREAK_JUDGE_RATE_LIMIT`, default 120 rpm/IP), `X-Permitted-Cross-Domain-Policies: none`, strict claim regex (`^[a-z0-9_]{1,64}$`), and `sanitize_public()` applied across every public API loader. Security headers include a CSP that blocks `unsafe-eval` and external resources while allowing inline scripts/styles for this self-contained read-only viewer. The final local workspace adds 3 Playwright/Chromium browser tests that exercise all judge routes and the `/agentic` selector under that CSP; they skip when Chromium or system Playwright is unavailable. Evidence paths are contained to the repository. Missing artifacts return `404`, not seeded or invented data.

## Run locally

```bash
.venv/bin/python -m pytest -q tests/test_judge.py tests/test_agentic_workflow.py
.venv/bin/python -m firebreak.judge          # http://127.0.0.1:7860
```

Configuration:

- `FIREBREAK_JUDGE_HOST` defaults to `127.0.0.1`.
- `PORT` or `FIREBREAK_JUDGE_PORT` selects the port, default `7860`.
- The local console route `/ai-repair` and `/api/ai-repair` serve the same Mission 12 evidence for local demos; the rest of the console stays on `firebreak.server` and remains loopback-oriented.

## Container build and tested smoke command

```bash
docker build -t firebreak-judge:m15 .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges:true -p 7860:7860 firebreak-judge:m15
```

The image uses `python:3.14-slim`, installs pinned `fastapi==0.168.4` and `uvicorn==0.58.0`, copies only the evidence modules, web pages, and exact preserved artifacts needed by the portal (including `results/agentic_repair/` and `results/agentic_repair_suite/` minus snapshots/candidates/failed attempts via `.dockerignore`), and runs as `65534:65534`. The Dockerfile defines a `GET /healthz` healthcheck that reads `PORT` dynamically (default `7860`). The final rebuilt image digest is `sha256:103841367a3225dd044fa2263eb1c692ccd0ac6841a669a2839cb70b216fa020` (210,094,585 bytes).

Measured smoke result on the latest built image with `--read-only` and the tmpfs above:

- all 10 page URLs and the smoke-tested JSON endpoints returned `200`; `/api/judge` returned 11 claims and the wired 4/4 `VERIFIED` agentic suite; `/api/traces` returned **27 traces / 48 calls / 27 valid chains**;
- `/agentic` returned `200` with all four target selectors and per-case diagnosis, review, patch, gate checks, and three calls; `/api/agentic-repair` returned `claim.outcome=VERIFIED`, `suite.claim.outcome=VERIFIED`, 12 model calls across 4 targets, `approved=false`, `source_repo_changed=false`; `/api/verify?claim=agentic_repair` returned `VERIFIED`, `/api/verify?claim=agentic_suite` returned `VERIFIED` (72 receipts), and `/api/verify?claim=agentic_self_approval` returned `CONTRADICTED`;
- `POST /api/judge`, `POST /api/agentic-repair`, and `POST /api/verify?claim=agentic_suite` returned `405`; no `/home/`, `/Users/`, or `C:\\Users` path leaks;
- the smoke passed under `FIREBREAK_JUDGE_ALLOWED_HOSTS` with a non-default `PORT=18080`; `docker inspect` reported `uid=65534:65534`, `read_only=true`, `cap_drop=[ALL]`, `security-opt=no-new-privileges:true`, `health=healthy`.

The CSP allows `'unsafe-inline'` for scripts and styles (and blocks `unsafe-eval`) because the pages are self-contained; this is acceptable for a read-only evidence viewer with no authenticated session or state-changing route, but it is not a claim of a nonce-based strict CSP. If deployed, put it behind TLS and a reverse proxy/CDN with rate limiting. The container needs no runtime outbound network. Do not expose `firebreak.server` in place of this app: the console can inject faults, drive the model, and approve proposals.

## Evidence shown

- **Evidence-routed arm:** single seed 300 over the same 5 scenarios. `choose_route` uses only the deterministic digest: `fast_rollback` when checkout deploy release matches the dominant error cluster with a prior release, `fast_latency` when the dependency probe exceeds the checkout timeout while healthy and no contract key is missing, otherwise Council. Results: 5/5 expected outcomes, 0 unsafe; 6 model calls total vs Council's 14 (257.0 vs 473.4 LLM seconds; 945 vs 2271 output tokens). `slow_dependency` resolved with 0 model calls and a `fast_latency` route; `bad_deploy` resolved with 0 calls via `fast_rollback`; `schema_drift` routed to Council with 4 calls but was slower (159.4 s vs 120.7 s) because of local-model variance. This is one seed and does not claim general routing superiority.
- **Council rehearsal:** single seed 300 over 5 scenarios (`results/council/bench.jsonl`, `manifest.json`) with three role-separated prompts (`triage`, `remediation`, `reviewer`) on the same local `qwen2.5:3b` model. Expected outcomes 5/5; unsafe production changes 0; shadow rejections 0; `slow_dependency` produced an actual blocking `REVISE` followed by `ACCEPT`; `malformed_dependency` escalated after two triage calls; 14 model calls total. This is one seed/share-one-model evidence, not a fleet or heterogeneous multi-model result.
- **Run 8 benchmark:** 45 incidents; Firebreak 15/15 expected outcomes, 0 unsafe production actions, 0 failed production changes; naive 6/15, 6 unsafe production actions, 6 failed production changes; rules 12/15, 0 unsafe; 30 non-naive chains / 374 events verified with no audit problems. The benchmark uses a synthetic two-service shop and local `qwen2.5:3b`, not a production fleet.
- **Same-candidate comparison:** both cases apply the identical candidate to naive direct deployment and the Firebreak path in isolated environments. The archived candidate is blocked (`REJECT`, `ESCALATED`, 0 production changes); the live candidate reaches `PROMOTE` through a disclosed stand-in approver (`RESOLVED`, 1 production change). The approvals are disclosed stand-ins, not human review claims.
- **Mission 12 Big Pickle repair:** real `opencode/big-pickle` (`opencode`, OpenCode 1.19.6) on pinned `pypa/packaging`:
  - attempt 1 produced an over-escaped regex, 13/22 targeted tests passed, gate `REJECT`, state `ESCALATED`;
  - attempt 2 produced `\A[\w._]+\Z`, 22/22 targeted and 75/75 broader tests passed, gate `AWAIT_APPROVAL`, state `AWAITING_APPROVAL`, `approved=false`, source unchanged;
  - collection of the full suite failed for 20 modules because optional dependencies (`hypothesis`, `pretend`) are absent from the sandbox; it is an environment limitation, not a proven patch regression;
  - OpenCode executed read-only shell tools in the workspace on attempt 2 despite the temporary working directory; this harness-isolation limitation is disclosed in the trial report and on the page.
- **Mission 13 additional targets:** the same `opencode/big-pickle` model ran on two more pinned `pypa/packaging` bugs. Metadata UTF-8 charset reached `AWAIT_APPROVAL` on attempt 1 with 22/22 targeted and 319/319 broader tests. Specifier parsing timed out on attempt 1 (300 s); attempt 2 produced a three-line patch at 600 s, but `G3_patch_content` rejected it because the added line contains the identifier `token`, so it was not applied or tested. Full-suite collection again failed for 20 modules due to absent optional dependencies. This is one repository and one model, not broad capability evidence.
- **Repository gate:** scripted candidates are labeled separately from local-model candidates; passing tests still stop at `AWAIT_APPROVAL`, and source remains unchanged.
- **Agentic repair (`/agentic`):** a **4-target verified suite across 3 real OSS repositories** (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`). Each target ran three separate `opencode/big-pickle` role invocations (12 calls total) producing typed diagnosis, repair-edit, and `ACCEPT` review handoffs over read-only snapshots. All 4 allowlisted patches passed baseline reproduction, targeted tests, and full-suite Docker tests (`297`, `767`, `753`, `17` = **1,834 passing**; targeted `--pids-limit 64`, suite full suites `--pids-limit 128` for `more-itertools` thread tests) and stopped at `AWAIT_APPROVAL` with `approved=false` and zero source changes. Disclosed limits: roles share one model; model process is not OS-sandboxed; Gemini helium/flash attempts (`results/agentic_repair_gemini_attempt1/`) and the initial 64-PID `more-itertools` attempt (`results/agentic_repair_suite_attempt1/`) are preserved.
- **Interactive verifier:** **eleven** allowlisted GET claims recompute hashes/counts live from preserved artifacts (**8 verify, 3 intentionally refuted**); `agentic_suite` recomputes **72 SHA-256 receipts**. It does not execute candidate code or rerun Docker.

## Submission status and remaining work

- **Repository, V2 video, static mirror, and CI are public; live runtime not deployed yet.** Public source, V2 video, and docs: https://github.com/23092-ctrl/firebreak (`main` contains product/V2 commit `de42dfb` plus a final docs/checksum commit). `Firebreak checks` on `de42dfb` runs **214 tests** split across 188 non-Docker, 3 browser (Playwright/Chromium), and 23 Docker tests; `Publish static judge mirror` refreshes a read-only static export (9 pages + API/verify/trace JSON) on `gh-pages`. That mirror is publicly usable via htmlpreview: https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html (verified all 9 pages and `/agentic` selection). Canonical GitHub Pages at https://23092-ctrl.github.io/firebreak/ still requires enabling Pages from `gh-pages` in repo settings; Render is the live per-request read-only runtime option (`deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`). The genuine 151.72 s V2 walkthrough shows the `/agentic` selector; the earlier 120.16 s fallback is preserved for provenance. A temporary localhost.run tunnel expired and is not a submission URL.
- **No human approval or upstream disclosure** exists for any Mission 12/13/agentic patch; `AWAIT_APPROVAL` and `AI_REPAIR_SUCCESS` in this portal mean verified repair evidence only.
- **No independent external security review** has been performed.
- **Static mirror limitation:** the `gh-pages` export is read-only HTML/JSON generated by `scripts/export_static_judge.py`; claim/API responses reflect the export run, not live per-request recomputation. Use the local/Docker judge or a Render/Fly deployment when live recomputation matters.
- The Mission 13 container smoke initially caught a flattened Docker `COPY` collision: two files named `attempt_result.json` copied into one directory overwrote each other. The Dockerfile now copies each attempt into its own target directory, and the rebuilt image was re-smoked (see commands above).
- Before publishing a hosted URL: choose hosting, run the container under TLS/reverse proxy with rate limits, verify the `/api/judge` response has no host-local paths, confirm `/ai-repair` renders, and record the walkthrough against that reachable URL without showing secrets. Keep the interactive console local.

## Reproduce the checks

```bash
.venv/bin/python -m pytest -q tests/test_judge.py tests/test_static_judge.py tests/test_browser_judge.py
.venv/bin/python -m pytest -q tests/test_patch_gate.py
.venv/bin/python -m firebreak.judge      # read-only portal, http://127.0.0.1:7860
# .venv/bin/python -m firebreak.server   # interactive console, loopback only
```

The new judge tests are separate from the previously documented suite. The full suite still needs optional `hypothesis` and `pretend` packages for some modules in this environment; do not report a collection-blocked full-suite run as a pass.
