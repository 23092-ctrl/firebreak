# Firebreak — Final Reproduction Guide

**Date:** 2026-12-31

**Public `main` commit:** `64c6c1ac9dc2e0fe62aefccf82561ace793ac94b` (prior four-target / 214-test state)

**Workspace:** `/home/cheikh/projects/firebreak`

**Goal:** reproduce the read-only judge, claims, tests, container smoke, and packaged evidence without calling a model.

> The public `main` (`64c6c1a`) reproduces the prior 214-test/four-target workspace and V2 video. The current **uncommitted** working tree adds two agentic targets, the live bounded run with quota resilience and archived history, the parametrized-node-ID fix, an `action.yml` CI fixture, a portable Gate Certificate, and 27 tests, for **241 tests** and a six-target agentic suite. Commit/push first if reproducing the six-target/live state from a fresh clone; replace the commit hash below with `git rev-parse HEAD` after committing.

## 1. Pinned prerequisites

- Linux or macOS; Python 3.12+ for the project.
- Docker for the 23 Docker-marked tests and judge container.
- Optional browser verification: system Chromium or Playwright-bundled Chromium, plus Playwright Python (auto-detected; override with `FIREBREAK_CHROMIUM` / `FIREBREAK_PLAYWRIGHT_PYTHON`); the 3 `@pytest.mark.browser` tests skip automatically when unavailable. They require no model and no network beyond localhost.
- No model, Ollama, API key, or network access is needed to inspect preserved evidence or run the judge portal.
- Optional for rerunning the agentic workflow: OpenCode/`opencode/big-pickle`, a fresh output directory, and Docker.

## 2. Fresh checkout and environment

```bash
git clone https://github.com/23092-ctrl/firebreak.git
cd firebreak
git rev-parse HEAD   # latest public main; prior four-target commit is 64c6c1ac9dc2e0fe62aefccf82561ace793ac94b
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e . pytest httpx
sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt
```

Expected checksum result: every listed file reports `OK` and the command exits 0. Any later committed edit must refresh `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` before this check can pass.

## 3. Read-only judge portal

```bash
.venv/bin/python -m firebreak.judge
# In another shell:
curl -sf http://127.0.0.1:7860/healthz
curl -sf 'http://127.0.0.1:7860/api/verify?claim=agentic_suite' | python3 -m json.tool | head -40
```

Expected key results:

- `/healthz` → `{"ok":true,"mode":"read-only"}`
- `/api/judge` → 11 allowlisted claims
- `/api/verify?claim=agentic_repair` → `VERIFIED`
- `/api/verify?claim=agentic_suite` → `VERIFIED`, 112 receipts
- `/api/verify?claim=agentic_self_approval` → `CONTRADICTED`
- `/api/verify?claim=mission15_multi_repo` → `VERIFIED`, 17 receipts
- `/api/traces` → 27 traces, 48 recorded model calls, 27 verified chains
- `/api/agentic-repair` → 6/6 suite targets verified across 4 repositories, 20 recorded calls, 0 approvals, 0 source changes
- `POST /api/judge` and `POST /api/agentic-repair` → `405`, `Allow: GET, HEAD`

Pages to inspect: `/`, `/playground`, `/traces`, `/workflow`, `/mission15`, `/agentic`, `/ai-repair`, `/repo-guard`, `/compare`.

On `/agentic`, select each of the six targets. Each selection is rendered from that target's preserved artifacts and shows issue, per-role models, diagnosis, patch, adversarial review, gate checks, tests, accepted round, and all recorded read-only role calls (including rejected/retried calls when present).

## 4. Tests

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q -m "not docker"
PYTHONPATH=. .venv/bin/python -m pytest -q -m docker
PYTHONPATH=. .venv/bin/python -m pytest -q
```

Current workspace collection is **241 tests** (**218 non-Docker, including 3 browser, 19 live-mode, and 3 gate-certificate tests, + 23 Docker**). Public `main` (`64c6c1a`) remains at 214 tests (191 + 23). The current work adds 27 non-Docker tests (multi-model workflow, live bounded run, quota resilience/provenance/archive, static secrecy, `action.yml` fixture, parametrized-node-ID allowlist, and Gate Certificate verification/tamper rejection). The Docker job builds `firebreak-sandbox:pytest-9.2.0`; live Docker mode uses the separately pinned `firebreak-sandbox:m15-multi` image (`docker/sandbox-m15.Dockerfile`):

```bash
docker pull python:3.14-slim
docker build -t firebreak-sandbox:pytest-9.2.0 -f docker/sandbox.Dockerfile docker
docker build -t firebreak-sandbox:m15-multi -f docker/sandbox-m15.Dockerfile docker
```

Focused verification for the evidence selector, static mirror, and real browser interaction:

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_judge.py tests/test_static_judge.py tests/test_browser_judge.py
```

