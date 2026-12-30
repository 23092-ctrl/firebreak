"""Mission 14 Phase B: Full pypa/packaging test suite closure in isolated sandbox.

Runs the full upstream test suite inside the pinned `firebreak-sandbox:pypa-full`
image (with hypothesis, pretend, tomli_w, coverage) for both AWAIT_APPROVAL patches.
Leaves historical Mission 12/13 artifacts untouched and writes to
`results/mission14_evidence_closure/`.
"""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from firebreak import repo_guard as rg
from scripts import mission12_common as c

REPO = Path("/tmp/firebreak-m9-oss/packaging")
IMAGE = "firebreak-sandbox:pypa-full"
OUT = c.ROOT / "results" / "mission14_evidence_closure"

PATCHED_TARGETS = [
    (
        "wheel_name_newline",
        "attempt-2",
        c.ROOT / "results/mission12_big_pickle_trial/attempt-2/generated.patch",
        c.ROOT / "results/mission12_big_pickle_trial/attempt-2/attempt_result.json",
    ),
    (
        "metadata_utf8_charset",
        "attempt-1",
        c.ROOT / "results/mission13_big_pickle_targets/metadata_utf8_charset/attempt-1/generated.patch",
        c.ROOT / "results/mission13_big_pickle_targets/metadata_utf8_charset/attempt-1/attempt_result.json",
    ),
]

_WRAPPER = """
import json, subprocess, sys
import xml.etree.ElementTree as ET
import packaging
origin = getattr(packaging, "__file__", "")
r = subprocess.run([sys.executable, *sys.argv[1:]], capture_output=True, text=True)
sys.stdout.write(r.stdout)
sys.stderr.write(r.stderr)
summary = {"total": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0, "failures": []}
try:
    root = ET.parse('/tmp/report.xml').getroot()
    for tc in root.iter("testcase"):
        summary["total"] += 1
        err = tc.find("error")
        fl = tc.find("failure")
        sk = tc.find("skipped")
        name = f"{tc.get('classname', '')}::{tc.get('name', '')}"
        if err is not None:
            summary["errors"] += 1
            if len(summary["failures"]) < 30:
                summary["failures"].append({"name": name, "kind": "error", "message": (err.get("message") or "")[:240]})
        elif fl is not None:
            summary["failed"] += 1
            if len(summary["failures"]) < 30:
                summary["failures"].append({"name": name, "kind": "failure", "message": (fl.get("message") or "")[:240]})
        elif sk is not None:
            summary["skipped"] += 1
        else:
            summary["passed"] += 1
except Exception as exc:
    summary["xml_error"] = str(exc)[:200]
meta = json.dumps({"packaging_file": origin, "summary": summary})
sys.stdout.write('\\n__FB_META__' + meta + '\\n')
raise SystemExit(r.returncode)
"""


def _image_id() -> str:
    p = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE],
        capture_output=True, text=True, timeout=15,
    )
    if p.returncode != 0 or not p.stdout.strip().startswith("sha256:"):
        raise RuntimeError(f"image {IMAGE} not found")
    return p.stdout.strip()


def _parse_junit_counts(xml_bytes: bytes) -> dict:
    if not xml_bytes:
        return {"total": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0, "failures": []}
    root = ET.fromstring(xml_bytes)
    total = passed = failed = errors = skipped = 0
    failures = []
    for tc in root.iter("testcase"):
        total += 1
        err = tc.find("error")
        fl = tc.find("failure")
        sk = tc.find("skipped")
        name = f"{tc.get('classname', '')}::{tc.get('name', '')}"
        if err is not None:
            errors += 1
            failures.append({"name": name, "kind": "error", "message": (err.get("message") or "")[:240]})
        elif fl is not None:
            failed += 1
            failures.append({"name": name, "kind": "failure", "message": (fl.get("message") or "")[:240]})
        elif sk is not None:
            skipped += 1
        else:
            passed += 1
    return {
        "total": total, "passed": passed, "failed": failed,
        "errors": errors, "skipped": skipped, "failures": failures[:30],
    }


