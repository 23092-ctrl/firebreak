# Secure demo and deployment assessment

- **Date:** 2026-12-25
- **Scope:** how the current application may be run for judging/demo, and what blocks public or multi-user deployment.
- **Decision:** **local, single-user demo on a trusted machine only; public deployment is blocked by missing authentication/authorization and is not authorized in this phase.** A loopback Host allowlist and cross-origin/cross-site mutation rejection were added for local CSRF/DNS-rebinding defense, but they are not authentication. Candidate code execution now defaults to a disposable Docker sandbox; runtime containers also run with explicit capability, privilege, read-only-root, tmpfs, and PID limits. Default Docker network egress and the trusted Docker daemon remain limits.

Status terms: **VERIFIED** = observed in this repository/environment; **DESIGN** = supported by source inspection, not penetration-tested; **BLOCKED** = must not be exposed as-is.

## 1. What the current application exposes

| Surface | Default binding | Access control | Notes |
|---|---|---|---|
| Console/API (`firebreak/server.py`) | `127.0.0.1:8080` | No login; loopback trust plus Host/Origin checks | Serves the UI, `/compare`, read-only `/api/compare`, and mutating API; all UI assets are local (system fonts, no external CDN requests). `Host` must match `FIREBREAK_ALLOWED_HOSTS` (default `127.0.0.1,localhost,::1,testserver`); non-GET browser requests with a mismatched `Origin` or `Sec-Fetch-Site: cross-site` are rejected. `FIREBREAK_HOST` can override the bind address, but must remain loopback for the demo. |
| Comparison fixture/arms (`firebreak/compare.py`) | `127.0.0.1:18812`, `18810`, `18811` | Loopback only | Disposable containers/networks for one fixture and two isolated arms; cleaned up after the run. |
| Production checkout | `127.0.0.1:18800` | None | Only demo service published on the host; used by background traffic and screenshots. |
| Inventory | Docker network only | Network isolation only | Not published to the host. |
| Ollama | `127.0.0.1:11434` | None | Local model inference; reachable by local processes. |

Inspection findings (**VERIFIED** from source):

- The API has no login, token, session, role, or per-user separation. Anyone who can reach `127.0.0.1:8080` can read incidents and call privileged operations.
- Mutating routes include reset, fault injection (`/api/chaos/{fault}`), autopilot control, agent selection, operator response, and code-patch approve/reject.
- Browser mutation defense now rejects non-allowlisted `Host` headers and, when present, mismatched `Origin` or `Sec-Fetch-Site: cross-site` (tested in `tests/test_red_team.py`). This reduces cross-site form/fetch CSRF and DNS-rebinding exposure for a loopback-bound console; it is not authentication and does not stop a local process or a same-host client that sends no browser headers. There is no CSRF token, session model, or CORS policy.
- There are no API rate limits or per-user quotas. Work is serialized around one active incident and one pending approval.
- The console is a single shared operator view. Concurrent users could interfere with fault injection, approval, reset, and autopilot state.

## 2. Local demo procedure (recommended and only authorized mode)

Use a trusted, dedicated browser profile/window on the demo machine. Do not expose ports through a public tunnel, reverse proxy, or cloud host.

Requirements: Linux/macOS, Docker Engine running, Python 3.12 virtualenv with project dependencies, the `python:3.14-slim` image, Ollama, and the local model.

```bash
ollama serve                         # if not already running locally
ollama pull qwen2.5:3b               # first time only
docker pull python:3.14-slim         # first time only
docker build -f docker/sandbox.Dockerfile -t firebreak-sandbox:pytest-9.2.0 .  # repo-guard candidate sandbox
PYTHONPATH=. .venv/bin/python -m firebreak.server
```

Open `http://127.0.0.1:8080`. Defaults must remain `FIREBREAK_HOST=127.0.0.1`, `FIREBREAK_PORT=8080`, `FIREBREAK_PROD_PORT=18800`, and `FIREBREAK_AGENT=llm`. The console accepts only the default Host allowlist; if the demo port/hostname differs, set `FIREBREAK_ALLOWED_HOSTS` explicitly (never add public hostnames for an unauthenticated tunnel). The page should show the `llm` agent before recording.

