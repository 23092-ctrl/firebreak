"""Portable Gate Certificate bundle builder and standalone offline verifier.

A certificate binds one Patch Gate artifact to its exact file digest, the tested
base commit, each candidate's patch digest, changed-file digests, base-file
digests, gate checks, and the incident event hash chain in the preserved SQLite
database. A Gate Bundle packages the certificate, artifact, incident databases,
and this standalone verifier into one portable ``.tar.gz`` file.

This module uses only the Python standard library. The same file can be run in a
clean environment as ``python verify_gate.py <certificate-or-bundle>`` without
installing Firebreak or trusting the Judge Portal or an AI model.

Verification is offline. It does not call a model, run candidate code, or trust
the Judge Portal. It proves that the preserved evidence is internally consistent
and that the gate stopped at AWAIT_APPROVAL or REJECT with no approval or source
change. With ``--repo`` or ``--base-dir``, it also reapplies the patch offline to
the base files and recomputes the patched-file digests. It does not prove that
tests passed on another machine or that a human approved a patch.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath

SCHEMA = "firebreak.gate_certificate.v1"
BUNDLE_SCHEMA = "firebreak.gate_bundle.v1"
CERT_FILE = "gate_certificate.json"
BUNDLE_FILE = "firebreak-gate-bundle.tar.gz"
MANIFEST_FILE = "bundle_manifest.json"
VERIFIER_FILE = "verify_gate.py"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
DIFF_RE = re.compile(r"^diff --git a/(\S+) b/(\S+)$")
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?$")
VERIFICATION_SCOPE = (
    "Recomputes the artifact digest, patch digest, gate boundary, changed-file "
    "metadata, base-file metadata, incident database digest, and event hash chain "
    "from preserved files. With --repo or --base-dir, it also reapplies the patch "
    "offline and recomputes patched-file digests. It does not rerun candidate tests "
    "and does not approve or merge."
)
BUNDLE_NOTE = (
    "A bundle manifest detects edits inside the bundle. The bundle digest is not "
    "a digital signature and does not prove who created the bundle."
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


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str)


def _genesis(incident: str) -> str:
    return hashlib.sha256(f"FIREBREAK-GENESIS{incident}".encode()).hexdigest()


def _verify_chain(records: list[dict], incident: str) -> dict:
    """Recompute the event hash chain with the same rule as firebreak.store."""
    prev = _genesis(incident)
    for index, record in enumerate(records):
        event = record.get("event") if isinstance(record, dict) else None
        if not isinstance(event, dict) or event.get("seq") != index:
            return dict(ok=False, index=index, reason="sequence mismatch")
        h = hashlib.sha256((prev + _canonical(event)).encode()).hexdigest()
        if h != record.get("hash"):
            return dict(ok=False, index=index,
                        reason="hash mismatch (altered, inserted, removed or reordered)")
        prev = h
    return dict(ok=True, n=len(records), head=prev)


def _safe_rel(value: object) -> bool:
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        return False
    p = PurePosixPath(value)
    return not p.is_absolute() and all(part not in ("", ".", "..") for part in p.parts)


def _expect(condition: bool, message: str) -> None:
    if not condition:
        raise CertificateError(message)


def _resolve_incident_db(incident_db: str, artifact_path: Path) -> Path:
    raw = Path(incident_db)
    if raw.is_absolute():
        candidates = [artifact_path.parent / "incidents" / raw.name,
                      artifact_path.parent / raw.name, raw]
    else:
        candidates = [artifact_path.parent / raw,
                      artifact_path.parent / "incidents" / raw.name,
                      Path.cwd() / raw]
    for path in candidates:
        if path.is_file():
            return path.resolve()
    raise CertificateError(
        f"incident database not found for {incident_db!r}; expected beside the artifact or in the working directory"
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


def _apply_unified_patch(patch_text: str, base_texts: dict[str, str]) -> dict[str, str]:
    """Strictly reapply a git unified diff to base texts without executing code.

    Returns a map of changed path to patched text. The parser rejects headers,
    paths, line prefixes, or hunk counts that the Patch Gate would reject.
    """
    _expect(isinstance(patch_text, str) and bool(patch_text.strip()),
            "candidate has no patch text for replay")
    parsed: dict[str, list[dict]] = {}
    current: str | None = None
    hunk: dict | None = None
    saw_minus = saw_plus = False

    def finish_block() -> None:
        if current is not None:
            _expect(saw_minus and saw_plus and bool(parsed[current]),
                    f"incomplete diff block for {current!r}")

    for raw in patch_text.splitlines():
        if raw.startswith("diff --git "):
            finish_block()
            m = DIFF_RE.match(raw)
            _expect(m is not None, "unsupported or quoted diff --git header")
            a, b = m.groups()
            _expect(a == b and _safe_rel(a), f"unsupported diff path or rename: {a!r} -> {b!r}")
            _expect(a not in parsed, f"duplicate diff block: {a!r}")
            parsed[a] = []
            current = a
            hunk = None
            saw_minus = saw_plus = False
            continue
        if current is None:
            if raw == "":
                continue
            raise CertificateError(f"unexpected text before first diff block: {raw[:80]!r}")
        if raw.startswith("@@"):
            m = HUNK_RE.match(raw)
            _expect(m is not None, f"invalid hunk header: {raw[:80]!r}")
            old_start, old_count, new_start, new_count = m.groups()
            hunk = {
                "old_start": int(old_start),
                "old_count": int(old_count or "1"),
                "new_start": int(new_start),
                "new_count": int(new_count or "1"),
                "lines": [],
            }
            parsed[current].append(hunk)
            continue
        if raw.startswith("index "):
            continue
        if raw.startswith("--- a/"):
            _expect(raw[6:] == current and not saw_minus, f"invalid --- header for {current!r}")
            saw_minus = True
            continue
        if raw.startswith("+++ b/"):
            _expect(raw[6:] == current and saw_minus and not saw_plus,
                    f"invalid +++ header for {current!r}")
            saw_plus = True
            continue
        if raw.startswith("\\ No newline at end of file"):
            _expect(hunk is not None and bool(hunk["lines"]), "orphan no-newline marker")
            prefix, content, _ = hunk["lines"][-1]
            hunk["lines"][-1] = (prefix, content, True)
            continue
        if hunk is None:
            if raw == "":
                continue
            raise CertificateError(f"unsupported patch header: {raw[:80]!r}")
        _expect(raw[:1] in ("+", "-", " "),
                f"unsupported line inside hunk: {raw[:80]!r}")
        hunk["lines"].append((raw[0], raw[1:], False))
    finish_block()
    _expect(bool(parsed), "patch contains no git diff blocks")
    _expect(set(parsed) == set(base_texts),
            "patch changed files do not match the supplied base files")

    result: dict[str, str] = {}
    for rel, hunks in parsed.items():
        _expect(bool(hunks), f"patch block for {rel!r} has no hunks")
        src = base_texts[rel].splitlines(keepends=True)
        out: list[str] = []
        cursor = 0
        for h in hunks:
            start = h["old_start"] - 1 if h["old_start"] > 0 else 0
            _expect(cursor <= start <= len(src),
                    f"patch hunk start is out of range for {rel!r}")
            out.extend(src[cursor:start])
            index = start
            old_seen = new_seen = 0
            for prefix, content, no_newline in h["lines"]:
                line = content + ("" if no_newline else "\n")
                if prefix in (" ", "-"):
                    _expect(index < len(src) and src[index] == line,
                            f"patch does not apply cleanly to {rel!r}")
                    if prefix == " ":
                        out.append(src[index])
                        new_seen += 1
                    index += 1
                    old_seen += 1
                else:
                    out.append(line)
                    new_seen += 1
            _expect(old_seen == h["old_count"] and new_seen == h["new_count"],
                    f"patch hunk line counts do not match for {rel!r}")
            cursor = index
        out.extend(src[cursor:])
        result[rel] = "".join(out)
    return result


def _read_base_text(base_commit: object, rel: str, repo: str | None,
                    base_dir: str | None) -> str:
    _expect(isinstance(base_commit, str) and bool(base_commit),
            "certificate has no usable base commit for replay")
    if base_dir is not None:
        root = Path(base_dir).resolve()
        path = (root / rel).resolve()
        try:
            path.relative_to(root)
        except ValueError:
            raise CertificateError(f"base path escapes base directory: {rel!r}") from None
        _expect(path.is_file(), f"base file is missing under --base-dir: {rel!r}")
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise CertificateError(f"cannot read base file {rel!r}: {exc}") from None
    _expect(repo is not None, "no base source supplied")
    try:
        proc = subprocess.run(
            ["git", "-C", str(Path(repo).resolve()), "show", f"{base_commit}:{rel}"],
            capture_output=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise CertificateError(f"cannot run git show for {rel!r}: {exc}") from None
    _expect(proc.returncode == 0,
            f"cannot read base file {rel!r} at {base_commit} from --repo")
    try:
        return proc.stdout.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CertificateError(f"base file {rel!r} is not UTF-8: {exc}") from None


def _replay_candidate(item: dict, entry: dict, base_commit: object,
                      repo: str | None, base_dir: str | None) -> dict:
    cid = entry.get("id")
    changed_files = entry.get("changed_files")
    _expect(isinstance(changed_files, list) and bool(changed_files)
            and all(_safe_rel(rel) for rel in changed_files),
            f"candidate {cid!r} has an invalid changed_files list")
    base_hashes = entry.get("base_file_sha256") or {}
    _expect(isinstance(base_hashes, dict) and set(base_hashes) == set(changed_files),
            f"certificate {cid!r} lacks base_file_sha256 for every changed file; replay requires the newer evidence format")
    for rel, digest in base_hashes.items():
        _expect(isinstance(digest, str) and bool(HEX64.fullmatch(digest)),
                f"candidate {cid!r} has an invalid base digest for {rel!r}")
    base_texts: dict[str, str] = {}
    for rel in changed_files:
        text = _read_base_text(base_commit, rel, repo, base_dir)
        _expect(sha256_bytes(text.encode("utf-8")) == base_hashes[rel],
                f"base file digest does not match certificate for {rel!r}")
        base_texts[rel] = text
    patched = _apply_unified_patch(item.get("patch_text"), base_texts)
    recomputed: dict[str, str] = {}
    claimed = item.get("changed_file_sha256") or {}
    cert_claimed = entry.get("changed_file_sha256") or {}
    for rel in changed_files:
        digest = sha256_bytes(patched[rel].encode("utf-8"))
        _expect(digest == claimed.get(rel) == cert_claimed.get(rel),
                f"candidate {cid!r} recomputed patched digest mismatch for {rel!r}")
        recomputed[rel] = digest
    _expect(item.get("patched_file_sha256") == recomputed[changed_files[0]]
            == entry.get("patched_file_sha256"),
            f"candidate {cid!r} recomputed primary patched digest mismatch")
    return {
        "checked": True,
        "method": "pure-python-unified-diff-v1",
        "base_files_checked": len(changed_files),
        "patched_file_sha256": recomputed,
    }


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
            "base_file_sha256": dict(item.get("base_file_sha256") or {}),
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


def verify_certificate(cert_path: str | Path, repo: str | None = None,
                       base_dir: str | None = None) -> dict:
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
        changed_files = entry.get("changed_files") or []
        _expect(isinstance(changed_files, list) and bool(changed_files)
                and all(_safe_rel(rel) for rel in changed_files),
                f"candidate {cid!r} has an invalid changed_files list")
        base_hashes = entry.get("base_file_sha256") or {}
        _expect(isinstance(base_hashes, dict), f"candidate {cid!r} base_file_sha256 must be an object")
        if base_hashes:
            _expect(set(base_hashes) == set(changed_files),
                    f"candidate {cid!r} base_file_sha256 keys do not match changed_files")
            _expect(all(isinstance(v, str) and HEX64.fullmatch(v) for v in base_hashes.values()),
                    f"candidate {cid!r} has an invalid base file digest")
        for field in ("changed_files", "changed_file_sha256", "patched_file_sha256", "incident"):
            _expect(entry.get(field) == item.get(field), f"candidate {cid!r} {field} mismatch")
        _expect(base_hashes == (item.get("base_file_sha256") or {}),
                f"candidate {cid!r} base_file_sha256 mismatch")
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
        _expect(isinstance(db_name, str) and db_name and _safe_rel(db_name),
                f"candidate {cid!r} has no safe relative incident_db_file")
        db_path = (artifact_path.parent / db_name).resolve()
        _expect(db_path.is_file(), f"candidate {cid!r} incident database is missing")
        _expect(sha256_file(db_path) == entry.get("incident_db_sha256"),
                f"candidate {cid!r} incident database digest mismatch")
        records = _db_events(db_path, incident)
        _expect(bool(records), f"candidate {cid!r} incident database has no events")
        chain = _verify_chain(records, incident)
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
        if repo is not None or base_dir is not None:
            replay = _replay_candidate(item, entry, cert.get("base_commit"), repo, base_dir)
        else:
            replay = {"checked": False,
                      "reason": "no base source supplied (use --repo or --base-dir)"}
        replay_primary = (replay.get("patched_file_sha256") or {}).get(changed_files[0])
        checked.append({
            "id": cid,
            "decision": decision,
            "state": item.get("state"),
            "approved": False,
            "patch_sha256": patch_sha,
            "changed_files": changed_files,
            "base_file_sha256": base_hashes,
            "patched_file_sha256": replay_primary or item.get("patched_file_sha256"),
            "incident": incident,
            "chain_events": len(records),
            "chain_head": chain.get("head"),
            "replay": replay,
        })
    return {
        "ok": True,
        "certificate": str(cert_path),
        "schema": SCHEMA,
        "artifact_file": artifact_file,
        "artifact_sha256": cert.get("artifact_sha256"),
        "base_commit": cert.get("base_commit"),
        "source_repo_unchanged": True,
        "replay_checked": all(c["replay"].get("checked") is True for c in checked),
        "candidates": checked,
        "scope": VERIFICATION_SCOPE,
        "note": "AWAIT_APPROVAL is not approval, promotion or merge.",
    }



def build_bundle(artifact_path: str | Path, certificate_path: str | Path | None = None,
                 out_path: str | Path | None = None,
                 verifier_source: str | Path | None = None) -> dict:
    """Package a certificate, artifact, incident databases, and this verifier.

    The tar.gz is deterministic for the same input files: fixed member order,
    zero mtimes, fixed modes, and gzip mtime 0. The bundle digest is an integrity
    value, not a digital signature.
    """
    artifact_path = Path(artifact_path).resolve()
    certificate_path = (Path(certificate_path).resolve() if certificate_path
                        else artifact_path.parent / CERT_FILE)
    _expect(artifact_path.is_file(), f"artifact file is missing: {artifact_path}")
    _expect(certificate_path.is_file(), f"certificate file is missing: {certificate_path}")
    cert = json.loads(certificate_path.read_text(encoding="utf-8"))
    _expect(isinstance(cert, dict) and cert.get("schema") == SCHEMA,
            "certificate schema is not supported")
    artifact_file = cert.get("artifact_file")
    _expect(artifact_file == artifact_path.name,
            "artifact file name does not match the certificate")

    files: dict[str, bytes] = {}

    def add(arcname: str, source: Path) -> None:
        _expect(_safe_rel(arcname), f"unsafe bundle path: {arcname!r}")
        _expect(arcname not in files, f"duplicate bundle path: {arcname!r}")
        _expect(source.is_file(), f"bundle input is missing: {source}")
        files[arcname] = source.read_bytes()

    add(CERT_FILE, certificate_path)
    add(artifact_file, artifact_path)
    for entry in cert.get("candidates") or []:
        db_file = entry.get("incident_db_file")
        _expect(isinstance(db_file, str) and _safe_rel(db_file),
                f"candidate {entry.get('id')!r} has an invalid incident_db_file")
        add(db_file, (artifact_path.parent / db_file).resolve())
    verifier_path = (Path(verifier_source).resolve() if verifier_source
                     else Path(__file__).resolve())
    add(VERIFIER_FILE, verifier_path)

    entries = [
        {"path": name, "bytes": len(data), "sha256": sha256_bytes(data)}
        for name, data in sorted(files.items())
    ]
    manifest = {
        "schema": BUNDLE_SCHEMA,
        "certificate_file": CERT_FILE,
        "certificate_sha256": sha256_bytes(files[CERT_FILE]),
        "artifact_file": artifact_file,
        "artifact_sha256": sha256_bytes(files[artifact_file]),
        "verifier_file": VERIFIER_FILE,
        "verifier_sha256": sha256_bytes(files[VERIFIER_FILE]),
        "files": entries,
        "note": BUNDLE_NOTE,
    }
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    out = (Path(out_path).resolve() if out_path
           else artifact_path.parent / BUNDLE_FILE)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w") as tar:
                for name in sorted([*files, MANIFEST_FILE]):
                    data = manifest_bytes if name == MANIFEST_FILE else files[name]
                    info = tarfile.TarInfo(name=name)
                    info.size = len(data)
                    info.mtime = 0
                    info.mode = 0o644
                    info.uid = 0
                    info.gid = 0
                    info.uname = ""
                    info.gname = ""
                    tar.addfile(info, io.BytesIO(data))
    return {
        "bundle": str(out),
        "bundle_sha256": sha256_file(out),
        "bundle_file": out.name,
        "manifest_sha256": sha256_bytes(manifest_bytes),
        "files": len(files),
        "certificate_sha256": manifest["certificate_sha256"],
        "artifact_sha256": manifest["artifact_sha256"],
    }


def _extract_safe_tar(archive_path: Path, root: Path) -> None:
    root = root.resolve()
    seen: set[str] = set()
    try:
        tf = tarfile.open(archive_path, "r:gz")
    except (tarfile.TarError, OSError) as exc:
        raise CertificateError(f"cannot open bundle archive: {exc}") from None
    with tf:
        for member in tf:
            name = member.name
            _expect(_safe_rel(name), f"unsafe bundle member path: {name!r}")
            _expect(name not in seen, f"duplicate bundle member: {name!r}")
            seen.add(name)
            if member.isdir():
                (root / name).mkdir(parents=True, exist_ok=True)
                continue
            _expect(member.isfile(), f"bundle member is not a regular file: {name!r}")
            source = tf.extractfile(member)
            _expect(source is not None, f"bundle member cannot be read: {name!r}")
            dest = (root / name).resolve()
            try:
                dest.relative_to(root)
            except ValueError:
                raise CertificateError(f"bundle member escapes extraction root: {name!r}") from None
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(source.read())


def _verify_bundle_dir(root: Path, source_path: Path, repo: str | None,
                       base_dir: str | None) -> dict:
    root = root.resolve()
    manifest_path = root / MANIFEST_FILE
    _expect(manifest_path.is_file(), f"bundle manifest is missing: {MANIFEST_FILE}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _expect(isinstance(manifest, dict) and manifest.get("schema") == BUNDLE_SCHEMA,
            f"unsupported bundle schema: {manifest.get('schema') if isinstance(manifest, dict) else None!r}")
    raw_files = manifest.get("files")
    _expect(isinstance(raw_files, list) and bool(raw_files), "bundle manifest has no files")
    listed: dict[str, dict] = {}
    for entry in raw_files:
        _expect(isinstance(entry, dict), "bundle manifest file entry must be an object")
        path = entry.get("path")
        _expect(isinstance(path, str) and _safe_rel(path) and path != MANIFEST_FILE,
                f"bundle manifest has an unsafe path: {path!r}")
        _expect(path not in listed, f"bundle manifest has a duplicate path: {path!r}")
        digest = entry.get("sha256")
        size = entry.get("bytes")
        _expect(isinstance(digest, str) and bool(HEX64.fullmatch(digest))
                and isinstance(size, int) and size >= 0,
                f"bundle manifest has an invalid digest or size for {path!r}")
        target = (root / path).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            raise CertificateError(f"bundle path escapes bundle root: {path!r}") from None
        _expect(target.is_file(), f"bundle file is missing: {path!r}")
        data = target.read_bytes()
        _expect(len(data) == size and sha256_bytes(data) == digest,
                f"bundle file digest mismatch: {path!r}")
        listed[path] = entry

    symlinks = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_symlink()]
    _expect(not symlinks, f"bundle contains symlinks: {symlinks[:5]!r}")
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    expected = set(listed) | {MANIFEST_FILE}
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    _expect(not missing and not extra,
            f"bundle file set mismatch: missing={missing or '-'} extra={extra or '-'}")
    cert_file = manifest.get("certificate_file")
    _expect(cert_file == CERT_FILE and cert_file in listed,
            "bundle manifest has an invalid certificate_file")
    _expect(manifest.get("certificate_sha256") == listed[cert_file]["sha256"],
            "bundle manifest certificate digest mismatch")
    verifier_file = manifest.get("verifier_file")
    _expect(verifier_file == VERIFIER_FILE and verifier_file in listed,
            "bundle manifest has an invalid verifier_file")
    _expect(manifest.get("verifier_sha256") == listed[verifier_file]["sha256"],
            "bundle manifest verifier digest mismatch")
    artifact_file = manifest.get("artifact_file")
    _expect(isinstance(artifact_file, str) and artifact_file != MANIFEST_FILE
            and artifact_file in listed,
            "bundle manifest has an invalid artifact_file")
    _expect(manifest.get("artifact_sha256") == listed[artifact_file]["sha256"],
            "bundle manifest artifact digest mismatch")
    result = verify_certificate(root / cert_file, repo=repo, base_dir=base_dir)
    _expect(result.get("artifact_file") == artifact_file
            and result.get("artifact_sha256") == manifest.get("artifact_sha256"),
            "bundle manifest does not match the certificate")
    if source_path.is_dir():
        result["certificate"] = str((source_path / cert_file).resolve())
        archive_sha = None
    else:
        result["certificate"] = f"{source_path}#{cert_file}"
        archive_sha = sha256_file(source_path)
    result["bundle"] = {
        "schema": BUNDLE_SCHEMA,
        "path": str(source_path),
        "manifest_sha256": sha256_file(manifest_path),
        "files_verified": len(listed),
        "archive_sha256": archive_sha,
    }
    return result


def verify_bundle(bundle_path: str | Path, repo: str | None = None,
                  base_dir: str | None = None) -> dict:
    """Verify a Gate Bundle directory or .tar.gz archive offline."""
    bundle_path = Path(bundle_path).resolve()
    if bundle_path.is_dir():
        return _verify_bundle_dir(bundle_path, bundle_path, repo=repo, base_dir=base_dir)
    _expect(bundle_path.is_file(), f"bundle not found: {bundle_path}")
    try:
        with tempfile.TemporaryDirectory(prefix="firebreak-bundle-") as td:
            root = Path(td)
            _extract_safe_tar(bundle_path, root)
            return _verify_bundle_dir(root, bundle_path, repo=repo, base_dir=base_dir)
    except CertificateError:
        raise
    except (tarfile.TarError, OSError) as exc:
        raise CertificateError(f"cannot read bundle archive: {exc}") from None


def verify_target(target: str | Path, repo: str | None = None,
                  base_dir: str | None = None) -> dict:
    """Verify a certificate file, a bundle directory, or a bundle .tar.gz."""
    path = Path(target)
    if path.is_dir():
        return verify_bundle(path, repo=repo, base_dir=base_dir)
    if path.is_file() and path.name.endswith((".tar.gz", ".tgz")):
        return verify_bundle(path, repo=repo, base_dir=base_dir)
    return verify_certificate(path, repo=repo, base_dir=base_dir)


def cli(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Verify a Firebreak Gate Certificate or Gate Bundle offline."
    )
    ap.add_argument("certificate", help="Path to gate_certificate.json, a bundle directory, or a bundle .tar.gz")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--repo", help="Local Git clone of the tested repository for offline patch replay")
    group.add_argument("--base-dir", help="Directory with unmodified base files for offline patch replay")
    ns = ap.parse_args(argv)
    try:
        result = verify_target(ns.certificate, repo=ns.repo, base_dir=ns.base_dir)
    except (CertificateError, OSError, ValueError, KeyError, TypeError,
            sqlite3.Error, tarfile.TarError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
