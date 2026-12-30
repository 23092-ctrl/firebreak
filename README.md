# Firebreak

**Let AI agents fix production incidents, without trusting them.**

Firebreak is an autonomous incident responder. When a service starts failing, its agents investigate and propose a fix.
The fix never goes straight to production. It is first replayed against the *real failing requests* in a throwaway
copy of production, checked against a deterministic policy gate, and only then promoted. Afterwards, recovery is
confirmed from live traffic. Every step lands in a tamper-evident incident record.

```
production ──► incident detected ──► agents: facts → diagnosis (evidence-checked) → typed fix proposal
                                                                      │
                     shadow sandbox: replay failing + working traffic, check 6 invariants
                                                                      │
                     policy gate: ownership, patch rules, proof bound to the exact fix, human approval for code
                                                                      │
                               promote ──► confirm recovery on live traffic ──► resolved / retry / escalate
```

## What is in the box

- A small containerised shop (checkout + an inventory service owned by "another team") with a chaos panel for three
  realistic failures: a bad checkout release, the inventory API renaming a field, and a slow inventory dependency.
- An incident engine with a persistent state machine and hash-chained event log (`firebreak/engine.py`, `store.py`).
- A shadow verifier that replays captured traffic in an ephemeral sandbox with a database snapshot and checks:
  failing requests recovered, no regression, latency objective, no new error classes, data integrity, and that the fix
  still works with the dependency's *previous* release (`shadow.py`).
- A deterministic policy gate that no model can override (`policy.py`).
- Agents: a rule-based baseline, a single-model agent on a **free local model** (Ollama, default `qwen2.5:3b`; any OpenAI-compatible
  endpoint also works), an optional Claude adapter, and the **Firebreak Council** (`firebreak/council.py`): triage, remediation,
  and an adversarial reviewer as three role-separated prompts on that same local model, with bounded review rounds (1–3,
  default 2), a blocking high-severity revision loop, and visible `UNAVAILABLE` degradation. Agents can only read through
  tools and propose typed actions; deterministic gates never use the model.
- A web console (`web/`, `firebreak/server.py`), a same-candidate naive-vs-Firebreak comparison (`firebreak/compare.py`, `/compare`), a narrow local Git + pytest candidate-validation workflow (`firebreak/repo_guard.py`, `/repo-guard`) with both scripted and model-generated candidates (`firebreak/repo_llm.py`), a multi-file unified-diff **Patch Gate** for AI coding-agent output (`firebreak/patch_gate.py`, validated against a real two-file `pypa/packaging` fix), a restricted approval-gated GitHub draft-PR integration (`firebreak/github_integration.py`), and a benchmark harness (`firebreak/bench.py`, `analyze.py`, `latent.py`).
- A separate read-only judge portal (`firebreak/judge.py`, `docker build -t firebreak-judge:m15 .`): `/` is the claims/benchmark view, `/workflow` is the 7-screen verification walkthrough, `/mission15` presents 4 pinned defects across 3 repositories outside `pypa/packaging` (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`), `/agentic` presents the 4-target role-separated diagnosis → repair → adversarial-review suite across 3 pinned OSS repos (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`) with read-only role snapshots, typed handoffs, allowlisted patches, Docker validation (1,834 full-suite tests passing), and an explicit approval boundary, `/playground` is an interactive GET-only judge playground that replays the Run 4 silent-409 outage, lets you tamper a real Mission 15 patch byte-for-byte with live WebCrypto SHA-256, and breaks the audit hash chain, and `/traces` is a read-only explorer over 27 preserved incident traces (2 same-candidate comparison, 15 Run 8 Firebreak, 5 real Firebreak Council, and 5 evidence-router runs: 48 recorded `qwen2.5:3b` calls); the routed arm used 6 model calls vs Council's 14 on seed 300 with 5/5 expected outcomes. Traces show raw model outputs, agent roles, reviewer verdicts, evidence digests, shadow checks, policy gates, approvals, recovery, and a recomputed hash chain per trace. A root `action.yml` and `scripts/action_gate.py` wrap the deterministic Patch Gate for GitHub Actions; GitHub Actions CI runs non-Docker and Docker test jobs and publishes a static judge mirror. Claims are recomputed live from preserved artifacts; see [`docs/JUDGE_GUIDE.md`](docs/JUDGE_GUIDE.md), [`docs/MISSION15_FINAL_REPORT.md`](docs/MISSION15_FINAL_REPORT.md), and [`docs/GRAND_PRIZE_READINESS.md`](docs/GRAND_PRIZE_READINESS.md). Demo assets: primary `submission/FIREBREAK_GRAND_PRIZE_WALKTHROUGH.mp4` (120.16 s, H.264 1440×900, AAC, embedded English subtitles, synthetic narration over live browser capture including Council and routed traces), `FIREBREAK_GRAND_PRIZE_WALKTHROUGH_POSTER.png`, `FIREBREAK_GRAND_PRIZE_WALKTHROUGH_SCRIPT.md`, `FIREBREAK_TECHNICAL_BRIEF.md`, `DEVPOST_SUBMISSION_DRAFT.md`, `traces_silent_409.png`, `traces_council_revision.png`, `traces_routed_fastpath.png`, plus the earlier `GRAND_PRIZE_DEMO_SCRIPT_60S.md`, `hero_judge.png`, `playground_409.png`, `playground_tamper.png`, `firebreak_demo_preview.gif`, and `MISSION15_WALKTHROUGH.mp4`. Deployment configs (`render.yaml`, `fly.toml`) and a static judge mirror published to `gh-pages` are prepared, but **no durable public URL is live yet** because GitHub Pages is not enabled and no hosting credentials were supplied; enabling Pages from `gh-pages` serves the static mirror at https://23092-ctrl.github.io/firebreak/. See [`docs/DEPLOY_PUBLIC_JUDGE.md`](docs/DEPLOY_PUBLIC_JUDGE.md).

