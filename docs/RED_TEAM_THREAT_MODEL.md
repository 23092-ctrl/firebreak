# Red-team threat model

- **Date:** 2026-12-25
- **Scope:** local single-user Firebreak demo, repository-guard/model-generated repository workflow, local console/API, and local artifacts.
- **Authorization:** trusted local machine and owned fixture repositories only. This is not a penetration test against third-party systems or a production deployment.
- **Status:** internal threat model and adversarial regression suite; no independent external red-team has been completed.

## 1. Assets and security goals

| Asset / goal | Why it matters | Current boundary |
|---|---|---|
| Source repository | Candidate patches must not alter the operator's working repository | Repo-guard clones at an exact base commit; source is fingerprinted before/after; passing candidates still stop before source changes |
| Test integrity | A model must not weaken tests or select only convenient tests | Allowlisted pytest node IDs only; test files are validated and read-only from the candidate's perspective; candidate edits restricted to allowed source paths |
| Candidate/proof binding | A passed test must belong to the exact change that is promoted or approved | SHA-256 patch hash, base commit, patched-file SHA-256, and gate checks bind proof to candidate |
| Approval authority | A model or concurrent caller must not approve its own change | Approval is an operator endpoint; one-shot decision under a lock; candidate workflow always stops at `AWAITING_APPROVAL` |
| Audit record | Actions and decisions should be tamper-evident | SQLite hash-chained event records; `verify_chain` checks altered, reordered, removed, and truncated records against a trusted head |
| Local host/data | Local demo must not leak secrets or allow destructive execution unexpectedly | Loopback services; Docker candidate sandbox by default (no network, read-only root, unprivileged UID, dropped capabilities, pids/memory/CPU limits, no writable host mount); hardened workload containers; secret-pattern redaction; scrubbed test environment; bounded response capture; no public exposure |
| Service availability | A timed-out or hung test must not leave runaway processes | Pytest runs in its own process group with a timeout that kills the group; Docker candidates also run with 64-PID, 128 MiB, 1-CPU limits and are removed on timeout |

## 2. Trust boundaries and assumptions

1. **Trusted operator and local host.** The operator controls the machine, starts the server, owns the fixture repositories, and is the only authorized console user. Any attacker with local root/filesystem access is outside this model's protection.
2. **Untrusted model output.** The local model can be wrong, malformed, adversarial, or unavailable. Its response is data until parsed and verified.
3. **Trusted local repositories, with a default Docker sandbox.** `repo_guard` validates paths, symlinks, test node IDs, and environment variables. Candidate Python code executes by default inside a Docker container with `--network none`, read-only root and `/workspace`, UID/GID `65534:65534`, `--cap-drop ALL`, `no-new-privileges`, 64 PIDs, 128 MiB memory, 1 CPU, a 16 MiB `noexec,nosuid` `/tmp`, and no writable host mount. The Docker daemon is trusted; the sandbox is not a kernel-isolation proof and is not recommended for untrusted third-party repositories. The explicit `--isolation host` mode removes the container boundary and is only for trusted fixtures/legacy tests.
4. **Unauthenticated loopback console/API.** `127.0.0.1:8080` has no login, CSRF token, rate limit, or multi-user isolation. Middleware rejects non-allowlisted `Host` headers and cross-site mutating requests using `Origin`/`Sec-Fetch-Site`; this is browser-origin hardening, not authentication. The security model assumes no exposed network interface. Public deployment is blocked.
5. **Local Ollama endpoint.** The model endpoint at `127.0.0.1:11434` is an unauthenticated local service; prompts contain the fixture source/tests, not credentials. Model license is non-commercial (Qwen Research License).
6. **Filesystem trust anchor is limited.** Hash chains detect many accidental or targeted record edits, but someone with full write access could replace the whole SQLite file. A trusted external head/remote anchor is not implemented.

## 3. Threats and controls

