"""Adversarial and clean-room tests for portable Gate Bundles and replay verification."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

from fastapi.testclient import TestClient

from firebreak import certificate as cert_mod
from firebreak import judge
from tests.test_action_gate import _run, _spec


def _clean_env(tmp_path):
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(tmp_path),
        "LANG": "C.UTF-8",
    }


def _run_standalone(verifier, target, *, tmp_path, repo=None, base_dir=None):
    cmd = [sys.executable, "-I", "-S", str(verifier), str(target)]
    if repo is not None:
        cmd += ["--repo", str(repo)]
    if base_dir is not None:
        cmd += ["--base-dir", str(base_dir)]
    return subprocess.run(cmd, cwd=tmp_path, env=_clean_env(tmp_path),
                          capture_output=True, text=True, timeout=60)


def _extract_bundle(bundle, dest):
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(bundle, "r:gz") as tf:
        for member in tf.getmembers():
            assert member.isfile()
            target = (dest / member.name).resolve()
            target.relative_to(dest.resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            source = tf.extractfile(member)
            assert source is not None
            target.write_bytes(source.read())
    return dest


def _make_bundle(tmp_path):
    spec, repo = _spec(tmp_path)
    p, outputs, summary = _run(tmp_path, spec)
    assert p.returncode == 0, p.stderr + p.stdout
    payload = json.loads(p.stdout)
    bundle = Path(payload["bundle"])
    assert bundle.is_file()
    return payload, bundle, repo, outputs, summary


def test_action_emits_bundle_and_standalone_verifier_replays_patch(tmp_path):
    payload, bundle, repo, outputs, summary = _make_bundle(tmp_path)
    assert payload["bundle_sha256"] and len(payload["bundle_sha256"]) == 64
    assert f"bundle={bundle}" in outputs
    assert f"bundle_sha256={payload['bundle_sha256']}" in outputs
    assert "Gate bundle:" in summary
    cert = json.loads(Path(payload["certificate"]).read_text())
    assert cert["schema"] == cert_mod.SCHEMA
    cand = cert["candidates"][0]
    assert set(cand["base_file_sha256"]) == set(cand["changed_files"])
    assert len(cand["changed_files"]) == 2

    unpacked = _extract_bundle(bundle, tmp_path / "unpacked")
    manifest = json.loads((unpacked / cert_mod.MANIFEST_FILE).read_text())
    assert manifest["schema"] == cert_mod.BUNDLE_SCHEMA
    assert manifest["certificate_sha256"] == cert_mod.sha256_file(Path(payload["certificate"]))
    paths = {entry["path"] for entry in manifest["files"]}
    assert {cert_mod.CERT_FILE, cert_mod.VERIFIER_FILE,
            Path(payload["artifact"]).name} <= paths
    assert any(path.startswith("incidents/") for path in paths)

    verifier = unpacked / cert_mod.VERIFIER_FILE
    # No Firebreak package, no PYTHONPATH, no site-packages, and isolated mode.
    result = _run_standalone(verifier, bundle, tmp_path=tmp_path, repo=repo)
    assert result.returncode == 0, result.stderr + result.stdout
    d = json.loads(result.stdout)
    assert d["ok"] is True and d["replay_checked"] is True
    assert d["candidates"][0]["approved"] is False
    assert len(d["candidates"][0]["replay"]["patched_file_sha256"]) == 2
    assert d["candidates"][0]["patched_file_sha256"] == cand["patched_file_sha256"]
    assert d["bundle"]["archive_sha256"] == payload["bundle_sha256"]
    assert d["bundle"]["files_verified"] == len(manifest["files"])

    # The bundle construction is deterministic for the same preserved inputs.
    rebuilt = cert_mod.build_bundle(
        Path(payload["artifact"]), Path(payload["certificate"]),
        out_path=tmp_path / "rebuilt.tar.gz",
    )
    assert rebuilt["bundle_sha256"] == payload["bundle_sha256"]


def test_bundle_verifies_with_base_dir_and_rejects_tampered_base(tmp_path):
    payload, bundle, repo, _, _ = _make_bundle(tmp_path)
    unpacked = _extract_bundle(bundle, tmp_path / "unpacked")
    verifier = unpacked / cert_mod.VERIFIER_FILE
    cert = json.loads(Path(payload["certificate"]).read_text())
    base_dir = tmp_path / "base"
    for rel in cert["candidates"][0]["changed_files"]:
        dest = base_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(repo / rel, dest)

    ok = _run_standalone(verifier, bundle, tmp_path=tmp_path, base_dir=base_dir)
    assert ok.returncode == 0, ok.stderr + ok.stdout
    assert json.loads(ok.stdout)["replay_checked"] is True

    rel = cert["candidates"][0]["changed_files"][0]
    (base_dir / rel).write_text((base_dir / rel).read_text() + "\n# tampered base\n")
    bad = _run_standalone(verifier, bundle, tmp_path=tmp_path, base_dir=base_dir)
    assert bad.returncode == 1
    assert json.loads(bad.stdout)["ok"] is False
    assert "base file digest does not match certificate" in json.loads(bad.stdout)["error"]


def test_bundle_tamper_and_safe_archive_handling(tmp_path):
    payload, bundle, _, _, _ = _make_bundle(tmp_path)
    unpacked = _extract_bundle(bundle, tmp_path / "verifier")
    verifier = unpacked / cert_mod.VERIFIER_FILE
    manifest = json.loads((unpacked / cert_mod.MANIFEST_FILE).read_text())
    artifact_name = manifest["artifact_file"]

    # Modify a bundle member after packaging.
    copy1 = _extract_bundle(bundle, tmp_path / "copy_artifact")
    artifact = copy1 / artifact_name
    artifact.write_text(artifact.read_text() + " ")
    r1 = _run_standalone(verifier, copy1, tmp_path=tmp_path)
    assert r1.returncode == 1 and json.loads(r1.stdout)["ok"] is False
    assert "bundle file digest mismatch" in json.loads(r1.stdout)["error"]

    # Remove a member.
    copy2 = _extract_bundle(bundle, tmp_path / "copy_missing")
    db_file = next(entry["path"] for entry in manifest["files"] if entry["path"].startswith("incidents/"))
    (copy2 / db_file).unlink()
    r2 = _run_standalone(verifier, copy2, tmp_path=tmp_path)
    assert r2.returncode == 1 and json.loads(r2.stdout)["ok"] is False

    # Add an unlisted file.
    copy3 = _extract_bundle(bundle, tmp_path / "copy_extra")
    (copy3 / "extra.txt").write_text("unlisted")
    r3 = _run_standalone(verifier, copy3, tmp_path=tmp_path)
    assert r3.returncode == 1 and json.loads(r3.stdout)["ok"] is False
    assert "file set mismatch" in json.loads(r3.stdout)["error"]

    # Modify the bundled verifier; the manifest binds it too.
    copy4 = _extract_bundle(bundle, tmp_path / "copy_verifier")
    (copy4 / cert_mod.VERIFIER_FILE).write_text(
        (copy4 / cert_mod.VERIFIER_FILE).read_text() + "\n# tampered\n")
    r4 = _run_standalone(verifier, copy4, tmp_path=tmp_path)
    assert r4.returncode == 1 and json.loads(r4.stdout)["ok"] is False
    assert "bundle file digest mismatch" in json.loads(r4.stdout)["error"]

    # A malicious archive member must be rejected before extraction.
    evil = tmp_path / "evil.tar.gz"
    with tarfile.open(evil, "w:gz") as tf:
        data = b"evil"
        info = tarfile.TarInfo("../evil.txt")
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))
    r5 = _run_standalone(verifier, evil, tmp_path=tmp_path)
    assert r5.returncode == 1 and json.loads(r5.stdout)["ok"] is False
    assert "unsafe bundle member path" in json.loads(r5.stdout)["error"]


def test_replay_detects_forged_changed_file_digest_even_with_rebuilt_certificate(tmp_path):
    payload, bundle, repo, _, _ = _make_bundle(tmp_path)
    unpacked = _extract_bundle(bundle, tmp_path / "unpacked")
    cert_path = unpacked / cert_mod.CERT_FILE
    manifest = json.loads((unpacked / cert_mod.MANIFEST_FILE).read_text())
    artifact_path = unpacked / manifest["artifact_file"]
    artifact = json.loads(artifact_path.read_text())
    target_rel = artifact["candidates"][0]["changed_files"][1]
    artifact["candidates"][0]["changed_file_sha256"][target_rel] = "0" * 64
    artifact_path.write_text(json.dumps(artifact, indent=2))
    # Forge a new certificate and bundle so all inner digests are consistent.
    forged_cert = cert_mod.build_certificate(artifact_path)
    cert_path.write_text(json.dumps(forged_cert, indent=2))
    forged = cert_mod.build_bundle(
        artifact_path, cert_path, out_path=tmp_path / "forged.tar.gz",
    )

    verifier = unpacked / cert_mod.VERIFIER_FILE
    without_repo = _run_standalone(verifier, forged["bundle"], tmp_path=tmp_path)
    assert without_repo.returncode == 0, without_repo.stdout
    assert json.loads(without_repo.stdout)["replay_checked"] is False

    with_replay = _run_standalone(verifier, forged["bundle"], tmp_path=tmp_path, repo=repo)
    assert with_replay.returncode == 1
    out = json.loads(with_replay.stdout)
    assert out["ok"] is False
    assert "recomputed patched digest mismatch" in out["error"]
    assert payload["bundle_sha256"] != forged["bundle_sha256"]


def test_judge_portal_serves_exact_preserved_bundle_and_explains_proof():
    root = Path(__file__).resolve().parents[1]
    evidence_dir = root / "results" / "gate_bundle_evidence"
    bundle = evidence_dir / "firebreak-gate-bundle.tar.gz"
    expected_sha = "9e7ea8db9045035f8f8700492b8103107ae5022827a1a23f8788318c3fd71dbf"
    assert cert_mod.sha256_file(bundle) == expected_sha
    dockerfile = (root / "Dockerfile").read_text()
    assert "COPY results/gate_bundle_evidence/ ./results/gate_bundle_evidence/" in dockerfile
    judge._reset_rate_limits()
    client = TestClient(judge.app)
    try:
        resp = client.get("/gate-bundle/firebreak-gate-bundle.tar.gz")
        assert resp.status_code == 200
        assert resp.content == bundle.read_bytes()
        assert cert_mod.sha256_file(bundle) == expected_sha
        base = client.get("/gate-bundle/base/math_utils.py")
        assert base.status_code == 200
        assert base.content == (evidence_dir / "base" / "math_utils.py").read_bytes()
        assert client.post("/gate-bundle/firebreak-gate-bundle.tar.gz").status_code in (405, 404)
        html = client.get("/").text
        for needle in [
            'id="gate-bundle"',
            'href="gate-bundle/firebreak-gate-bundle.tar.gz" download',
            expected_sha,
            "Verify it without Firebreak",
            "AI proposes a repair",
            "An adversarial reviewer challenges it",
            "Deterministic gates evaluate it",
            "portable proof bundle records evidence",
            "independent verifier inspects the proof",
            "A human retains final authority",
            "hash-bound, not digitally signed",
            "does not rerun pytest or candidate tests",
            "AWAIT_APPROVAL",
            "approved=false",
            "-I -S verifier/verify_gate.py",
            "firebreak-external-consumer",
        ]:
            assert needle in html, needle
    finally:
        judge._reset_rate_limits()


def test_external_consumer_script_in_separate_directory_rejects_tampering(tmp_path):
    root = Path(__file__).resolve().parents[1]
    script = root / "results" / "gate_bundle_evidence" / "external_consumer" / "verify_from_outside.sh"
    out_dir = tmp_path / "outside-firebreak-repo"
    env = _clean_env(tmp_path)
    env.update(
        FIREBREAK_LOCAL_BUNDLE=str(root / "results" / "gate_bundle_evidence" / "firebreak-gate-bundle.tar.gz"),
        FIREBREAK_LOCAL_BASE=str(root / "results" / "gate_bundle_evidence" / "base" / "math_utils.py"),
    )
    result = subprocess.run(
        ["bash", str(script), str(out_dir)],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    assert "ALL CHECKS PASSED" in result.stdout
    assert "\"ok\": true" in result.stdout and "\"replay_checked\": true" in result.stdout
    assert "\"files_verified\": 4" in result.stdout
    for name in ("certificate", "manifest", "patch", "database", "archive"):
        assert f"PASS: tampered {name} rejected" in result.stdout, name
        tampered = json.loads((out_dir / f"tamper_{name}.json").read_text())
        assert tampered["ok"] is False, name
    # The clean consumer directory must not contain the Firebreak package.
    assert not (out_dir / "firebreak").exists()


@pytest.mark.docker
def test_gate_bundle_standalone_verifier_runs_in_clean_readonly_container(tmp_path):
    payload, bundle, repo, _, _ = _make_bundle(tmp_path)
    cert = json.loads(Path(payload["certificate"]).read_text())
    unpacked = _extract_bundle(bundle, tmp_path / "container_bundle")
    shutil.copy2(bundle, unpacked / bundle.name)
    base_dir = tmp_path / "base"
    for rel in cert["candidates"][0]["changed_files"]:
        dest = base_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(repo / rel, dest)
    cmd = [
        "docker", "run", "--rm", "--network", "none", "--read-only",
        "--tmpfs", "/tmp:rw,size=64m", "--user", "65534:65534",
        "-v", f"{unpacked}:/bundle:ro", "-v", f"{base_dir}:/base:ro",
        "python:3.14-slim", "python3", "-I", "-S", "-B",
        f"/bundle/{cert_mod.VERIFIER_FILE}", f"/bundle/{bundle.name}",
        "--base-dir", "/base",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr + result.stdout
    out = json.loads(result.stdout)
    assert out["ok"] is True and out["replay_checked"] is True
    assert out["candidates"][0]["approved"] is False
    assert out["bundle"]["files_verified"] == 4
    assert out["bundle"]["archive_sha256"] == payload["bundle_sha256"]