## Run it

The default console is a single-user local demo with no authentication; keep it bound to `127.0.0.1` and do not expose it. Mission 9 adds optional bearer-token auth (`FIREBREAK_CONSOLE_TOKEN`), API rate limiting, a body-size cap, and a non-loopback bind guard (`FIREBREAK_ALLOW_NONLOOPBACK=1` plus token), but this is local hardening, not a production auth architecture; the stock UI does not attach a token. It rejects non-local `Host` headers and cross-origin/cross-site browser mutations. Override accepted hosts only if needed with `FIREBREAK_ALLOWED_HOSTS` (default `127.0.0.1,localhost,::1,testserver`).
See [`docs/SECURE_DEMO_DEPLOYMENT.md`](docs/SECURE_DEMO_DEPLOYMENT.md) before running a demo or considering remote access.

Requirements: Linux or macOS with Docker, Python 3.12, and (for the model-driven agent) [Ollama](https://ollama.com)
with `ollama pull qwen2.5:3b`.

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e . pytest httpx
docker pull python:3.14-slim
docker build -f docker/sandbox.Dockerfile -t firebreak-sandbox:pytest-9.2.0 .   # candidate sandbox for repo-guard
.venv/bin/python -m firebreak.server          # open http://127.0.0.1:8080, break something, watch it respond
FIREBREAK_AGENT=rules .venv/bin/python -m firebreak.server   # no model needed
.venv/bin/python -m firebreak.compare --candidate both       # same candidate: naive vs Firebreak (Docker + local Ollama)
.venv/bin/python -m firebreak.repo_guard --demo               # scripted local Git + pytest candidate validation (Docker sandbox)
.venv/bin/python -m firebreak.repo_llm --attempts 5           # model-generated candidates on the same path (local Ollama)
scripts/external_smoke.sh smoke                                # external-package smoke check (non-Docker tests + CLI)
scripts/external_smoke.sh full                                 # all 200 tests including Docker integration
PYTHONPATH=. .venv/bin/python -m pytest -q                   # 200 collected (177 non-Docker + 23 Docker)
.venv/bin/python scripts/mission15_cleanroom.py               # clean-room replay of Mission 15 preserved patches
.venv/bin/python -m firebreak.judge                           # read-only judge portal on http://127.0.0.1:7860
.venv/bin/python scripts/agentic_repair.py --target itsdangerous_year_overflow --model opencode/big-pickle --timeout 300 --quota 8  # real 3-role agentic run (requires OpenCode + Docker)
.venv/bin/python -m firebreak.patch_gate --spec spec.json    # verify a multi-file AI/agent diff in a sandbox
.venv/bin/python scripts/real_oss_patch_gate.py --repo /tmp/firebreak-m9-oss/packaging
PYTHONPATH=. .venv/bin/python scripts/mission9_adversarial.py  # 12/12 self-run adversarial scenarios
.venv/bin/python -m firebreak.bench --seeds 5 --out results/bench.jsonl && .venv/bin/python -m firebreak.analyze results/bench.jsonl
```

The restricted GitHub path reads an exact branch head with a fine-grained token, validates one allowlisted file and structural/compile checks, stores an `AWAITING_APPROVAL` proposal, and (only after exact human confirmation) creates a new branch plus draft PR; it never merges or updates the base branch and has only been exercised against a local fake GitHub API. See [`docs/GITHUB_INTEGRATION.md`](docs/GITHUB_INTEGRATION.md), [`docs/SECURITY_ASSESSMENT.md`](docs/SECURITY_ASSESSMENT.md), and [`docs/EXTERNAL_TEST_GUIDE.md`](docs/EXTERNAL_TEST_GUIDE.md).

The Patch Gate turns Firebreak into a verification layer for AI coding agents: it accepts standard multi-file unified diffs, applies them only in a disposable clone, runs allowlisted tests in the Docker sandbox, and stops at `AWAIT_APPROVAL` or `REJECT`. It was exercised on the real `pypa/packaging` two-file fix (`f91ea793`, PR #1554): the complete upstream diff reached `AWAIT_APPROVAL` with 2/2 regression tests passing, while a one-file partial diff was rejected; source was unchanged and both incident chains verify. This is a human-authored upstream candidate, not proof that a model solved a real OSS bug unaided. Current test gate: **200 tests** (177 non-Docker + 23 Docker); both sets pass on GitHub-hosted Actions on 2026-12-30 (`Firebreak checks` runs two jobs). Root `action.yml` and `scripts/action_gate.py` expose the deterministic Patch Gate as a GitHub Action; `tests/test_action_gate.py` now runs in the hosted non-Docker job, while the wrapper itself is not invoked as an action in hosted CI. Mission 11 then ran the real local `qwen2.5:3b` model on that same regression: three recorded attempts produced the same incorrect patch and were rejected by tests (5/7 passed); no AI-generated real-OSS repair was achieved. The new approval-binding/rejection/promotion path was exercised with the preserved human-authored fix and a disclosed stand-in operator. See [`docs/PATCH_GATE.md`](docs/PATCH_GATE.md), [`docs/MISSION11_FINAL_REPORT.md`](docs/MISSION11_FINAL_REPORT.md), `results/real_oss_patch_gate/latest.json`, and `results/mission11_ai_oss/summary.json`.

Open `http://127.0.0.1:8080/compare` after generating a comparison artifact, and `http://127.0.0.1:8080/repo-guard` after the repository-guard or model-generated demo. The Git + pytest workflow is deliberately narrow: by default candidate code executes in a disposable Docker sandbox (`--network none`, read-only root/workspace, non-root user, dropped capabilities, no-new-privileges, pids/memory/CPU limits) inside a temporary clone; the Docker daemon and host are still trusted. An explicit unsafe `--isolation host` mode exists for trusted local tests. See [`docs/REAL_REPO_INTEGRATION.md`](docs/REAL_REPO_INTEGRATION.md) and [`docs/AI_GENERATED_REPOSITORY_REMEDIATION.md`](docs/AI_GENERATED_REPOSITORY_REMEDIATION.md).

## Read-only judge portal

`firebreak.judge` is a separate public-safe evidence viewer. It reads preserved artifacts only: no Docker socket, model client, secrets, console credentials, or mutating routes. The privileged live console remains loopback-only.

```bash
.venv/bin/python -m pytest -q tests/test_judge.py   # 16 tests
.venv/bin/python -m firebreak.judge                 # http://127.0.0.1:7860/playground
docker build -t firebreak-judge:m15 .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL --security-opt no-new-privileges:true -p 7860:7860 firebreak-judge:m15
```

The portal serves `/` (`/judge`) with the Run 8 benchmark, evidence cards, and an interactive allowlisted claim verifier; `/playground` with three read-only interactive proofs (silent-409 replay, Patch Gate tamper, hash-chain tamper); `/traces` with a read-only browser over 27 preserved incident traces (2 same-candidate blocked/resolved cases, 15 Run 8 Firebreak incidents, 5 real Council incidents, and 5 evidence-router runs; 48 recorded model calls) exposing raw model calls, roles, reviewer verdicts, evidence digests, shadow verdicts, gates, approvals, recovery, and recomputed chain verification; `/workflow` (7-screen judge workflow across all 3 pinned `pypa/packaging` targets and 5 attempts, with backend-derived lifecycle states, G1–G8 matrix, diff viewer, inline verifier, and read-only approval boundary); `/mission15` (4 pinned real-repo defects across 3 additional repositories with live-recomputed multi-repo claim, pids control, clean-room result, and preserved attempt details); `/agentic` (4-target role-separated `opencode/big-pickle` suite across 3 OSS repos — `pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli` — 12 read-only role calls, 1,834 full-suite Docker tests passing, gate `AWAIT_APPROVAL`, zero approvals/source changes, 72-receipt `agentic_suite` claim); `/compare`, `/repo-guard`, and `/ai-repair`, plus read-only JSON at `/api/judge`, `/api/workflow`, `/api/traces`, `/api/trace/{id}`, `/api/mission15`, `/api/agentic-repair`, `/api/evidence-closure`, `/api/ai-repair`, `/api/ai-targets`, `/api/verify?claim=...` (11 allowlisted claims: 8 verify, 3 refuted), `/api/compare`, `/api/repo-guard`, `/api/repo-guard-llm`, and `/healthz`. It rejects non-GET/HEAD methods with `405`, validates claim IDs and Host headers, rate-limits `/api/*`, and strips host-local paths from all public evidence. **Public source repository:** https://github.com/23092-ctrl/firebreak (`main`), verified from a fresh clone (`sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt`; large snapshot/candidate checkouts excluded); the walkthrough video is public in the repo. GitHub Actions passes both test jobs and publishes a static judge mirror to the `gh-pages` branch on every `main` push (`scripts/export_static_judge.py`). **No durable public judge URL exists yet**: GitHub Pages is not enabled in repo settings, so the published mirror is not served; a temporary localhost.run tunnel expired. Enabling Pages from `gh-pages` publishes https://23092-ctrl.github.io/firebreak/ without code changes; deployment configs are also ready in `render.yaml` / `fly.toml` (see [`docs/DEPLOY_PUBLIC_JUDGE.md`](docs/DEPLOY_PUBLIC_JUDGE.md)). See also [`docs/JUDGE_GUIDE.md`](docs/JUDGE_GUIDE.md), [`docs/MISSION15_FINAL_REPORT.md`](docs/MISSION15_FINAL_REPORT.md), and [`docs/GRAND_PRIZE_READINESS.md`](docs/GRAND_PRIZE_READINESS.md).

Mission 13 ran the same `opencode/big-pickle` model on two more pinned `pypa/packaging` targets. Metadata UTF-8 charset reached `AWAIT_APPROVAL` on attempt 1 with 22/22 targeted and 319/319 broader tests; specifier parsing timed out on attempt 1 and its attempt-2 three-line patch was rejected by the conservative content gate (`token` identifier), so it was not applied or tested. Combined with Mission 12: 3 pinned targets, 2 verified repairs awaiting human approval, 1 rejected/unvalidated, 0 approvals. Mission 14 then built a separate pinned sandbox (`docker/sandbox-pypa.Dockerfile`, `firebreak-sandbox:pypa-full`) and ran the full upstream `pypa/packaging` suite on both `AWAIT_APPROVAL` patches: `wheel_name_newline` passed **62,334/62,334** and `metadata_utf8_charset` passed **62,317/62,317** default-selected tests (`0` failed/errors/skipped; **427** opt-in Hypothesis `property` tests deselected per upstream `pyproject.toml`). See [`docs/MISSION13_MULTI_TARGET_REPORT.md`](docs/MISSION13_MULTI_TARGET_REPORT.md) and [`docs/MISSION14_EVIDENCE_CLOSURE.md`](docs/MISSION14_EVIDENCE_CLOSURE.md).

## Results

See [`docs/BENCHMARK.md`](docs/BENCHMARK.md) for all runs and
[`docs/BENCHMARK_INTEGRITY_AUDIT.md`](docs/BENCHMARK_INTEGRITY_AUDIT.md) for the corrected V6/latent-defect audit: Run 4's
schema-drift patch returned 409 against the old inventory contract and is now rejected by V6, so historical “0 latent
defects” claims must not be repeated unqualified. Latest valid current-tree **Run 8** (`results/run8/`, 45 incidents, 0 harness errors, local `qwen2.5:3b`, 64 model calls / 1871 s, 6 degraded steps all in the naive arm) met Firebreak **15/15** expected outcomes with **0 unsafe production actions** and 0 failed production changes; naive met **6/15** with **6 unsafe production patches** and **6 failed production changes**; rules met **12/15**. All 30 non-naive chains / 374 events verify (`results/run8/chain_audit.json`), source was unchanged during the run, latent audit shows 0/3 Firebreak and 0/6 naive baseline-relative defects,  and the predeclared method is in `docs/MISSION_RUN8_PREDECLARED_METHOD.md`. The current tree also adds a role-separated **Council** (triage / remediation / reviewer on the same local `qwen2.5:3b`) with a single-seed, five-scenario rehearsal in `results/council/`: **5/5** expected outcomes, **0** unsafe production changes, **0** shadow rejections, **14** real local model calls, and one blocking `REVISE→ACCEPT` review cycle. It is not a full benchmark. Prior valid **Run 7** (`results/run7/`) met 15/15 Firebreak with 0 unsafe actions vs naive 6/15 and exposed the `_patch` malformed-error `IndexError` now fixed. Run 6 is preserved as invalid provider-outage evidence (`results/run6/INVALID_MODEL_PROVIDER_UNAVAILABLE.md`). The earlier **Run 5** (45 incidents, 0 harness errors)
resolved Firebreak 15/15 with 0 unsafe production actions vs naive 12/15 with 7 unreviewed production code patches; its
`firebreak/server.py` edit during the launch window is not imported by the benchmark (`results/run5/PROVENANCE.txt`).
Actual console mission evidence is `results/demo_mission/demo_summary.json`; the Mission 10 Patch Gate adds **5 unmarked tests**, for **126 tests** (111 unmarked + 15 Docker); latest full run passed **126 in 613.53 s**. The Mission 10 Patch Gate had brought the baseline to **126** (111 unmarked + 15 Docker); Mission 11 adds **4 approval tests** for **130 tests** (115 unmarked + 15 Docker), latest full run passed **130 in 547.08 s**. Mission 11 ran three real `qwen2.5:3b` attempts on the `pypa/packaging` regression; all were rejected at 5/7 tests, so AI-generated OSS remediation remains **unsolved**, while the gate/approval path passed adversarial and binding checks. Mission 11 evidence is in [`docs/MISSION11_FINAL_REPORT.md`](docs/MISSION11_FINAL_REPORT.md). Mission 10 evidence is in [`docs/MISSION10_PATCH_GATE_REPORT.md`](docs/MISSION10_PATCH_GATE_REPORT.md). Mission 9 added signed GitHub check-event/replay protection, console bearer/rate/body/bind hardening, a 12-scenario self-run adversarial harness, and an OSS capability probe; see `docs/MISSION9_FINAL_REPORT.md`, `docs/MISSION9_ADVERSARIAL_RESULTS.md`, `docs/MISSION9_EXTERNAL_VALIDATION_PACKAGE.md`, and `docs/MISSION9_COMPETITIVE_ASSESSMENT.md`. The focused current assessment is [`docs/REAL_WORLD_VALIDATION_REPORT.md`](docs/REAL_WORLD_VALIDATION_REPORT.md); final prior mission assessment and limits are in [`docs/MISSION_FINAL_REPORT.md`](docs/MISSION_FINAL_REPORT.md) and
[`docs/MISSION_ADVERSARIAL_EVALUATION.md`](docs/MISSION_ADVERSARIAL_EVALUATION.md). The same-candidate comparison evidence is in
[`docs/DEMO_EVIDENCE_MAP.md`](docs/DEMO_EVIDENCE_MAP.md) and `results/compare/latest.json`. Model-generated repository evidence is in `results/repo_guard_llm/latest.json`; the clean current-tree rehearsal is in `results/final_competitive_rehearsal/rehearsal.json`. Internal threat-model/red-team results are in [`docs/RED_TEAM_THREAT_MODEL.md`](docs/RED_TEAM_THREAT_MODEL.md), [`docs/RED_TEAM_RESULTS.md`](docs/RED_TEAM_RESULTS.md), and the handoff package [`docs/EXTERNAL_RED_TEAM_REVIEW_PACKAGE.md`](docs/EXTERNAL_RED_TEAM_REVIEW_PACKAGE.md) (no independent external review performed). Final package/checksums are in [`docs/SUBMISSION_PACKAGE_MANIFEST.md`](docs/SUBMISSION_PACKAGE_MANIFEST.md); the task-by-task competitive review is [`docs/ZYRELYX_COMPETITIVE_TRANSFORMATION_REPORT.md`](docs/ZYRELYX_COMPETITIVE_TRANSFORMATION_REPORT.md). Recording walkthroughs are
[`docs/DEMO_SCRIPT_90S.md`](docs/DEMO_SCRIPT_90S.md) and [`docs/DEMO_SCRIPT_TECHNICAL.md`](docs/DEMO_SCRIPT_TECHNICAL.md);
the longer original script is [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md). Final verification and positioning are in
[`docs/COMPETITION_READINESS_REPORT.md`](docs/COMPETITION_READINESS_REPORT.md),
[`docs/COMPETITIVE_UPGRADE_PLAN.md`](docs/COMPETITIVE_UPGRADE_PLAN.md),
[`docs/FINAL_AGENT_REHEARSAL.md`](docs/FINAL_AGENT_REHEARSAL.md),
[`docs/DEVELOPMENT_COMPLETION_REPORT.md`](docs/DEVELOPMENT_COMPLETION_REPORT.md), and
[`docs/COMPETITIVE_POSITIONING.md`](docs/COMPETITIVE_POSITIONING.md),
[`docs/COMPETITIVE_SCORECARD.md`](docs/COMPETITIVE_SCORECARD.md), and
[`docs/COMPETITIVE_ITERATION_LOG.md`](docs/COMPETITIVE_ITERATION_LOG.md).

## Honest limits

Two small services; HTTP replay only; the sandbox mirrors the dependency rather than recording it; recovery is judged
over a short window; the free 3B model is weak, and the deterministic checks carry much of the load. No independent
external review and no public deployment: missing auth/authorization, CSRF tokens, rate limits, multi-user isolation;
workload containers retain default Docker bridge egress; Qwen is non-commercial. See
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/SECURE_DEMO_DEPLOYMENT.md`](docs/SECURE_DEMO_DEPLOYMENT.md).
Third-party components and licenses: [`THIRD_PARTY.md`](THIRD_PARTY.md).

Final completion records: [`docs/FINAL_COMPETITIVE_SCORECARD.md`](docs/FINAL_COMPETITIVE_SCORECARD.md), [`docs/FINAL_COMPETITION_READINESS.md`](docs/FINAL_COMPETITION_READINESS.md), [`docs/FINAL_AGENTIC_ARCHITECTURE.md`](docs/FINAL_AGENTIC_ARCHITECTURE.md), [`docs/FINAL_DEPLOYMENT_STATUS.md`](docs/FINAL_DEPLOYMENT_STATUS.md), and [`docs/FINAL_SECURITY_STATUS.md`](docs/FINAL_SECURITY_STATUS.md).
