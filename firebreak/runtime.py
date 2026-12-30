"""Environment runtime: prod and ephemeral shadow environments on Docker.

Each environment has its own network (fb-<env>), containers (fb-<env>-<service>), data dir and control dir
under runtime/<env>/. Only resources with the fb- prefix are ever created or removed.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import subprocess
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASES = ROOT / "target" / "releases"            # human-authored releases
GENERATED = ROOT / "runtime" / "releases"           # releases produced by remediation (patches)
IMAGE = os.environ.get("FIREBREAK_IMAGE", "python:3.14-slim")
SERVICES = ("inventory", "checkout")                # start order
PUBLIC = "checkout"                                 # the only service published on the host


class RuntimeError_(Exception):
    pass


def sh(*args: str, check: bool = True) -> str:
    p = subprocess.run(args, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError_(f"{' '.join(args[:3])}...: {p.stderr.strip()[:300]}")
    return p.stdout.strip()


_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def _segment(value: str, label: str) -> str:
    if not isinstance(value, str) or not _SEGMENT.fullmatch(value):
        raise RuntimeError_(f"invalid {label} {value!r}")
    return value


def release_dir(service: str, release: str) -> Path:
    service = _segment(service, "service")
    release = _segment(release, "release")
    for base in (RELEASES, GENERATED):
        d = base / service / release
        if (d / "app.py").exists():
            return d
    raise RuntimeError_(f"unknown release {service}/{release}")


@dataclass
class Spec:
    service: str
    release: str
    env: dict = field(default_factory=dict)

    def to_dict(self):
        return dict(service=self.service, release=self.release, env=dict(self.env))


class Environment:
    def __init__(self, name: str, port: int):
        if not name.replace("-", "").isalnum():
            raise ValueError("environment name must be alphanumeric/dashes")
        self.name, self.port = name, port
        self.dir = ROOT / "runtime" / name
        self.data, self.control = self.dir / "data", self.dir / "control"
        self.net = f"fb-{name}"

    # ---------------------------------------------------------------- state
    def _state_path(self):
        return self.dir / "state.json"

    def state(self) -> dict:
        p = self._state_path()
        return json.loads(p.read_text()) if p.exists() else {"specs": {}, "history": []}

    def _save(self, st):
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self._state_path().with_suffix(".tmp"); tmp.write_text(json.dumps(st, indent=1)); tmp.replace(self._state_path())

    # ---------------------------------------------------------------- lifecycle
    def container(self, service):
        return f"fb-{self.name}-{service}"

    def _run(self, spec: Spec):
        rd = release_dir(spec.service, spec.release)
        sh("docker", "rm", "-f", self.container(spec.service), check=False)
        args = ["docker", "run", "-d", "--name", self.container(spec.service), "--network", self.net,
                "--network-alias", spec.service, "--memory", "96m", "--cpus", "1.0",
                "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--pids-limit", "128",
                "--read-only", "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m",
                "--label", "firebreak=1", "--label", f"firebreak.env={self.name}",
                "--user", f"{os.getuid()}:{os.getgid()}",           # host-owned data files
                "-e", "PYTHONDONTWRITEBYTECODE=1",
                "-v", f"{rd}:/app:ro", "-e", f"RELEASE={spec.release}"]
        if spec.service == PUBLIC:
            args += ["-v", f"{self.data}:/data", "-p", f"127.0.0.1:{self.port}:8000"]
        else:
            args += ["-v", f"{self.control}:/control:ro"]
        for k, v in spec.env.items():
            args += ["-e", f"{k}={v}"]
        sh(*args, IMAGE, "python", "/app/app.py")

    def up(self, specs: dict[str, Spec], reason="initial"):
        self.data.mkdir(parents=True, exist_ok=True); self.control.mkdir(parents=True, exist_ok=True)
        (self.control / "fault.json").touch(exist_ok=True)
        sh("docker", "network", "create", "--label", "firebreak=1", self.net, check=False)
        for svc in SERVICES:
            self._run(specs[svc]); self.wait_service(svc)
        st = self.state(); st["specs"] = {k: v.to_dict() for k, v in specs.items()}
        st["history"].append(dict(ts=time.time(), action="up", reason=reason, specs=st["specs"])); self._save(st)
        self.wait_healthy()

    def deploy(self, spec: Spec, reason: str, actor: str = "human"):
        st = self.state(); prev = st["specs"].get(spec.service)
        self._run(spec); self.wait_service(spec.service)
        st["specs"][spec.service] = spec.to_dict()
        st["history"].append(dict(ts=time.time(), action="deploy", service=spec.service, release=spec.release,
                                  env=spec.env, previous=prev, reason=reason, actor=actor))
        self._save(st); self.wait_healthy()

    def specs(self) -> dict[str, Spec]:
        return {k: Spec(**v) for k, v in self.state()["specs"].items()}

    def set_fault(self, fault: dict):
        self.control.mkdir(parents=True, exist_ok=True)
        (self.control / "fault.json").write_text(json.dumps(fault))

    def fault(self) -> dict:
        try:
            return json.loads((self.control / "fault.json").read_text() or "{}")
        except Exception:
            return {}

    def wait_service(self, service, timeout=15.0) -> float:
        """Health of one service, checked from inside its own container (internal services have no host port)."""
        t0 = time.time(); probe = "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=1)"
        while time.time() - t0 < timeout:
            if subprocess.run(["docker", "exec", self.container(service), "python", "-c", probe], capture_output=True).returncode == 0:
                return time.time() - t0
            time.sleep(0.1)
        raise RuntimeError_(f"{self.name}: {service} not healthy after {timeout}s")

    def wait_healthy(self, timeout=15.0) -> float:
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=1).read()
                return time.time() - t0
            except Exception:
                time.sleep(0.05)
        raise RuntimeError_(f"{self.name}: checkout not healthy after {timeout}s")

    def down(self):
        for svc in SERVICES:
            sh("docker", "rm", "-f", self.container(svc), check=False)
        sh("docker", "network", "rm", self.net, check=False)

    def destroy(self):
        self.down(); shutil.rmtree(self.dir, ignore_errors=True)

    # ---------------------------------------------------------------- data
    def snapshot_db_to(self, other: "Environment"):
        """Consistent copy of prod's orders.db into another environment (SQLite online backup)."""
        other.data.mkdir(parents=True, exist_ok=True)
        src = self.data / "orders.db"
        if not src.exists():
            return
        with sqlite3.connect(src) as s, sqlite3.connect(other.data / "orders.db") as d:
            s.backup(d)

    def read_jsonl(self, kind: str) -> list[dict]:
        p = self.data / f"{kind}.jsonl"
        if not p.exists():
            return []
        out = []
        for line in p.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass        # partially written line
        return out

    def metrics(self) -> dict:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/metrics", timeout=2) as r:
            return json.loads(r.read())


def sweep(prefix="fb-shadow-"):
    """Remove leftover shadow containers/networks (crash recovery)."""
    for c in sh("docker", "ps", "-a", "--filter", "label=firebreak=1", "--format", "{{.Names}}", check=False).split():
        if c.startswith(prefix):
            sh("docker", "rm", "-f", c, check=False)
    for n in sh("docker", "network", "ls", "--filter", "label=firebreak=1", "--format", "{{.Name}}", check=False).split():
        if n.startswith(prefix):
            sh("docker", "network", "rm", n, check=False)
