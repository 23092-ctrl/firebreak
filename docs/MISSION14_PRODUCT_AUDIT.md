# Mission 14 — Product & Security Audit

**Date:** 2026-12-27  
**Baseline:** `HEAD adb64efe73c0bc6dd7818b3f1c0bf8b129af9ee9` plus preserved Mission 1–13 working tree (152 modified/untracked paths).  
**Scope:** End-to-end audit of Firebreak as a judge-facing product: evidence integrity, interactive workflow, public read-only portal (`firebreak.judge`), local privileged console boundary (`firebreak.server`), Patch Gate & Docker sandbox (`firebreak.patch_gate`, `firebreak.repo_guard`), container packaging (`Dockerfile`, `docker/sandbox.Dockerfile`), and documentation consistency.

---

## 1. Executive Verdict

Firebreak already has strong technical substance: fail-closed Docker sandboxing, hash-chained incident records, explicit approval/promotion binding (`approve_candidate`, `validate_approval`, `promote_approved_patch`), real `opencode/big-pickle` OSS repair trials (M12/M13), and a clean read-only judge portal (`firebreak.judge`).

However, **four gaps prevent it from feeling like a finished, judge-ready product**:

1. **Fragmented evidence UX instead of a coherent workflow.** Judges bounce between `/` (overview + verifier), `/ai-repair` (M12 narrative + M13 table), `/compare`, and `/repo-guard` without a unified step-by-step lifecycle view (`GENERATED → VALIDATED → AWAITING_APPROVAL / REJECTED → APPROVED → PROMOTED`) showing how a single scenario moves from bug to gated decision.
2. **Incomplete evidence closure on the full `pypa/packaging` suite.** `docker/sandbox.Dockerfile` installs only `pytest==9.2.0`, causing 20 modules to fail collection (`hypothesis`, `pretend`). We need a reproducible pinned sandbox image with the upstream test group to actually run the full suite (or isolate exact remaining blockers) against both `AWAIT_APPROVAL` patches without modifying historical artifacts.
3. **Verifier & sanitization hardening gaps.** Several public endpoints and verifier claims lack full cross-artifact integrity checks or consistent output sanitization.
4. **Stale submission metadata & missing deployment/walkthrough deliverables.** `docs/SUBMISSION_PACKAGE_MANIFEST.md` still reflects Mission 11 (130 tests, 4 web files). No walkthrough script, Playwright UI verification screenshots/video, or external validation guide for Mission 14 exists yet.

---

## 2. Severity-Ranked Findings

