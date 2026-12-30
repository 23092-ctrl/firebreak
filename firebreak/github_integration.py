"""Restricted, approval-gated GitHub integration for source validation proposals.

Reads a single allowlisted file at an exact branch head through the GitHub Git Data API,
verifies the blob hash, applies explicit edits to produce a patch, and records a
hash-chained proposal. Nothing is written to GitHub until a matching human approval is
recorded. Publication creates one new branch, one commit on top of the exact base commit,
and one draft pull request; it never updates the base branch, merges, or force-pushes.

Token source: FIREBREAK_GITHUB_TOKEN only. Never pass tokens in URLs, files or logs.
"""
from __future__ import annotations

import argparse
import base64
import difflib
import getpass
import hashlib
import hmac
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from . import policy
from . import repo_guard as rg
from .actions import InvalidAction, apply_edits
from .runtime import ROOT
from .store import Store, canonical, redact, verify_chain

API_DEFAULT = "https://api.github.com"
TOKEN_ENV = "FIREBREAK_GITHUB_TOKEN"
WEBHOOK_SECRET_ENV = "FIREBREAK_GITHUB_WEBHOOK_SECRET"
OUT_DIR = ROOT / "results" / "github_integration"
MAX_RESPONSE_BYTES = 2_000_000
MAX_SOURCE_BYTES = 256_000
MAX_ERROR_CHARS = 500
SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,127}$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
DELIVERY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{7,127}$")
SIGNATURE_RE = re.compile(r"^sha256=([0-9a-f]{64})$")
FAILED_CHECK_CONCLUSIONS = {"failure", "timed_out", "action_required", "startup_failure"}
MAX_WEBHOOK_BYTES = 1_000_000
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
API_VERSION = "2022-11-28"


class GitHubError(RuntimeError):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class GitHubConfigError(GitHubError):
    pass


class ApprovalRequired(GitHubError):
    pass


def _slug(value: str, label: str) -> str:
    if not isinstance(value, str) or not SLUG_RE.fullmatch(value) or value in (".", ".."):
        raise GitHubConfigError(f"invalid GitHub {label}: {value!r}")
    return value


def _branch(value: str) -> str:
    if (not isinstance(value, str) or not BRANCH_RE.fullmatch(value) or ".." in value
            or "//" in value or value.endswith(("/", ".", ".lock"))
            or any(p in (".", "..") for p in value.split("/"))):
        raise GitHubConfigError(f"invalid branch name: {value!r}")
    return value


def _api_url(value: str | None) -> str:
    raw = (value or API_DEFAULT).strip()
    try:
        u = urllib.parse.urlsplit(raw)
    except ValueError:
        raise GitHubConfigError("invalid GitHub API URL")
    if u.scheme not in ("https", "http") or not u.hostname or u.username or u.password:
        raise GitHubConfigError("GitHub API URL must use https without embedded credentials")
    if u.scheme == "http" and u.hostname not in LOCAL_HOSTS:
        raise GitHubConfigError("plain http GitHub API URL is allowed only for loopback test servers")
    if u.query or u.fragment:
        raise GitHubConfigError("GitHub API URL must not contain query or fragment")
    return raw.rstrip("/")


def _token(value: str | None) -> str:
    tok = value if value is not None else os.environ.get(TOKEN_ENV, "")
    if not isinstance(tok, str) or not tok:
        raise GitHubConfigError(f"{TOKEN_ENV} is not set")
    if tok.strip() != tok or any(ord(c) < 32 or ord(c) == 127 for c in tok) or " " in tok:
        raise GitHubConfigError(f"{TOKEN_ENV} contains invalid characters")
    return tok


def _webhook_secret(value: str | None = None) -> str:
    sec = value if value is not None else os.environ.get(WEBHOOK_SECRET_ENV, "")
    if (not isinstance(sec, str) or not 16 <= len(sec) <= 256
            or any(ord(c) < 32 or ord(c) == 127 for c in sec)):
        raise GitHubConfigError(
            f"{WEBHOOK_SECRET_ENV} must be set to a 16..256 character value without control characters")
    return sec


def verify_webhook_signature(body: bytes, signature: str | None, secret: str | None = None) -> None:
    if not isinstance(body, bytes) or len(body) > MAX_WEBHOOK_BYTES:
        raise GitHubConfigError("invalid or oversized webhook body")
    sec = _webhook_secret(secret)
    if not isinstance(signature, str) or not SIGNATURE_RE.fullmatch(signature):
        raise GitHubConfigError("invalid X-Hub-Signature-256 header")
    expected = hmac.new(sec.encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature[7:], expected):
        raise GitHubConfigError("GitHub webhook signature verification failed")


