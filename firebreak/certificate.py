"""Portable Gate Certificate builder and offline verifier.

A certificate binds one Patch Gate artifact to its exact file digest, the tested
base commit, each candidate's patch digest, changed-file digests, gate checks,
and the incident event hash chain in the preserved SQLite database.

Verification is offline. It does not call a model, run candidate code, or trust
the Judge Portal. It proves that the preserved evidence is internally consistent
and that the gate stopped at AWAIT_APPROVAL or REJECT with no approval or source
change. It does not prove that tests passed on another machine or that a human
approved a patch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import time
from pathlib import Path

from firebreak.runtime import ROOT
from firebreak.store import verify_chain

SCHEMA = "firebreak.gate_certificate.v1"
CERT_FILE = "gate_certificate.json"
VERIFICATION_SCOPE = (
    "Recomputes the artifact digest, patch digest, gate boundary, changed-file "
    "metadata, incident database digest, and event hash chain from preserved "
    "files. It does not rerun candidate tests and does not approve or merge."
)


class CertificateError(Exception):
    """Raised when a certificate or its evidence fails verification."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _resolve_incident_db(incident_db: str, artifact_path: Path) -> Path:
    raw = Path(incident_db)
    candidates = ([raw] if raw.is_absolute()
                  else [Path.cwd() / raw, ROOT / raw, artifact_path.parent / raw])
    for path in candidates:
        if path.is_file():
            return path.resolve()
    raise CertificateError(
        f"incident database not found for {incident_db!r}; expected beside the artifact or under the repository root"
    )


def _db_events(db_path: Path, incident: str) -> list[dict]:
    uri = db_path.as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        rows = con.execute(
            "SELECT body, hash FROM event WHERE incident=? ORDER BY seq", (incident,)
        ).fetchall()
    finally:
        con.close()
    return [dict(event=json.loads(body), hash=digest) for body, digest in rows]


def build_certificate(artifact_path: str | Path) -> dict:
    """Build a certificate from a Patch Gate artifact and its incident databases."""
    artifact_path = Path(artifact_path).resolve()
    raw = artifact_path.read_bytes()
    artifact = json.loads(raw)
    source = artifact.get("source") or {}
    candidates = []
    for item in artifact.get("candidates") or []:
        patch_text = item.get("patch_text")
        if not isinstance(patch_text, str) or not patch_text:
            raise CertificateError(f"candidate {item.get('id')!r} has no patch text")
        patch_sha = sha256_bytes(patch_text.encode())
        if item.get("patch_hash") != patch_sha[:16]:
            raise CertificateError(f"candidate {item.get('id')!r} patch hash does not match its patch text")
        gate = item.get("gate") or {}
        chain = item.get("hash_chain") or {}
        incident = item.get("incident")
        incident_db = item.get("incident_db")
        if not isinstance(incident, str) or not incident:
            raise CertificateError(f"candidate {item.get('id')!r} has no incident id")
        if not isinstance(incident_db, str) or not incident_db:
            raise CertificateError(f"candidate {item.get('id')!r} has no incident database path")
        db_path = _resolve_incident_db(incident_db, artifact_path)
        try:
            db_file = db_path.relative_to(artifact_path.parent).as_posix()
        except ValueError:
            db_file = db_path.name
        candidates.append({
            "id": item.get("id"),
            "decision": item.get("decision"),
            "state": item.get("state"),
            "approved": item.get("approved"),
            "approval_required": item.get("approval_required"),
            "source_repo_changed": item.get("source_repo_changed"),
            "patch_hash": item.get("patch_hash"),
            "patch_sha256": patch_sha,
            "changed_files": list(item.get("changed_files") or []),
            "changed_file_sha256": dict(item.get("changed_file_sha256") or {}),
            "patched_file_sha256": item.get("patched_file_sha256"),
            "test_passed": (item.get("test_proof") or {}).get("passed"),
            "test_summary": (item.get("test_proof") or {}).get("summary"),
            "gate_decision": gate.get("decision"),
            "gate_checks": [
                {"id": check.get("id"), "status": check.get("status")}
                for check in (gate.get("checks") or [])
            ],
            "incident": incident,
            "incident_db_file": db_file,
            "incident_db_sha256": sha256_file(db_path),
            "hash_chain": {
                "ok": chain.get("ok"),
                "events": chain.get("events"),
                "head": chain.get("head"),
            },
        })
    return {
        "schema": SCHEMA,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "artifact_file": artifact_path.name,
        "artifact_sha256": sha256_bytes(raw),
        "repo_label": artifact.get("repo_label"),
        "base_commit": source.get("base_commit"),
        "base_ref": source.get("base_ref"),
        "source_repo_unchanged": source.get("source_repo_unchanged"),
        "isolation": artifact.get("isolation"),
        "errors": list(artifact.get("errors") or []),
        "candidates": candidates,
        "note": "AWAIT_APPROVAL is not approval, promotion or merge.",
        "verification_scope": VERIFICATION_SCOPE,
    }


