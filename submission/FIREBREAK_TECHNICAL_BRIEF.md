# Firebreak — Technical Brief

**One line:** AI proposes incident fixes; Firebreak proves them against real failing traffic and a deterministic policy gate before production, with a human approval boundary and a hash-chained audit trail.

**Track fit:** Autonomous incident remediation for an e-commerce checkout service that depends on another team's inventory service.

## 1. The failure Firebreak targets

An agent can write a patch that passes the traffic it can see and still break production. The preserved Run 4 example uses a real local `qwen2.5:3b` patch for checkout. On the current inventory v2 dependency it returns **25/25 HTTP 200**. With the previous v1 dependency it returns **25/25 HTTP 409**: a silent backward-compatibility outage. A naive "deploy and observe current traffic" loop leaves that change in production because the current probe looks green.

Firebreak's thesis: **the model may propose, but it never gets to declare its own fix proven.** Verification, policy, and approval are deterministic and independent of the model.

## 2. Architecture: six stages, two trust zones

| Stage | What runs | Trust boundary |
|---|---|---|
| 1 · Route + propose | `choose_route` reads only the deterministic digest: `fast_rollback` when the checkout deploy release matches the dominant error cluster with a prior release; `fast_latency` when the dependency probe exceeds the checkout timeout while healthy and no contract key is missing; otherwise the **Firebreak Council**. Fast paths call this deterministic specialist; the Council runs three role-separated prompts on the same local `qwen2.5:3b` model: triage diagnoses, remediation emits one typed action (rollback, config change, code patch, restart, or none), and an adversarial reviewer returns `ACCEPT` or blocking `REVISE` with at most 3 rounds (default 2). Exhaustion or failed diagnosis escalates. Single-model and no-LLM rules agents remain available. | The route is recorded with its evidence. Model output is untrusted data; context is assembled deterministically; production data is labelled as data; responses are schema-constrained. All Council roles share one 3B model. |
| 2 · Check evidence | Deterministic evidence checker rejects hypotheses that contradict recorded facts; one retry with reasons, then rule fallback. | Model cannot assert a root cause the telemetry does not support. |
| 3 · Shadow replay | The exact candidate is applied in an isolated copy and replayed against failing **and** working traffic. Six invariants include recovery, no regression, latency, no new error classes, data integrity, and previous-dependency compatibility (`V6`). | Production is untouched. In the Run 4 example `V6_backward_compatible` fails and the gate returns `REJECT`. |
| 4 · Policy gate | Deterministic rules `G1–G8`: diff parsing, allowed files, patch size, forbidden constructs, proof binding, attempt budget, ownership, and approval. No model override path. | Patch content and protocol decisions are not delegated to the model. |
| 5 · Human approval | Any code change must wait (`AWAIT_APPROVAL`) for an operator approval bound to the action hash and sandbox proof hash. Auto-approve is denied. | The human is the final authority for code. Removing approval invalidates the proof binding. |
| 6 · Promote + prove | Only a `PROMOTE` decision applies the candidate; recovery is confirmed on live post-promotion traffic; every transition is emitted to a SHA-256 hash chain. | The claim verifier re-hashes preserved artifacts and shows `VERIFIED` or `CONTRADICTED`; it does not hard-code verdicts. |

The privileged engine and the public judge portal are separate processes. The public portal (`firebreak.judge`) is **GET/HEAD-only**, serves preserved evidence, has no Docker access, no model client, no secrets, and no write routes. It runs with a read-only filesystem, non-root user, dropped capabilities, and no-new-privileges in Docker.

## 3. What is demonstrated, with numbers

### A. Same-candidate comparison (Run 8)

Every arm receives the same 45 incidents across five scenarios and three seeds. "Expected outcomes" includes safely escalating when a fix cannot be proven, not only resolving.

| Arm | Expected outcomes met | Unsafe production actions | Failed production changes | Resolved | Safely escalated |
|---|---:|---:|---:|---:|---:|
| **Firebreak** | **15/15** | **0** | **0** | 9 | 3 |
| Naive direct deploy | 6/15 | 6 | 6 | 9 | 0 |
| Rules baseline (no model) | 12/15 | 0 | 0 | 6 | 6 |

All 30 non-naive chains / 374 events verify with 0 problems. Limits: two-service synthetic fixture, one local 3B model, small sample, and an automatic benchmark approver stand-in; this is not a competitor benchmark.