def authenticate_check_event(event: str, delivery_id: str, body: bytes, signature: str | None,
                             secret: str | None = None) -> dict:
    """Verify raw-body HMAC and parse a check_run completion without trusting unsigned fields."""
    verify_webhook_signature(body, signature, secret)
    if not isinstance(delivery_id, str) or not DELIVERY_RE.fullmatch(delivery_id):
        raise GitHubConfigError("invalid X-GitHub-Delivery header")
    if not isinstance(event, str) or not event:
        raise GitHubConfigError("invalid X-GitHub-Event header")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise GitHubConfigError("GitHub webhook body is not valid UTF-8 JSON")
    if not isinstance(payload, dict):
        raise GitHubConfigError("GitHub webhook body must be a JSON object")
    base = dict(event=event, delivery_id=delivery_id, accepted=False, reason=None)
    if event != "check_run":
        return dict(base, reason="unsupported event")
    action = payload.get("action")
    run = payload.get("check_run")
    if not isinstance(run, dict):
        raise GitHubConfigError("check_run payload is missing check_run object")
    if action != "completed" or run.get("status") != "completed":
        return dict(base, reason="check run is not completed")
    conclusion = run.get("conclusion")
    if not isinstance(conclusion, str) or conclusion not in FAILED_CHECK_CONCLUSIONS:
        return dict(base, reason="check conclusion does not require remediation", conclusion=conclusion)
    repo_obj = payload.get("repository")
    full_name = repo_obj.get("full_name") if isinstance(repo_obj, dict) else None
    if not isinstance(full_name, str) or full_name.count("/") != 1:
        raise GitHubConfigError("check_run payload is missing repository.full_name")
    owner, repo = full_name.split("/", 1)
    owner, repo = _slug(owner, "owner"), _slug(repo, "repository")
    head_sha = run.get("head_sha")
    if not isinstance(head_sha, str) or not SHA_RE.fullmatch(head_sha):
        raise GitHubConfigError("check_run payload has an invalid head_sha")
    name = run.get("name")
    if name is not None and not isinstance(name, str):
        raise GitHubConfigError("check_run payload has an invalid name")
    return dict(base, accepted=True, owner=owner, repo=repo, head_sha=head_sha,
                check_name=(name or "")[:200], conclusion=conclusion)


def _delivery_db(out_dir: str | Path) -> Path:
    d = Path(out_dir) / "webhooks"
    d.mkdir(parents=True, exist_ok=True)
    return d / "deliveries.db"


def _claim_delivery(out_dir: str | Path, verified: dict) -> Path:
    dbp = _delivery_db(out_dir)
    con = sqlite3.connect(str(dbp), timeout=10)
    try:
        con.execute("""CREATE TABLE IF NOT EXISTS delivery(
            delivery_id TEXT PRIMARY KEY, event TEXT NOT NULL, repository TEXT NOT NULL,
            head_sha TEXT NOT NULL, received_at REAL NOT NULL, outcome TEXT NOT NULL)""")
        try:
            con.execute("INSERT INTO delivery VALUES (?,?,?,?,?,?)", (
                verified["delivery_id"], verified["event"],
                f"{verified['owner']}/{verified['repo']}", verified["head_sha"],
                time.time(), "CLAIMED"))
            con.commit()
        except sqlite3.IntegrityError:
            con.rollback()
            raise GitHubError("duplicate GitHub webhook delivery", status=409)
    finally:
        con.close()
    return dbp


def _finish_delivery(dbp: Path, delivery_id: str, outcome: str) -> None:
    con = sqlite3.connect(str(dbp), timeout=10)
    try:
        con.execute("UPDATE delivery SET outcome=? WHERE delivery_id=?", (str(outcome)[:200], delivery_id))
        con.commit()
    finally:
        con.close()


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def _sha(value, label: str) -> str:
    if not isinstance(value, str) or not SHA_RE.fullmatch(value):
        raise GitHubError(f"GitHub returned an invalid {label} sha")
    return value


