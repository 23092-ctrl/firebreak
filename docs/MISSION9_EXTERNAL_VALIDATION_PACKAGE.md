# Firebreak — Mission 9 External Validation Package

**Date:** 2026-12-26
**Purpose:** allow an authorized third party to reproduce Firebreak's local behavior, run the Mission 9 adversarial harness, and evaluate the signed GitHub check-event path without access to the author's machine or credentials.
**Status:** package prepared; **no independent tester has run it yet**.
**Current self-run result:** 121/121 tests passed in 616.48 s; 12/12 adversarial scenario groups passed.
**Current source digest (bench-style):** `293bf14e69ef965e74093f96296853d6466ea61d7f9c8c09eb10d5fedd11c50f`

---

## 1. What is being validated

Firebreak is a narrow local remediation prototype. The external check is whether a fresh environment can:

1. install/use the project without hidden state;
2. run the full test suite and the 12-scenario adversarial harness;
3. start the local console and reproduce the Host/Origin, optional bearer-token, rate-limit, and body-cap checks;
4. exercise the signed GitHub check-event path against a fake GitHub API and, if authorized, a disposable repository;
5. verify that the repository's safety boundaries and evidence claims match `docs/MISSION9_FINAL_REPORT.md`.

This package is **not** an authorization to test third-party systems. Use only a local machine, your own lab, or a disposable repository you are authorized to modify.

---

## 2. Requirements

| Requirement | Notes |
|---|---|
| Linux environment | Tested on this host with Python 3.12.16 |
| Python 3.11+ | Virtual environment recommended |
| Docker daemon | Required for Docker-marked sandbox tests; daemon/host is trusted |
| Local image `firebreak-sandbox:pytest-9.2.0` | Repository guard sandbox tests may fail closed without it; build instructions are in the repository docs/Dockerfile |
| SQLite | Used for incident/audit storage and webhook replay protection |
| Optional Ollama + `qwen2.5:3b` | Needed only for model-driven manual runs, not for all unit tests |
| Network | Not required for fake-API tests; required only for a live authorized GitHub validation |
| Credentials | **Never commit credentials.** A live GitHub test needs an authorized token and disposable repo supplied by the tester |

The author's environment had no `FIREBREAK_GITHUB_TOKEN`, no `GITHUB_TOKEN`/`GH_TOKEN`, no `gh` CLI, and no `FIREBREAK_GITHUB_WEBHOOK_SECRET`. Live GitHub integration was therefore not tested by the author.

---

## 3. Threat model and safety boundaries

### In scope for local validation

- Untrusted model output or malformed structured candidates.
- Untrusted repository patch content and symlinks.
- Duplicate or tampered webhook payloads and signatures.
- Stale commit heads and unauthorized repository writes.
- Cross-origin, unlisted-Host, unauthenticated, oversized, or rapid API requests.
- Tampered/truncated/reordered audit chains and concurrent incident writes.
- Failure of the local model provider.

### Out of scope / not guaranteed

- Public internet exposure of the console.
- A determined host or kernel attacker; Docker daemon and host are trusted.
- Multi-tenant isolation, TLS termination, enterprise SSO, secrets management.
- Production-grade high availability or disaster recovery.
- Arbitrary multi-file repository remediation; current candidate handling is single-file and fixture-oriented.
- Live GitHub correctness until tested against a real authorized repository.
- Kernel/container escape resistance beyond standard Docker isolation controls.

Do not put real secrets or production repositories in the test environment.

---

## 4. Fresh local reproduction

From the repository root:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

If the project has a different install command, follow the repository's `README.md`; do not install undeclared packages.

### 4.1 Full test suite

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q
```

Expected on the author's host: **121 passed** (about 10 minutes due to Docker tests). If a Docker image is missing, report the exact failure; the repository guard is intentionally fail-closed.

### 4.2 Mission 9 adversarial harness

```bash
PYTHONPATH=. .venv/bin/python scripts/mission9_adversarial.py
```

Expected: **12/12 scenario groups passed** and `results/mission9_adversarial/latest.json` written. The harness is self-run regression evidence, not an audit.

### 4.3 Focused GitHub fake-API tests

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_github_integration.py
```

Expected: **9 passed**, including signature verification, exact-body tampering, replay refusal, head mismatch, and CLI check-event handling.

