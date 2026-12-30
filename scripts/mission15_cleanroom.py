#!/usr/bin/env python3
"""Mission 15 clean-room reproducibility check.

Starts from a brand-new temporary directory, clones the pinned upstream
repositories from GitHub, builds the pinned sandbox image from its Dockerfile,
re-verifies baseline failures and upstream-fix passes, replays the four
preserved candidate patches through the real Patch Gate (G1-G8), and runs each
repository's full upstream test suite at pids_limit=256.

Usage:
  .venv/bin/python scripts/mission15_cleanroom.py [--workdir /tmp/...] [--skip-build]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def _run(cmd: list[str], *, cwd: Path | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(f"command failed ({p.returncode}): {' '.join(cmd)}\n{p.stdout[-1200:]}\n{p.stderr[-1200:]}")
    return p


def _approved_patch(tid: str, patches_dir: Path) -> tuple[Path, dict]:
    tdir = patches_dir / tid
    for attempt in sorted(tdir.glob("attempt-*")):
        ar = attempt / "attempt_result.json"
        patch = attempt / "generated.patch"
        if not ar.is_file() or not patch.is_file():
            continue
        data = json.loads(ar.read_text())
        if data.get("status") == "validated":
            return patch, data
    raise RuntimeError(f"no validated attempt for {tid}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", default=f"/tmp/firebreak-m15-cleanroom-{int(time.time())}")
    ap.add_argument("--patches-dir", default=str(ROOT / "results" / "mission15"))
    ap.add_argument("--image-tag", default="firebreak-sandbox:m15-cleanroom")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--fast-clone", action="store_true", help="Use git clone --depth 1 for initial fetch; requires commits reachable from default branch")
    args = ap.parse_args()

    work = Path(args.workdir).expanduser().resolve()
    if work.exists() and any(work.iterdir()):
        raise SystemExit(f"clean-room directory must be new/empty: {work}")
    work.mkdir(parents=True, exist_ok=True)
    started = time.time()
    print(f"[cleanroom] workdir={work}", flush=True)

    # 1) Clone pinned upstream repositories from GitHub (no local /tmp repo cache).
    sources = work / "sources"
    sources.mkdir()
    repo_names = ["itsdangerous", "more-itertools", "tomli"]
    urls = {
        "itsdangerous": "https://github.com/pallets/itsdangerous.git",
        "more-itertools": "https://github.com/more-itertools/more-itertools.git",
        "tomli": "https://github.com/hukkin/tomli.git",
    }
    for name in repo_names:
        dest = sources / name
        cmd = ["git", "clone", "--quiet"]
        if args.fast_clone:
            cmd += ["--depth", "50"]
        cmd += [urls[name], str(dest)]
        _run(cmd, timeout=300)
        head = _run(["git", "-C", str(dest), "rev-parse", "HEAD"]).stdout.strip()
        print(f"[cleanroom] cloned {name} HEAD={head}", flush=True)

    # 2) Build sandbox image from the pinned Dockerfile.
    if not args.skip_build:
        _run([
            "docker", "build", "-f", str(ROOT / "docker" / "sandbox-m15.Dockerfile"),
            "-t", args.image_tag, str(ROOT / "docker"),
        ], timeout=900)
    image_id = _run([
        "docker", "image", "inspect", "--format", "{{.Id}}", args.image_tag,
    ]).stdout.strip()
    if not image_id.startswith("sha256:"):
        raise RuntimeError(f"image {args.image_tag!r} missing or invalid id")
    print(f"[cleanroom] image={args.image_tag} id={image_id}", flush=True)

    # 3) Configure the real Mission 15 harness against clean-room paths.
    os.environ["FIREBREAK_M15_SANDBOX_IMAGE"] = args.image_tag
    import mission15_benchmark as m15

    m15.REPO_ROOT = sources
    m15.OUT_ROOT = work / "prepare"
    m15.SANDBOX_IMAGE = args.image_tag
    m15.rg.SANDBOX_IMAGE = args.image_tag
    for target in m15.TARGETS.values():
        target["repo_dir"] = str(sources / Path(target["repo_dir"]).name)

    # 4) Re-run baseline failure and upstream-fix pass oracles.
    rc = m15.cmd_prepare(None)
    manifest = json.loads((work / "prepare" / "manifest.json").read_text())
    prepare_ok = rc == 0 and all(
        t["baseline_fails_as_expected"] and t["upstream_fix_passes_as_expected"]
        for t in manifest["targets"]
    )
    print(f"[cleanroom] prepare ok={prepare_ok} rc={rc}", flush=True)

    # 5) Replay every preserved validated patch through Patch Gate + full suite.
    patches_dir = Path(args.patches_dir)
    input_patches = work / "input_patches"
    input_patches.mkdir()
    replay = []
    for tid, target in m15.TARGETS.items():
        patch_path, attempt_data = _approved_patch(tid, patches_dir)
        patch_bytes = patch_path.read_bytes()
        patch_sha = hashlib.sha256(patch_bytes).hexdigest()
        expected_sha = attempt_data.get("generated_patch_sha256")
        if patch_sha != expected_sha:
            raise RuntimeError(f"{tid}: preserved patch sha mismatch {patch_sha} != {expected_sha}")
        local_patch = input_patches / f"{tid}.patch"
        local_patch.write_bytes(patch_bytes)
        patch_text = patch_bytes.decode("utf-8")
        print(f"[cleanroom] {tid}: patch sha256={patch_sha[:16]}", flush=True)

        oracle_repo = work / "oracles" / tid
        oracle_info = m15.build_oracle(oracle_repo, target)
        gate = m15.pg.run_patch_gate(
            oracle_repo, base_ref=oracle_info["oracle_commit"], tests=target["test_nodes"],
            candidates=[{"id": f"cleanroom-{tid}", "patch": patch_text,
                         "rationale": "clean-room replay of preserved Mission 15 generated patch"}],
            allowed_paths=target["allowed"], out_dir=work / "gate" / tid,
            timeout_s=180.0, isolation="docker", pythonpath=target["pythonpath"],
        )
        cand = gate["candidates"][0]
        gate_ok = (
            cand["decision"] == "AWAIT_APPROVAL"
            and cand["approved"] is False
            and cand["source_repo_changed"] is False
            and cand["gate"]["checks"] and all(c["status"] == "PASS" for c in cand["gate"]["checks"] if c["id"] != "G7_approval")
            and cand["test_proof"]["summary"]["failed"] == 0
            and cand["test_proof"]["summary"].get("errors", 0) == 0
            and cand["test_proof"]["summary"]["total"] > 0
        )

        full_clone = work / "full" / tid / "clone"
        m15.rg._clone_at(oracle_repo, oracle_info["oracle_commit"], full_clone)
        pf = full_clone.parent / f"{tid}.patch"
        pf.write_text(patch_text, encoding="utf-8")
        m15.rg._git(full_clone, "apply", "--check", "--whitespace=nowarn", str(pf))
        m15.rg._git(full_clone, "apply", "--whitespace=nowarn", str(pf))
        full = m15.run_sandbox_pytest(
            full_clone, list(target["full_suite_targets"]), image_id=image_id,
            pythonpath=target["pythonpath"], extra_pythonpath=target.get("extra_pythonpath"),
            timeout_s=300.0, pids_limit=256,
        )
        full.pop("stdout_full", None)
        full.pop("stderr_full", None)
        full_ok = (
            full["exit_code"] == 0 and not full["timed_out"]
            and full["summary"]["failed"] == 0 and full["summary"]["errors"] == 0
            and full["summary"]["total"] > 0
        )
        rec = {
            "target": tid, "repo_name": target["repo_name"],
            "preserved_patch_sha256": patch_sha,
            "gate_decision": cand["decision"], "gate_ok": gate_ok,
            "gate_summary": cand["test_proof"]["summary"],
            "full_suite": full["summary"], "full_suite_ok": full_ok,
            "full_suite_exit_code": full["exit_code"],
            "full_suite_failing": full["failing_tests"],
            "full_suite_stdout_tail": full["stdout_tail"][-700:],
        }
        replay.append(rec)
        print(f"[cleanroom] {tid}: gate={cand['decision']} gate_ok={gate_ok} full_ok={full_ok} full={full['summary']}", flush=True)

    out = {
        "cleanroom": True,
        "workdir": str(work),
        "image_tag": args.image_tag,
        "image_id": image_id,
        "sources_cloned_from_github": urls,
        "prepare_ok": prepare_ok,
        "prepare_rc": rc,
        "prepare_targets": [
            {"target": t["id"], "baseline": t["baseline"]["summary"],
             "upstream_fix": t["upstream_fix_check"]["summary"],
             "baseline_fails": t["baseline_fails_as_expected"],
             "upstream_passes": t["upstream_fix_passes_as_expected"]}
            for t in manifest["targets"]
        ],
        "replay": replay,
        "all_ok": prepare_ok and all(r["gate_ok"] and r["full_suite_ok"] for r in replay),
        "duration_s": round(time.time() - started, 2),
    }
    result_path = work / "cleanroom_result.json"
    result_path.write_text(json.dumps(out, indent=2) + "\n")
    print(f"[cleanroom] all_ok={out['all_ok']} duration={out['duration_s']}s result={result_path}", flush=True)
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