| Threat | Attack/failure path | Control | Residual risk |
|---|---|---|---|
| Source-path traversal or out-of-scope edit | Model returns `../pricing.py`, absolute path, backslash, or another file | Candidate path validation and `G1_scope`; test path parsing covered by adversarial tests | Allowed-source edits may still contain logic bugs; tests and policy scope limit, not prove correctness |
| Symlink escape from repository | Committed/manually planted symlink points source or test outside clone | Symlink checks reject source targets before apply and symlinked test files before execution; default Docker sandbox has no writable host mount and no network; tests in `test_red_team.py` | Docker daemon is trusted; kernel/container escape is out of scope; host mode has no OS sandbox |
| Test tampering or weakening | Model edits `test_pricing.py`, adds skips, or changes assertions | Allowlisted test files are read-only for candidate edits; edited file rejected by scope; missing/skipped/failed tests block; JUnit parsing | A weak test suite can still pass a wrong implementation |
| Stale proof reuse | Patch changes after test run but old proof is reused | Exact patch hash + base commit binding; gate fails mismatched proof | Proof is local and not a remote attestation |
| Forbidden or oversized patch | Model inserts shell/import/unsafe constructs or large change | Policy forbidden-pattern scan and changed-line limit; structural gate rejects before apply/execution where possible | Regex/static policy is not a complete code-safety proof |
| Model response injection/size abuse | Huge response, secret-looking string, extra keys, nested/malformed edit | Response length cap; `redact` before storage; strict parser rejects extra/missing keys and non-exact edit shape; bounded error text | Redaction patterns may miss novel secret formats; raw model response remains sensitive if model emits sensitive data |
| Model fallback misattribution | Model fails and a rules agent answers under model label | No fallback in `repo_llm`; failures record `model_call`/parse stages with `fallback=false`; main agent records fallback origin | Historical artifacts before provenance fields cannot be retroactively enriched |
| Environment leakage into pytest/Git | `GIT_CONFIG_*`, proxies, API keys, `PYTEST_ADDOPTS`, `PYTHONPATH` influence tests | Sanitized `_test_env` and Git env; tests verify secret-named variables and injection variables are removed; Docker sandbox receives a minimal sanitized env | Host mode is not hermetic; Docker daemon/environment trust remains |
| Hung test or child process | Test spawns a long-running child and times out | Pytest in new process group; timeout kills process group; regression checks child PID disappears; Docker sandbox caps PIDs/memory/CPU | Host mode has no cgroup limits; container removal is not a kernel-enforcement proof |
| Concurrent or repeated approval | Two callers race `/approve`/`reject` or replay decision | Lock-protected one-shot decision; one winner, all others `409`; wrong incident `404`; Host/Origin/Sec-Fetch-Site guard rejects cross-site browser mutations | No login, CSRF token, or rate limit; trusted-local only |
| Chain tampering or substitution | Delete/reorder events, copy another incident's chain, truncate against trusted head | Per-incident hash chain; `verify_chain` detects modified/reordered/missing entries, cross-incident substitution, and trusted-head mismatch | Whole-database replacement is not prevented |
| Secret capture in logs/artifacts | Model or errors echo tokens | Secret-pattern redaction in stored response/error fields and test output clipping | Not a general DLP system; do not send secrets to the local model |
| Unauthorized network exposure | Operator starts host `0.0.0.0` or tunnels console | Explicit blocked-deployment documentation; default loopback; no auth/multi-user controls | If operator exposes it, boundary is lost; blocked by policy |
| Console/UI external dependency | Page makes external font/API requests | Local-only assets; browser validation asserts zero external requests | Browser itself and host network remain outside app control |
| Cross-site browser request to loopback console | Malicious page POSTs to `/approve` or other mutating endpoint | Host allowlist plus `Origin`/`Sec-Fetch-Site` middleware rejects cross-site mutations and unlisted Host headers (`tests/test_red_team.py`) | Not authentication; non-browser local clients and allowed Origins still need operator trust |
| Crash/concurrency corruption | Concurrent SQLite readers/writers, reset during injection | Store lock and injection/worker guards; regression tests | Process crash mid-transaction is not fully modeled |

## 4. Out of scope

- Public or multi-tenant deployment, authentication, authorization, TLS, CSRF tokens, rate limiting, and tenant isolation.
- Container escape, Docker-daemon compromise, kernel/host compromise, or running untrusted repositories/code in `repo_guard` (the sandbox reduces exposure but untrusted-repository use remains unsupported).
- Supply-chain compromise of Python/Docker/Ollama dependencies or OS packages.
- Full prompt-injection evaluation against arbitrary repositories.
- Formal verification of policy regexes, completeness of secret redaction, or cryptographic tamper-proof storage.
- Exploit-weaponization or third-party target testing.

## 5. Verification linkage

The adversarial regression suite is `tests/test_red_team.py`; supporting tests are in `tests/test_repo_guard.py`, `tests/test_repo_llm.py`, `tests/test_approval.py`, `tests/test_store.py`, `tests/test_attribution.py`, and `tests/test_server.py`. Results and exact observations are in `docs/RED_TEAM_RESULTS.md`. The independent-review handoff and explicit limitation are in `docs/EXTERNAL_RED_TEAM_REVIEW_PACKAGE.md`.