### 4.4 Console security tests

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_red_team.py
```

Expected: **14 passed**, including cross-origin/Host rejection, bearer-token fail-closed behavior, rate limits, body caps, and non-loopback bind guard.

---

## 5. Manual console checks

Start the console using the repository's documented launch command. For token-mode testing, set a strong temporary token and keep the server on loopback:

```bash
export FIREBREAK_CONSOLE_TOKEN="$(python - <<'PY'
import secrets
print(secrets.token_urlsafe(32))
PY
)"
```

Do **not** expose this process publicly. A non-loopback bind refuses to start unless both a valid token and `FIREBREAK_ALLOW_NONLOOPBACK=1` are set; that opt-in does not make public deployment safe.

Checks to perform:

1. **Unauthenticated API request** → expect `401` with `WWW-Authenticate: Bearer`.
2. **Correct bearer token** → expect normal response.
3. **Wrong token** → expect `401`.
4. **Oversized API body over 65,536 bytes** → expect `413`.
5. **Rapid repeated requests** → expect `429` with `Retry-After` (default 120 requests per 10 s).
6. **Unlisted Host or cross-origin mutation** → expect rejection as covered by tests.
7. **Invalid token configuration** (e.g. empty/too-short token when set) → expect fail-closed `503`.

Note: the shipped browser UI does not currently attach a bearer token. Token mode was tested at the HTTP test layer; browser authentication under token mode remains an open implementation gap.

---

## 6. Signed GitHub check-event procedure (fake API first, live only if authorized)

### 6.1 Environment

```bash
export FIREBREAK_GITHUB_WEBHOOK_SECRET="<16-256 character shared secret>"
```

For a live disposable repository, set a narrowly scoped token and explicit owner/repo through the supported configuration (`FIREBREAK_GITHUB_TOKEN`, `FIREBREAK_GITHUB_OWNER`, `FIREBREAK_GITHUB_REPO`; see `docs/GITHUB_INTEGRATION.md`). Never test against a repository you do not own or have written authorization to modify.

### 6.2 CLI check-event path

The CLI verifies the exact raw webhook body before any GitHub read/prepare action:

```bash
PYTHONPATH=. .venv/bin/python -m firebreak.github_integration check-event \
  --event check_run \
  --delivery "$DELIVERY_ID" \
  --signature "sha256=$HMAC_HEX" \
  --payload /path/to/exact-raw-body.json \
  --candidate /path/to/candidate.json \
  --allowed path/to/allowed_file.py
```

The signature must be HMAC-SHA256 over the exact payload bytes using `FIREBREAK_GITHUB_WEBHOOK_SECRET`. Test at minimum:

- valid failing `check_run` → proposal prepared (or status reported) with no publication;
- same delivery ID replayed → rejected with conflict;
- tampered body or wrong signature → ignored/rejected;
- wrong event or non-failing conclusion → ignored;
- head SHA mismatch → rejected before source reads/writes;
- approval absent → no draft PR publication.

### 6.3 Live validation boundary

A live test is complete only when an authorized tester records:

1. the disposable repository and base commit;
2. the exact signed delivery payload and delivery ID;
3. request/response status or CLI output (secrets redacted);
4. whether a proposal was created, whether it stopped at approval, and whether any branch/PR was created;
5. confirmation that no merge, bypass, or unrelated repository write occurred.

If no authorized repository/token is available, report the live path as **unverified**. That is the correct current author-side status.

---

## 7. Evidence available to the tester

| Evidence | Path | SHA-256 / note |
|---|---|---|
| Final Mission 9 report | `docs/MISSION9_FINAL_REPORT.md` | See package checksum list |
| Adversarial scenario results | `docs/MISSION9_ADVERSARIAL_RESULTS.md` | See package checksum list |
| Adversarial artifact | `results/mission9_adversarial/latest.json` | `0e4a096be6e9c6ac4c947d267a2ca2000925be6174ae44e6a9eeb9232ad23542` |
| OSS capability probe | `results/mission9_oss_probe/latest.json` | `c01e2142cccbc107af63d0e0a2cac2410fd67e30db4d50199224e96125dbfbe8` |
| Checksums | `docs/SUBMISSION_PACKAGE_SHA256SUMS.txt` | Verify with `sha256sum -c` |
| Historical Run 8 benchmark | `results/run8/` | Pre-Mission-9 source; not a test of current code |

---

## 8. Expected vs actual summary

| Check | Expected | Author-side actual | Independent actual |
|---|---|---|---|
| Full test suite | All pass | 121 passed in 616.48 s | **Not run** |
| Adversarial harness | 12/12 scenario groups pass | 12/12 passed | **Not run** |
| Signed check-event tests | Valid accepted; tampered/replayed ignored/rejected | 9 GitHub integration tests passed against fake API | **Not run** |
| Console security tests | Auth/rate/size/Host/Origin enforced | 14 red-team tests passed | **Not run** |
| Live GitHub event/PR | No writes without explicit approval | **Not tested** — no credentials/repo | **Not run** |
| Multi-file OSS remediation | Not supported yet | Probe confirms single-file schema gap | **Not run** |
| Benchmark on current source | Not claimed | No new benchmark; Run 8 predates Mission 9 | Not applicable |

---

## 9. Independent tester declaration

A reviewer should report:

- date/time and host environment;
- source tree digest/commit plus working-tree state;
- commands run and raw results (redact secrets);
- failures, skips, missing Docker images, and deviations;
- whether live GitHub access was used and under what authorization;
- limitations of the review and anything not tested.

Do not mark this package “independently verified” until a separate person or organization has executed it and produced their own evidence.
