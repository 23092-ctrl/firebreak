# External test guide

**Purpose:** let an independent person reproduce the checks on their own machine without relying on this repository's author or saved artifacts.

**Status:** this guide and `scripts/external_smoke.sh` are provided for external use. **No independent external tester has executed them yet.** Do not describe the external-validation step as completed until a tester records real results.

**Scope:** use only a disposable local checkout, a disposable local Ollama model, and (only if you have authorization) a disposable GitHub test repository. Do not point this at production systems or expose the console beyond loopback.

## 1. Preconditions

- Linux or macOS, Python 3.12, Docker Engine, Git.
- Optional model path: local Ollama with `qwen2.5:3b` (`ollama pull qwen2.5:3b`). The model is non-commercial licensed; use only for evaluation.
- A fresh copy of the `firebreak` repository at the supplied commit/path. Do not reuse `runtime/` or historical `results/`.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e . pytest httpx
docker pull python:3.14-slim
docker build -f docker/sandbox.Dockerfile -t firebreak-sandbox:pytest-9.2.0 .
```

If `uv` is unavailable, use the equivalent `python3.12 -m venv .venv` and `.venv/bin/pip install`.

## 2. Automated smoke and full checks

The helper script only runs local tests; it makes no network/GitHub writes.

```bash
scripts/external_smoke.sh smoke     # CLI surface + all non-Docker tests (~1-2 min)
scripts/external_smoke.sh full      # all tests, including Docker integration (~10-12 min)
```

Expected on a healthy current tree (pre-Mission-9 baseline: 115 tests; after Mission 10: **126 tests, including 5 Patch Gate tests**): both exit successfully; the full run includes the same-mock GitHub integration tests, Patch Gate tests, and Docker-isolated engine/console tests. For the Mission 9/10-specific checks after the script:

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_github_integration.py   # expected 9 passed
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_red_team.py             # expected 14 passed
PYTHONPATH=. .venv/bin/python scripts/mission9_adversarial.py                 # expected 12/12
```

If a check fails, preserve the exact failing test name and output rather than retrying silently or editing expectations.

## 3. Manual local console usability check

This starts the local **loopback-only** single-user demo (default no-auth mode). Mission 9 also supports `FIREBREAK_CONSOLE_TOKEN` bearer auth, API rate limiting, body cap, and a non-loopback bind guard; see `docs/MISSION9_EXTERNAL_VALIDATION_PACKAGE.md`. Do not expose even token mode publicly.

```bash
# Terminal A: local model
ollama serve
# another terminal, first time only
ollama pull qwen2.5:3b

# Terminal B
PYTHONPATH=. FIREBREAK_HOST=127.0.0.1 FIREBREAK_PORT=8080 FIREBREAK_PROD_PORT=18800 \
  FIREBREAK_AGENT=llm .venv/bin/python -m firebreak.server
```

1. Open `http://127.0.0.1:8080` in a browser on the same machine. Confirm it loads without external CDN requests.
2. Record the initial `GET /api/state`: healthy specs, `busy: false`, `pending: null`.
3. Trigger the bad-release fault, either from the page or:
   ```bash
   curl -sS -X POST http://127.0.0.1:8080/api/chaos/bad_deploy
   ```
   Wait for autopilot/response. Confirm the incident reaches `RESOLVED` and `/api/incidents/<id>` reports `verify.ok: true` and the expected state chain.
4. Trigger `POST /api/chaos/schema_drift`. If a code patch is proposed, the UI/API enters `AWAITING_APPROVAL` with a `pending` action. Inspect the action and text before choosing reject or approve. A rejected proposal must not change production. An approved proposal must pass shadow replay and resolve only after recovery confirmation.
5. Trigger `POST /api/chaos/malformed_dependency`. Expected: escalation with no production change. Trigger `POST /api/reset`; if a run is active, expect `409` rather than a torn-down running incident.
6. With a separate client, verify a disallowed Host is rejected:
   ```bash
   curl -sS -o /dev/null -w '%{http_code}\n' -H 'Host: not-allowed.example' http://127.0.0.1:8080/api/state
   ```
   Expected: `403`.
