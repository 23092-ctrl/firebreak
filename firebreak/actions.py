"""Typed remediation actions: the ONLY way an agent can change anything. Each action turns current specs into
candidate specs; a code patch additionally materialises a generated release. Validation here is structural;
policy (who may do what) lives in policy.py."""
from __future__ import annotations

import hashlib
import json
import shutil
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter

from .runtime import GENERATED, Spec, release_dir

CONFIG_KEYS = {"INV_TIMEOUT": (0.05, 5.0), "FALLBACK": ("off", "accept_pending")}


class Rollback(BaseModel):
    kind: Literal["rollback"]
    service: str
    to_release: str


class SetConfig(BaseModel):
    kind: Literal["set_config"]
    service: str
    changes: dict[str, str] = Field(min_length=1, max_length=4)


class Restart(BaseModel):
    kind: Literal["restart"]
    service: str


class Edit(BaseModel):
    old: str = Field(min_length=1, max_length=2000)
    new: str = Field(max_length=2000)


class CodePatch(BaseModel):
    kind: Literal["code_patch"]
    service: str
    base_release: str
    file: str = "app.py"
    edits: list[Edit] = Field(min_length=1, max_length=5)


Action = Annotated[Union[Rollback, SetConfig, Restart, CodePatch], Field(discriminator="kind")]
ACTION = TypeAdapter(Action)


class InvalidAction(Exception):
    pass


def parse(obj) -> Rollback | SetConfig | Restart | CodePatch:
    try:
        return ACTION.validate_python(obj)
    except Exception as e:
        raise InvalidAction(str(e)[:400])


def action_hash(a) -> str:
    return hashlib.sha256(json.dumps(a.model_dump(), sort_keys=True).encode()).hexdigest()[:12]


def apply_edits(source: str, edits: list[Edit]) -> str:
    out = source
    for i, e in enumerate(edits):
        n = out.count(e.old)
        if n != 1:
            raise InvalidAction(f"edit {i}: 'old' text must occur exactly once (found {n})")
        out = out.replace(e.old, e.new)
    return out


def materialise_patch(p: CodePatch) -> str:
    """Write the patched release under runtime/releases/<svc>/<base>-p<hash>/ and return its name."""
    if p.file != "app.py":
        raise InvalidAction("only app.py may be patched")
    src = (release_dir(p.service, p.base_release) / p.file).read_text()
    patched = apply_edits(src, p.edits)
    try:
        compile(patched, f"{p.service}/{p.file}", "exec")
    except SyntaxError as e:
        raise InvalidAction(f"patched file does not compile: {e.msg} (line {e.lineno})")
    name = f"{p.base_release}-p{action_hash(p)}"
    d = GENERATED / p.service / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / p.file).write_text(patched)
    (d / "PATCH.json").write_text(json.dumps(p.model_dump(), indent=1))
    return name


def candidate_specs(current: dict[str, Spec], a) -> dict[str, Spec]:
    if a.service not in current:
        raise InvalidAction(f"unknown service {a.service}")
    cur = current[a.service]; new = dict(current)
    if isinstance(a, Rollback):
        release_dir(a.service, a.to_release)                     # must exist
        new[a.service] = Spec(a.service, a.to_release, dict(cur.env))
    elif isinstance(a, SetConfig):
        env = dict(cur.env)
        for k, v in a.changes.items():
            if k not in CONFIG_KEYS:
                raise InvalidAction(f"config key {k} not in allowlist {sorted(CONFIG_KEYS)}")
            rng = CONFIG_KEYS[k]
            if isinstance(rng[0], float):
                try:
                    f = float(v)
                except ValueError:
                    raise InvalidAction(f"{k} must be a number")
                if not rng[0] <= f <= rng[1]:
                    raise InvalidAction(f"{k}={v} outside {rng}")
            elif v not in rng:
                raise InvalidAction(f"{k} must be one of {rng}")
            env[k] = v
        new[a.service] = Spec(a.service, cur.release, env)
    elif isinstance(a, Restart):
        new[a.service] = Spec(cur.service, cur.release, dict(cur.env))
    elif isinstance(a, CodePatch):
        if a.base_release != cur.release:
            raise InvalidAction(f"patch base {a.base_release} != running release {cur.release}")
        new[a.service] = Spec(a.service, materialise_patch(a), dict(cur.env))
    return new