## 5. Judge container (read-only, non-root)

```bash
docker build -t firebreak-judge:m15 .
docker run --rm --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -p 7860:7860 firebreak-judge:m15
```

In another shell, run the same `/healthz`, claim, page, and `POST` checks from section 3. The container image digest and smoke results for the final workspace are recorded in `docs/FINAL_RELEASE_VERIFICATION.md`; rebuilds can produce a different digest because `python:3.14-slim` is tag-pinned, not digest-pinned.

## 6. Static judge mirror export

```bash
.venv/bin/python scripts/export_static_judge.py --out site
.venv/bin/python -m http.server 8000 --directory site
```

Expected export counts: **9 pages, 12 API JSON files, 11 verify JSON files, 27 trace JSON files**. The mirror recomputes values at export time; it is not per-request live recomputation.

## 7. Real OSS and agentic evidence

No model rerun is required to verify the preserved artifacts:

```bash
curl -sf http://127.0.0.1:7860/api/mission15 | python3 -m json.tool | head -60
curl -sf http://127.0.0.1:7860/api/agentic-repair | python3 -m json.tool | head -80
```

Expected:

- **Agentic suite:** 6 pinned defects across `pallets/itsdangerous`, `more-itertools/more-itertools`, `hukkin/tomli`, and `pallets/markupsafe`; 20 recorded role calls (four 3-call shared-model targets, one 3-call per-role-model target, and one 5-call per-role-model target with two rejected/retried attempts); targeted/full-suite counts `7/7`→`297`, `6/6`→`767`, `10/10`→`753`, `5/5`→`17`, `5/5`→`36`, `3/3`→`16`; 1,886 total full-suite tests passing; every gate `AWAIT_APPROVAL`; `approved=false`; `source_repo_changed=false`. `markupsafe` full-suite count deselects 17 speedup-parametrized variants because the sandbox has no C compiler; pure-Python implementation passed 36/36.
- **Mission 15:** 4 patches, 4 `AWAIT_APPROVAL`, 0 approvals, 0 source changes, clean-room replay `all_ok=true`.

Optional controlled rerun (requires OpenCode and Docker; write to a new directory so preserved evidence is not overwritten):

```bash
.venv/bin/python scripts/agentic_repair.py \
  --target itsdangerous_year_overflow \
  --model opencode/big-pickle \
  --timeout 300 --quota 8 \
  --out-root /tmp/firebreak-agentic-repro
```

A model rerun is stochastic and may not reproduce the same patch or call count.

## 8. Static checks

```bash
PYTHONPATH=. .venv/bin/python -m compileall -q firebreak tests scripts
git diff --check
```

For all inline browser scripts:

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import subprocess
for path in sorted(Path("web").glob("*.html")):
    text = path.read_text()
    if "<script>" not in text:
        continue
    js = text.split("<script>", 1)[1].split("</script>", 1)[0]
    out = Path("/tmp") / (path.stem + "_check.js")
    out.write_text(js)
    subprocess.run(["node", "--check", str(out)], check=True)
    print("ok", path)
PY
```

## 9. Expected failures and limits

- Missing Docker: Docker-marked tests are expected to be skipped only if selected explicitly; `-m "not docker"` should still pass.
- `agentic_self_approval` is intentionally `CONTRADICTED`; it disproves self-approval.
- Public `main` at `64c6c1a` includes the selector, hardening, browser tests, and V2 walkthrough. Render builds from `main`; ensure it builds the latest commit with the six-target/live tree. Live mode is opt-in and needs a server-side key; Docker live test isolation needs a host Docker daemon and the `firebreak-sandbox:m15-multi` image.
- No model rerun, human approval, upstream merge, third-party audit, or production deployment is implied by this guide.
