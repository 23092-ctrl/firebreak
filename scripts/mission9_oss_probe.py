#!/usr/bin/env python3
"""Read-only probe of whether Firebreak's current repository path can encode a multi-file OSS candidate."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="local clone of selected OSS repository")
    ap.add_argument("--out", default=str(ROOT / "results" / "mission9_oss_probe" / "latest.json"))
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    from firebreak import repo_guard as rg
    from firebreak import repo_llm as rl
    from firebreak.store import canonical

    head = git(repo, "rev-parse", "HEAD")
    remote = git(repo, "remote", "get-url", "origin")
    status = git(repo, "status", "--porcelain=v1")
    py_files = sorted(str(p.relative_to(repo)) for p in repo.rglob("*.py") if ".git" not in p.parts)
    test_files = sorted(p for p in py_files if Path(p).name.startswith("test_"))
    licenses = sorted(p.name for p in repo.iterdir() if p.is_file() and p.name.upper().startswith("LICENSE"))
    multi = dict(id="multi-file-probe", files=[
        dict(file="src/packaging/version.py", edits=[dict(old="a", new="b")]),
        dict(file="src/packaging/utils.py", edits=[dict(old="c", new="d")]),
    ], rationale="capability probe only")
    try:
        rg.RepoCandidate.model_validate(multi)
        schema_accepts_multi_file = True
        schema_error = None
    except Exception as e:
        schema_accepts_multi_file = False
        schema_error = f"{type(e).__name__}: {str(e)[:300]}"
    result = dict(
        schema_version=1, kind="read-only capability probe; no OSS remediation was run",
        repository=dict(remote=remote, head=head, clean=status == ""),
        license_files=licenses, python_files=len(py_files), test_files=len(test_files),
        candidate_schema=dict(accepts_multiple_files=schema_accepts_multi_file, rejection=schema_error,
                              fields=sorted(rg.RepoCandidate.model_fields)),
        model_candidate_schema=dict(allowed_file_enum=rl.SCHEMA["properties"]["file"].get("enum"),
                                    max_edits=rl.SCHEMA["properties"]["edits"].get("maxItems"),
                                    multi_file_supported=False),
        actual_multi_file_evaluation_performed=False,
        blocking_reason=("Current RepoCandidate binds one file and repo_llm allows only pricing.py; "
                         "there is no multi-file candidate, generic OSS test discovery, or same-candidate naive arm."),
        probe_digest=canonical(dict(head=head, remote=remote, schema_error=schema_error)),
    )
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