7. Stop the server with `Ctrl-C`. Do not expose port 8080 or 18800 via a tunnel or reverse proxy.
8. Optional token-mode check: restart with a temporary `FIREBREAK_CONSOLE_TOKEN`; confirm no token / wrong token returns `401`, correct bearer token works, oversized body returns `413`, and rapid requests return `429`. The shipped browser UI does not attach the token; this is an API check, not a complete browser auth design.

Repeat the console check with `FIREBREAK_AGENT=rules` only if you want a deterministic UI/provider check. Do not present the rules-only run as a live-model evaluation.

## 4. Restricted GitHub integration check (authorized disposable repository only)

Create a **new disposable test repository** you own and a **fine-grained token** restricted to that repository. Minimum permissions: Metadata read, Contents read/write, Pull requests read/write. Do not test on a repository you do not control.

```bash
export FIREBREAK_GITHUB_TOKEN='...'   # keep out of shell history/screenshots/logs
```

Put this candidate JSON in `/tmp/firebreak-candidate.json` for a disposable repo whose `pricing.py` contains the matching old text:

```json
{
  "source": "external-tester",
  "file": "pricing.py",
  "rationale": "Disposable validation demo",
  "edits": [
    {
      "old": "value = quantity * unit_price\n",
      "new": "value = quantity * unit_price - discount\n"
    }
  ]
}
```

```bash
.venv/bin/python -m firebreak.github_integration prepare \
  --repo OWNER/DISPOSABLE-REPO \
  --candidate /tmp/firebreak-candidate.json \
  --allowed pricing.py \
  --out-dir /tmp/firebreak-gh-test
```

Expected prepare behavior:

- Reads the exact base branch/head and verifies the blob SHA; makes **no write**.
- Rejects non-applicable edits, syntax errors, allowed-path violations, stale bases, and unsafe API URLs.
- If accepted, exits 0 with `status: AWAITING_APPROVAL`, a `proposal_hash`, `verification.tests_executed: false` (structural/compile checks only), and a local hash-chained audit.
- No token appears in stdout, files, or audit events.

Only if you explicitly approve the exact patch, run:

```bash
.venv/bin/python -m firebreak.github_integration publish \
  --proposal /tmp/firebreak-gh-test/proposal-*.json \
  --operator YOUR_NAME
```

The CLI displays the patch and requires typing `APPROVE <first-16-of-proposal-hash>`. On approval it creates one new `firebreak/...` branch, one commit, and one **draft** PR; it never merges, updates the base branch, or force-pushes. Verify the PR is a draft and inspect the branch/diff. If a publication error occurs after branch creation, verify any rollback report; an uncertain outcome requires manual review. Delete the disposable branch/PR/repository when finished.

**Mission 9 signed check-event path:** set a 16–256-character `FIREBREAK_GITHUB_WEBHOOK_SECRET` and run `-m firebreak.github_integration check-event --event check_run --delivery ... --signature 'sha256=...' --payload <exact-raw-body> --candidate ... --allowed ...`. It verifies HMAC-SHA256 over the exact body, rejects duplicate deliveries, binds to the exact head, and prepares without publishing. Fake-API tests cover 9 cases; no live webhook has been tested.

**This submission did not execute the live GitHub path:** no authorized token/repository was available. The mock-API tests in `tests/test_github_integration.py` are the only GitHub-integration evidence here. Report live testing separately.

## 5. What to record and return

Do not edit the benchmark definitions or expected outcomes. Return a short report with:

- date/time, OS/version, Python version, Docker version, model name/digest, commit hash and any local diff;
- exact commands and exit codes for the automated checks;
- whether each console action reached the displayed state and whether `/api/incidents/<id>` chain verification passed;
- whether a draft PR was created in the disposable repository (and its URL/number) or why it was not tested;
- any unexpected prompt/browser/CLI behavior, with screenshots/log excerpts only after removing tokens and private data.

## 6. Boundaries

- The default console is a single-user loopback demo; optional Mission 9 bearer auth/rate/body/bind controls are local hardening, not a production auth architecture. Do not deploy it publicly.
- Docker isolation is containment under a trusted Docker daemon, not a hardened multi-tenant sandbox.
- The local model is small and non-commercial; a successful run is not evidence of production reliability or model superiority.
- The GitHub integration runs structural/compile checks only and creates draft PRs; it is not a CI system or an auto-merge bot.