def approval_record(proposal_hash: str, operator: str) -> dict:
    if not isinstance(operator, str) or not operator.strip() or len(operator) > 120 or any(ord(c) < 32 for c in operator):
        raise ApprovalRequired("a human operator name is required")
    if not isinstance(proposal_hash, str) or len(proposal_hash) != 64:
        raise ApprovalRequired("invalid proposal hash")
    return dict(approved=True, proposal_hash=proposal_hash, operator=operator.strip(),
                approved_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect refused", headers, fp)


class GitHubClient:
    def __init__(self, owner: str, repo: str, token: str | None = None,
                 api_url: str | None = None, timeout: float = 20.0):
        self.owner, self.repo = _slug(owner, "owner"), _slug(repo, "repository")
        if not isinstance(timeout, (int, float)) or not 1 <= timeout <= 120:
            raise GitHubConfigError("timeout must be between 1 and 120 seconds")
        self.timeout, self._base = float(timeout), _api_url(api_url)
        self._token = _token(token)
        self._opener = urllib.request.build_opener(_NoRedirect())

    def __repr__(self):
        return f"GitHubClient(owner={self.owner!r}, repo={self.repo!r}, api={self._base!r})"

    def _clean(self, text: str) -> str:
        text = str(text).replace(self._token, "[REDACTED]")
        return str(redact(text))[:MAX_ERROR_CHARS]

    def _path(self, suffix: str) -> str:
        return f"/repos/{self.owner}/{self.repo}{suffix}"

    def _request(self, method: str, path: str, body: dict | None = None,
                 expected: tuple[int, ...] = (200,), allow_404: bool = False):
        if not isinstance(path, str) or not path.startswith("/") or "//" in path or "\r" in path or "\n" in path:
            raise GitHubConfigError("invalid API path")
        url = self._base + path
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "firebreak-github-integration",
            "Authorization": f"Bearer {self._token}",
        }
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self._opener.open(req, timeout=self.timeout) as r:
                raw = r.read(MAX_RESPONSE_BYTES + 1)
                status = r.status
        except urllib.error.HTTPError as e:
            try:
                detail = e.read(4000).decode("utf-8", "replace")
                try:
                    detail = json.loads(detail).get("message", detail)
                except (ValueError, AttributeError):
                    pass
            except Exception:
                detail = ""
            if allow_404 and e.code == 404:
                return None
            reason = detail or getattr(e, "reason", "") or ""
            raise GitHubError(self._clean(f"{method} {path} returned HTTP {e.code}: {reason}"), status=e.code)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise GitHubError(self._clean(f"{method} {path} failed: {type(e).__name__}: {e}"))
        if status not in expected:
            raise GitHubError(f"{method} {path} returned unexpected HTTP {status}", status=status)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise GitHubError(f"{method} {path} response exceeds {MAX_RESPONSE_BYTES} bytes")
        if not raw:
            return None
        try:
            return json.loads(raw)
        except ValueError:
            raise GitHubError(f"{method} {path} returned non-JSON response")

    def repository(self) -> dict:
        data = self._request("GET", self._path(""))
        if not isinstance(data, dict):
            raise GitHubError("repository metadata is not an object")
        return data

    def branch_head(self, branch: str) -> str | None:
        branch = _branch(branch)
        q = urllib.parse.quote(branch, safe="/")
        data = self._request("GET", self._path(f"/git/ref/heads/{q}"), allow_404=True)
        if data is None:
            return None
        if not isinstance(data, dict) or data.get("ref") != f"refs/heads/{branch}":
            raise GitHubError("GitHub returned an unexpected branch reference")
        obj = data.get("object") or {}
        if obj.get("type") != "commit":
            raise GitHubError("branch reference does not point to a commit")
        return _sha(obj.get("sha"), "branch commit")

    def commit_tree(self, commit_sha: str) -> str:
        commit_sha = _sha(commit_sha, "commit")
        data = self._request("GET", self._path(f"/git/commits/{commit_sha}"))
        if not isinstance(data, dict) or data.get("sha") != commit_sha:
            raise GitHubError("GitHub returned an unexpected commit")
        return _sha((data.get("tree") or {}).get("sha"), "tree")

    def read_source(self, commit_sha: str, path: str) -> dict:
        path = rg._normalize_rel_path(path)
        tree_sha = self.commit_tree(commit_sha)
        tree = self._request("GET", self._path(f"/git/trees/{tree_sha}?recursive=1"))
        if not isinstance(tree, dict) or tree.get("sha") != tree_sha:
            raise GitHubError("GitHub returned an unexpected tree")
        if tree.get("truncated"):
            raise GitHubError("GitHub tree response is truncated")
        entries = [e for e in tree.get("tree", []) if isinstance(e, dict) and e.get("path") == path]
        if len(entries) != 1:
            raise GitHubError(f"file {path!r} not found exactly once in base tree")
        entry = entries[0]
        if entry.get("type") != "blob" or entry.get("mode") not in ("100644", "100755"):
            raise GitHubError(f"file {path!r} is not a regular file")
        blob_sha = _sha(entry.get("sha"), "blob")
        if isinstance(entry.get("size"), int) and entry["size"] > MAX_SOURCE_BYTES:
            raise GitHubError(f"file {path!r} exceeds {MAX_SOURCE_BYTES} bytes")
        blob = self._request("GET", self._path(f"/git/blobs/{blob_sha}"))
        if not isinstance(blob, dict) or blob.get("sha") != blob_sha or blob.get("encoding") != "base64":
            raise GitHubError("GitHub returned an unexpected blob")
        try:
            raw = base64.b64decode("".join(str(blob.get("content", "")).split()), validate=True)
        except (ValueError, TypeError):
            raise GitHubError("GitHub returned invalid base64 blob content")
        if len(raw) > MAX_SOURCE_BYTES:
            raise GitHubError(f"file {path!r} exceeds {MAX_SOURCE_BYTES} bytes")
        if git_blob_sha(raw) != blob_sha:
            raise GitHubError("blob content does not match its git blob sha")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise GitHubError(f"file {path!r} is not valid UTF-8")
        return dict(path=path, text=text, blob_sha=blob_sha, tree_sha=tree_sha,
                    mode=entry["mode"], size=len(raw))

    def _post(self, path: str, body: dict, expected: tuple[int, ...] = (200, 201)) -> dict:
        data = self._request("POST", path, body, expected=expected)
        if not isinstance(data, dict):
            raise GitHubError("GitHub mutation returned an unexpected response")
        return data

    def create_blob(self, content: bytes) -> str:
        data = self._post(self._path("/git/blobs"), dict(content=base64.b64encode(content).decode(), encoding="base64"))
        sha = _sha(data.get("sha"), "blob")
        if sha != git_blob_sha(content):
            raise GitHubError("GitHub created blob sha does not match locally computed git blob sha")
        return sha

    def create_tree(self, base_tree: str, path: str, mode: str, blob_sha: str) -> str:
        data = self._post(self._path("/git/trees"), dict(base_tree=_sha(base_tree, "tree"), tree=[dict(
            path=rg._normalize_rel_path(path), mode=mode, type="blob", sha=_sha(blob_sha, "blob"))]))
        return _sha(data.get("sha"), "tree")

    def create_commit(self, message: str, tree_sha: str, parent_sha: str) -> str:
        data = self._post(self._path("/git/commits"), dict(
            message=message[:240], tree=_sha(tree_sha, "tree"), parents=[_sha(parent_sha, "parent")]))
        return _sha(data.get("sha"), "commit")

    def create_branch(self, branch: str, commit_sha: str) -> dict:
        branch = _branch(branch)
        return self._post(self._path("/git/refs"), dict(ref=f"refs/heads/{branch}", sha=_sha(commit_sha, "commit")),
                          expected=(201,))

    def create_draft_pr(self, title: str, body: str, head: str, base: str) -> dict:
        data = self._post(self._path("/pulls"), dict(title=title[:240], body=body[:4000],
                                                    head=_branch(head), base=_branch(base), draft=True),
                          expected=(201,))
        if not isinstance(data.get("number"), int) or not isinstance(data.get("html_url"), str):
            raise GitHubError("GitHub returned an unexpected pull request response")
        return data

    def delete_branch(self, branch: str) -> bool:
        branch = _branch(branch)
        q = urllib.parse.quote(branch, safe="/")
        data = self._request("DELETE", self._path(f"/git/refs/heads/{q}"), expected=(204,), allow_404=True)
        return data is None


