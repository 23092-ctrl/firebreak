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

### C. Role-separated agentic repair suite (4 defects, 3 OSS repos)

`scripts/agentic_repair.py` ran three separate `opencode/big-pickle` role invocations — diagnosis, repair proposal, and adversarial review — over read-only snapshots across **4 pinned single-file defects in 3 independent repositories** (`pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`). Across all 4 targets (**12 completed role calls**), the orchestrator applied typed allowlisted edits, adversarial review returned `ACCEPT`, and every candidate passed targeted and full-suite Docker tests (`297/297`, `767/767`, `753/753`, `17/17` = **1,834 tests passing**; targeted runs at `--pids-limit 64`, suite full-suite runs at `128` for `more-itertools`'s 100-thread test). All 4 stopped at `AWAIT_APPROVAL` with `approved=false` and zero source changes. The role calls share one model (not independent-model validation), and the local model process was not OS-sandboxed. Failed Gemini helium/flash attempts (`results/agentic_repair_gemini_attempt1/`) and the initial 64-PID `more-itertools` attempt (`results/agentic_repair_suite_attempt1/`) are preserved and disclosed. The selectable `/agentic` page (buttons plus `?target=` deep links for all 4 cases, showing issue, diagnosis, review, patch, gate checks, tests, and three role calls), `/api/agentic-repair`, and `agentic_suite` verifier (**72 SHA-256 receipts**) recompute every digest and hash chain from preserved artifacts.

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
- **Reusable as a gate for coding agents:** the multi-file Patch Gate accepts standard agent diffs, applies them only in a disposable clone, runs allowlisted tests under Docker isolation, and stops at `AWAIT_APPROVAL` or `REJECT`. Root `action.yml` / `scripts/action_gate.py` wrap it for GitHub Actions without granting approval or merge. Their tests run in the hosted non-Docker CI job; the wrapper itself is not invoked as an action in hosted CI.

## 5. Current verification and run instructions

- **Tests (current `main`):** **214 tests** = **191 non-Docker** (including 3 portable Playwright/Chromium browser tests) + **23 Docker** on product/V2 commit `de42dfb` (plus final docs commit). Local split runs passed: 191 passed in 85.08 s; 23 passed in 558.03 s. The 3 browser tests cover desktop/mobile rendering of all judge routes (no console/page errors, failed requests, horizontal overflow, or `[object ...]` coercion bugs), all four `/agentic` target switches, and playground/trace interactions under the portal CSP. Previous public commit `5bee2e8` collected **200 tests** (177 + 23). Hosted CI splits the current suite into 188 non-Docker + 3 browser + 23 Docker jobs; all passed in run `52738713799`.
- **Judge image:** final `firebreak-judge:m15` rebuilt as `sha256:103841367a3225dd044fa2263eb1c692ccd0ac6841a669a2839cb70b216fa020` (210,094,585 bytes); smoke-tested read-only/non-root (`uid=65534:65534`, `ro=true`, `cap-drop=ALL`, `no-new-privileges`) under Host allowlisting and a non-default `PORT=18080`: all 10 page URLs returned `200`, `/api/judge` returned 11 claims and the 4/4 `VERIFIED` agentic suite, `/api/agentic-repair` returned suite `VERIFIED` (4 targets, 12 calls, `approved=false`, `source_repo_changed=false`), `/api/traces` returned 27 traces / 48 calls / 27 valid chains, `/api/verify?claim=agentic_suite` returned `VERIFIED` (72 receipts), `/api/verify?claim=agentic_self_approval` returned `CONTRADICTED`, `POST` routes returned `405`, no host-local path leaks, and the container health check reported `healthy`.
- **Walkthrough:** `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4` (151.72 s, 1440×900, AAC, 34 embedded English subtitles) is a genuine Playwright/Chromium capture with synthetic narration, recorded from the running local portal including Council and routed traces and the selectable `/agentic` four-target suite. The earlier 120.16 s fallback is preserved for provenance and predates `/agentic`; metadata is in `submission/FIREBREAK_VIDEO_*.md`.

```bash
# Local read-only judge portal (http://127.0.0.1:7860/playground and /traces)
.venv/bin/python -m firebreak.judge

# Docker (read-only, non-root)
docker build -t firebreak-judge:m15 .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges:true -p 7860:7860 firebreak-judge:m15

# Verification
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"   # 191 passed
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker          # 23 passed
sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt
```

## 6. Honest limitations

- Not production-ready: local single-user engine; the judge portal is a read-only evidence viewer, not a live remediation console. No live Render deployment exists yet; canonical GitHub Pages is disabled, though the static mirror is publicly usable through htmlpreview.
- No independent external audit, live GitHub merge, upstream acceptance, or human approval of the Mission 15 patches. The V2 walkthrough is published in the repo but not yet uploaded to YouTube (user action).
- The model ran locally; the 45-incident benchmark uses a small 3B model and a synthetic two-service environment. The Council shares that one model across three prompts and has only one-seed, five-scenario evidence; it is not heterogeneous multi-model orchestration. Routed evidence is also one seed; schema-drift recovery was slower under routing (159.4 s vs 120.7 s). Hosted CI runs tests and static export on `de42dfb`; the GitHub Action wrapper is tested in hosted CI but not invoked as an action there. No live Render judge runtime exists at the time of writing; canonical Pages enablement and YouTube upload are pending user actions.
- Public source repository and repo-hosted V2 walkthrough: https://github.com/23092-ctrl/firebreak (`main` at product/V2 commit `de42dfb` plus docs commit). Local and read-only Docker runs are verified; the static judge mirror is publicly usable via https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html. A Render live runtime and canonical GitHub Pages URL remain pending user actions. A temporary localhost.run tunnel expired and is not a submission URL. Render and Pages instructions are in `deployment/RENDER_FINAL_DEPLOYMENT_GUIDE.md`.