For the same-candidate comparison, run this separate loopback-only command (requires Docker and local Ollama for the live case), then open `http://127.0.0.1:8080/compare`:

```bash
.venv/bin/python -m firebreak.compare --candidate both
```

The comparison artifact is local under `results/compare/` and is served read-only at `/api/compare`. The Firebreak arm uses a disclosed stand-in approver, not a human reviewer; archived Run 4 candidates are labeled as archived and are not live model calls. Do not edit the artifact to remove disclosures.

The `rules` mode (`FIREBREAK_AGENT=rules`) is useful for a mechanics-only UI check without Ollama. It is not the default model-driven agent and should not be represented as the agent demo.

Stop the server with `Ctrl-C`, then remove demo resources if needed:

```bash
PYTHONPATH=. .venv/bin/python - <<'PY'
from firebreak.runtime import Environment, sweep
Environment("demo-prod", 18800).destroy()
sweep()
PY
docker ps -a --filter label=firebreak=1
docker network ls --filter label=firebreak=1
```

The last two commands should print only headers. `sweep()` is for leftover Firebreak shadow containers/networks; it is not a general Docker cleanup command.

## 3. Resource and isolation model

**Measured topology/resources:**

- Each service container is limited to `--memory 96m --cpus 1.0`; production runs two containers (checkout, inventory). Shadow verification runs its own ephemeral environment, and schema-drift verification now runs baseline and candidate compatibility environments, so memory/CPU multiply during approval-gated patches. The comparator runs sequential fixture/arm environments and verifies cleanup.
- Workload containers run as the host user (`--user uid:gid`), not root, and have no Docker socket. Release code is mounted read-only (`/app:ro`); the checkout container additionally gets a writable host data directory, and inventory reads its control config read-only.
- Workload containers now use explicit hardening: `--cap-drop ALL`, `--security-opt no-new-privileges:true`, `--read-only` root, `--tmpfs /tmp:rw,noexec,nosuid,size=16m`, `--pids-limit 128`, `PYTHONDONTWRITEBYTECODE=1`, plus the existing 96 MiB / 1.0 CPU limits. They use Docker's default seccomp profile and default bridge network: outbound network access is **not** default-denied, user-namespace remapping is not configured, and the Docker daemon/socket is trusted. The isolation boundary is ordinary Docker plus the host account; it is not hardened multi-tenant isolation.
- The model and release code execute locally. A code patch is generated by the model and executed during shadow replay in a container. Policy checks are guardrails, not a sandbox: obvious dangerous constructs are blocked by a small regex list, but the code is still untrusted generated code and must not be run for hostile users on a host with sensitive data.
- Repository candidate validation (`firebreak/repo_guard.py`) now defaults to a disposable Docker sandbox: `firebreak-sandbox:pytest-9.2.0` built from `docker/sandbox.Dockerfile`, `--network none`, read-only root and `/workspace`, non-root UID/GID `65534:65534`, `--cap-drop ALL`, no-new-privileges, 64 PIDs, 128 MiB memory, 1.0 CPU, no writable host mount, sanitized env, and JUnit XML returned over container stdout. The explicit `--isolation host` mode is unsafe and exists only for legacy/trusted tests. Docker daemon and host remain trusted; this is containment, not a kernel-level multi-tenant boundary.
- The base model is `qwen2.5:3b`, distributed under the **Qwen Research License (non-commercial)**. A commercial/public service must use a model whose license permits the intended use or a compatible hosted/OpenAI endpoint.
- On the recorded 7.52 GiB test host, completed Ollama incidents were slow enough that host memory availability fell below 0.5 GiB at times; CPU inference was a major contributor to incident time. Use a clean host with at least 8 GiB RAM, and prefer 16 GiB or more if also running a browser/recorder. Do not run unrelated containers during the recorded incident.
- No TLS, reverse proxy, secret manager, remote logging, multi-instance coordination, or per-user database isolation is implemented.