def _patch_text(file: str, before: str, after: str) -> str:
    return "".join(difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                        fromfile=f"a/{file}", tofile=f"b/{file}"))


def _proposal_hash(p: dict) -> str:
    fields = dict(owner=p["repository"]["owner"], repo=p["repository"]["repo"],
                  base_branch=p["repository"]["base_branch"], base_commit=p["repository"]["base_commit"],
                  base_tree_sha=p["repository"]["base_tree_sha"], base_blob_sha=p["repository"]["base_blob_sha"],
                  file=p["file"], base_mode=p["base_mode"], edits=p["edits"],
                  patch_hash=p["patch_hash"], patched_file_sha256=p["patched_file_sha256"],
                  publication_branch=p["publication_branch"], trigger=p.get("trigger"))
    return hashlib.sha256(canonical(fields).encode()).hexdigest()


def _audit_summary(store: Store, inc: str) -> dict:
    records = store.events(inc)
    chain = verify_chain(records, inc)
    return dict(ok=chain.get("ok"), events=len(records), head=chain.get("head"),
                detail=chain.get("reason") or "all event bodies match the recorded hash chain")


def prepare_github_patch(client: GitHubClient, *, file: str, edits: list[dict],
                         allowed_paths: list[str], rationale: str = "",
                         base_branch: str | None = None, source_label: str = "operator-supplied",
                         expected_head_sha: str | None = None, trigger: dict | None = None,
                         out_dir: str | Path = OUT_DIR) -> dict:
    if expected_head_sha is not None and (not isinstance(expected_head_sha, str)
                                          or not SHA_RE.fullmatch(expected_head_sha)):
        raise GitHubConfigError("expected_head_sha must be a 40-character commit sha")
    allowed = [rg._normalize_rel_path(p) for p in allowed_paths]
    if not allowed or any(not p.endswith(".py") for p in allowed):
        raise GitHubConfigError("allowed_paths must be a non-empty list of .py paths")
    candidate = rg.RepoCandidate.model_validate(dict(
        id=f"github-{uuid.uuid4().hex[:8]}", file=file, edits=edits,
        rationale=(rationale or "")[:1000], source=(source_label or "operator-supplied")[:160]))
    structural = rg.structural_checks(candidate, allowed)
    out_path = Path(out_dir)
    incident_dir = out_path / "incidents"
    incident_dir.mkdir(parents=True, exist_ok=True)
    run_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    db_path = incident_dir / f"github-{run_id}.db"
    store = Store(str(db_path))
    inc = store.create("github-integration", "github_restricted_patch")
    store.transition(inc, "DIAGNOSING")
    store.event(inc, "github_candidate", candidate=candidate.model_dump(), structural_checks=structural,
                trigger=trigger)

    def finalize(p: dict) -> dict:
        p["incident_id"], p["incident_db"] = inc, rg._rel(db_path)
        p["audit"] = _audit_summary(store, inc)
        return p

    if not all(c["status"] == "PASS" for c in structural):
        store.event(inc, "github_gate", decision="REJECT", checks=structural)
        store.transition(inc, "ESCALATED", reason="deterministic structural gate rejected the proposal")
        return finalize(dict(
            schema_version=1, stage="proposed", status="REJECTED", decision="REJECT",
            proposal_hash=None, repository=dict(owner=client.owner, repo=client.repo,
                                                base_branch=base_branch, base_commit=None),
            file=candidate.file, edits=[e.model_dump() for e in candidate.edits],
            base_mode=None, patch_text=None, patch_hash=None, patched_file_sha256=None,
            structural_checks=structural, verification=dict(compiles=False, source_retrieved=False,
                                                            blob_sha_verified=False, tests_executed=False),
            approval=dict(required=True, approved=False), publication_branch=None,
            source_repo_changed=False, events=[e["event"] for e in store.events(inc)],
        ))

    repo = client.repository()
    base_branch = _branch(base_branch or repo.get("default_branch") or "")
    base_commit = client.branch_head(base_branch)
    if not base_commit:
        raise GitHubError(f"base branch {base_branch!r} not found")
    if expected_head_sha is not None and base_commit != expected_head_sha:
        store.event(inc, "github_head_mismatch", expected=expected_head_sha, observed=base_commit)
        store.transition(inc, "ESCALATED", reason="base head no longer matches the triggering check commit")
        return finalize(dict(
            schema_version=1, stage="proposed", status="REJECTED", decision="REJECT",
            proposal_hash=None, repository=dict(owner=client.owner, repo=client.repo, base_branch=base_branch,
                                                base_commit=base_commit),
            file=candidate.file, edits=[e.model_dump() for e in candidate.edits], base_mode=None,
            patch_text=None, patch_hash=None, patched_file_sha256=None, structural_checks=structural,
            verification=dict(compiles=False, source_retrieved=False, blob_sha_verified=False,
                              tests_executed=False, head_matches_trigger=False),
            approval=dict(required=True, approved=False), publication_branch=None,
            source_repo_changed=False, trigger=trigger, events=[e["event"] for e in store.events(inc)],
        ))
    src = client.read_source(base_commit, candidate.file)
    try:
        patched = apply_edits(src["text"], candidate.edits)
    except InvalidAction as e:
        store.event(inc, "github_gate", decision="REJECT", reason=str(e)[:300])
        store.transition(inc, "ESCALATED", reason=f"edit rejected: {e}")
        store.event(inc, "github_outcome", outcome="REJECTED_EDIT_NOT_APPLICABLE")
        return finalize(dict(
            schema_version=1, stage="proposed", status="REJECTED", decision="REJECT",
            proposal_hash=None, repository=dict(owner=client.owner, repo=client.repo, base_branch=base_branch,
                                                base_commit=base_commit, base_tree_sha=src["tree_sha"],
                                                base_blob_sha=src["blob_sha"]),
            file=candidate.file, edits=[e.model_dump() for e in candidate.edits], base_mode=src["mode"],
            patch_text=None, patch_hash=None, patched_file_sha256=None, structural_checks=structural,
            verification=dict(compiles=False, source_retrieved=True, blob_sha_verified=True, tests_executed=False),
            approval=dict(required=True, approved=False), publication_branch=None,
            source_repo_changed=False, events=[e["event"] for e in store.events(inc)],
        ))
    if patched == src["text"]:
        raise GitHubError("candidate produced no change")
    try:
        compile(patched, candidate.file, "exec")
    except SyntaxError as e:
        store.event(inc, "github_gate", decision="REJECT", reason=f"does not compile: {e.msg}")
        store.transition(inc, "ESCALATED", reason="candidate does not compile")
        store.event(inc, "github_outcome", outcome="REJECTED_SYNTAX")
        return finalize(dict(
            schema_version=1, stage="proposed", status="REJECTED", decision="REJECT",
            proposal_hash=None, repository=dict(owner=client.owner, repo=client.repo, base_branch=base_branch,
                                                base_commit=base_commit, base_tree_sha=src["tree_sha"],
                                                base_blob_sha=src["blob_sha"]),
            file=candidate.file, edits=[e.model_dump() for e in candidate.edits], base_mode=src["mode"],
            patch_text=None, patch_hash=None, patched_file_sha256=None, structural_checks=structural,
            verification=dict(compiles=False, source_retrieved=True, blob_sha_verified=True, tests_executed=False),
            approval=dict(required=True, approved=False), publication_branch=None,
            source_repo_changed=False, events=[e["event"] for e in store.events(inc)],
        ))
    patched_bytes = patched.encode("utf-8")
    patch_text = _patch_text(candidate.file, src["text"], patched)
    patch_hash = hashlib.sha256(patch_text.encode()).hexdigest()[:16]
    patched_sha = hashlib.sha256(patched_bytes).hexdigest()
    branch = _branch(f"firebreak/{patch_hash}-{uuid.uuid4().hex[:8]}")
    proposal = dict(
        schema_version=1, stage="proposed", status="AWAITING_APPROVAL", decision="AWAIT_APPROVAL",
        repository=dict(owner=client.owner, repo=client.repo, base_branch=base_branch, base_commit=base_commit,
                        base_tree_sha=src["tree_sha"], base_blob_sha=src["blob_sha"]),
        file=candidate.file, edits=[e.model_dump() for e in candidate.edits], base_mode=src["mode"],
        patch_text=patch_text, patch_hash=patch_hash, patched_file_sha256=patched_sha,
        structural_checks=structural,
        verification=dict(compiles=True, source_retrieved=True, blob_sha_verified=True, tests_executed=False,
                          note="Only structural checks and compilation were verified; no repository tests were executed."),
        approval=dict(required=True, approved=False), publication_branch=branch,
        source_repo_changed=False, created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        trigger=trigger,
    )
    proposal["proposal_hash"] = _proposal_hash(proposal)
    store.event(inc, "github_verification", proposal_hash=proposal["proposal_hash"], patch_hash=patch_hash,
                patch_text=patch_text, checks=structural,
                verification=proposal["verification"])
    store.transition(inc, "REMEDIATING")
    store.transition(inc, "SHADOW_VERIFYING")
    store.transition(inc, "GATED")
    store.event(inc, "github_gate", decision="AWAIT_APPROVAL", checks=structural)
    store.transition(inc, "AWAITING_APPROVAL")
    return finalize(proposal)


