"""Bounded, judge-triggerable live agent run.

This module turns a pinned repository snapshot into a disposable Git clone, runs the
real three-role agentic repair workflow (diagnosis -> repair -> adversarial review)
against hosted models over HTTPS, executes the allowlisted tests in a child-process
sandbox (scrubbed environment + rlimits + timeout), and stops at the deterministic
Patch Gate with `approved=false`.

Controls: one target only, one active run, a per-IP hourly quota, a global daily cap,
a bounded model-call quota, per-role timeouts, and no client-supplied paths. The model
API key stays in the server process environment and is scrubbed from every child
process and every public response.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from . import evidence
from . import repo_guard as rg
from .agentic_workflow import AgentCallFailed, AgenticError, run_agentic_repair, write_json
from .model_http import GeminiRunner

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_ROOT = ROOT / "results" / "live_targets"
DEFAULT_TARGET = "markupsafe_striptags_spacing"
DEFAULT_ROLE_MODELS = {
    "diagnosis": "gemini-3.1-flash-lite",
    "repair": "gemini-3.5-flash",
    "review": "gemini-3.6-flash",
}
DEFAULT_FALLBACK_MODELS = (
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-flash-latest",
)
RUN_ID_RE = re.compile(r"^[a-f0-9]{12}$")
_IP_WINDOW_S = 3600.0
_LIVE_LIMITATIONS = (
    "Live runs call a hosted model API (Google Gemini) over HTTPS from this server. "
    "Prompts and repository file excerpts leave the server; no API key is sent to the browser "
    "or written to trace artifacts.",
    "All three roles use distinct Gemini model IDs through the same Firebreak orchestrator and "
    "the same provider; this is per-role model separation, not an independent vendor audit.",
    "Live-mode tests run in a child process with a scrubbed environment, CPU/file/memory rlimits, "
    "a hard timeout and a disposable clone (process isolation). It has no container or network "
    "namespace, so it is weaker than the Docker sandbox used for the preserved evidence.",
    "Every live run is bounded to one pinned target, one active run at a time, a per-IP hourly "
    "quota and a global daily cap. A live run is never approved, merged or written back to any "
    "source repository; G7 stays PENDING and the gate stops at AWAIT_APPROVAL.",
)
_DOCKER_LIMITATION = (
    "Live-mode tests ran inside the disposable Docker sandbox: network none, read-only root "
    "filesystem and read-only workspace mount, non-root user 65534:65534, all capabilities "
    "dropped, no-new-privileges, PIDs/memory/CPU limits, and a hard timeout."
)
_PROCESS_LIMITATION = _LIVE_LIMITATIONS[2]


def _live_limitations(backend: str) -> list:
    items = list(_LIVE_LIMITATIONS)
    items[2] = _DOCKER_LIMITATION if backend == "docker" else _PROCESS_LIMITATION
    return items


def _flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default


@dataclass(frozen=True)
class LiveConfig:
    enabled: bool
    api_key: str
    target: str
    role_models: dict
    quota: int
    role_timeout_s: float
    tool_timeout_s: float
    runs_per_ip_hour: int
    daily_runs: int
    max_tool_rounds: int
    archive_dir: str
    fallback_models: tuple = DEFAULT_FALLBACK_MODELS
    retries_per_model: int = 1
    retry_max_wait_s: float = 15.0
    test_isolation: str = "process"
    sandbox_image: str = "firebreak-sandbox:m15-multi"

    @classmethod
    def from_env(cls) -> "LiveConfig":
        key = os.environ.get("FIREBREAK_LIVE_API_KEY") or os.environ.get("GEMINI_API_KEY") or ""
        role_models = {}
        for role, default in DEFAULT_ROLE_MODELS.items():
            role_models[role] = (
                os.environ.get(f"FIREBREAK_LIVE_MODEL_{role.upper()}", "").strip() or default
            )
        return cls(
            enabled=_flag("FIREBREAK_LIVE_ENABLED") and bool(key),
            api_key=key,
            target=os.environ.get("FIREBREAK_LIVE_TARGET", "").strip() or DEFAULT_TARGET,
            role_models=role_models,
            quota=max(3, min(_int_env("FIREBREAK_LIVE_QUOTA", 8), 10)),
            role_timeout_s=max(20.0, min(_float_env("FIREBREAK_LIVE_ROLE_TIMEOUT", 75.0), 120.0)),
            tool_timeout_s=max(10.0, min(_float_env("FIREBREAK_LIVE_TOOL_TIMEOUT", 45.0), 90.0)),
            runs_per_ip_hour=max(0, _int_env("FIREBREAK_LIVE_RUNS_PER_IP_HOUR", 2)),
            daily_runs=max(0, _int_env("FIREBREAK_LIVE_DAILY_RUNS", 24)),
            max_tool_rounds=max(0, min(_int_env("FIREBREAK_LIVE_TOOL_ROUNDS", 6), 8)),
            archive_dir=os.environ.get("FIREBREAK_LIVE_ARCHIVE_DIR", "").strip(),
            fallback_models=tuple(
                m.strip() for m in os.environ.get(
                    "FIREBREAK_LIVE_MODEL_FALLBACKS", ",".join(DEFAULT_FALLBACK_MODELS)
                ).split(",") if m.strip()
            ),
            retries_per_model=max(0, min(_int_env("FIREBREAK_LIVE_RETRIES_PER_MODEL", 1), 3)),
            retry_max_wait_s=max(
                0.0, min(_float_env("FIREBREAK_LIVE_RETRY_MAX_WAIT", 15.0), 30.0)
            ),
            test_isolation=(
                os.environ.get("FIREBREAK_LIVE_TEST_ISOLATION", "process").strip().lower()
                if os.environ.get("FIREBREAK_LIVE_TEST_ISOLATION", "process").strip().lower()
                in ("process", "docker", "auto") else "process"
            ),
            sandbox_image=(
                os.environ.get("FIREBREAK_LIVE_SANDBOX_IMAGE", "").strip()
                or "firebreak-sandbox:m15-multi"
            ),
        )

    def limits(self) -> dict:
        return {
            "targets": [self.target],
            "role_models": dict(self.role_models),
            "max_model_calls": self.quota,
            "role_timeout_s": self.role_timeout_s,
            "runs_per_ip_per_hour": self.runs_per_ip_hour,
            "daily_runs": self.daily_runs,
            "concurrent_runs": 1,
            "max_tool_rounds": self.max_tool_rounds,
            "fallback_models": list(self.fallback_models),
            "retries_per_model": self.retries_per_model,
            "retry_max_wait_s": self.retry_max_wait_s,
            "test_isolation": self.test_isolation,
            "sandbox_image": self.sandbox_image,
        }


class LiveError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def load_target(target_id: str) -> tuple[dict, dict, Path]:
    """Return (target config for the workflow, manifest, snapshot directory)."""
    base = SNAPSHOT_ROOT / target_id
    manifest_path = base / "target.json"
    snapshot = base / "snapshot"
    if not manifest_path.is_file() or not snapshot.is_dir():
        raise LiveError(503, "live target snapshot is not bundled in this build")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("id") != target_id:
        raise LiveError(503, "live target manifest mismatch")
    target = dict(manifest)
    target["parent_commit"] = target.get("parent_commit") or target["parent"]
    return target, manifest, snapshot


def materialize_snapshot(snapshot: Path, dest: Path) -> str:
    """Copy the bundled snapshot to a disposable clone and commit it; return the commit."""
    shutil.copytree(snapshot, dest, symlinks=False)
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": "/tmp",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_AUTHOR_NAME": "Firebreak Live Oracle",
        "GIT_AUTHOR_EMAIL": "live-oracle@local.invalid",
        "GIT_COMMITTER_NAME": "Firebreak Live Oracle",
        "GIT_COMMITTER_EMAIL": "live-oracle@local.invalid",
        "GIT_AUTHOR_DATE": "2026-12-31T00:00:00Z",
        "GIT_COMMITTER_DATE": "2026-12-31T00:00:00Z",
    }
    for cmd in (
        ["git", "init", "-q"],
        ["git", "config", "core.autocrlf", "false"],
        ["git", "add", "-A"],
        ["git", "commit", "-q", "-m", "pinned live target snapshot (base + regression tests)"],
    ):
        proc = subprocess.run(cmd, cwd=dest, env=env, capture_output=True, text=True, timeout=30)
        if proc.returncode != 0:
            raise AgenticError(f"snapshot git step failed: {cmd[1]}: {proc.stderr[-300:]}")
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=dest, env=env, capture_output=True, text=True, timeout=15,
    )
    commit = head.stdout.strip()
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise AgenticError("snapshot commit hash unavailable")
    return commit


def live_pytest(clone: Path, tests: list[str], *, pythonpath: str = "src",
                extra_pythonpath: str | None = None, timeout_s: float = 60.0,
                image_id: str = "", pids_limit: int | None = None,
                isolation: str = "process") -> dict:
    """Run allowlisted tests in a Docker sandbox or a bounded child process."""
    clone = clone.resolve()
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="fb-live-report-") as rd:
        xml_path = Path(rd) / "report.xml"
        if isolation == "docker":
            run = rg._run_docker_tests(
                clone, tests, timeout_s, xml_path, pythonpath=pythonpath or None,
                extra_pythonpath=extra_pythonpath,
                pids_limit=pids_limit or 64,
            )
            code, out, err, timed_out = (
                run["exit_code"], run["stdout"], run["stderr"], run["timed_out"]
            )
            iso = run["isolation"]
        else:
            env = rg._process_env(clone, pythonpath)
            parts = [env["PYTHONPATH"]]
            if extra_pythonpath:
                parts.append(str((clone / extra_pythonpath).resolve()))
            env["PYTHONPATH"] = os.pathsep.join(parts)
            cmd = [
                sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider",
                f"--junitxml={xml_path}", *tests,
            ]
            code, out, err, timed_out = rg._bounded_run(
                cmd, timeout_s=timeout_s, env=env, cwd=clone,
                preexec_fn=rg._process_limits(timeout_s),
            )
            iso = {
                "backend": "process", "env_scrubbed": True, "rlimits": True,
                "network_namespace": False, "timeout_s": timeout_s, "disposable_clone": True,
            }
        cases = rg._parse_junit(xml_path)
    duration = round(time.time() - started, 2)
    failed = sum(1 for c in cases if c["status"] == "failed")
    skipped = sum(1 for c in cases if c["status"] == "skipped")
    passed = sum(1 for c in cases if c["status"] == "passed")
    failing = [f"{c['classname']}::{c['name']}" for c in cases if c["status"] != "passed"]
    return {
        "tests": list(tests),
        "exit_code": code,
        "timed_out": timed_out,
        "duration_s": duration,
        "summary": {"total": len(cases), "passed": passed, "failed": failed,
                    "errors": 0, "skipped": skipped},
        "failing_tests": failing[:40],
        "stdout_tail": (out or "")[-2500:],
        "stderr_tail": (err or "")[-1200:],
        "isolation": iso,
    }


def read_last_success(archive_dir: str | Path | None) -> dict | None:
    """Return the newest archived public result that reached AWAITING_APPROVAL."""
    base = Path(archive_dir) if archive_dir else ROOT / "results" / "live_runs"
    if not base.is_dir():
        return None
    best: tuple[tuple[str, float, str], str, dict] | None = None
    for child in base.iterdir():
        if not child.is_dir() or not RUN_ID_RE.fullmatch(child.name):
            continue
        public_path = child / "public.json"
        if not public_path.is_file():
            continue
        try:
            public = json.loads(public_path.read_text(encoding="utf-8"))
            mtime = public_path.stat().st_mtime
        except (OSError, ValueError):
            continue
        if not isinstance(public, dict) or public.get("state") != "AWAITING_APPROVAL":
            continue
        if public.get("stub") or (public.get("execution") or {}).get("mode") == "stub-deterministic":
            continue
        timestamp = public.get("finished_at") or public.get("started_at")
        if not isinstance(timestamp, str) or not timestamp:
            try:
                case_data = json.loads((child / "case.json").read_text(encoding="utf-8"))
                timestamp = case_data.get("finished_at") or case_data.get("started_at") or ""
            except (OSError, ValueError, AttributeError):
                timestamp = ""
        key = (timestamp, mtime, child.name)
        if best is None or key > best[0]:
            best = (key, child.name, public, child)
    if best is None:
        return None
    _key, run_id, public, child = best
    started_at = public.get("started_at")
    finished_at = public.get("finished_at")
    total_runtime_s = public.get("total_runtime_s")
    case: dict = {}
    case_path = child / "case.json"
    if case_path.is_file():
        try:
            loaded = json.loads(case_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                case = loaded
                started_at = started_at or case.get("started_at")
                finished_at = finished_at or case.get("finished_at")
                total_runtime_s = total_runtime_s or case.get("total_runtime_s")
        except (OSError, ValueError):
            pass
    if "execution" not in public:
        runner = str(case.get("runner") or "")
        legacy_stub = bool(case.get("stub")) or "stub" in runner.lower()
        public["stub"] = legacy_stub
        public["execution"] = {
            "mode": "stub-deterministic" if legacy_stub else "hosted-model",
            "runner": runner or ("stub-deterministic" if legacy_stub else "gemini-http-live"),
            "real_model_calls": not legacy_stub,
            "source": "legacy archive (case.json)",
        }
    if not finished_at:
        finished_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(_mtime))
    models = public.get("models")
    trace = public.get("trace") or []
    if isinstance(models, dict) and isinstance(trace, list):
        used: dict[str, list[str]] = {}
        for ev in trace:
            if (isinstance(ev, dict) and ev.get("event") == "model_call"
                    and ev.get("role") and ev.get("model")):
                names = used.setdefault(str(ev["role"]), [])
                if ev["model"] not in names:
                    names.append(str(ev["model"]))
        models.setdefault("models_used_by_role", used)
        models.setdefault("retry_events", sum(
            1 for ev in trace if isinstance(ev, dict) and ev.get("event") == "model_retry"
        ))
    return {
        "run_id": run_id,
        "source": "archive",
        "started_at": started_at,
        "finished_at": finished_at,
        "total_runtime_s": total_runtime_s,
        "elapsed_s": total_runtime_s,
        "result": evidence.sanitize_public(public),
    }


def _public_case(case: dict, trace: list[dict], target: dict) -> dict:
    """Build the sanitized public result for one live run."""
    accepted = case.get("accepted") or {}
    rounds = []
    for item in case.get("repair_rounds") or []:
        entry = {
            "round": item.get("round"),
            "patch_sha256": item.get("patch_sha256"),
            "changed_files": item.get("changed_files") or [],
            "apply_error": item.get("apply_error"),
            "call": _call_summary(item.get("call")),
        }
        if item.get("patch_path"):
            entry["patch_available"] = True
        targeted = item.get("targeted") or {}
        if targeted:
            entry["targeted"] = {
                "summary": targeted.get("summary"), "exit_code": targeted.get("exit_code"),
                "timed_out": targeted.get("timed_out"),
                "failing_tests": targeted.get("failing_tests"),
                "isolation": (targeted.get("isolation") or {}).get("backend"),
            }
        review = item.get("review") or {}
        if review:
            entry["review"] = review.get("handoff")
            entry["review_call"] = _call_summary(review.get("call"))
        rounds.append(entry)
    gate = case.get("gate") or {}
    public = {
        "live": bool(case.get("live", not case.get("stub"))),
        "target": {
            "id": target["id"], "repo_name": target["repo_name"], "repo_url": target["repo_url"],
            "license": target["license"], "parent_commit": target["parent_commit"],
            "allowed_files": target["allowed"],
        },
        "status": case.get("status"), "state": case.get("state"),
        "approved": False, "source_repo_changed": False,
        "started_at": case.get("started_at"), "finished_at": case.get("finished_at"),
        "total_runtime_s": case.get("total_runtime_s"),
        "stub": bool(case.get("stub")),
        "execution": case.get("execution") or {
            "mode": "hosted-model", "runner": case.get("runner"), "real_model_calls": True,
        },
        "model_calls": case.get("model_calls"),
        "models": case.get("model"),
        "diagnosis": {
            "handoff": (case.get("diagnosis") or {}).get("handoff"),
            "call": _call_summary((case.get("diagnosis") or {}).get("call")),
            "schema_history": (case.get("diagnosis") or {}).get("schema_history"),
        },
        "repair_rounds": rounds,
        "accepted": {
            "round": accepted.get("round"),
            "patch_sha256": accepted.get("patch_sha256"),
            "changed_files": accepted.get("changed_files"),
            "patch": accepted.get("patch"),
            "review": accepted.get("review"),
            "repair_rationale": accepted.get("repair_rationale"),
        },
        "gate": {
            "decision": gate.get("decision"), "state": gate.get("state"),
            "approved": gate.get("approved"), "checks": gate.get("checks"),
            "patch_hash": gate.get("patch_hash"),
        },
        "full_suite": case.get("full_suite"),
        "limitations": case.get("limitations") or list(_LIVE_LIMITATIONS),
        "trace": trace,
    }
    role_models_used: dict[str, list[str]] = {}
    for ev in trace:
        if ev.get("event") == "model_call" and ev.get("role") and ev.get("model"):
            models = role_models_used.setdefault(str(ev["role"]), [])
            if ev["model"] not in models:
                models.append(str(ev["model"]))
    if isinstance(public.get("models"), dict):
        public["models"]["models_used_by_role"] = role_models_used
        public["models"]["retry_events"] = sum(
            1 for ev in trace if ev.get("event") == "model_retry"
        )
    return evidence.sanitize_public(public)


def _call_summary(meta: dict | None) -> dict | None:
    if not isinstance(meta, dict):
        return None
    return {
        "model": meta.get("model"), "elapsed_s": meta.get("elapsed_s"),
        "tool_rounds": meta.get("tool_rounds"), "tool_calls": meta.get("tool_calls"),
        "usage": meta.get("usage"), "workspace_unchanged": meta.get("workspace_unchanged"),
        "raw_response_sha256": meta.get("raw_response_sha256"),
        "transport_attempt": meta.get("transport_attempt"),
    }


class LiveManager:
    """Single-active-run manager with per-IP and global quotas."""

    def __init__(self, config: LiveConfig, *, runner_factory=None, pytest_runner=None):
        self.config = config
        self._runner_factory = runner_factory or self._default_runner
        self._pytest_runner = pytest_runner or live_pytest
        self._lock = threading.Lock()
        self._runs: dict[str, dict] = {}
        self._order: deque[str] = deque()
        self._active: str | None = None
        self._ip_hits: dict[str, deque[float]] = {}
        self._day = time.strftime("%Y-%m-%d", time.gmtime())
        self._day_count = 0
        self._max_keep = 12
        self._last_success = read_last_success(config.archive_dir)

    @staticmethod
    def _default_runner(work_dir: Path, target: dict, config: LiveConfig, on_event):
        return GeminiRunner(
            model=config.role_models["diagnosis"],
            out_dir=work_dir / "runner",
            api_key=config.api_key,
            role_models=dict(config.role_models),
            timeout_s=config.role_timeout_s,
            quota=config.quota,
            max_tool_rounds=config.max_tool_rounds,
            runner_kind="gemini-http",
            fallback_models=list(config.fallback_models),
            max_retries_per_model=config.retries_per_model,
            max_retry_wait_s=config.retry_max_wait_s,
            on_event=on_event,
        )

    def info(self) -> dict:
        config = self.config
        target_meta = None
        if config.enabled:
            try:
                target, manifest, _ = load_target(config.target)
                target_meta = {
                    "id": target["id"], "repo_name": target["repo_name"],
                    "repo_url": target["repo_url"], "license": target["license"],
                    "parent_commit": target["parent_commit"],
                    "allowed_files": target["allowed"],
                    "bug_description": target.get("bug_description"),
                    "test_nodes": target.get("test_nodes"),
                }
            except LiveError as exc:
                target_meta = {"error": exc.detail}
        with self._lock:
            active = self._active
            recent = [self._summary(self._runs[rid]) for rid in reversed(self._order)]
            last_success = self._last_success
        return {
            "enabled": bool(config.enabled and target_meta and "error" not in target_meta),
            "mode": "live-bounded",
            "target": target_meta,
            "limits": config.limits(),
            "active_run_id": active,
            "recent_runs": recent,
            "last_success": last_success,
            "limitations": _live_limitations(
                "docker" if config.test_isolation == "docker" else "process"
            ),
            "isolation": (
                "docker if available, else process (auto)" if config.test_isolation == "auto"
                else config.test_isolation
            ),
        }

    def _summary(self, run: dict) -> dict:
        result = run.get("result") or {}
        gate = result.get("gate") or {}
        return {
            "run_id": run["run_id"], "status": run["status"], "stage": run.get("stage"),
            "target": run.get("target"), "started_at": run.get("started_at"),
            "finished_at": run.get("finished_at"), "elapsed_s": run.get("elapsed_s"),
            "model_calls": run.get("model_calls"),
            "gate_decision": gate.get("decision"),
            "state": result.get("state") or run.get("state"),
            "error": run.get("error"),
        }

    def _prune(self) -> None:
        while len(self._order) > self._max_keep:
            old = self._order.popleft()
            self._runs.pop(old, None)

    def submit(self, client_ip: str) -> dict:
        config = self.config
        if not config.enabled:
            raise LiveError(503, "live runs are disabled on this deployment")
        target, manifest, snapshot = load_target(config.target)
        now = time.monotonic()
        day = time.strftime("%Y-%m-%d", time.gmtime())
        with self._lock:
            if self._active is not None:
                raise LiveError(409, "a live run is already in progress; retry when it finishes")
            if day != self._day:
                self._day, self._day_count = day, 0
            if config.daily_runs and self._day_count >= config.daily_runs:
                raise LiveError(429, "daily live-run cap reached; use the preserved evidence pages")
            bucket = self._ip_hits.setdefault(str(client_ip or "unknown"), deque())
            cutoff = now - _IP_WINDOW_S
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if config.runs_per_ip_hour and len(bucket) >= config.runs_per_ip_hour:
                raise LiveError(429, "per-IP live-run quota reached; retry later")
            if len(self._ip_hits) > 2048:
                self._ip_hits.clear()
            bucket.append(now)
            self._day_count += 1
            run_id = uuid.uuid4().hex[:12]
            run = {
                "run_id": run_id, "status": "queued", "stage": "queued",
                "target": target["id"], "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "finished_at": None, "elapsed_s": None, "error": None,
                "events": [], "result": None, "model_calls": 0,
                "trace": [], "state": None,
            }
            self._runs[run_id] = run
            self._order.append(run_id)
            self._active = run_id
            self._prune()
        thread = threading.Thread(
            target=self._execute, args=(run_id, target, manifest, snapshot), daemon=True,
        )
        thread.start()
        return {"run_id": run_id, "status": "queued", "target": target["id"]}

    def get(self, run_id: str) -> dict:
        if not RUN_ID_RE.fullmatch(run_id or ""):
            raise LiveError(404, "unknown run id")
        with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                raise LiveError(404, "run not found or expired")
            return {
                **self._summary(run),
                "events": list(run["events"]),
                "result": run["result"],
                "trace": list(run["trace"]),
                "verification": run.get("verification"),
            }

    def _execute(self, run_id: str, target: dict, manifest: dict, snapshot: Path) -> None:
        config = self.config
        started = time.time()

        def on_event(event: dict) -> None:
            with self._lock:
                run = self._runs.get(run_id)
                if run is None:
                    return
                if len(run["events"]) < 80:
                    clean = evidence.sanitize_public(event)
                    run["events"].append(clean)
                    run["trace"].append(clean)
                ev = event.get("event")
                if ev == "model_call":
                    run["stage"] = f"{event.get('role')} call {event.get('call_id')}"
                    run["model_calls"] = run.get("model_calls", 0) + 1
                elif ev == "handoff_accepted":
                    run["stage"] = f"{event.get('role')} handoff accepted"
                elif ev == "handoff_rejected":
                    run["stage"] = f"{event.get('role')} handoff rejected (schema retry)"
                elif ev == "repair_apply_rejected":
                    run["stage"] = "repair edit rejected (retry round)"
                elif ev == "adversarial_review":
                    run["stage"] = f"adversarial review {event.get('decision')}"

        def set_stage(stage: str) -> None:
            with self._lock:
                run = self._runs.get(run_id)
                if run is not None:
                    run["stage"] = stage

        with self._lock:
            self._runs[run_id]["status"] = "running"
        work_dir = Path(tempfile.mkdtemp(prefix="fb-live-"))
        previous_image = rg.SANDBOX_IMAGE
        try:
            backend = config.test_isolation
            sandbox_image_id = "process-isolation"
            if backend in ("docker", "auto"):
                try:
                    rg.SANDBOX_IMAGE = config.sandbox_image
                    sandbox_image_id = rg._sandbox_image_id()
                    backend = "docker"
                except rg.RepoGuardError as exc:
                    if backend == "docker":
                        raise AgenticError(
                            "Docker live test isolation was requested but is unavailable: "
                            + str(exc)[:200]
                        )
                    backend = "process"
            if backend == "process":
                rg.SANDBOX_IMAGE = "process-isolation (live run)"
            oracle_repo = work_dir / "oracle"
            set_stage("materializing pinned snapshot")
            oracle_commit = materialize_snapshot(snapshot, oracle_repo)

            def pytest_adapter(clone, tests, *, image_id="", pythonpath="src",
                               extra_pythonpath=None, timeout_s=60.0, pids_limit=None):
                return self._pytest_runner(
                    clone, tests, pythonpath=pythonpath or "src",
                    extra_pythonpath=extra_pythonpath, timeout_s=timeout_s,
                    pids_limit=pids_limit, isolation=backend,
                )

            runner = self._runner_factory(work_dir, target, config, on_event)
            set_stage("baseline reproduction")
            run_dir = work_dir / "run"
            case = run_agentic_repair(
                target=target, baseline=manifest.get("baseline") or {}, oracle_repo=oracle_repo,
                oracle_commit=oracle_commit, work_root=run_dir,
                run_sandbox_pytest=pytest_adapter, runner=runner,
                image_id=sandbox_image_id, gate_isolation=backend,
            )
            accepted = case.get("accepted")
            if isinstance(accepted, dict):
                patch_file = run_dir / "patches" / f"round-{accepted.get('round')}.patch"
                if patch_file.is_file():
                    accepted["patch"] = patch_file.read_text(encoding="utf-8")
            runner_kind = str(getattr(runner, "runner_kind", "") or "gemini-http")
            is_stub = bool(getattr(runner, "is_stub", False)) or "stub" in runner_kind.lower()
            if is_stub and "stub" not in runner_kind.lower():
                runner_kind = "stub-deterministic"
            case["source_repo_changed"] = False
            case["approved"] = False
            case["stub"] = is_stub
            case["execution"] = {
                "mode": "stub-deterministic" if is_stub else "hosted-model",
                "runner": runner_kind,
                "real_model_calls": not is_stub,
            }
            case["model_calls"] = runner.calls_started
            # One completion timestamp for the wrapper, public result, archive, and cache so
            # they can never disagree by a second.
            finished_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            elapsed_s = round(time.time() - started, 2)
            case["finished_at"] = finished_at
            case["total_runtime_s"] = elapsed_s
            case["runner"] = runner_kind
            case["live"] = not is_stub
            case["limitations"] = _live_limitations(backend)
            model_info = case.get("model") or {}
            model_info["requested"] = "live per-role model assignment"
            model_info["fallback_reason"] = (
                "Each role used a configured hosted model over HTTPS with read-only repository "
                "tools: " + ", ".join(f"{r}={m}" for r, m in config.role_models.items())
                + ". All roles ran through the same Firebreak orchestrator and provider."
            )
            if is_stub:
                model_info["billing_note"] = (
                    "Deterministic stub run: no hosted model was called. This result is not "
                    "a real model execution."
                )
                model_info["fallback_reason"] = (
                    "Stub runner used by a local script or test; no network and no real model calls."
                )
                model_info["effective_models"] = {}
                model_info["stub"] = True
            else:
                model_info["billing_note"] = (
                    "Per-role model separation within one provider; not independent multi-vendor "
                    "validation or a third-party audit."
                )
                model_info["effective_models"] = {
                    role: runner.model_for(role) for role in ("diagnosis", "repair", "review")
                }
                model_info["stub"] = False
            model_info["fallbacks_used"] = sum(
                1 for event in getattr(runner, "events", []) if event.get("event") == "model_fallback"
            )
            case["model"] = model_info
            with self._lock:
                run = self._runs.get(run_id)
                trace = list(run["trace"]) if run else []
                if run is not None:
                    run["state"] = case.get("state")
            public = _public_case(case, trace, target)
            if config.archive_dir:
                try:
                    archive = Path(config.archive_dir) / run_id
                    archive.mkdir(parents=True, exist_ok=True)
                    (archive / "case.json").write_text(
                        json.dumps(evidence.sanitize_public(case), indent=2, default=str) + "\n",
                        encoding="utf-8",
                    )
                    (archive / "public.json").write_text(
                        json.dumps(public, indent=2, default=str) + "\n", encoding="utf-8",
                    )
                    shutil.copytree(run_dir, archive / "run", dirs_exist_ok=True)
                    shutil.copytree(work_dir / "runner", archive / "runner", dirs_exist_ok=True)
                except OSError:
                    pass
            with self._lock:
                run = self._runs.get(run_id)
                if run is not None:
                    run["result"] = public
                    run["state"] = case.get("state")
                    run["status"] = "completed" if case.get("state") else "failed"
                    run["stage"] = "completed"
                    run["finished_at"] = finished_at
                    run["elapsed_s"] = elapsed_s
                    run["model_calls"] = runner.calls_started
                    if (not is_stub and run["status"] == "completed"
                            and case.get("state") == "AWAITING_APPROVAL"):
                        self._last_success = {
                            "run_id": run_id,
                            "source": "memory",
                            "started_at": case.get("started_at"),
                            "finished_at": finished_at,
                            "total_runtime_s": elapsed_s,
                            "elapsed_s": elapsed_s,
                            "result": public,
                        }
                    if self._active == run_id:
                        self._active = None
        except (AgenticError, AgentCallFailed, LiveError) as exc:
            self._fail(run_id, str(exc)[:400], started)
            self._archive_failure(run_id, work_dir)
        except Exception as exc:  # defensive: never leave the single slot locked
            self._fail(run_id, f"internal error: {type(exc).__name__}: {str(exc)[:200]}", started)
            self._archive_failure(run_id, work_dir)
        finally:
            rg.SANDBOX_IMAGE = previous_image
            shutil.rmtree(work_dir, ignore_errors=True)
            with self._lock:
                if self._active == run_id:
                    self._active = None

    def _archive_failure(self, run_id: str, work_dir: Path) -> None:
        if not self.config.archive_dir:
            return
        try:
            archive = Path(self.config.archive_dir) / run_id
            archive.mkdir(parents=True, exist_ok=True)
            for name in ("run", "runner"):
                source = work_dir / name
                if source.is_dir():
                    shutil.copytree(source, archive / name, dirs_exist_ok=True)
        except OSError:
            pass

    def _fail(self, run_id: str, message: str, started: float) -> None:
        with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                return
            run["status"] = "failed"
            run["stage"] = "failed"
            run["error"] = evidence.sanitize_public(message)
            run["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            run["elapsed_s"] = round(time.time() - started, 2)
            if self._active == run_id:
                self._active = None
