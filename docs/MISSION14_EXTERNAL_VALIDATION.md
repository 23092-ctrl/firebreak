# Mission 14 — External Validation Package

**Date:** 2026-12-27  
**Status:** **SELF-TESTED ONLY — NO INDEPENDENT EXTERNAL TESTER HAS EXECUTED THIS PACKAGE.**

Use this checklist when handing Firebreak to an independent reviewer or judge.

---

## 1. Quick Read-Only Verification (No Docker Build, No Model, No Network)

```bash
.venv/bin/python -m pytest -q tests/test_judge.py
.venv/bin/python -m compileall -q firebreak tests
git diff --check HEAD
sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt
```

Expected:
- `tests/test_judge.py`: `14 passed`.
- `compileall`: exit `0`.
- `git diff --check HEAD`: exit `0`, empty output.
- `sha256sum -c`: all entries `OK`.

---

## 2. Containerized Judge Portal Verification (Read-Only, Non-Root)

```bash
docker build -t firebreak-judge:m14 .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -p 127.0.0.1:7860:7860 firebreak-judge:m14
```

Verify manually or with `curl`:
1. `GET /healthz` → `{"ok": true, "mode": "read-only"}`.
2. Open `http://127.0.0.1:7860/workflow` → confirm 3 scenarios, 5 attempts, 7 screens, lifecycle states derived from JSON, zero approval buttons.
3. Call `GET /api/verify?claim=mission14_full_suite_closure` → `VERIFIED` (`62334` and `62317`, `deselected_opt_in_property_each: 427`, `approved_any: false`).
4. Call `GET /api/verify?claim=bigpickle_full_suite` → `CONTRADICTED` (historical honesty preserved).
5. Call `POST /api/workflow` → `405` with `Allow: GET, HEAD`.
6. Call `GET /api/verify?claim=../../etc/passwd` → `400`.
7. Confirm responses carry `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Permitted-Cross-Domain-Policies: none`, and `Cache-Control: no-store` on `/api/*`.

---

## 3. Reproducing Mission 14 Full-Suite Closure (Optional, ~6 minutes)

Requires a local clone of `https://github.com/pypa/packaging` at `/tmp/firebreak-m9-oss/packaging` containing the pinned parent/fix commits:

```bash
docker build -f docker/sandbox-pypa.Dockerfile -t firebreak-sandbox:pypa-full docker
.venv/bin/python scripts/mission14_evidence_closure.py
```

Verify:
- `results/mission14_evidence_closure/summary.json` reports `source_repo_unchanged: true`, `candidate_code_imported: true`, `wheel_name_newline`: `62334/62334`, `metadata_utf8_charset`: `62317/62317`, `approved: false`.
- `specifier_arbitrary_spaced` is NOT executed (blocked by `G3_patch_content`).

---

## 4. Reviewer Questions to Answer Honestly

1. Does any public API response leak host-local absolute paths (`/home/`, `/Users/`, `/root/`, `/tmp/`)?
2. Can any HTTP method, claim string, or Host header cause mutation, traversal, or an unhandled `500`?
3. Do all claims in `README.md`, `docs/JUDGE_GUIDE.md`, and `/workflow` match raw artifacts?
4. Are the 427 deselected opt-in `property` tests, single-repo scope, conservative `token` rejection, workspace shell-access note, and absent public deployment clearly disclosed?
5. Is `firebreak.server` clearly separated from `firebreak.judge`?
