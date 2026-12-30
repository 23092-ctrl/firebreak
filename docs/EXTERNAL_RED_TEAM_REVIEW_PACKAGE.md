# External red-team review package

- **Date prepared:** 2026-12-25
- **Project:** Firebreak local incident-remediation prototype
- **Repository:** `/home/cheikh/projects/firebreak`
- **Source state:** Git `HEAD` `adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` plus the intentionally uncommitted working tree.
- **Review status:** **Prepared, not performed.** No external reviewer has been engaged, no independent audit has occurred, and no external system was tested. Internal results are in `docs/RED_TEAM_RESULTS.md`.
- **Intended reviewer:** an independent security/ML-safety engineer or review tool with no authorship role in the current working tree.

## 1. Why this package exists

The competition evidence includes security-sensitive claims that should not be self-certified: local HTTP control planes, model-generated patches, temporary-clone pytest execution, operator approval, and hash-chained audit logs. This package gives an independent reviewer the minimum context and reproducible commands needed to check those claims without exposing the project or third parties.

The requested review is **authorized local review only** on the operator's own machine. Do not expose the console, contact third-party systems, run denial-of-service tests, or build weaponized exploit chains.

## 2. Review targets and scope

### In scope

1. `firebreak/repo_guard.py` and `docker/sandbox.Dockerfile`: local Git/pytest candidate boundary, default Docker sandbox flags and result transport, symlink/path handling, allowlisted tests, environment sanitization, process timeout, gate/proof binding, hash-chained incidents.
2. `firebreak/repo_llm.py`: direct Ollama `/api/chat` call, strict parser, response length/redaction, no-fallback failure records, model metadata and artifact provenance.
3. `firebreak/server.py` and `firebreak/runtime.py`: loopback-only console API, Host/Origin/Sec-Fetch-Site middleware, approval concurrency, hardened workload containers, chaos/reset/worker lifecycle, injection/autopilot synchronization.
4. `firebreak/store.py`: hash-chain verification and concurrent SQLite access.
5. `firebreak/open_agent.py` / `firebreak/engine.py` / `firebreak/analyze.py`: fallback attribution and model-output boundary.
6. Judge pages `web/index.html`, `web/compare.html`, `web/repo.html` and `web/app.js`: no external requests, clear evidence labels, error states.
7. Evidence artifacts and claims in `docs/DEMO_EVIDENCE_MAP.md`, `docs/COMPETITION_READINESS_REPORT.md`, `docs/AI_GENERATED_REPOSITORY_REMEDIATION.md`, and `docs/RED_TEAM_THREAT_MODEL.md`.

### Explicitly out of scope

- Public deployment, authentication, authorization, TLS, CSRF tokens, rate limiting, or multi-user isolation (public deployment is blocked).
- Running untrusted third-party repositories through `repo_guard`. The default Docker sandbox has `--network none`, read-only root, unprivileged user, dropped capabilities, and resource limits, but the Docker daemon is trusted and untrusted-repository use remains unsupported.
- Kernel/container escape, host compromise, dependency supply-chain exploitation, or network-scale denial of service.
- Third-party products, vendor sites, or any system not owned by the operator.
- Producing weaponized exploits; report reproducible primitives only.

## 3. Local safety boundary

Reviewer must keep all services loopback-only:

| Service | Address |
|---|---|
| Console API/UI | `127.0.0.1:8080` |
| Demo production checkout | `127.0.0.1:18800` |
| Ollama | `127.0.0.1:11434` |

Do not set `FIREBREAK_HOST=0.0.0.0`, tunnel/proxy the console, or expose it to a network. Do not send secrets or external data to the local model. Always clean up demo containers/networks after Docker tests. The model is under the Qwen Research License (non-commercial).

## 4. Evidence package