| ID | Severity | Area | Finding (file:line) | Impact | Mission 14 Action |
|---|---|---|---|---|---|
| F-01 | **High** | Verifier integrity | `firebreak/evidence.py:464-478` (`run8_outcomes`) does not verify `bench.jsonl` SHA-256 against `manifest.json:results_sha256`. | A tampered `bench.jsonl` with matching counts could still return `VERIFIED` for `run8_outcomes`. | Verify manifest digest inside `run8_outcomes` and include `manifest.json` in receipts. |
| F-02 | **High** | Verifier integrity | `firebreak/evidence.py:590-630` (`additional_targets`) does not verify `generated.patch` SHA-256, `generation.json` consistency, `manual_rewrite`, `source_repo_changed`, or `base_commit`. | Mission 13 claim checks rely solely on `attempt_result.json` instead of cross-checking patch bytes and generation metadata. | Cross-check `generated.patch`, `generation.json`, and `attempt_result.json` for both M13 targets; update `Dockerfile` to copy those artifacts into the container image. |
| F-03 | **High** | Verifier integrity | `firebreak/evidence.py:509-547` (`bigpickle_repair`) does not verify `source_repo_changed is False` or `manual_rewrite is False`. | Claim wording states repair remains held cleanly without proving source immutability and non-manual edit status in the predicate. | Add `source_repo_changed is False`, `manual_rewrite is False`, and `gate_decision == candidate.decision` assertions. |
| F-04 | **High** | Sanitization consistency | `firebreak/evidence.py:195-413, 459-641` — `ai_repair_summary()`, `ai_target_trials_summary()`, and `verify_claim()` do not pass outputs through `sanitize_public()`. | Only `/api/compare`, `/api/repo-guard`, and `/api/repo-guard-llm` ran `sanitize_public()`. Future artifact strings containing local paths could leak on other endpoints. | Wrap **all** public API loaders and `verify_claim()` return payloads in `sanitize_public()`. |
| F-05 | **High** | Evidence closure | `docker/sandbox.Dockerfile:1-4` installs only `pytest==9.2.0`; `pypa/packaging` test group requires `hypothesis`, `pretend`, `pip`, `tomli_w`, `coverage`. | 20 full-suite modules fail collection in M12/M13. Judges cannot tell if patches pass the full upstream suite. | Create `docker/sandbox-pypa.Dockerfile` with pinned deps (leaving historical `sandbox.Dockerfile` untouched), run full suites for both `AWAIT_APPROVAL` patches in isolated containers, preserve raw logs in `results/mission14_evidence_closure/`. |
| F-06 | **Medium** | Product UX | No unified 7-screen workflow connecting Problem → Target & Provenance → Candidate Diff → Isolated Sandbox → Policy Gate (G1–G8) → Evidence & Verifier → Approval & Promotion Boundary. | Judges see disconnected evidence dumps rather than Firebreak's product loop. | Add `GET /api/workflow` and `web/workflow.html` (`/workflow`) with scenario selector across all 3 pinned targets (4 attempts), backend-derived lifecycle states, G1–G8 matrix, diff viewer, inline verifier trigger, and explicit read-only approval boundary. |
| F-07 | **Medium** | Public portal hardening | `firebreak/judge.py:27-53` lacks optional `Host` allowlist validation, per-client rate limiting, query-length guard on `/api/verify`, and strict `X-Permitted-Cross-Domain-Policies` / error sanitization. | Exposed public container behind a misconfigured proxy could accept arbitrary `Host` headers or unbounded burst polling of `/api/verify` (which recomputes SHA-256 on disk). | Add configurable `FIREBREAK_JUDGE_ALLOWED_HOSTS` (opt-in/wildcard-safe for PaaS), lightweight bounded in-memory sliding-window rate limiter on `/api/` (`FIREBREAK_JUDGE_RATE_LIMIT`, default 120 req/min/IP), strict claim-ID syntax/length check (`<= 64` chars, `[a-z0-9_]+`) before lookup, and explicit `400`/`429` JSON responses. |
| F-08 | **Medium** | Container packaging | `Dockerfile:19-24` omits `generated.patch` and `generation.json` for Mission 13 targets. | Containerized verifier cannot check Mission 13 patch digests against disk bytes. | Copy M13 `generated.patch` and `generation.json` (plus `mission14_evidence_closure/` summary and `web/workflow.html`) into `Dockerfile` with distinct per-attempt target paths. |
| F-09 | **Medium** | Claim accuracy / Stale manifest | `docs/SUBMISSION_PACKAGE_MANIFEST.md` dated 2026-12-26 still lists 130 tests, 4 web files, and omits M12/M13/judge portal. | Judges auditing the manifest find contradictions with `README.md` (146 tests) and `docs/JUDGE_GUIDE.md`. | Regenerate manifest and `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` at Phase I after all edits. |
| F-10 | **Low** | Conservative gate policy | `firebreak/policy.py` regex `(?i)auth\|password\|secret\|token` rejects `specifier_arbitrary_spaced` attempt 2 on Python identifier `token`. | Disclosed false positive blocks validation of PR #1531 repair. | **Preserve policy unchanged** (Mission 14 non-negotiable: do not weaken security controls to make a target pass). Document clearly as an intentional conservative boundary in the workflow UI and audit. |
| F-11 | **Low** | Deployment & media | No public hosting URL exists (no credentials/domain authorized); no walkthrough video file exists yet. | External judges cannot open a hosted URL directly. | Produce complete deployment specs/report (no fabricated URLs) and record a real headless Chromium + FFmpeg walkthrough video of the local judge portal (`submission/MISSION14_WALKTHROUGH.webm` / `.mp4`) alongside `submission/MISSION14_WALKTHROUGH_SCRIPT.md`. |

---

## 3. Verified Baseline Integrity (Phase A Spot-Check)

Computed SHA-256 of preserved patch files on disk and compared against `attempt_result.json`, `generation.json`, and `candidate.patch_hash`:

| Target / Attempt | Patch SHA-256 (disk == result == gen) | Decision / State | `manual_rewrite` | `approved` | `source_repo_changed` | Base commit |
|---|---|---|---|---|---|---|
| M12 `wheel_name_newline` / attempt-2 | `61b55c89f55cd273f6ac53164530092e09a5ad38b9d0a74ee292cdfbf72d0ab4` (match) | `AWAIT_APPROVAL` / `AWAITING_APPROVAL` | `False` | `False` | `False` | `1da77fe948aac767a15c84aafe47a48fc78d81bf` |
| M13 `metadata_utf8_charset` / attempt-1 | `f6f1889766384a92449c226e3a2a5ba7b05320213bce4fd676a7257b7e09ec00` (match) | `AWAIT_APPROVAL` / `AWAITING_APPROVAL` | `False` | `False` | `False` | `56f60d6dc11aea4cec366a43d66350b74e62d930` |
| M13 `specifier_arbitrary_spaced` / attempt-2 | `e7a94934543fa785d420c42addade67d9536799a8d5564870946a1e673627083` (match) | `REJECT` / `ESCALATED` | `False` | `False` | `False` | `323cd38d7ee6beb41b1478982b630c3b85517c82` |

All three parent commits (`9c6f09ba...`, `58c6cd70...`, `a00861f4...`) are verified present in `/tmp/firebreak-m9-oss/packaging`.

Test collection verified: **146 tests collected** (`131` unmarked + `15` Docker-marked).

---

## 4. Boundaries Explicitly Preserved

- Historical Mission 1–13 artifacts under `results/` remain untouched.
- `firebreak/patch_gate.py` G1–G8 policy rules and explicit human approval checks remain unchanged and fail-closed.
- `firebreak/server.py` (privileged local console) remains separate from `firebreak.judge` (read-only public portal).
- No candidate patch is auto-approved or promoted. No synthetic reviewer identity is introduced.
- No git commit or push is performed under Mission 14.