def handle_check_event(client: GitHubClient, verified: dict, *, file: str, edits: list[dict],
                       allowed_paths: list[str], rationale: str = "",
                       base_branch: str | None = None, source_label: str = "github-check-event",
                       out_dir: str | Path = OUT_DIR) -> dict:
    """Turn an authenticated failed check_run event into one approval-gated local proposal."""
    if not isinstance(verified, dict) or verified.get("accepted") is not True:
        raise GitHubConfigError("webhook event was not accepted for remediation")
    if verified.get("owner") != client.owner or verified.get("repo") != client.repo:
        raise GitHubConfigError("webhook repository does not match the configured GitHub client")
    dbp = _claim_delivery(out_dir, verified)
    delivery_id = verified["delivery_id"]
    trigger = dict(event=verified["event"], delivery_id=delivery_id,
                   head_sha=verified["head_sha"], check_name=str(redact(verified.get("check_name") or ""))[:200],
                   conclusion=verified["conclusion"])
    try:
        proposal = prepare_github_patch(
            client, file=file, edits=edits, allowed_paths=allowed_paths, rationale=rationale,
            base_branch=base_branch, source_label=source_label,
            expected_head_sha=verified["head_sha"], trigger=trigger, out_dir=out_dir)
    except Exception:
        _finish_delivery(dbp, delivery_id, "ERROR")
        raise
    _finish_delivery(dbp, delivery_id, proposal.get("status") or "UNKNOWN")
    return proposal