The current local demo architecture is shown below. It keeps every user-facing listener on loopback and uses Docker only for the demo and shadow services.

```text
trusted browser ── 127.0.0.1:8080 ── FastAPI console
                                      ├── 127.0.0.1:11434 Ollama
                                      └── Docker networks: production + shadow services
                                             └── 127.0.0.1:18800 checkout (demo only)
```

## 4. Threat model and why public exposure is blocked

Relevant threats if the API were exposed beyond the local trusted user:

1. **Unauthenticated privileged control.** A caller could inject faults, reset or replace production state, trigger model runs, approve a patch, or change the agent. The system has no authentication/authorization boundary.
2. **CSRF from a local browser.** A loopback listener is not automatically safe against browser-originated requests from other sites. The Host allowlist plus `Origin`/`Sec-Fetch-Site` middleware rejects cross-site browser mutations in tested cases, but there is no CSRF token, so local non-browser clients and any browser request lacking inspectable headers remain in the trusted-local threat model.
3. **Resource exhaustion.** Fault injection, model inference, sandbox runs, and approvals can consume CPU/memory and spawn containers; there are no quotas or rate limits.
4. **Generated code execution.** Model-authored line patches are executed in shadow containers. Docker containment, limited patch size/ownership checks, and approval reduce accidental damage but do not make arbitrary code safe for hostile exposure.
5. **Dependency trust and supply chain.** The demo uses local Docker images and a local model; there is no image signing/digest pinning in runtime configuration, no SBOM pipeline, and no control over what an external model endpoint logs.
6. **Data and secrets.** Incidents can contain request metadata/error snippets. The compact local demo has no customer data, but public deployment would require data classification, retention, access control, redaction, and secret handling that are not present.
7. **Network egress.** Workload containers use default Docker bridge networks, not internal-only networks with explicit egress policy. The repo-guard candidate sandbox does use `--network none`. Public isolation would still require default-deny egress and separate production/sandbox policies.

Therefore this build must not be exposed on `0.0.0.0`, a public IP, a tunnel, or shared infrastructure. If remote judging is ever required, use an existing private, authenticated channel (for example, an approved screen-share with the operator), not a public deployment of this service.

## 5. Required work before any public/multi-user deployment

These are **not implemented** and must not be claimed in the submission:

- Add authenticated users/roles and an authorization matrix; keep privileged operator actions separate from read-only viewers.
- Extend the current Host/Origin/cross-site checks into a complete anti-CSRF design with sessions/tokens if browser authentication is added; put TLS and a hardened proxy in front of the service only after access control exists.
- Add per-user/session state isolation, rate limits, quotas, and request size/duration limits.
- Move from the local non-commercial model to a license-compatible model/endpoint; define data-processing and retention terms.
- Finish container hardening: user-namespace/remapped IDs, custom seccomp/AppArmor profiles, default-deny egress with separate production/sandbox policies, and image digest pinning/image scanning. (Read-only root/tmpfs, capability drop, no-new-privileges, PID/memory/CPU limits, and sandbox `--network none` are now in place.)
- Add external durable state/locking and multi-instance deployment semantics; SQLite and one console process are local-demo choices only.
- Add monitoring, structured audit export, backup/restore, secret management, dependency update policy, and an incident-response contact.
- Run a dedicated security review and penetration test before exposure.

## 6. Assessment

**READY FOR LOCAL DEMO** on a trusted single-user machine, with the default loopback bindings and the operational limits above. **PUBLIC DEPLOYMENT BLOCKED**: unauthenticated privileged API, local-only state, generated-code execution under a trusted Docker daemon, non-commercial model license, absent rate limits/multi-user isolation, and default Docker egress remain unsafe for exposure. (Loopback Host/Origin mutation rejection and container/repo-sandbox hardening reduce local risk but do not create an authentication boundary.) No public deployment or external publishing was performed.