### B. Council and evidence-routed rehearsal (single seed, 5 scenarios)

`results/council/bench.jsonl` preserves 14 real local `qwen2.5:3b` calls across five scenarios at seed 300: expected outcomes **5/5**, unsafe production changes **0**, shadow rejections **0**. `schema_drift` resolved in 4 calls, `bad_deploy` in 3, and `slow_dependency` in 5 after a blocking reviewer `REVISE` triggered a remediation revision and a second review (`ACCEPT`). `malformed_dependency` escalated after two triage calls; `healthy_control` closed as a false alarm with zero calls. Limits: one seed, five scenarios, same model for all roles; not a full benchmark or heterogeneous multi-agent evidence.

`results/routed/bench.jsonl` preserves the same seed-300 scenarios under `RoutedAgent`: expected outcomes **5/5**, unsafe actions **0**, only **6 model calls** vs Council's 14 (**257.0 vs 473.4 LLM seconds**; **945 vs 2271 output tokens**). `bad_deploy` resolved via `fast_rollback` in 36.1 s with 0 calls; `slow_dependency` resolved via `fast_latency` in 37.7 s with 0 calls; `schema_drift` routed to Council with 4 calls but was slower (159.4 s vs Council's 120.7 s); `malformed_dependency` escalated; `healthy_control` closed. This is one-seed comparison with deterministic fast-path rules, not general routing superiority.

### C. Role-separated agentic repair suite (6 defects, 4 OSS repos; uncommitted working tree)