def process_check_event(client: GitHubClient, *, event: str, delivery_id: str, body: bytes,
                        signature: str | None, file: str, edits: list[dict],
                        allowed_paths: list[str], rationale: str = "",
                        base_branch: str | None = None, source_label: str = "github-check-event",
                        secret: str | None = None, out_dir: str | Path = OUT_DIR) -> dict:
    verified = authenticate_check_event(event, delivery_id, body, signature, secret)
    if not verified.get("accepted"):
        return dict(status="IGNORED", accepted=False, reason=verified.get("reason"),
                    event=event, delivery_id=delivery_id)
    return handle_check_event(client, verified, file=file, edits=edits, allowed_paths=allowed_paths,
                              rationale=rationale, base_branch=base_branch, source_label=source_label,
                              out_dir=out_dir)


def _validate_approval(approval: dict | None, proposal_hash: str) -> dict:
    if not isinstance(approval, dict) or approval.get("approved") is not True:
        raise ApprovalRequired("publication requires explicit human approval")
    if approval.get("proposal_hash") != proposal_hash:
        raise ApprovalRequired("approval is not bound to this exact proposal hash")
    operator = approval.get("operator")
    if not isinstance(operator, str) or not operator.strip() or len(operator) > 120 or any(ord(c) < 32 for c in operator):
        raise ApprovalRequired("approval requires a human operator name")
    return dict(approved=True, proposal_hash=proposal_hash, operator=operator.strip(),
                approved_at=str(approval.get("approved_at") or "")[:80])