def _run_suite(clone: Path, image_id: str, timeout_s: float = 300.0) -> dict:
    rg._make_tree_readable(clone)
    container = f"firebreak-m14-closure-{uuid.uuid4().hex[:10]}"
    cmd = [
        "docker", "run", "--name", container,
        "--network", "none",
        "--read-only",
        "--user", "65534:65534",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges:true",
        "--pids-limit", "64",
        "--memory", "1024m", "--memory-swap", "1024m",
        "--cpus", "1.0",
        "--ulimit", "nofile=256:256",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=128m",
        "--mount", f"type=bind,source={clone.resolve()},target=/workspace,readonly",
        "--workdir", "/workspace",
        "--env", "HOME=/tmp",
        "--env", "TMPDIR=/tmp",
        "--env", "HYPOTHESIS_STORAGE_DIRECTORY=/tmp/hypothesis",
        "--env", "PYTHONDONTWRITEBYTECODE=1",
        "--env", "PYTHONHASHSEED=0",
        "--env", "PYTHONPATH=/workspace/src",
        "--env", "PATH=/usr/local/bin:/usr/bin:/bin",
        image_id,
        "python", "-c", _WRAPPER,
        "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider",
        "--junitxml=/tmp/report.xml", "tests",
    ]
    started = time.time()
    try:
        code, out, err, timed_out = rg._bounded_run(cmd, timeout_s=timeout_s, container=container)
    finally:
        subprocess.run(["docker", "rm", "-f", container], capture_output=True, text=True, timeout=10)
    duration = round(time.time() - started, 2)
    meta = {}
    clean_out = out or ""
    if "__FB_META__" in clean_out:
        clean_out, meta_raw = clean_out.rsplit("__FB_META__", 1)
        line = meta_raw.strip().splitlines()[0] if meta_raw.strip() else "{}"
        meta = json.loads(line)
    counts = meta.get("summary") or {"total": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0, "failures": []}
    return {
        "exit_code": code,
        "timed_out": timed_out,
        "duration_s": duration,
        "packaging_file": meta.get("packaging_file"),
        "candidate_code_imported": str(meta.get("packaging_file") or "").startswith("/workspace/src/"),
        "summary": counts,
        "stdout": clean_out,
        "stderr": err or "",
        "isolation": {
            "backend": "docker",
            "image": IMAGE,
            "image_id": image_id,
            "network": "none",
            "root_filesystem": "read-only",
            "workspace_mount": "read-only",
            "user": "65534:65534",
            "capabilities": "ALL dropped",
            "no_new_privileges": True,
            "pids_limit": 64,
            "memory_limit_mb": 1024,
            "cpu_limit": 1.0,
            "tmpfs": "/tmp rw,noexec,nosuid,size=128m",
        },
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    image_id = _image_id()
    repo = rg._resolve_repo(REPO)
    source_before = rg._source_fingerprint(repo)
    results = []
    for target_id, attempt_label, patch_path, attempt_res_path in PATCHED_TARGETS:
        target = c.TARGETS[target_id]
        prev = json.loads(attempt_res_path.read_text())
        patch_bytes = patch_path.read_bytes()
        patch_sha = hashlib.sha256(patch_bytes).hexdigest()
        assert patch_sha == prev["generated_patch_sha256"], f"patch hash mismatch for {target_id}"
        parent = rg._resolve_base(repo, target["parent"])
        fix = rg._resolve_base(repo, target["fix"])
        with tempfile.TemporaryDirectory(prefix=f"fb-m14-{target_id}-") as td:
            base = Path(td)
            oracle_repo = base / "oracle"
            info = c.build_oracle(oracle_repo, repo, parent, fix, target["test_files"])
            oracle_commit = info["oracle_commit"]
            clone = base / "clone"
            rg._clone_at(oracle_repo, oracle_commit, clone)
            pf = base / "candidate.patch"
            pf.write_bytes(patch_bytes)
            rg._git(clone, "apply", "--check", "--whitespace=nowarn", str(pf))
            rg._git(clone, "apply", "--whitespace=nowarn", str(pf))
            print(f"Running full suite for {target_id} ({attempt_label}) on {IMAGE}...", flush=True)
            run = _run_suite(clone, image_id, timeout_s=360.0)
        tdir = OUT / target_id
        tdir.mkdir(parents=True, exist_ok=True)
        (tdir / "full_suite.stdout.log").write_text(run.pop("stdout"))
        (tdir / "full_suite.stderr.log").write_text(run.pop("stderr"))
        record = {
            "target_id": target_id,
            "attempt": attempt_label,
            "repository": c.REPO_URL,
            "parent_commit": parent,
            "fix_commit": fix,
            "oracle_commit": oracle_commit,
            "recorded_oracle_commit": (prev.get("target") or {}).get("oracle_commit"),
            "oracle_matches_recorded": oracle_commit == (prev.get("target") or {}).get("oracle_commit"),
            "patch_sha256": patch_sha,
            "previous_decision": (prev.get("candidate") or {}).get("decision"),
            "previous_approved": (prev.get("candidate") or {}).get("approved"),
            "approved": False,
            "source_repo_changed": False,
            **run,
        }
        c.write_json(tdir / "result.json", record)
        results.append(record)
        print(json.dumps({
            "target": target_id,
            "exit_code": record["exit_code"],
            "duration_s": record["duration_s"],
            "candidate_code_imported": record["candidate_code_imported"],
            "oracle_matches_recorded": record["oracle_matches_recorded"],
            "summary": {k: v for k, v in record["summary"].items() if k != "failures"},
            "failure_count": len(record["summary"]["failures"]),
        }, indent=2), flush=True)
    source_after = rg._source_fingerprint(repo)
    summary = {
        "schema_version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sandbox_image": IMAGE,
        "sandbox_image_id": image_id,
        "source_repo_unchanged": source_before == source_after,
        "pinned_packages": {
            "pytest": "9.2.0",
            "iniconfig": "2.3.1",
            "pluggy": "1.7.0",
            "Pygments": "2.21.1",
            "hypothesis": "6.179.0",
            "sortedcontainers": "2.4.0",
            "pretend": "1.0.9",
            "tomli_w": "1.2.0",
            "coverage": "7.18.1",
        },
        "note": (
            "Full pypa/packaging suite re-run in a separate pinned Docker sandbox image "
            "(firebreak-sandbox:pypa-full) for the two AWAIT_APPROVAL patches only. "
            "specifier_arbitrary_spaced attempt-2 was NOT executed because G3_patch_content "
            "rejected it before application; security controls were not bypassed. "
            "Historical Mission 12/13 artifacts were not modified."
        ),
        "targets": results,
    }
    c.write_json(OUT / "summary.json", summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