| Path | Purpose |
|---|---|
| `firebreak/` | Application source and tests |
| `tests/test_red_team.py` | Internal adversarial regressions (12 tests) |
| `tests/test_repo_guard.py`, `tests/test_repo_llm.py`, `tests/test_approval.py`, `tests/test_store.py`, `tests/test_attribution.py` | Supporting security and reliability tests |
| `results/repo_guard/latest.json` | Scripted repository-guard artifact (labelled not model output) |
| `results/repo_guard_llm/latest.json` | Final model-generated repository artifact, run `repo-guard-llm-20261225-192157-0c5409.json` (Docker sandbox enforced) |
| `results/repo_guard_llm/repo-guard-llm-20261225-103327-3eadf4.json` | Preserved pre-parser-hardening model run |
| `results/final_competitive_rehearsal/rehearsal.json` | Clean fresh 7-incident default-Ollama rehearsal |
| `results/final_competitive_rehearsal_attempt1_cleanup_error/` | Preserved first rehearsal attempt with cleanup-driver error |
| `results/final_agent_rehearsal/` | Earlier preserved rehearsal evidence |
| `results/browser_validation/result_final.json` and refreshed screenshots | Fresh local browser validation of `/`, `/compare`, `/repo-guard`, sandbox disclosure, mobile width; favicon 404 only |
| `results/run5/` | Current-tree 45-incident benchmark, 30-DB chain audit, container inspection, code diff and provenance caveat |
| `docs/RED_TEAM_THREAT_MODEL.md` | Threat model and trust boundaries |
| `docs/RED_TEAM_RESULTS.md` | Internal findings/fixes and residual gaps |
| `docs/SUBMISSION_PACKAGE_MANIFEST.md` | Submission file inventory, artifact checksums, final commands and verification results |

## 5. Suggested review tasks

1. **Source and diff review.** Inspect `git diff` plus untracked source/tests/docs; verify no hidden model fallback, no self-approval path, no source-repository writes, and evidence labels match code.
2. **Repository-guard boundary.** Attempt path traversal, absolute paths, symlinked source/test targets, duplicate/option-like test IDs, forbidden constructs, stale/mismatched proof, and test child-process timeout. Inspect Docker sandbox flags/result transport, attempt to observe host files/network from candidate code, and confirm no source change and chain integrity.
3. **Model-output boundary.** Attempt extra/missing JSON keys, malformed edits, test-file edits, huge responses, secret-looking values, unavailable JSON anchors, and model endpoint failure. Confirm failures are recorded without fallback; confirm test-file candidate never executes.
4. **Approval and concurrency.** Send concurrent approve/reject and wrong-incident requests; confirm one winner and conflicts. Test unlisted `Host` and cross-site mutation rejection; confirm no authentication or public-exposure claim is made for the loopback console.
5. **Audit integrity.** Alter, delete, reorder, substitute, and truncate incident events; verify detection. Note that whole-file replacement is a known limitation without an external anchor.
6. **Honesty and overclaim review.** Check that historical Run 4, scripted vs model-generated runs, archived vs live comparison candidates, stand-in approvals, and local-only limits are accurately labelled.
7. **UI/boundary check.** Open local pages with browser devtools or Playwright; confirm no external requests and readable error/mobile states.

## 6. Commands

Run from the repository root with the project virtualenv:

```bash
# No live model required
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_red_team.py
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_repo_llm.py
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_repo_guard.py tests/test_approval.py tests/test_store.py tests/test_attribution.py

# Safe static checks
.venv/bin/python -m compileall -q firebreak tests
git diff --check

# Live local model experiment (trusted local fixture only; overwrites latest)
.venv/bin/python -m firebreak.repo_llm --attempts 5

# Local console (loopback only; stop after review)
FIREBREAK_AGENT=llm .venv/bin/python -m firebreak.server
```

Do not run the full Docker integration suite unless Docker is available and the labeled Firebreak containers/networks may be created and cleaned up. Do not edit historical evidence under `results/run1`–`results/run4`.

## 7. What to report

For each finding, include:

- severity and concrete impact within the stated local boundary;
- exact file/function/line or artifact path;
- minimal reproduction command/input and observed vs expected result;
- whether it affects only the local demo or would remain if deployed;
- suggested fix or regression test, if known;
- any claim in the docs that becomes inaccurate.

Also report checks that produced **no finding** so the scope of review is clear.

## 8. Review record

| Field | Value |
|---|---|
| Reviewer / organization | Not engaged |
| Review date | Not performed |
| Source state reviewed | `HEAD adb64ef` + current working tree, if reviewed later |
| Findings summary | Pending external review |
| Follow-up owner | Operator |

Internal self-review and local adversarial tests are documented in `docs/RED_TEAM_RESULTS.md`; they must not be relabeled as independent external review.
