# Final release verification

**Verification date:** 2026-12-30 (UTC)

**Workspace:** `/home/cheikh/projects/firebreak`

**Product/V2 commit:** `de42dfb002c2dbd7fef43119fdfd7bec190dd9b5` on `main` (pushed to https://github.com/23092-ctrl/firebreak) plus the final docs/checksum commit

**Environment:** Python 3.12.16 in `.venv`; system Python 3.14.10 with Playwright; Docker 29.10.1; Node v26.14.0; Chromium 158.0.8127.107; Linux.

## Verification matrix

| Check | Command | Result |
|---|---|---|
| Test collection | `.venv/bin/python -m pytest tests --collect-only -q` | **214 tests collected**: 191 non-Docker (including 3 browser) + 23 Docker |
| Non-Docker tests (local) | `.venv/bin/python -m pytest -q -m "not docker"` | **191 passed, 23 deselected in 85.08 s** |
| Docker-marked tests (local) | `.venv/bin/python -m pytest -q -m docker` | **23 passed, 191 deselected in 558.03 s** |
| Focused judge/static/browser tests (final) | `.venv/bin/python -m pytest -q tests/test_judge.py tests/test_static_judge.py tests/test_browser_judge.py` | **22 passed in 37.97 s** (16 judge + 3 static + 3 browser) |
| Portable browser tests | `.venv/bin/python -m pytest -q tests/test_browser_judge.py` | **3 passed in 27.60 s** (auto-discovers system Chromium or bundled Playwright Chromium) |
| Static export | `.venv/bin/python scripts/export_static_judge.py --out /tmp/firebreak-static-site` | Exit 0; **9 pages**, **12 API JSON**, **11 verify JSON**, **27 trace JSON**, plus `build-info.json`; **61 files total** |
| Static site privacy scan | `grep -RIn -E '/home/\|/Users/\|C:\\\\Users' /tmp/firebreak-static-site` | No host-local path matches |
| Static site token scan | token-pattern grep for common GitHub/OpenAI token prefixes | No token-pattern matches |
| Python compile | `.venv/bin/python -m compileall -q firebreak tests scripts` | Passed |
| Whitespace check | `git diff --check` | Passed (no output) at the final docs commit |
| Inline JS syntax | extract each `<script>` from `web/*.html` and `node --check` | **9/9 inline scripts passed**; `web/index.html` has no inline script |
| Container build | `docker build -t firebreak-judge:m15 .` | Built successfully; image ID `sha256:103841367a3225dd044fa2263eb1c692ccd0ac6841a669a2839cb70b216fa020`, size **210,094,585 bytes** |
| Container smoke | `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh http://127.0.0.1:18080` against read-only container with `PORT=18080`, `FIREBREAK_JUDGE_ALLOWED_HOSTS=127.0.0.1:18080` | **PASS** |
| Container inspect | `docker inspect firebreak-judge-final` | `user=65534:65534`, `read_only=true`, `cap_drop=[ALL]`, `security-opt=no-new-privileges:true`, `health=healthy` |
| Pushed CI: `Publish static judge mirror` | GitHub Actions run `52738713945` on `de42dfb` | **success**; refreshed `gh-pages` (commit `a9118c40`, 61 files) |
| Pushed CI: `Firebreak checks` — browser-tests | GitHub Actions run `52738713799` on `de42dfb` | **success** |
| Pushed CI: `Firebreak checks` — non-docker-tests | GitHub Actions run `52738713799` on `de42dfb` | **success** |
| Pushed CI: `Firebreak checks` — docker-tests | GitHub Actions run `52738713799` on `de42dfb` | **success** (all three jobs and the static mirror publish passed) |
| Public static mirror via htmlpreview | Playwright against `https://htmlpreview.github.io/?https://raw.githubusercontent.com/23092-ctrl/firebreak/gh-pages/index.html` + all 9 pages | **All 9 pages rendered**; `/agentic` showed 4 `.case-btn` controls and selected `tomli_key_recursion`; `/playground` rendered 15 buttons; no page/console errors from Firebreak pages |
| V2 walkthrough | `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4` | **151.72 s**, H.264 1440×900 25 fps, AAC mono 24 kHz + embedded `mov_text` English subtitles (**34 cues**), 20,740,755 bytes; real Playwright/Chromium capture with synthetic narration; OCR/frame checks show the four-target `/agentic` page and `/mission15` |
| V2 checksums | `sha256sum submission/FIREBREAK_FINAL_WALKTHROUGH_V2*` | mp4 `1473958e57ddeabb10808c3148ea3594ba760434410aa375581fbc1b715d445f`; srt `2ec95ec470b1b7fcd318c934846f1f44b5e08abc08fb0873efe14f2375e65e0c`; poster `f32eb8013e1ed9a09e6a417171a36ce40a7f79258ea33ae972e34fae5098ae22` |
| Checksums | `sha256sum -c docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` | **All 1,171 entries OK** (exit 0), including the V2 mp4/srt/poster; verified locally and in a fresh clone of `main` |

Notes:
- Local 214-test verification was done in the two split runs above, not in one combined `pytest -q` invocation. Together they cover all 214 collected tests with no skips locally.
- Hosted CI splits the same 214 tests into 188 non-Docker, 3 browser (Playwright + Chromium installed on the runner), and 23 Docker tests. Browser tests also skip automatically on machines lacking Chromium/Playwright.
- The earlier public commit `5bee2e8` had 200 tests (177 + 23) and green CI; `de42dfb` adds 14 tests (11 unit/integration + 3 browser) and the browser CI job.

## Container smoke details

The final container was launched with:

```bash
docker run -d --name firebreak-judge-final \
  --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL --security-opt no-new-privileges:true \
  -e PORT=18080 -e FIREBREAK_JUDGE_ALLOWED_HOSTS=127.0.0.1:18080 \
  -p 127.0.0.1:18080:18080 firebreak-judge:m15
```

The smoke script confirmed:

- `/healthz` → `{"ok":true,"mode":"read-only"}`;
- all 10 page URLs returned `200` with expected markers: `/`, `/judge`, `/workflow`, `/mission15`, `/agentic`, `/playground`, `/ai-repair`, `/compare`, `/repo-guard`, `/traces`;
- `/agentic` contains the selectable case renderer; `/api/agentic-repair` reports 4/4 verified targets across 3 repositories, 12 role calls, 4 `AWAIT_APPROVAL`, 0 approved, 0 source repositories changed, with per-case diagnosis, review, patch text, 8+ gate checks, and 3 role calls;
- `/api/judge` lists all 11 allowlisted claims;
- `/api/verify?claim=agentic_repair` → `VERIFIED` (19 receipts); `agentic_suite` → `VERIFIED` (72 receipts); `agentic_self_approval` → `CONTRADICTED`; `mission15_multi_repo` → `VERIFIED` (17 receipts); `run8_outcomes` → `VERIFIED` (2 receipts);
- `/api/traces` → 27 traces, 48 model calls, 27/27 valid chains;
- `/api/mission15` → 0 approvals, 0 source changes;
- `POST /api/judge`, `POST /api/agentic-repair`, and `POST /api/verify?claim=agentic_suite` → `405`;
- no `/home/`, `/Users/`, or `C:\Users` paths in API JSON;
- the Docker health check, using `PORT` dynamically, reported `healthy`, and the smoke script printed `PASS: deployed Firebreak judge smoke test`.

## Browser test repair during verification

The new browser tests originally failed under the portal's CSP because Playwright's `wait_for_function` relies on eval, which the CSP intentionally blocks (`script-src 'self' 'unsafe-inline'` without `unsafe-eval`). The tests were later made portable (system or Playwright-bundled Chromium) and extended to catch `[object HTMLSpanElement]` text-coercion bugs in `/agentic` table tags; the actual nested-`el()` bug was fixed in `web/agentic.html`. The portal CSP was **not** weakened. All 3 browser tests pass locally and in hosted CI.

## Claim and disclosure verification

- Agentic suite figures verified from preserved artifacts: **itsdangerous 297/297**, **more-itertools replace 767/767**, **more-itertools falsy 753/753**, **tomli 17/17** = **1,834** full-suite tests; targeted counts 7/7, 6/6, 10/10, 5/5.
- All four gate decisions are `AWAIT_APPROVAL`; `approved=false`; `source_repo_changed=false`; read-only role workspaces unchanged.
- Claims: **8 VERIFIED / 3 CONTRADICTED** (`bigpickle_autonomous`, `bigpickle_full_suite`, `agentic_self_approval`).
- The genuine V2 walkthrough `submission/FIREBREAK_FINAL_WALKTHROUGH_V2.mp4` is 151.72 s and **does** show the `/agentic` four-target selector. The older 120.16 s fallback is preserved unchanged for provenance and does **not** show the selector.
- No live Render URL, no enabled canonical Pages URL, no YouTube upload, no human approval, no upstream merge, and no independent audit are claimed.

## Not verified / pending user

- Render deployment and post-deployment smoke against a public URL (needs the user's Render account).
- YouTube upload of the V2 walkthrough (needs the user's Google/YouTube account).
- Canonical GitHub Pages enablement; `https://23092-ctrl.github.io/firebreak/` remains 404 until repository settings change. The static mirror is publicly usable via htmlpreview over `gh-pages`.
- Final Devpost publication and team/eligibility confirmation.
- Independent external reproduction or security audit.
