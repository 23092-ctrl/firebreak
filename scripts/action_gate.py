#!/usr/bin/env python3
"""GitHub Action entry point for the deterministic Firebreak Patch Gate.

Runs the same Patch Gate as the CLI, writes a compact GitHub step summary and outputs,
and fails on a REJECT (or a malformed gate run). A passing candidate remains
AWAIT_APPROVAL: this script never approves, promotes or merges a patch.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from firebreak import certificate as cert_mod
from firebreak import patch_gate as pg
from firebreak import repo_guard as rg


def render_summary(artifact: dict, *, failed: bool, certificate: str | None = None,
                   bundle: str | None = None) -> str:
    source = artifact.get("source") or {}
    lines = [
        "## Firebreak Patch Gate",
        "",
        f"- Base commit: `{source.get('base_commit')}`",
        f"- Allowlisted tests: `{len(source.get('tests_allowlist') or [])}` · failing at base: `{len(source.get('failing_tests_at_base') or [])}`",
        f"- Isolation: `{(artifact.get('isolation') or {}).get('backend')}` · source unchanged: `{source.get('source_repo_unchanged')}`",
    ]
    if certificate:
        lines.append(f"- Gate certificate: `{certificate}` (verify offline with `python scripts/verify_gate.py <path>`)")
    if bundle:
        lines.append(f"- Gate bundle: `{bundle}` (verify offline with the bundled `verify_gate.py`, no Firebreak install required)")
    lines += [
        "",
        "| Candidate | Decision | State | Tests | Changed files |",
        "|---|---|---|---|---|",
    ]
    for c in artifact.get("candidates") or []:
        s = (c.get("test_proof") or {}).get("summary") or {}
        tests = f"{s.get('passed', 0)}/{s.get('total', 0)} passed, {s.get('failed', 0)} failed, {s.get('skipped', 0)} skipped"
        lines.append(f"| `{c.get('id')}` | `{c.get('decision')}` | `{c.get('state')}` | {tests} | {len(c.get('changed_files') or [])} |")
    lines += ["", "A passing candidate is **not approved or merged**; code patches still require explicit human approval."]
    if failed:
        lines += ["", "**Result: failed** — at least one candidate was rejected or the gate run was invalid."]
    else:
        lines += ["", "**Result: gate passed** — no candidate was rejected; any `AWAIT_APPROVAL` remains a human decision."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out-dir", default=str(pg.OUT_DIR))
    ap.add_argument("--isolation", choices=rg.ISOLATION_MODES, default="docker")
    ap.add_argument("--timeout", type=float, default=20.0)
    ap.add_argument("--fail-on-reject", action=argparse.BooleanOptionalAction, default=True)
    a = ap.parse_args(argv)
    failed = True
    artifact = None
    try:
        spec = pg.load_spec(a.spec)
        artifact = pg.run_patch_gate(
            spec["repo"], base_ref=spec["base_ref"], tests=spec["tests"],
            candidates=spec["candidates"], allowed_paths=spec["allowed_paths"],
            out_dir=a.out_dir, timeout_s=a.timeout, repo_label=spec["repo_label"],
            isolation=a.isolation, pythonpath=spec["pythonpath"],
        )
        decisions = [str(c.get("decision")) for c in artifact.get("candidates") or []]
        failed = bool(artifact.get("errors")) or (a.fail_on_reject and "REJECT" in decisions)
        summary = dict(
            passed=not failed, artifact=artifact.get("artifact"),
            base_commit=(artifact.get("source") or {}).get("base_commit"),
            decisions=decisions,
            candidates=[dict(id=c.get("id"), decision=c.get("decision"), state=c.get("state"),
                             summary=(c.get("test_proof") or {}).get("summary"),
                             patch_hash=c.get("patch_hash"), chain_ok=(c.get("hash_chain") or {}).get("ok"))
                        for c in artifact.get("candidates") or []],
            source_repo_unchanged=artifact.get("source", {}).get("source_repo_unchanged"),
            note="AWAIT_APPROVAL is not approval, promotion or merge.",
        )
        try:
            artifact_path = Path(str(summary["artifact"]))
            if not artifact_path.is_absolute():
                artifact_path = Path.cwd() / artifact_path
            artifact_path = artifact_path.resolve()
            cert = cert_mod.build_certificate(artifact_path)
            certificate_path = artifact_path.parent / cert_mod.CERT_FILE
            certificate_path.write_text(json.dumps(cert, indent=2) + "\n", encoding="utf-8")
            summary["certificate"] = str(certificate_path)
            summary["certificate_sha256"] = cert_mod.sha256_file(certificate_path)
            bundle = cert_mod.build_bundle(artifact_path, certificate_path)
            summary["bundle"] = bundle["bundle"]
            summary["bundle_sha256"] = bundle["bundle_sha256"]
        except Exception as cert_error:
            failed = True
            summary["passed"] = False
            summary["certificate_error"] = f"{type(cert_error).__name__}: {cert_error}"[:500]
    except Exception as e:
        summary = dict(passed=False, error=f"{type(e).__name__}: {e}"[:500])
        artifact = None
    text = (render_summary(artifact, failed=failed, certificate=summary.get("certificate"),
                           bundle=summary.get("bundle"))
            if artifact else f"## Firebreak Patch Gate\n\n**Result: failed** — {summary['error']}\n")
    if artifact and summary.get("certificate_error"):
        text += f"\n**Certificate error:** {summary['certificate_error']}\n"
    print(json.dumps(summary, indent=2))
    if os.environ.get("GITHUB_OUTPUT"):
        clean = lambda v: str(v or "").replace("\r", "").replace("\n", "")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            out.write(f"passed={'true' if summary.get('passed') else 'false'}\n")
            out.write(f"artifact={clean(summary.get('artifact'))}\n")
            out.write(f"decisions={clean(','.join(summary.get('decisions') or []))}\n")
            if summary.get("certificate"):
                out.write(f"certificate={clean(summary.get('certificate'))}\n")
                out.write(f"certificate_sha256={clean(summary.get('certificate_sha256'))}\n")
            if summary.get("bundle"):
                out.write(f"bundle={clean(summary.get('bundle'))}\n")
                out.write(f"bundle_sha256={clean(summary.get('bundle_sha256'))}\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
            out.write(text)
    return 0 if summary.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