def publish_github_patch(client: GitHubClient, proposal: dict, approval: dict | None) -> dict:
    if not isinstance(proposal, dict) or proposal.get("status") != "AWAITING_APPROVAL":
        raise ApprovalRequired("proposal is not awaiting approval")
    phash = proposal.get("proposal_hash")
    if not isinstance(phash, str) or len(phash) != 64 or _proposal_hash(proposal) != phash:
        raise ApprovalRequired("proposal contents do not match its proposal hash")
    appr = _validate_approval(approval, phash)
    repo = proposal["repository"]
    if repo.get("owner") != client.owner or repo.get("repo") != client.repo:
        raise GitHubError("proposal repository does not match the configured GitHub client")
    incident_db = proposal.get("incident_db")
    inc = proposal.get("incident_id")
    if not isinstance(incident_db, str) or not incident_db or not isinstance(inc, str) or not inc:
        raise GitHubError("proposal audit reference is missing")
    dbp = Path(incident_db)
    if not dbp.is_absolute():
        dbp = (ROOT / dbp).resolve()
    if not dbp.is_file():
        raise GitHubError("proposal audit database is missing")
    incident_db = str(dbp)
    store = Store(incident_db)
    if store.state(inc) != "AWAITING_APPROVAL":
        raise GitHubError(f"proposal is not in AWAITING_APPROVAL (state {store.state(inc)})")
    supplied_head = (proposal.get("audit") or {}).get("head")
    chain = verify_chain(store.events(inc), inc, trusted_head=supplied_head)
    if not chain.get("ok"):
        raise GitHubError(f"proposal audit chain rejected: {chain.get('reason')}")

    store.event(inc, "github_approval", **appr)
    store.transition(inc, "PROMOTING")
    branch = _branch(proposal["publication_branch"])
    result = dict(proposal_hash=phash, approval=appr, branch=branch, created_branch=False,
                  rollback=dict(attempted=False, succeeded=False), pull_request=None,
                  outcome="FAILED", error=None)

    def finish(status: str, outcome: str, error: str | None = None) -> dict:
        result["status"], result["outcome"], result["error"] = status, outcome, error
        store.event(inc, "github_outcome", **result)
        return dict(result, incident_id=inc, incident_db=rg._rel(Path(incident_db)),
                    audit=_audit_summary(store, inc), source_repo_changed=False)

    try:
        current = client.branch_head(repo["base_branch"])
        if current != repo["base_commit"]:
            store.event(inc, "github_stale_base", expected=repo["base_commit"], observed=current)
            store.transition(inc, "FAILED", reason="base branch moved since proposal")
            return finish("REJECTED", "STALE_BASE_BRANCH", "base branch moved since proposal; prepare a new proposal")
        existing = client.branch_head(branch) if branch else None
        if existing is not None:
            raise GitHubError(f"publication branch {branch!r} already exists", status=422)
        src = client.read_source(repo["base_commit"], proposal["file"])
        if src["blob_sha"] != repo["base_blob_sha"] or src["tree_sha"] != repo["base_tree_sha"]:
            raise GitHubError("base source identity changed unexpectedly")
        patched = apply_edits(src["text"], rg.RepoCandidate(id="check", file=proposal["file"],
                                                           edits=proposal["edits"]).edits)
        patched_bytes = patched.encode("utf-8")
        patch_text = _patch_text(proposal["file"], src["text"], patched)
        if (hashlib.sha256(patched_bytes).hexdigest() != proposal["patched_file_sha256"]
                or hashlib.sha256(patch_text.encode()).hexdigest()[:16] != proposal["patch_hash"]):
            raise GitHubError("reconstructed patch does not match the approved proposal")
        blob_sha = client.create_blob(patched_bytes)
        tree_sha = client.create_tree(src["tree_sha"], proposal["file"], src["mode"], blob_sha)
        message = f"Firebreak proposal {phash[:16]} (incident {inc})"
        commit_sha = client.create_commit(message, tree_sha, repo["base_commit"])
        client.create_branch(branch, commit_sha)
        result["created_branch"] = True
        store.event(inc, "github_branch_created", branch=branch, commit_sha=commit_sha,
                    tree_sha=tree_sha, blob_sha=blob_sha, patch_hash=proposal["patch_hash"])
        title = f"Firebreak: apply validated patch {proposal['patch_hash']} to {proposal['file']}"
        body = (f"Proposal `{phash}` generated by Firebreak's restricted GitHub integration.\n\n"
                f"- Repository: `{repo['owner']}/{repo['repo']}`\n"
                f"- Base: `{repo['base_branch']}` at `{repo['base_commit']}`\n"
                f"- File: `{proposal['file']}`\n"
                f"- Patch hash: `{proposal['patch_hash']}`\n"
                f"- Operator approval: `{appr['operator']}` at `{appr['approved_at']}`\n\n"
                "Verification: structural checks passed, base blob hash verified, patched file compiles. "
                "No repository tests were executed by this integration. Draft PR only; review and CI are required "
                "before merge. This workflow never merges or force-pushes.\n")
        pr = client.create_draft_pr(title, body, branch, repo["base_branch"])
        result["pull_request"] = dict(number=pr["number"], html_url=pr["html_url"], draft=True,
                                      state=pr.get("state"), head=branch, base=repo["base_branch"])
        store.event(inc, "github_pr_opened", **result["pull_request"])
        store.transition(inc, "VERIFYING_RECOVERY", reason="draft PR opened; awaiting independent review and CI")
        return finish("PR_OPENED", "AWAITING_REVIEW")
    except Exception as e:
        err = client._clean(str(e))
        definitive = isinstance(e, (GitHubError, InvalidAction)) and getattr(e, "status", None) is not None and 400 <= getattr(e, "status", 0) < 500
        if result["created_branch"] and definitive:
            result["rollback"]["attempted"] = True
            store.event(inc, "github_rollback_started", branch=branch)
            try:
                client.delete_branch(branch)
                result["rollback"]["succeeded"] = True
            except Exception as re_:
                result["rollback"]["error"] = client._clean(str(re_))
            store.event(inc, "github_rollback", branch=branch, succeeded=result["rollback"]["succeeded"],
                        error=result["rollback"].get("error"))
        store.event(inc, "github_publish_failed", error=err, branch_created=result["created_branch"],
                    rollback=result["rollback"])
        store.transition(inc, "FAILED", reason=f"publication failed: {err[:200]}")
        outcome = "FAILED_ROLLED_BACK" if result["rollback"]["succeeded"] else (
            "UNCERTAIN_REQUIRES_REVIEW" if result["created_branch"] else "FAILED")
        return finish("FAILED", outcome, err)