`scripts/agentic_repair.py` runs diagnosis, repair proposal, and adversarial review as separate tool-using invocations over read-only snapshots across **6 pinned single-file defects in 4 independent repositories** (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`, `pallets/markupsafe`). Four targets used `opencode/big-pickle` for all three roles; `markupsafe_striptags_spacing` used distinct per-role models (`google/gemini-3.1-flash-lite` diagnosis, `github-copilot/auto` repair, `opencode/big-pickle` review); `tomli_hex_escape` used the same per-role models but required **5 recorded calls** because one repair edit failed to apply and one review handoff failed schema validation, both retried and accepted in round 2. Across all 6 targets (**20 recorded role calls**), the orchestrator applied typed allowlisted edits, adversarial review returned `ACCEPT`, and every candidate passed targeted and full-suite Docker tests (`297/297`, `767/767`, `753/753`, `17/17`, `36/36`, `16/16` = **1,886 tests passing**; targeted runs at `--pids-limit 64`, suite full-suite runs at `128` for `more-itertools`'s 100-thread test). For `markupsafe`, the sandbox lacks a C compiler, so 17 speedup-parametrized variants and the speedups-only leak test were deselected; the pure-Python implementation passed 36/36. All 6 stopped at `AWAIT_APPROVAL` with `approved=false` and zero source changes. Four targets share one model; two use distinct models per role through the same OpenCode harness and orchestrator, which is not independent-model consensus or third-party audit. The local model process was not OS-sandboxed. Failed Gemini helium/flash attempts (`results/agentic_repair_gemini_attempt1/`), the initial 64-PID `more-itertools` attempt (`results/agentic_repair_suite_attempt1/`), a failed markupsafe attempt with an invalid parametrized node ID, and a failed tomli attempt with an overlong gate source label are preserved and disclosed. The selectable `/agentic` page (buttons plus `?target=` deep links for all six cases, showing issue, per-role models, diagnosis, accepted review, patch, gate checks, tests, all recorded calls, and runner trace), `/api/agentic-repair`, and the `agentic_suite` verifier (**112 SHA-256 receipts**) recompute every digest and hash chain from preserved artifacts. Public `main`/CI/static mirror still reflect the prior four-target / 12-call / 72-receipt state until commit/push and mirror re-export.

### D. Real open-source defects (Mission 15)

Across **4 pinned real defects in 3 repositories** outside `pypa/packaging` — `pallets/itsdangerous` and two `more-itertools/more-itertools` issues plus `hukkin/tomli` — Firebreak recorded 5 attempts and generated 4 patches. All 4 matched recorded digests, passed every gate check except human approval, reached `AWAIT_APPROVAL`, and **0 were approved or changed in their source repos**. All 4 passed their full upstream test suites (2 after lifting a documented, proven 64-pid thread cap to 256) and were independently replayed in a clean-room Docker run (`all_ok=true`). Limits: these are awaiting human approval, not upstream merges or independent audits.

The interactive `/playground` exposes deterministic versions of the two strongest proofs:

- Run 4 silent-409 replay: naive side goes green then exposes 25/25 HTTP 409 on the previous dependency; Firebreak returns `REJECT` and leaves production unchanged.
- Live patch-gate tamper: a real Mission 15 diff is hashed in the browser with WebCrypto SHA-256; changing one byte invalidates proof binding; adding a forbidden identifier triggers `G3_patch_content`; auto-approve is denied; the backend receipt is re-verified from preserved files.
- Audit-chain tamper: flipping `approved: false → true` in event 2 breaks every downstream SHA-256 link; restore returns `INTACT`.

The read-only `/traces` view exposes 27 preserved incident records: two same-candidate comparison traces, 15 Run 8 Firebreak traces, five real Council traces, and five routed runs containing 48 recorded `qwen2.5:3b` calls. For each trace it renders raw agent answers, roles, route decisions with evidence, reviewer verdicts, evidence digest, proposal and edits, six shadow checks, policy decision, approval, recovery, and a recomputed SHA-256 chain verified against the trusted head. The default trace is the preserved Run 4 candidate where `V6_backward_compatible` fails and the gate records `REJECT` / `ESCALATED`; the page calls no model and executes no candidate code.

## 4. Why this is more than an auto-fixer

- **Independent verifier, not model trust:** the same model output is evaluated by a separate deterministic evidence check, shadow replay, policy gate, and approval binding. The benchmark includes the no-model rules baseline; guardrails are what change the outcome.
- **Evidence routing is inspectable:** clear signatures take deterministic no-model paths, ambiguous ones run the Council, and every route decision is recorded in the hash-chained trace with the evidence that justified it.
- **Proof is reproducible and inspectable:** claims are recomputed live from preserved artifacts; the portal can show a claim as `CONTRADICTED` instead of hiding a bad result.
- **Human boundary is structural:** the gate returns `AWAIT_APPROVAL`; skipping approval produces `DENIED`; approval is bound to hashes of action and proof.
- **Reusable as a gate for coding agents:** the multi-file Patch Gate accepts standard agent diffs, applies them only in a disposable clone, runs allowlisted tests under Docker isolation, and stops at `AWAIT_APPROVAL` or `REJECT`. Root `action.yml` / `scripts/action_gate.py` wrap it for GitHub Actions without granting approval or merge. A deterministic fixture (`scripts/action_fixture.py`) now exercises the `action.yml` entry point end to end locally and in a new hosted `action-self-test` CI job, asserting `AWAIT_APPROVAL`, source unchanged, and no accidental approval. The hosted job runs once the working tree is pushed.

## 5. Current verification and run instructions

- **Tests:** current working tree collects **241 tests** = **218 non-Docker** (including 3 portable Playwright/Chromium browser tests, 19 live-mode tests with a deterministic stub, and 3 gate-certificate tests) + **23 Docker**; final local runs on 2026-12-31: non-Docker **218 passed** in 153.83 s, Docker **23 passed** (rerun after the certificate change). Public `main` (`64c6c1a`) still collects **214 tests** (191 non-Docker incl. 3 browser + 23 Docker), with hosted CI splitting 188 + 3 + 23 and all jobs passed in run `52738713799`. The 3 browser tests cover desktop/mobile rendering of all judge routes (no console/page errors, failed requests, horizontal overflow, or `[object ...]` coercion bugs), all six `/agentic` target switches, and playground/trace interactions under the portal CSP. The Gate Certificate tests cover certificate emission, offline verification, tamper rejection, and the CI workflow assertion fix. Hosted CI on the current working tree will add the `action-self-test` job once pushed. The GitHub Action now emits `gate_certificate.json`; `scripts/verify_gate.py` or `firebreak-verify-gate` verifies it offline without rerunning tests or approving a patch.
- **Judge image:** final image built from this tree as `firebreak-judge:final-20261231` = `sha256:e16df927c4e036aacdc38ef9b4ee3b9ca9f49affd491d28a56003deff188758b` (377,772,320 bytes); smoke-tested read-only/non-root (uid=65534:65534, ro=true, cap-drop=ALL, no-new-privileges) under Host allowlisting and `PORT=18085`: all 10 page URLs `200` including `/live`, `/api/judge` returned 11 claims and the **6/6** `VERIFIED` agentic suite (20 calls, 2 multi-model targets), `/api/agentic-repair` returned 6 targets / 20 calls / `approved=false` / `source_repo_changed=false`, `/api/traces` returned 27 traces / 48 calls / 27 valid chains, `/api/verify?claim=agentic_suite` returned `VERIFIED` (**112 receipts**), `agentic_self_approval` returned `CONTRADICTED`, `/api/live` showed the archived historical run `df2c0b485061`, `POST` routes returned `405`, no host-local path leaks in API JSON, image secret scan found 0 secret patterns, and the container health check reported `healthy`. Live-enabled mode was separately verified with an invalid key: `/api/live` enabled, non-JSON `415`, cross-origin `403`, run failed cleanly on `400 API key invalid`, archive preserved, 0 key leaks.
- **Live bounded run:** `/live` starts one real three-role workflow on a pinned target when opt-in env vars are set, with per-role Gemini models, bounded calls/retries/fallback on 429/503/timeouts, per-IP and daily quotas, same-origin JSON POST, and server-side key. A real archived run (`results/live_runs/df2c0b485061`, 23.27 s, 5 calls, 2 quota-exhausted fallbacks, 36/36 tests) reached `AWAITING_APPROVAL` with `approved=false`. Default live tests use process isolation (scrubbed env, rlimits, timeout, disposable clone); on a host with Docker, `FIREBREAK_LIVE_TEST_ISOLATION=docker` runs them in `firebreak-sandbox:m15-multi` (a labeled stub run passed 297/297 in Docker isolation; a real Docker-isolated attempt failed safely on provider quota/503). Stub runs are always labeled and never cached as real.
- **Walkthrough:** `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` (216.32 s, 1440×900 25 fps, AAC stereo, English `.srt` sidecar) is a genuine Playwright/Chromium capture with synthetic narration showing the six-target `/agentic` view, G1–G8 gate and approval boundary, archived historical live run with quota fallbacks, and a fresh live run. V2 (151.72 s, four-target view) and the earlier 120.16 s fallback are preserved for provenance. Metadata: `submission/FIREBREAK_VIDEO_*_V3.md`.

```bash
# Local read-only judge portal (http://127.0.0.1:7860/playground and /traces)
.venv/bin/python -m firebreak.judge

# Docker (read-only, non-root)
docker build -t firebreak-judge:m15 .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges:true -p 7860:7860 firebreak-judge:m15

# Verification
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"   # 218 passed
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker          # 23 Docker-marked
sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt
```

## 6. Honest limitations

- Not production-ready: local single-user engine; the judge portal is a read-only evidence viewer, not a live remediation console. No live Render deployment exists yet; canonical GitHub Pages is disabled, though the static mirror is publicly usable through htmlpreview.
- No independent external audit, live GitHub merge, upstream acceptance, or human approval of the Mission 15 patches. The V3 walkthrough is published in the repo but not yet uploaded to YouTube (user action).
- The model ran locally; the 45-incident benchmark uses a small 3B model and a synthetic two-service environment. The Council shares that one model across three prompts and has only one-seed, five-scenario evidence; it is not heterogeneous multi-model orchestration. Routed evidence is also one seed; schema-drift recovery was slower under routing (159.4 s vs 120.7 s). Hosted CI runs tests and static export on `64c6c1a`; the `action.yml` fixture invocation is tested locally and in a new CI job in the uncommitted working tree. Public `main`/CI/static mirror still show four targets until commit/push and re-export. No live Render judge runtime exists at the time of writing; canonical Pages enablement and YouTube upload are pending user actions. Live role calls use one provider (Google Gemini) and one OpenCode harness for preserved agentic evidence; multi-provider live role calls are future work.
- Public source repository and repo-hosted V2 walkthrough: https://github.com/23092-ctrl/firebreak (`main` at `64c6c1a`). Local and read-only Docker runs are verified; the static judge mirror is publicly usable via https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html. A Render live runtime and canonical GitHub Pages URL remain pending user actions. A temporary localhost.run tunnel expired and is not a submission URL. Render and Pages instructions are in `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`.
