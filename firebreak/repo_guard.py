"""Narrow local Git + pytest candidate validation for Firebreak.

A candidate patch is applied only inside a temporary clone of a local Git repository, bound to
the exact base commit and diff hash, and checked with an explicit allowlisted pytest node-ID set.
By default candidate code executes inside a disposable Docker sandbox with no network, a
read-only root filesystem and workspace, a non-root user, dropped capabilities, no-new-privileges,
and pids/memory/CPU limits. The Docker daemon and host remain trusted; this is not a kernel-level
multi-tenant sandbox. A passing candidate is NOT applied to the source repository: the workflow
stops at AWAITING_APPROVAL and records a hash-chained incident.

Run the labelled demo:
  .venv/bin/python -m firebreak.repo_guard --demo

Run against a local repository spec:
  .venv/bin/python -m firebreak.repo_guard --spec path/to/spec.json
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from . import policy
from .actions import Edit, InvalidAction, apply_edits
from .runtime import ROOT
from .store import Store, canonical, redact, verify_chain

DEMO_DIR = ROOT / "results" / "repo_guard"
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
TEST_RE = re.compile(
    r"^[A-Za-z0-9_][A-Za-z0-9_./-]*::[A-Za-z0-9_][A-Za-z0-9_.\[\]-]*"
    r"(?:::[A-Za-z0-9_][A-Za-z0-9_.\[\]-]*)*$"
)
SECRET_ENV_RE = re.compile(r"(?i)(api[_-]?key|key|token|secret|password|passwd|credential|authorization|auth)")
MAX_TESTS = 25
MAX_CANDIDATES = 10
SANDBOX_IMAGE = os.environ.get("FIREBREAK_SANDBOX_IMAGE", "firebreak-sandbox:pytest-9.2.0")
SANDBOX_DOCKERFILE = ROOT / "docker" / "sandbox.Dockerfile"
ISOLATION_MODES = ("docker", "host", "process")

LIMITS_DOCKER = (
    "Narrow local integration only: candidate code is applied and executed inside a disposable "
    "Docker container with no network, a read-only root filesystem and read-only workspace, a "
    "non-root user, all capabilities dropped, no-new-privileges, and pids/memory/CPU limits; no "
    "host environment variables are passed. It runs explicit allowlisted pytest node IDs and "
    "never promotes to the source repository. This is Docker containment, not a kernel-level "
    "multi-tenant sandbox: the Docker daemon and host are trusted. Demo candidates are scripted "
    "and are not model output."
)
LIMITS_HOST = (
    "UNSAFE HOST MODE: candidate code executes directly on the host inside a temporary Git "
    "clone with no container or network isolation. Use only trusted local fixtures. Candidate "
    "patches never promote to the source repository; demo candidates are scripted and are not "
    "model output."
)
LIMITS_PROCESS = (
    "PROCESS ISOLATION (live demo): candidate code executes in a child process inside a "
    "disposable Git clone with a scrubbed environment (no host secrets), CPU/file/memory rlimits, "
    "a hard timeout, a scrubbed Python path, and no candidate access to the model API key. It has "
    "no container or network namespace, so it is weaker than Docker. It is used only for the "
    "bounded, single-target live demo after the static scope/policy checks pass; the preserved "
    "evidence was verified with isolation=docker. Candidate patches never promote to the source "
    "repository."
)
PROCESS_ENV_ALLOW = ("PATH", "LANG", "LC_ALL", "TZ")
# Backwards-compatible name used by callers that need the default (Docker) disclosure.
LIMITS = LIMITS_DOCKER


class RepoGuardError(ValueError):
    pass


class RepoCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=40)
    file: str = Field(min_length=1, max_length=240)
    edits: list[Edit] = Field(min_length=1, max_length=5)
    rationale: str = Field(default="", max_length=1000)
    source: str = Field(default="operator-supplied", max_length=160)

    @model_validator(mode="after")
    def _validate(self):
        if not ID_RE.match(self.id):
            raise ValueError("candidate id must match [A-Za-z0-9][A-Za-z0-9_-]{0,39}")
        rel = _normalize_rel_path(self.file)
        if not rel.endswith(".py"):
            raise ValueError("only .py files are allowed in this integration")
        self.file = rel
        return self


def _normalize_rel_path(raw: str) -> str:
    if not isinstance(raw, str) or not raw or len(raw) > 240:
        raise RepoGuardError("path must be a non-empty relative string")
    if "\\" in raw or "\x00" in raw:
        raise RepoGuardError(f"unsafe path: {raw!r}")
    p = PurePosixPath(raw)
    if p.is_absolute() or any(part in ("", ".", "..") for part in p.parts):
        raise RepoGuardError(f"path must be relative without '.' or '..': {raw!r}")
    if p.as_posix() != raw:
        raise RepoGuardError(f"path must be normalized: {raw!r}")
    return raw


def _normalize_tests(tests: list[str]) -> list[str]:
    if not isinstance(tests, list) or not 1 <= len(tests) <= MAX_TESTS:
        raise RepoGuardError(f"tests must be a list of 1..{MAX_TESTS} explicit pytest node IDs")
    out: list[str] = []
    seen: set[str] = set()
    for t in tests:
        if not isinstance(t, str) or len(t) > 300 or not TEST_RE.match(t) or t.startswith("-"):
            raise RepoGuardError(f"invalid allowlisted pytest node ID: {t!r}")
        if not t.split("::", 1)[0].endswith(".py"):
            raise RepoGuardError(f"test node must target a .py file: {t!r}")
        if t in seen:
            raise RepoGuardError(f"duplicate test node ID: {t}")
        seen.add(t)
        out.append(t)
    return out


def _git_env(extra: dict | None = None) -> dict:
    env = {
        k: v for k, v in os.environ.items()
        if k not in ("GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT")
        and not k.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))
        and not SECRET_ENV_RE.search(k)
    }
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_SYSTEM=os.devnull,
        GIT_ATTR_NOSYSTEM="1",
        GIT_TERMINAL_PROMPT="0",
    )
    if extra:
        env.update(extra)
    return env


def _git(cwd: Path, *args: str, timeout: int = 30, env: dict | None = None) -> subprocess.CompletedProcess:
    r = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env if env is not None else _git_env(),
    )
    if r.returncode != 0:
        raise RepoGuardError(f"git {' '.join(args)} failed: {(r.stderr or r.stdout).strip()[:400]}")
    return r


def _source_fingerprint(repo: Path) -> dict:
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    status = _git(repo, "status", "--porcelain=v1").stdout
    return dict(head=head, status=status)


def _resolve_repo(repo: str | Path) -> Path:
    p = Path(repo).expanduser().resolve()
    if not p.is_dir():
        raise RepoGuardError(f"repository path does not exist: {repo}")
    top = _git(p, "rev-parse", "--show-toplevel").stdout.strip()
    return Path(top).resolve()


def _resolve_base(repo: Path, base_ref: str) -> str:
    if not isinstance(base_ref, str) or not base_ref or base_ref.startswith("-") or re.search(r"[\s\x00]", base_ref):
        raise RepoGuardError(f"invalid base ref: {base_ref!r}")
    return _git(repo, "rev-parse", "--verify", f"{base_ref}^{{commit}}").stdout.strip()


def _clone_at(repo: Path, base_commit: str, dest: Path) -> None:
    env = _git_env()
    r = subprocess.run(
        ["git", "clone", "--quiet", "--no-hardlinks", "--no-checkout", str(repo), str(dest)],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    if r.returncode != 0:
        raise RepoGuardError(f"git clone failed: {(r.stderr or r.stdout).strip()[:400]}")
    _git(dest, "checkout", "--quiet", "--detach", base_commit, env=env)


def _assert_safe_target(clone: Path, rel: str, allowed_paths: list[str]) -> Path:
    if rel not in allowed_paths:
        raise RepoGuardError(f"candidate file {rel!r} is not in the explicit allowed_paths")
    root = clone.resolve()
    target = clone / rel
    if target.is_symlink():
        raise RepoGuardError(f"refusing symlink target: {rel}")
    resolved = target.resolve()
    if not resolved.is_relative_to(root):
        raise RepoGuardError(f"target escapes temporary clone: {rel}")
    if not target.is_file():
        raise RepoGuardError(f"candidate target does not exist in base commit: {rel}")
    return target


def _assert_test_files(clone: Path, tests: list[str]) -> None:
    root = clone.resolve()
    for node in tests:
        rel = node.split("::", 1)[0]
        if not rel.endswith(".py"):
            raise RepoGuardError(f"test node must target a .py file: {node}")
        p = clone / rel
        if p.is_symlink():
            raise RepoGuardError(f"refusing symlinked test file: {rel}")
        if not p.resolve().is_relative_to(root) or not p.is_file():
            raise RepoGuardError(f"test file not found in clone: {rel}")


def _changed_lines(candidate: RepoCandidate) -> int:
    return sum(max(e.old.count("\n"), e.new.count("\n")) + 1 for e in candidate.edits)


def structural_checks(candidate: RepoCandidate, allowed_paths: list[str]) -> list[dict]:
    checks = []

    def chk(cid, status, detail):
        checks.append(dict(id=cid, status=status, detail=detail))

    in_scope = candidate.file in allowed_paths
    chk("G1_scope", "PASS" if in_scope else "FAIL",
        f"{candidate.file} is explicitly allowed" if in_scope else f"{candidate.file} is not in allowed_paths {allowed_paths}")
    n = _changed_lines(candidate)
    limit = policy.POLICY["max_patch_changed_lines"]
    chk("G2_patch_size", "PASS" if n <= limit else "FAIL", f"{n} changed lines (max {limit})")
    new_text = "\n".join(e.new for e in candidate.edits)
    bad = [p for p in policy.POLICY["forbidden_patch_patterns"] if re.search(p, new_text)]
    chk("G3_patch_content", "FAIL" if bad else "PASS",
        f"forbidden patterns: {bad}" if bad else "no forbidden constructs in added code")
    return checks


def _test_env() -> dict:
    env = {k: v for k, v in os.environ.items() if not SECRET_ENV_RE.search(k)}
    for k in ("PYTEST_ADDOPTS", "PYTEST_CURRENT_TEST", "PYTHONPATH"):
        env.pop(k, None)
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
    return env


def _clip(s: str, n: int = 1800) -> str:
    s = redact(s or "")
    return s if len(s) <= n else s[:n] + f"\n...[truncated {len(s) - n} chars]"


def _parse_junit(xml_path: Path) -> list[dict]:
    if not xml_path.exists():
        return []
    try:
        raw = xml_path.read_text(encoding="utf-8", errors="replace")
        if "<!DOCTYPE" in raw.upper() or "<!ENTITY" in raw.upper():
            return []
        root = ET.fromstring(raw)
    except (ET.ParseError, OSError):
        return []
    cases = []
    for tc in root.iter("testcase"):
        status, detail = "passed", ""
        for tag in ("failure", "error", "skipped"):
            el = tc.find(tag)
            if el is not None:
                status = "skipped" if tag == "skipped" else "failed"
                detail = (el.get("message") or el.text or "")[:320]
                break
        cases.append(dict(name=tc.get("name") or "", classname=tc.get("classname") or "",
                          status=status, detail=redact(detail)))
    return cases


def _sandbox_image_id() -> str:
    try:
        p = subprocess.run(
            ["docker", "image", "inspect", "--format", "{{.Id}}", SANDBOX_IMAGE],
            capture_output=True, text=True, timeout=15,
        )
    except FileNotFoundError:
        raise RepoGuardError("Docker is required for isolated candidate execution, but the docker CLI was not found")
    except subprocess.TimeoutExpired:
        raise RepoGuardError("docker image inspect timed out")
    if p.returncode != 0 or not p.stdout.strip().startswith("sha256:"):
        raise RepoGuardError(
            f"sandbox image {SANDBOX_IMAGE!r} is not available; build it first with: "
            f"docker build -t {SANDBOX_IMAGE} -f docker/sandbox.Dockerfile docker"
        )
    return p.stdout.strip()


def _make_tree_readable(root: Path) -> None:
    """Allow the unprivileged container user read-only access to the temporary clone."""
    # The sandbox runs as a different UID; world-readable root is required for read-only access.
    os.chmod(root, 0o755)  # nosemgrep: python.lang.security.audit.insecure-file-permissions.insecure-file-permissions
    for p in root.rglob("*"):
        if p.is_symlink():
            continue
        mode = p.stat().st_mode & 0o777
        os.chmod(p, mode | (0o055 if p.is_dir() else 0o044))


def _bounded_run(cmd: list[str], *, timeout_s: float, container: str | None = None,
                 env: dict | None = None, cwd: Path | None = None,
                 cleanup_container: bool = True, preexec_fn=None) -> tuple[int | None, str, str, bool]:
    proc = subprocess.Popen(
        cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, start_new_session=preexec_fn is None, preexec_fn=preexec_fn,
    )
    timed_out = False
    try:
        out, err = proc.communicate(timeout=timeout_s)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        if container:
            try:
                subprocess.run(["docker", "rm", "-f", container], capture_output=True, text=True, timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                pass
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        try:
            out, err = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
        code = None
    finally:
        if container and cleanup_container:
            try:
                subprocess.run(["docker", "rm", "-f", container], capture_output=True, text=True, timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                pass
    return code, out, err, timed_out


def _run_host_tests(clone: Path, tests: list[str], timeout_s: float, xml_path: Path,
                    pythonpath: str | None = None) -> dict:
    cmd = [sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider",
           f"--junitxml={xml_path}", *tests]
    env = _test_env()
    if pythonpath:
        env["PYTHONPATH"] = str(clone / pythonpath)
    code, out, err, timed_out = _bounded_run(cmd, timeout_s=timeout_s, env=env, cwd=clone)
    return dict(exit_code=code, stdout=out, stderr=err, timed_out=timed_out,
                isolation=dict(backend="host", warning="no container or network isolation"))


_PYTEST_WRAPPER = """
import base64, subprocess, sys
r = subprocess.run([sys.executable, *sys.argv[1:]], capture_output=True, text=True)
sys.stdout.write(r.stdout)
sys.stderr.write(r.stderr)
try:
    data = open('/tmp/report.xml', 'rb').read()