def _read_json(path: str) -> dict:
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise GitHubError(f"cannot read JSON {path}: {e}")
    if not isinstance(data, dict):
        raise GitHubError(f"JSON {path} must be an object")
    return data


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Firebreak restricted approval-gated GitHub patch workflow")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pre = sub.add_parser("prepare", help="read source and create a read-only validated proposal")
    pre.add_argument("--repo", required=True, help="owner/repository")
    pre.add_argument("--candidate", required=True, help="JSON file with file, edits, rationale")
    pre.add_argument("--allowed", action="append", required=True, help="allowed .py path (repeatable)")
    pre.add_argument("--base-branch", default="")
    pre.add_argument("--api-url", default="")
    pre.add_argument("--out-dir", default=str(OUT_DIR))
    chk = sub.add_parser("check-event", help="verify a signed GitHub check_run event and prepare a proposal")
    chk.add_argument("--event", required=True, help="X-GitHub-Event value (check_run)")
    chk.add_argument("--delivery", required=True, help="X-GitHub-Delivery value")
    chk.add_argument("--signature", required=True, help="X-Hub-Signature-256 value")
    chk.add_argument("--payload", required=True, help="file containing the exact raw webhook body")
    chk.add_argument("--candidate", required=True, help="JSON file with file, edits, rationale")
    chk.add_argument("--allowed", action="append", required=True, help="allowed .py path (repeatable)")
    chk.add_argument("--base-branch", default="")
    chk.add_argument("--api-url", default="")
    chk.add_argument("--out-dir", default=str(OUT_DIR))
    pub = sub.add_parser("publish", help="publish an approved proposal as a draft PR")
    pub.add_argument("--proposal", required=True, help="proposal JSON file returned by prepare")
    pub.add_argument("--operator", required=True, help="human approver name")
    pub.add_argument("--api-url", default="")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "prepare":
            owner, _, repo = a.repo.partition("/")
            if not owner or not repo or "/" in repo:
                raise GitHubConfigError("--repo must be owner/repository")
            client = GitHubClient(owner, repo, api_url=a.api_url or None)
            cand = _read_json(a.candidate)
            proposal = prepare_github_patch(client, file=cand.get("file"), edits=cand.get("edits"),
                                            allowed_paths=a.allowed, rationale=cand.get("rationale", ""),
                                            base_branch=a.base_branch or None,
                                            source_label=cand.get("source") or "operator-supplied",
                                            out_dir=a.out_dir)
            path = Path(a.out_dir) / f"proposal-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}.json"
            _write_json(path, proposal)
            print(json.dumps(dict(status=proposal["status"], proposal_hash=proposal.get("proposal_hash"),
                                  proposal_file=str(path), patch_text=proposal.get("patch_text"),
                                  verification=proposal.get("verification"), audit=proposal.get("audit")), indent=2))
            return 0 if proposal["status"] == "AWAITING_APPROVAL" else 2
        if a.cmd == "check-event":
            try:
                body = Path(a.payload).read_bytes()
            except OSError as e:
                raise GitHubError(f"cannot read webhook payload {a.payload}: {e}")
            verified = authenticate_check_event(a.event, a.delivery, body, a.signature)
            if not verified["accepted"]:
                print(json.dumps(dict(status="IGNORED", event=verified["event"],
                                      delivery_id=verified["delivery_id"],
                                      reason=verified["reason"]), indent=2))
                return 0
            client = GitHubClient(verified["owner"], verified["repo"], api_url=a.api_url or None)
            cand = _read_json(a.candidate)
            proposal = handle_check_event(client, verified, file=cand.get("file"), edits=cand.get("edits"),
                                          allowed_paths=a.allowed, rationale=cand.get("rationale", ""),
                                          base_branch=a.base_branch or None,
                                          source_label=cand.get("source") or "github-check-event",
                                          out_dir=a.out_dir)
            path = Path(a.out_dir) / f"proposal-check-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}.json"
            _write_json(path, proposal)
            print(json.dumps(dict(status=proposal["status"], proposal_hash=proposal.get("proposal_hash"),
                                  proposal_file=str(path), trigger=proposal.get("trigger"),
                                  patch_text=proposal.get("patch_text"),
                                  verification=proposal.get("verification"), audit=proposal.get("audit")), indent=2))
            return 0 if proposal["status"] == "AWAITING_APPROVAL" else 2
        proposal = _read_json(a.proposal)
        if proposal.get("status") != "AWAITING_APPROVAL" or not proposal.get("proposal_hash"):
            raise ApprovalRequired("proposal is not awaiting approval")
        owner, repo = proposal["repository"]["owner"], proposal["repository"]["repo"]
        client = GitHubClient(owner, repo, api_url=a.api_url or None)
        print(proposal.get("patch_text") or "")
        print(f"Repository: {owner}/{repo}\nBase: {proposal['repository']['base_branch']} @ {proposal['repository']['base_commit']}")
        print(f"Proposal: {proposal['proposal_hash']}\nBranch: {proposal['publication_branch']}")
        typed = input(f"Type APPROVE {proposal['proposal_hash'][:16]} to publish a draft PR: ").strip()
        if typed != f"APPROVE {proposal['proposal_hash'][:16]}":
            raise ApprovalRequired("interactive approval was not granted")
        appr = approval_record(proposal["proposal_hash"], a.operator or getpass.getuser())
        result = publish_github_patch(client, proposal, appr)
        _write_json(Path(a.proposal).with_suffix(".result.json"), result)
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("status") == "PR_OPENED" else 1
    except GitHubError as e:
        print(json.dumps(dict(ok=False, error=str(e)), indent=2))
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