def _expect(condition: bool, message: str) -> None:
    if not condition:
        raise CertificateError(message)


def verify_certificate(cert_path: str | Path) -> dict:
    """Verify a Gate Certificate and its preserved evidence offline."""
    cert_path = Path(cert_path).resolve()
    cert = json.loads(cert_path.read_text(encoding="utf-8"))
    _expect(isinstance(cert, dict), "certificate must be a JSON object")
    _expect(cert.get("schema") == SCHEMA, f"unsupported certificate schema: {cert.get('schema')!r}")
    artifact_file = cert.get("artifact_file")
    _expect(isinstance(artifact_file, str) and artifact_file, "certificate has no artifact_file")
    _expect(Path(artifact_file).name == artifact_file, "artifact_file must be a plain file name")
    artifact_path = cert_path.parent / artifact_file
    _expect(artifact_path.is_file(), f"artifact file is missing: {artifact_file}")
    raw = artifact_path.read_bytes()
    _expect(sha256_bytes(raw) == cert.get("artifact_sha256"),
            "artifact digest does not match the certificate")
    artifact = json.loads(raw)
    source = artifact.get("source") or {}
    _expect(artifact.get("scenario") == "unified_diff_patch_gate", "artifact is not a Patch Gate result")
    _expect(artifact.get("errors") == [], "artifact contains gate errors")
    _expect(source.get("base_commit") == cert.get("base_commit"),
            "base commit does not match the certificate")
    _expect(source.get("source_repo_unchanged") is True, "source repository was not confirmed unchanged")
    _expect((artifact.get("cleanup") or {}).get("source_repo_untouched") is True,
            "artifact cleanup does not confirm the source repository is untouched")
    _expect((artifact.get("cleanup") or {}).get("temporary_clones_removed") is True,
            "artifact cleanup does not confirm temporary clones were removed")

    artifact_candidates = {c.get("id"): c for c in artifact.get("candidates") or []}
    cert_candidates = cert.get("candidates") or []
    _expect(bool(cert_candidates), "certificate has no candidates")
    _expect(len(cert_candidates) == len(artifact_candidates)
            and {c.get("id") for c in cert_candidates} == set(artifact_candidates),
            "candidate list does not match the artifact")

    checked = []
    for entry in cert_candidates:
        cid = entry.get("id")
        item = artifact_candidates.get(cid)
        _expect(item is not None, f"candidate {cid!r} is missing from the artifact")
        patch_text = item.get("patch_text")
        _expect(isinstance(patch_text, str) and bool(patch_text), f"candidate {cid!r} has no patch text")
        patch_sha = sha256_bytes(patch_text.encode())
        _expect(entry.get("patch_sha256") == patch_sha, f"candidate {cid!r} patch digest mismatch")
        _expect(item.get("patch_hash") == patch_sha[:16] == entry.get("patch_hash"),
                f"candidate {cid!r} patch hash mismatch")
        gate = item.get("gate") or {}
        decision = item.get("decision")
        _expect(decision in ("AWAIT_APPROVAL", "REJECT"),
                f"candidate {cid!r} has an invalid gate decision {decision!r}")
        _expect(entry.get("decision") == decision == gate.get("decision"),
                f"candidate {cid!r} decision mismatch")
        _expect(entry.get("state") == item.get("state"), f"candidate {cid!r} state mismatch")
        _expect(item.get("approved") is False and entry.get("approved") is False,
                f"candidate {cid!r} is marked approved")
        _expect(item.get("approval_required") is True and entry.get("approval_required") is True,
                f"candidate {cid!r} does not require approval")
        _expect(item.get("source_repo_changed") is False and entry.get("source_repo_changed") is False,
                f"candidate {cid!r} reports a source repository change")
        for field in ("changed_files", "changed_file_sha256", "patched_file_sha256", "incident"):
            _expect(entry.get(field) == item.get(field), f"candidate {cid!r} {field} mismatch")
        proof = item.get("test_proof") or {}
        _expect(entry.get("test_passed") == proof.get("passed"), f"candidate {cid!r} test status mismatch")
        _expect(entry.get("test_summary") == proof.get("summary"), f"candidate {cid!r} test summary mismatch")
        checks = [{"id": c.get("id"), "status": c.get("status")} for c in (gate.get("checks") or [])]
        _expect(entry.get("gate_checks") == checks, f"candidate {cid!r} gate checks mismatch")
        check_map = {c["id"]: c["status"] for c in checks}
        _expect(check_map.get("G7_approval") == "PENDING", f"candidate {cid!r} has no pending human-approval gate")
        if decision == "AWAIT_APPROVAL":
            _expect(item.get("state") == "AWAITING_APPROVAL",
                    f"candidate {cid!r} is not in AWAITING_APPROVAL")
            _expect(all(status == "PASS" for cid_check, status in check_map.items() if cid_check != "G7_approval"),
                    f"candidate {cid!r} has a non-passing gate check")
            _expect(proof.get("passed") is True, f"candidate {cid!r} lacks passing test proof")
        else:
            _expect(item.get("state") == "ESCALATED", f"candidate {cid!r} is not in ESCALATED")
            _expect(any(status in ("FAIL", "UNVERIFIED") for cid_check, status in check_map.items()
                        if cid_check != "G7_approval"),
                    f"candidate {cid!r} is REJECT without a failed check")

        incident = item.get("incident")
        db_name = entry.get("incident_db_file")
        _expect(isinstance(db_name, str) and db_name, f"candidate {cid!r} has no incident_db_file")
        _expect(Path(db_name).name == db_name or not Path(db_name).is_absolute(),
                f"candidate {cid!r} incident path must be relative")
        db_path = (artifact_path.parent / db_name).resolve()
        _expect(db_path.is_file(), f"candidate {cid!r} incident database is missing")
        _expect(sha256_file(db_path) == entry.get("incident_db_sha256"),
                f"candidate {cid!r} incident database digest mismatch")
        records = _db_events(db_path, incident)
        _expect(bool(records), f"candidate {cid!r} incident database has no events")
        chain = verify_chain(records, incident)
        expected_chain = item.get("hash_chain") or {}
        _expect(chain.get("ok") is True, f"candidate {cid!r} event hash chain is invalid")
        _expect(chain.get("n") == len(records), f"candidate {cid!r} event count mismatch")
        _expect(expected_chain.get("ok") is True and expected_chain.get("head") == chain.get("head")
                and expected_chain.get("events") == len(records),
                f"candidate {cid!r} hash chain metadata mismatch")
        cert_chain = entry.get("hash_chain") or {}
        _expect(cert_chain.get("ok") is True and cert_chain.get("head") == chain.get("head")
                and cert_chain.get("events") == len(records),
                f"candidate {cid!r} certificate hash chain mismatch")
        checked.append({
            "id": cid,
            "decision": decision,
            "state": item.get("state"),
            "approved": False,
            "patch_sha256": patch_sha,
            "incident": incident,
            "chain_events": len(records),
            "chain_head": chain.get("head"),
        })
    return {
        "ok": True,
        "certificate": str(cert_path),
        "schema": SCHEMA,
        "artifact_file": artifact_file,
        "artifact_sha256": cert.get("artifact_sha256"),
        "base_commit": cert.get("base_commit"),
        "source_repo_unchanged": True,
        "candidates": checked,
        "scope": VERIFICATION_SCOPE,
        "note": "AWAIT_APPROVAL is not approval, promotion or merge.",
    }


def cli(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Verify a Firebreak Gate Certificate and its preserved evidence offline."
    )
    ap.add_argument("certificate", help="Path to gate_certificate.json")
    ns = ap.parse_args(argv)
    try:
        result = verify_certificate(ns.certificate)
    except (CertificateError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