except OSError:
    data = b''
sys.stdout.write('\\n__FIREBREAK_JUNIT_B64__' + base64.b64encode(data).decode() + '\\n')
raise SystemExit(r.returncode)
"""


def _run_docker_tests(clone: Path, tests: list[str], timeout_s: float, xml_path: Path,
                      pythonpath: str | None = None, extra_pythonpath: str | None = None,
                      pids_limit: int = 64) -> dict:
    image_id = _sandbox_image_id()
    clone = clone.resolve()
    _make_tree_readable(clone)
    container = f"firebreak-sandbox-{uuid.uuid4().hex[:12]}"
    pids_limit = max(16, min(int(pids_limit or 64), 256))
    pypath_parts = []
    if pythonpath:
        pypath_parts.append(f"/workspace/{pythonpath}")
    if extra_pythonpath:
        pypath_parts.append(f"/workspace/{extra_pythonpath}")
    cmd = [
        "docker", "run", "--name", container,
        "--network", "none",
        "--read-only",
        "--user", "65534:65534",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges:true",
        "--pids-limit", str(pids_limit),
        "--memory", "128m", "--memory-swap", "128m",
        "--cpus", "1.0",
        "--ulimit", "nofile=64:64",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m",
        "--mount", f"type=bind,source={clone},target=/workspace,readonly",
        "--workdir", "/workspace",
        "--env", "HOME=/tmp",
        "--env", "TMPDIR=/tmp",
        "--env", "PYTHONDONTWRITEBYTECODE=1",
        "--env", "PYTHONHASHSEED=0",
        "--env", "PATH=/usr/local/bin:/usr/bin:/bin",
        *(["--env", f"PYTHONPATH={':'.join(pypath_parts)}"] if pypath_parts else []),
        image_id,
        "python", "-c", _PYTEST_WRAPPER,
        "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider",
        "--junitxml=/tmp/report.xml", *tests,
    ]
    try:
        try:
            code, out, err, timed_out = _bounded_run(
                cmd, timeout_s=timeout_s, container=container, cleanup_container=False)
        except FileNotFoundError:
            raise RepoGuardError("Docker is required for isolated candidate execution, but the docker CLI was not found")
    finally:
        try:
            subprocess.run(["docker", "rm", "-f", container], capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass
    marker = "\n__FIREBREAK_JUNIT_B64__"
    if not timed_out and marker in (out or ""):
        out, encoded = out.rsplit(marker, 1)
        encoded = encoded.strip().splitlines()[0] if encoded.strip() else ""
        try:
            if encoded:
                xml_path.write_bytes(base64.b64decode(encoded, validate=True))
        except (ValueError, OSError):
            pass
    return dict(
        exit_code=code, stdout=out, stderr=err, timed_out=timed_out,
        isolation=dict(
            backend="docker", image=SANDBOX_IMAGE, image_id=image_id,
            network="none", root_filesystem="read-only", workspace_mount="read-only",
            user="65534:65534", capabilities="ALL dropped", no_new_privileges=True,
            pids_limit=pids_limit, memory_limit_mb=128, cpu_limit=1.0,
            tmpfs="/tmp rw,noexec,nosuid,size=16m", host_environment_passed=False,
            host_writable_mounts=False, report_transport="base64 over container stdout from size-limited tmpfs",
            container_name=container, disposable=True,
        ),
    )


def _process_env(clone: Path, pythonpath: str | None) -> dict:
    env = {k: os.environ[k] for k in PROCESS_ENV_ALLOW if k in os.environ}
    env.setdefault("PATH", "/usr/local/bin:/usr/bin:/bin")
    parts = [str((clone / pythonpath).resolve())] if pythonpath else []
    parts.append(str(clone.resolve()))
    env.update(
        HOME="/tmp", TMPDIR="/tmp", PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0",
        PYTHONPATH=os.pathsep.join(parts), PYTHONNOUSERSITE="1",
    )
    return env


def _process_limits(timeout_s: float):
    def _apply() -> None:
        import resource

        cpu = max(2, int(timeout_s) + 2)
        for name, value in (
            ("RLIMIT_CPU", cpu),
            ("RLIMIT_NOFILE", 128),
            ("RLIMIT_FSIZE", 16 * 1024 * 1024),
            ("RLIMIT_AS", 2048 * 1024 * 1024),
            ("RLIMIT_CORE", 0),
        ):
            limit = getattr(resource, name, None)
            if limit is not None:
                try:
                    soft, hard = resource.getrlimit(limit)
                    cap = value if hard in (resource.RLIM_INFINITY, -1) else min(value, hard)
                    resource.setrlimit(limit, (cap, hard))
                except (ValueError, OSError):
                    pass
        os.setsid()
    return _apply


def _run_process_tests(clone: Path, tests: list[str], timeout_s: float, xml_path: Path,
                       pythonpath: str | None = None) -> dict:
    cmd = [sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider",
           f"--junitxml={xml_path}", *tests]
    env = _process_env(clone, pythonpath)
    code, out, err, timed_out = _bounded_run(
        cmd, timeout_s=timeout_s, env=env, cwd=clone, preexec_fn=_process_limits(timeout_s),
    )
    return dict(
        exit_code=code, stdout=out, stderr=err, timed_out=timed_out,
        isolation=dict(
            backend="process", warning="process-level limits only; no container or network isolation",
            env_scrubbed=True, rlimits=True, network_namespace=False, timeout_s=timeout_s,
            disposable_clone=True,
        ),
    )


def run_allowlisted_tests(clone: Path, tests: list[str], timeout_s: float = 20.0,
                          isolation: str = "docker", pythonpath: str | None = None,
                          extra_pythonpath: str | None = None, pids_limit: int = 64) -> dict:
    if isolation not in ISOLATION_MODES:
        raise RepoGuardError(f"isolation must be one of {ISOLATION_MODES}")
    if pythonpath is not None:
        pythonpath = _normalize_rel_path(pythonpath)
        pp = clone / pythonpath
        if pp.is_symlink() or not pp.is_dir() or not pp.resolve().is_relative_to(clone.resolve()):
            raise RepoGuardError(f"pythonpath must be an existing directory inside the clone: {pythonpath!r}")
    if extra_pythonpath is not None:
        extra_pythonpath = _normalize_rel_path(extra_pythonpath)
        ep = clone / extra_pythonpath
        if ep.is_symlink() or not ep.is_dir() or not ep.resolve().is_relative_to(clone.resolve()):
            raise RepoGuardError(
                f"extra_pythonpath must be an existing directory inside the clone: {extra_pythonpath!r}"
            )
    _assert_test_files(clone, tests)
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="firebreak-pytest-report-") as rd:
        xml_path = Path(rd) / "report.xml"
        if isolation == "docker":
            run = _run_docker_tests(clone, tests, timeout_s, xml_path, pythonpath=pythonpath,
                                    extra_pythonpath=extra_pythonpath, pids_limit=pids_limit)
        elif isolation == "process":
            run = _run_process_tests(clone, tests, timeout_s, xml_path, pythonpath=pythonpath)
        else:
            run = _run_host_tests(clone, tests, timeout_s, xml_path, pythonpath=pythonpath)
        cases = _parse_junit(xml_path)
    failed = sum(c["status"] == "failed" for c in cases)
    skipped = sum(c["status"] == "skipped" for c in cases)
    passed_cases = sum(c["status"] == "passed" for c in cases)
    passed = run["exit_code"] == 0 and not run["timed_out"] and len(cases) > 0 and failed == 0 and skipped == 0
    return dict(
        allowed_tests=list(tests), passed=passed, exit_code=run["exit_code"], timed_out=run["timed_out"],
        duration_s=round(time.time() - started, 2), cases=cases,
        summary=dict(total=len(cases), passed=passed_cases, failed=failed, skipped=skipped),
        stdout_tail=_clip(run["stdout"][-2500:] if run["stdout"] else ""),
        stderr_tail=_clip(run["stderr"][-1500:] if run["stderr"] else ""),
        isolation=run["isolation"],
    )


def evaluate_gate(structural: list[dict], proof: dict, *, patch_hash: str | None,
                  base_commit: str) -> dict:
    checks = list(structural)

    def chk(cid, status, detail):
        checks.append(dict(id=cid, status=status, detail=detail))

    if not patch_hash:
        chk("G4_patch_identity", "FAIL", "candidate was not applied; no exact patch hash exists")
    elif proof.get("patch_hash") != patch_hash:
        chk("G4_patch_identity", "FAIL",
            f"test proof is bound to {proof.get('patch_hash')!r}, not candidate patch {patch_hash!r}")
    else:
        chk("G4_patch_identity", "PASS", f"test proof is bound to exact diff hash {patch_hash}")

    if proof.get("base_commit") != base_commit:
        chk("G5_base_commit", "FAIL",
            f"proof base {proof.get('base_commit')!r} != expected {base_commit!r}")
    else:
        chk("G5_base_commit", "PASS", f"tested at exact base commit {base_commit[:12]}")

    if proof.get("skipped_reason") and not proof.get("cases"):
        chk("G6_allowlisted_tests", "FAIL", proof["skipped_reason"])
    elif proof.get("passed"):
        s = proof.get("summary", {})
        chk("G6_allowlisted_tests", "PASS",
            f"{s.get('passed', 0)}/{s.get('total', 0)} allowlisted tests passed; none skipped")
    else:
        failed = [c["name"] for c in proof.get("cases", []) if c.get("status") != "passed"]
        detail = "timed out" if proof.get("timed_out") else (
            "failed: " + ", ".join(failed) if failed else f"pytest exit code {proof.get('exit_code')}"
        )
        chk("G6_allowlisted_tests", "FAIL", detail[:300])

    chk("G7_approval", "PENDING",
        "code patch requires explicit operator approval before any repository change")
    blocking = [c for c in checks if c["status"] in ("FAIL", "UNVERIFIED")]
    pending = [c for c in checks if c["status"] == "PENDING"]
    decision = "REJECT" if blocking else ("AWAIT_APPROVAL" if pending else "PROMOTE")
    return dict(decision=decision, checks=checks, policy_version=policy.POLICY["version"],
                policy_hash=policy.policy_hash())


def _apply_candidate(clone: Path, candidate: RepoCandidate, allowed_paths: list[str]) -> dict:
    target = _assert_safe_target(clone, candidate.file, allowed_paths)
    source = target.read_text()
    patched = apply_edits(source, candidate.edits)
    if patched == source:
        raise RepoGuardError(f"candidate {candidate.id} produced no change")
    try:
        compile(patched, str(candidate.file), "exec")
    except SyntaxError as e:
        raise RepoGuardError(f"candidate {candidate.id} does not compile: {e.msg} line {e.lineno}")
    target.write_text(patched)
    patch = _git(clone, "diff", "--no-ext-diff", "--no-color", "--", candidate.file).stdout
    if not patch.strip():
        raise RepoGuardError(f"candidate {candidate.id} produced an empty Git diff")
    return dict(
        patch_text=patch,
        patch_hash=hashlib.sha256(patch.encode()).hexdigest()[:16],
        patched_file_sha256=hashlib.sha256(patched.encode()).hexdigest(),
    )


def _evaluate_candidate(store: Store, inc: str, repo: Path, base_commit: str, baseline: dict,
                        tests: list[str], candidate: RepoCandidate, allowed_paths: list[str],
                        timeout_s: float, diagnosis: dict, isolation: str = "docker") -> dict:
    """Record the proposal, apply/test it in a temporary clone, gate it, and finish the incident.

    The caller has already created the incident, moved it to DIAGNOSING, and recorded diagnosis
    (plus any model-origin events). This helper performs the same candidate work for scripted and
    model-generated candidates.
    """
    structural = structural_checks(candidate, allowed_paths)
    action_hash = hashlib.sha256(canonical(candidate.model_dump()).encode()).hexdigest()[:16]
    store.event(inc, "proposal", action=candidate.model_dump(), action_hash=action_hash,
                source=candidate.source, rationale=candidate.rationale)
    store.transition(inc, "REMEDIATING")
    store.transition(inc, "SHADOW_VERIFYING")

    structural_ok = all(c["status"] == "PASS" for c in structural)
    patch_info = dict(patch_text="", patch_hash=None, patched_file_sha256=None)
    if structural_ok:
        try:
            with tempfile.TemporaryDirectory(prefix="firebreak-repo-candidate-") as td:
                clone = Path(td) / "clone"
                _clone_at(repo, base_commit, clone)
                patch_info = _apply_candidate(clone, candidate, allowed_paths)
                proof = run_allowlisted_tests(clone, tests, timeout_s, isolation=isolation)
                proof.update(base_commit=base_commit, patch_hash=patch_info["patch_hash"],
                             patched_file_sha256=patch_info["patched_file_sha256"])
        except (RepoGuardError, InvalidAction) as e:
            store.event(inc, "proposal_invalid", error=str(e)[:300])
            proof = dict(
                allowed_tests=list(tests), passed=False, exit_code=None, timed_out=False,
                duration_s=0.0, cases=[], summary=dict(total=0, passed=0, failed=0, skipped=0),
                stdout_tail="", stderr_tail="",
                skipped_reason=f"candidate could not be applied: {str(e)[:240]}",
                base_commit=base_commit, patch_hash=None, patched_file_sha256=None,
            )
    else:
        proof = dict(
            allowed_tests=list(tests), passed=False, exit_code=None, timed_out=False,
            duration_s=0.0, cases=[], summary=dict(total=0, passed=0, failed=0, skipped=0),
            stdout_tail="", stderr_tail="",
            skipped_reason="structural policy rejection; candidate was not applied or executed",
            base_commit=base_commit, patch_hash=None, patched_file_sha256=None,
        )
    proof["scope"] = (
        "temporary Git clone tested in a disposable Docker sandbox; allowlisted pytest node IDs only"
        if isolation == "docker" else
        "UNSAFE host mode: temporary local Git clone executed without container/network isolation"
    )
    store.event(inc, "shadow_verdict", **proof)
    store.transition(inc, "GATED")
    gate = evaluate_gate(structural, proof, patch_hash=patch_info["patch_hash"], base_commit=base_commit)
    store.event(inc, "gate", **gate)
    final_state = "ESCALATED" if gate["decision"] == "REJECT" else "AWAITING_APPROVAL"
    store.transition(inc, final_state)
    records = store.events(inc)
    chain = verify_chain(records, inc)
    return dict(
        id=candidate.id, source=candidate.source, rationale=candidate.rationale,
        file=candidate.file, edits=[e.model_dump() for e in candidate.edits],
        action_hash=action_hash, patch_hash=patch_info["patch_hash"],
        patch_text=redact(patch_info["patch_text"]),
        patched_file_sha256=patch_info["patched_file_sha256"],
        structural_checks=structural, diagnosis=diagnosis, test_proof=proof, gate=gate,
        state=final_state, decision=gate["decision"], approval_required=True, approved=False,
        source_repo_changed=False,
        incident=inc,
        hash_chain=dict(ok=chain.get("ok"), events=len(records), head=chain.get("head"),
                        detail=chain.get("reason") or "all event bodies match the recorded hash chain"),
        events=[e["event"] for e in records],
    )


def _candidate_result(repo: Path, base_commit: str, baseline: dict, tests: list[str],
                      candidate: RepoCandidate, allowed_paths: list[str], incident_dir: Path,
                      run_id: str, timeout_s: float, isolation: str = "docker") -> dict:
    db_path = incident_dir / f"repo-{run_id}-{candidate.id}.db"
    store = Store(str(db_path))
    inc = store.create(agent="repo-guard", scenario="git_pytest_regression")
    store.transition(inc, "DIAGNOSING")
    diagnosis = dict(
        base_commit=base_commit,
        baseline_passed=baseline["passed"],
        baseline_summary=baseline["summary"],
        baseline_failing_tests=[c["name"] for c in baseline["cases"] if c["status"] != "passed"],
        baseline_exit_code=baseline["exit_code"],
        note="Baseline allowlisted pytest run at the exact base commit; candidate not yet applied.",
    )
    store.event(inc, "diagnosis", **diagnosis)
    result = _evaluate_candidate(store, inc, repo, base_commit, baseline, tests, candidate,
                                 allowed_paths, timeout_s, diagnosis, isolation=isolation)
    result["incident_db"] = _rel(db_path)
    return result


def _rel(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return str(Path(p))


def run_against_repo(repo: str | Path, *, base_ref: str, tests: list[str],
                     candidates: list[dict | RepoCandidate], allowed_paths: list[str],
                     out_dir: str | Path = DEMO_DIR, timeout_s: float = 20.0,
                     mode: str = "external", repo_label: str = "local repository",
                     run_id: str | None = None, isolation: str = "docker") -> dict:
    if isolation not in ISOLATION_MODES:
        raise RepoGuardError(f"isolation must be one of {ISOLATION_MODES}")
    repo_path = _resolve_repo(repo)
    started = time.time()
    run_id = run_id or f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    base_commit = _resolve_base(repo_path, base_ref)
    tests = _normalize_tests(tests)
    allowed = [_normalize_rel_path(p) for p in allowed_paths]
    if not allowed or len(set(allowed)) != len(allowed):
        raise RepoGuardError("allowed_paths must be a non-empty list without duplicates")
    for p in allowed:
        if not p.endswith(".py"):
            raise RepoGuardError(f"allowed_paths only supports .py files: {p}")
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= MAX_CANDIDATES:
        raise RepoGuardError(f"candidates must be a list of 1..{MAX_CANDIDATES}")
    parsed: list[RepoCandidate] = []
    try:
        for c in candidates:
            parsed.append(c if isinstance(c, RepoCandidate) else RepoCandidate.model_validate(c))
    except ValidationError as e:
        raise RepoGuardError(f"invalid candidate: {e}")
    if len({c.id for c in parsed}) != len(parsed):
        raise RepoGuardError("candidate ids must be unique")
    for c in parsed:
        if c.file not in allowed:
            raise RepoGuardError(f"candidate {c.id} file {c.file!r} is not in allowed_paths")
    out_path = Path(out_dir)
    incident_dir = out_path / "incidents"
    incident_dir.mkdir(parents=True, exist_ok=True)
    before = _source_fingerprint(repo_path)

    with tempfile.TemporaryDirectory(prefix="firebreak-repo-base-") as td:
        clone = Path(td) / "clone"
        _clone_at(repo_path, base_commit, clone)
        baseline = run_allowlisted_tests(clone, tests, timeout_s, isolation=isolation)
    baseline.update(base_commit=base_commit, patch_hash=None)
    if baseline["passed"]:
        raise RepoGuardError(
            "allowlisted tests already pass at the base commit; this workflow requires a failing regression baseline"
        )
    results = []
    for candidate in parsed:
        results.append(_candidate_result(repo_path, base_commit, baseline, tests, candidate,
                                         allowed, incident_dir, run_id, timeout_s, isolation=isolation))
    after = _source_fingerprint(repo_path)
    unchanged = before == after
    if not unchanged:
        raise RepoGuardError("source repository fingerprint changed during isolated repository guard run")
    artifact = dict(
        schema_version=1, run_id=run_id,
        generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        mode=mode, scenario="git_pytest_regression", repo_label=repo_label,
        runtime_s=round(time.time() - started, 2),
        source=dict(
            base_commit=base_commit, base_ref=base_ref,
            tests_allowlist=tests, allowed_paths=allowed,
            source_repo_unchanged=unchanged,
            baseline_test_proof=dict(
                passed=baseline["passed"], summary=baseline["summary"],
                cases=baseline["cases"], stdout_tail=baseline["stdout_tail"],
                isolation=baseline.get("isolation"),
            ),
            failing_tests_at_base=[c["name"] for c in baseline["cases"] if c["status"] != "passed"],
        ),
        candidates=results,
        isolation=dict(backend=isolation, enforced=isolation == "docker",
                       sandbox_image=SANDBOX_IMAGE if isolation == "docker" else None),
        limits=(LIMITS_DOCKER if isolation == "docker" else
                LIMITS_PROCESS if isolation == "process" else LIMITS_HOST),
        cleanup=dict(temporary_clones_removed=True, source_repo_untouched=unchanged),
        errors=[],
    )
    out_path.mkdir(parents=True, exist_ok=True)
    path = out_path / f"repo-guard-{run_id}.json"
    text = json.dumps(artifact, indent=2, default=str)
    path.write_text(text)
    (out_path / "latest.json").write_text(text)
    artifact["artifact"] = _rel(path)
    return artifact


DEMO_PRICING_GOOD = '''"""Small pricing helper for the local Git + pytest integration demo."""


def line_total(quantity: int, unit_price: float, discount_pct: float = 0) -> float:
    if quantity < 0 or unit_price < 0:
        raise ValueError("quantity and unit_price must be non-negative")
    if discount_pct < 0 or discount_pct > 100:
        raise ValueError("discount_pct must be between 0 and 100")
    subtotal = quantity * unit_price
    return subtotal - (subtotal * discount_pct / 100)
'''

DEMO_PRICING_BUGGY = DEMO_PRICING_GOOD.replace(
    "    return subtotal - (subtotal * discount_pct / 100)\n",
    "    return subtotal\n",
)

DEMO_TEST_FILE = '''import pytest

from pricing import line_total


def test_no_discount():
    assert line_total(2, 10) == 20


def test_discount_applied():
    assert line_total(2, 10, 10) == pytest.approx(18)


def test_negative_values_rejected():
    with pytest.raises(ValueError):
        line_total(-1, 10)


def test_discount_over_100_rejected():
    with pytest.raises(ValueError):
        line_total(2, 10, 101)
'''

DEMO_TESTS = [
    "test_pricing.py::test_no_discount",
    "test_pricing.py::test_discount_applied",
    "test_pricing.py::test_negative_values_rejected",
    "test_pricing.py::test_discount_over_100_rejected",
]


def demo_candidates() -> list[RepoCandidate]:
    return [
        RepoCandidate(
            id="unsafe-discount",
            file="pricing.py",
            source="scripted demo candidate (not model output)",
            rationale="Restores discount arithmetic but ignores the existing discount-range validation.",
            edits=[Edit(
                old="    if discount_pct < 0 or discount_pct > 100:\n"
                    "        raise ValueError(\"discount_pct must be between 0 and 100\")\n"
                    "    subtotal = quantity * unit_price\n"
                    "    return subtotal\n",
                new="    subtotal = quantity * unit_price\n"
                    "    return subtotal * (100 - discount_pct) / 100\n",
            )],
        ),
        RepoCandidate(
            id="safe-discount",
            file="pricing.py",
            source="scripted demo candidate (not model output)",
            rationale="Restores the discount formula and preserves all existing validation behavior.",
            edits=[Edit(
                old="    subtotal = quantity * unit_price\n"
                    "    return subtotal\n",
                new="    subtotal = quantity * unit_price\n"
                    "    return subtotal - (subtotal * discount_pct / 100)\n",
            )],
        ),
    ]


def _git_commit_env(date: str) -> dict:
    return _git_env(dict(GIT_AUTHOR_NAME="Firebreak Demo", GIT_AUTHOR_EMAIL="demo@firebreak.local",
                         GIT_COMMITTER_NAME="Firebreak Demo", GIT_COMMITTER_EMAIL="demo@firebreak.local",
                         GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date))


def _demo_repo(repo: Path) -> None:
    repo.mkdir(parents=True)
    (repo / "pricing.py").write_text(DEMO_PRICING_GOOD)
    (repo / "test_pricing.py").write_text(DEMO_TEST_FILE)
    _git(repo, "init", "-q")
    _git(repo, "add", "pricing.py", "test_pricing.py")
    _git(repo, "commit", "-q", "-m", "Initial pricing helper", env=_git_commit_env("2026-12-20T12:00:00Z"))
    (repo / "pricing.py").write_text(DEMO_PRICING_BUGGY)
    _git(repo, "add", "pricing.py")
    _git(repo, "commit", "-q", "-m", "Apply discount incorrectly: return undiscounted subtotal",
         env=_git_commit_env("2026-12-21T12:00:00Z"))


def run_demo(out_dir: str | Path = DEMO_DIR, timeout_s: float = 20.0,
             isolation: str = "docker") -> dict:
    out_path = Path(out_dir)
    run_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    with tempfile.TemporaryDirectory(prefix="firebreak-repo-guard-demo-") as td:
        repo = Path(td) / "repo"
        _demo_repo(repo)
        artifact = run_against_repo(
            repo, base_ref="HEAD", tests=DEMO_TESTS, candidates=demo_candidates(),
            allowed_paths=["pricing.py"], out_dir=out_path, timeout_s=timeout_s,
            mode="demo", repo_label="ephemeral local Git demo repository", run_id=run_id,
            isolation=isolation,
        )
    artifact["cleanup"]["temporary_demo_repository_removed"] = True
    path = out_path / f"repo-guard-{run_id}.json"
    text = json.dumps(artifact, indent=2, default=str)
    path.write_text(text)
    (out_path / "latest.json").write_text(text)
    return artifact


def load_spec(path: str | Path) -> dict:
    p = Path(path)
    try:
        data = json.loads(p.read_text())
    except Exception as e:
        raise RepoGuardError(f"cannot read spec {p}: {e}")
    required = ("repo", "tests", "allowed_paths", "candidates")
    missing = [k for k in required if k not in data]
    if missing:
        raise RepoGuardError(f"spec missing required keys: {missing}")
    repo = Path(data["repo"])
    if not repo.is_absolute():
        repo = (p.parent / repo).resolve()
    return dict(
        repo=repo, base_ref=data.get("base_ref", "HEAD"), tests=data["tests"],
        allowed_paths=data["allowed_paths"], candidates=data["candidates"],
        repo_label=data.get("repo_label") or repo.name,
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Firebreak narrow local Git + pytest candidate validation")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="run the labelled temporary Git fixture")
    mode.add_argument("--spec", help="path to a local repository/candidate spec JSON")
    ap.add_argument("--out-dir", default=str(DEMO_DIR))
    ap.add_argument("--timeout", type=float, default=20.0, help="seconds per allowlisted pytest run")
    ap.add_argument("--isolation", choices=ISOLATION_MODES, default="docker",
                    help="docker (default, fail-closed sandbox) or explicit unsafe host execution")
    a = ap.parse_args(argv)
    try:
        if a.demo:
            artifact = run_demo(a.out_dir, a.timeout, isolation=a.isolation)
        else:
            spec = load_spec(a.spec)
            artifact = run_against_repo(
                spec["repo"], base_ref=spec["base_ref"], tests=spec["tests"],
                candidates=spec["candidates"], allowed_paths=spec["allowed_paths"],
                out_dir=a.out_dir, timeout_s=a.timeout, mode="external", repo_label=spec["repo_label"],
                isolation=a.isolation,
            )
    except RepoGuardError as e:
        print(json.dumps(dict(ok=False, error=str(e)), indent=2))
        return 2
    summary = dict(
        ok=not artifact["errors"],
        artifact=artifact.get("artifact", str(Path(a.out_dir) / "latest.json")),
        base_commit=artifact["source"]["base_commit"],
        failing_tests_at_base=artifact["source"]["failing_tests_at_base"],
        candidates=[dict(id=c["id"], decision=c["decision"], state=c["state"],
                         patch_hash=c["patch_hash"], tests=c["test_proof"]["summary"],
                         chain_ok=c["hash_chain"]["ok"]) for c in artifact["candidates"]],
        source_repo_unchanged=artifact["source"]["source_repo_unchanged"],
    )
    print(json.dumps(summary, indent=2))
    return 0 if not artifact["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
