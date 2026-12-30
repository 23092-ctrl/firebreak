"""Tests for restricted GitHub integration against a local fake GitHub REST API."""
import base64
import hashlib
import hmac
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from firebreak import github_integration as gh
from firebreak import repo_guard as rg
from firebreak.store import Store, verify_chain

OWNER, REPO = "acme", "demo"
BASE_COMMIT = "1" * 40
BASE_TREE = "2" * 40
BASE_BLOB_BYTES = rg.DEMO_PRICING_BUGGY.encode()
BASE_BLOB = gh.git_blob_sha(BASE_BLOB_BYTES)
TOKEN = "ghp_" + "A" * 36
SAFE_EDIT = [dict(
    old="    subtotal = quantity * unit_price\n    return subtotal\n",
    new="    subtotal = quantity * unit_price\n    return subtotal - (subtotal * discount_pct / 100)\n",
)]


class MockGitHub:
    token = TOKEN

    def __init__(self):
        self.requests = []
        self.heads = {"main": BASE_COMMIT}
        self.commits = {BASE_COMMIT: {"tree": BASE_TREE}}
        self.blobs = {BASE_BLOB: BASE_BLOB_BYTES}
        self.trees = {BASE_TREE: self.tree_payload()}
        self.refs = {}
        self.pulls = []
        self.fail_pr = False
        self.tamper_blob = False

    def tree_payload(self):
        return dict(sha=BASE_TREE, truncated=False, tree=[dict(
            path="pricing.py", mode="100644", type="blob", sha=BASE_BLOB, size=len(BASE_BLOB_BYTES))])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, obj=None, headers=None):
        raw = b"" if obj is None else json.dumps(obj).encode()
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        if obj is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        if raw:
            self.wfile.write(raw)

    def handle_one(self):
        g = self.server.github
        parsed = urlsplit(self.path)
        path, query = parsed.path, parsed.query
        auth = self.headers.get("Authorization", "")
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n)) if n else None
        g.requests.append(dict(method=self.command, path=path, query=query, auth=auth, body=body))
        if path == "/redirect":
            self.reply(302, headers={"Location": "http://127.0.0.1/elsewhere"})
            return
        if auth != f"Bearer {g.token}":
            self.reply(401, {"message": f"bad credentials: {auth}"})
            return
        prefix = f"/repos/{OWNER}/{REPO}"
        try:
            if self.command == "GET" and path == prefix:
                self.reply(200, {"full_name": f"{OWNER}/{REPO}", "default_branch": "main"})
            elif path.startswith(prefix + "/git/ref/heads/") and self.command == "GET":
                branch = path[len(prefix + "/git/ref/heads/"):]
                if branch not in g.heads:
                    self.reply(404, {"message": "Not Found"})
                else:
                    self.reply(200, {"ref": f"refs/heads/{branch}", "object": {"type": "commit", "sha": g.heads[branch]}})
            elif path.startswith(prefix + "/git/commits/") and self.command == "GET":
                sha = path.rsplit("/", 1)[1]
                if sha not in g.commits:
                    self.reply(404, {"message": "Not Found"})
                else:
                    self.reply(200, {"sha": sha, "tree": {"sha": g.commits[sha]["tree"]}})
            elif path.startswith(prefix + "/git/trees/") and self.command == "GET":
                sha = path.rsplit("/", 1)[1]
                if sha not in g.trees:
                    self.reply(404, {"message": "Not Found"})
                else:
                    self.reply(200, g.trees[sha])
            elif path.startswith(prefix + "/git/blobs/") and self.command == "GET":
                sha = path.rsplit("/", 1)[1]
                if sha not in g.blobs:
                    self.reply(404, {"message": "Not Found"})
                else:
                    raw = g.blobs[sha]
                    if g.tamper_blob:
                        raw = raw + b"tampered"
                    self.reply(200, {"sha": sha, "encoding": "base64",
                                     "content": base64.b64encode(raw).decode(), "size": len(raw)})
            elif path == prefix + "/git/blobs" and self.command == "POST":
                raw = base64.b64decode(body["content"], validate=True)
                sha = gh.git_blob_sha(raw)
                g.blobs[sha] = raw
                self.reply(201, {"sha": sha})
            elif path == prefix + "/git/trees" and self.command == "POST":
                sha = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()
                g.trees[sha] = {"sha": sha, "tree": body["tree"], "truncated": False}
                self.reply(201, {"sha": sha})
            elif path == prefix + "/git/commits" and self.command == "POST":
                sha = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()
                g.commits[sha] = {"tree": body["tree"]}
                self.reply(201, {"sha": sha})
            elif path == prefix + "/git/refs" and self.command == "POST":
                assert body["ref"].startswith("refs/heads/")
                branch = body["ref"][len("refs/heads/"):]
                if branch in g.heads:
                    self.reply(422, {"message": "Reference already exists"})
                else:
                    g.heads[branch] = body["sha"]
                    self.reply(201, {"ref": body["ref"], "object": {"type": "commit", "sha": body["sha"]}})
            elif path == prefix + "/pulls" and self.command == "POST":
                if g.fail_pr:
                    self.reply(422, {"message": "Validation Failed"})
                else:
                    number = len(g.pulls) + 1
                    g.pulls.append(body)
                    self.reply(201, {"number": number, "html_url": f"https://example.test/{OWNER}/{REPO}/pull/{number}",
                                     "state": "open"})
            elif path.startswith(prefix + "/git/refs/heads/") and self.command == "DELETE":
                branch = path[len(prefix + "/git/refs/heads/"):]
                if branch in g.heads and branch != "main":
                    del g.heads[branch]
                    self.reply(204)
                else:
                    self.reply(404, {"message": "Not Found"})
            else:
                self.reply(404, {"message": f"unhandled {self.command} {path}"})
        except Exception as e:
            self.reply(500, {"message": f"{type(e).__name__}: {e}"})

    do_GET = handle_one
    do_POST = handle_one
    do_DELETE = handle_one


@pytest.fixture
def fake():
    state = MockGitHub()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.github = state
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    state.url = f"http://127.0.0.1:{srv.server_port}"
    yield state
    srv.shutdown()
    srv.server_close()


def prepare(tmp_path, fake, **kw):
    client = gh.GitHubClient(OWNER, REPO, token=TOKEN, api_url=fake.url)
    opts = dict(file="pricing.py", edits=SAFE_EDIT, allowed_paths=["pricing.py"], base_branch="main",
                rationale="fix discount", out_dir=tmp_path / "out")
    opts.update(kw)
    return gh.prepare_github_patch(client, **opts)


def test_prepare_then_exact_approval_creates_only_draft_pr_and_chain(fake, tmp_path):
    p = prepare(tmp_path, fake)
    assert p["status"] == "AWAITING_APPROVAL" and p["decision"] == "AWAIT_APPROVAL"
    assert p["verification"]["compiles"] is True and p["verification"]["tests_executed"] is False
    assert p["source_repo_changed"] is False and p["audit"]["ok"] is True
    assert p["proposal_hash"] == gh._proposal_hash(p)
    assert "discount_pct / 100" in p["patch_text"]
    assert TOKEN not in json.dumps(p)
    assert fake.requests and all(r["method"] == "GET" for r in fake.requests)
    assert fake.heads["main"] == BASE_COMMIT and not fake.pulls

    client = gh.GitHubClient(OWNER, REPO, token=TOKEN, api_url=fake.url)
    before = len(fake.requests)
    with pytest.raises(gh.ApprovalRequired):
        gh.publish_github_patch(client, p, None)
    with pytest.raises(gh.ApprovalRequired):
        gh.publish_github_patch(client, p, gh.approval_record("0" * 64, "alice"))
    assert len(fake.requests) == before

    approval = gh.approval_record(p["proposal_hash"], "alice")
    result = gh.publish_github_patch(client, p, approval)
    assert result["status"] == "PR_OPENED" and result["outcome"] == "AWAITING_REVIEW"
    assert result["created_branch"] is True and result["rollback"]["attempted"] is False
    assert result["pull_request"]["number"] == 1 and result["pull_request"]["draft"] is True
    assert result["audit"]["ok"] is True and result["source_repo_changed"] is False
    assert TOKEN not in json.dumps(result)
    writes = [r for r in fake.requests[before:] if r["method"] != "GET"]
    assert [(r["method"], r["path"].rsplit("/", 1)[-1]) for r in writes] == [
        ("POST", "blobs"), ("POST", "trees"), ("POST", "commits"), ("POST", "refs"), ("POST", "pulls")]
    pr = fake.pulls[0]
    assert pr["draft"] is True and pr["base"] == "main" and pr["head"] == p["publication_branch"]
    assert "No repository tests were executed" in pr["body"]
    assert fake.heads["main"] == BASE_COMMIT
    assert fake.heads[p["publication_branch"]] != BASE_COMMIT
    assert p["publication_branch"].startswith("firebreak/")

    db = Store(str(Path(p["incident_db"]) if Path(p["incident_db"]).is_absolute()
                   else gh.ROOT / p["incident_db"]))
    assert verify_chain(db.events(p["incident_id"]), p["incident_id"])["ok"] is True
    assert db.state(p["incident_id"]) == "VERIFYING_RECOVERY"
    before_replay = len(fake.requests)
    with pytest.raises(gh.GitHubError, match="not in AWAITING_APPROVAL"):
        gh.publish_github_patch(client, p, approval)
    assert len(fake.requests) == before_replay


def test_structural_and_non_applicable_edits_are_rejected_read_only(fake, tmp_path):
    bad = prepare(tmp_path, fake, edits=[dict(old="    return subtotal\n", new="    import subprocess\n    return subtotal\n")])
    assert bad["status"] == "REJECTED" and bad["decision"] == "REJECT"
    assert bad["proposal_hash"] is None and fake.requests == []
    missing = prepare(tmp_path, fake, edits=[dict(old="this text is not in pricing.py", new="return 0")])
    assert missing["status"] == "REJECTED"
    assert all(r["method"] == "GET" for r in fake.requests)
    assert not any(r["path"].endswith("/pulls") for r in fake.requests)


def test_stale_base_is_rejected_before_writes(fake, tmp_path):
    p = prepare(tmp_path, fake)
    fake.heads["main"] = "9" * 40
    client = gh.GitHubClient(OWNER, REPO, token=TOKEN, api_url=fake.url)
    result = gh.publish_github_patch(client, p, gh.approval_record(p["proposal_hash"], "alice"))
    assert result["status"] == "REJECTED" and result["outcome"] == "STALE_BASE_BRANCH"
    assert not any(r["method"] == "POST" or r["method"] == "DELETE" for r in fake.requests)
    assert fake.heads["main"] == "9" * 40


def test_pr_failure_rolls_back_only_the_new_branch(fake, tmp_path):
    p = prepare(tmp_path, fake)
    fake.fail_pr = True
    client = gh.GitHubClient(OWNER, REPO, token=TOKEN, api_url=fake.url)
    result = gh.publish_github_patch(client, p, gh.approval_record(p["proposal_hash"], "alice"))
    assert result["status"] == "FAILED" and result["outcome"] == "FAILED_ROLLED_BACK"
    assert result["rollback"] == dict(attempted=True, succeeded=True)
    assert result["branch"] not in fake.heads and fake.heads["main"] == BASE_COMMIT
    assert not fake.pulls
    deletes = [r for r in fake.requests if r["method"] == "DELETE"]
    assert len(deletes) == 1 and deletes[0]["path"].endswith(result["branch"])
    assert result["audit"]["ok"] is True


def test_blob_integrity_redirect_http_and_token_redaction(fake, tmp_path):
    fake.tamper_blob = True
    with pytest.raises(gh.GitHubError, match="does not match its git blob sha"):
        prepare(tmp_path, fake)
    fake.tamper_blob = False
    with pytest.raises(gh.GitHubConfigError, match="plain http"):
        gh.GitHubClient(OWNER, REPO, token=TOKEN, api_url="http://example.test")
    with pytest.raises(gh.GitHubConfigError, match="not set"):
        gh.GitHubClient(OWNER, REPO, token="", api_url=fake.url)
    client = gh.GitHubClient(OWNER, REPO, token=TOKEN, api_url=fake.url)
    with pytest.raises(gh.GitHubError) as err:
        client._request("GET", "/redirect")
    assert err.value.status == 302 and "redirect refused" in str(err.value).lower()
    bad = gh.GitHubClient(OWNER, REPO, token="wrong-token", api_url=fake.url)
    with pytest.raises(gh.GitHubError) as err:
        bad.repository()
    assert "wrong-token" not in str(err.value) and "[REDACTED]" in str(err.value)


def _signed_check(body: dict, secret: str) -> tuple[bytes, str]:
    raw = json.dumps(body, separators=(",", ":")).encode()
    return raw, "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


def _failed_check(head_sha: str = BASE_COMMIT, conclusion: str = "failure") -> dict:
    return dict(
        action="completed",
        repository=dict(full_name=f"{OWNER}/{REPO}", default_branch="main"),
        check_run=dict(name="ci/tests", status="completed", conclusion=conclusion, head_sha=head_sha),
    )


def test_signed_failed_check_event_prepares_once_and_replay_is_rejected(fake, tmp_path):
    secret = "webhook-test-secret-0123456789"
    raw, sig = _signed_check(_failed_check(), secret)
    client = gh.GitHubClient(OWNER, REPO, token=TOKEN, api_url=fake.url)
    out = tmp_path / "out"
    p = gh.process_check_event(client, event="check_run", delivery_id="delivery-00000001", body=raw,
                               signature=sig, secret=secret, file="pricing.py", edits=SAFE_EDIT,
                               allowed_paths=["pricing.py"], base_branch="main", out_dir=out)
    assert p["status"] == "AWAITING_APPROVAL"
    assert p["trigger"] == dict(event="check_run", delivery_id="delivery-00000001",
                                head_sha=BASE_COMMIT, check_name="ci/tests", conclusion="failure")
    assert p["proposal_hash"] == gh._proposal_hash(p)
    assert p["source_repo_changed"] is False and fake.pulls == []
    assert all(r["method"] == "GET" for r in fake.requests)
    before = len(fake.requests)
    with pytest.raises(gh.GitHubError, match="duplicate GitHub webhook delivery"):
        gh.process_check_event(client, event="check_run", delivery_id="delivery-00000001", body=raw,
                               signature=sig, secret=secret, file="pricing.py", edits=SAFE_EDIT,
                               allowed_paths=["pricing.py"], base_branch="main", out_dir=out)
    assert len(fake.requests) == before


def test_webhook_signature_body_and_event_validation(fake, tmp_path):
    secret = "webhook-test-secret-0123456789"
    raw, sig = _signed_check(_failed_check(), secret)
    client = gh.GitHubClient(OWNER, REPO, token=TOKEN, api_url=fake.url)
    out = tmp_path / "out"
    with pytest.raises(gh.GitHubConfigError, match="signature verification failed"):
        gh.process_check_event(client, event="check_run", delivery_id="delivery-00000002", body=raw,
                               signature="sha256=" + "0" * 64, secret=secret, file="pricing.py",
                               edits=SAFE_EDIT, allowed_paths=["pricing.py"], out_dir=out)
    with pytest.raises(gh.GitHubConfigError, match="signature verification failed"):
        gh.process_check_event(client, event="check_run", delivery_id="delivery-00000003",
                               body=raw.replace(b"failure", b"timed_out"), signature=sig, secret=secret,
                               file="pricing.py", edits=SAFE_EDIT, allowed_paths=["pricing.py"], out_dir=out)
    assert not fake.requests

    success_raw, success_sig = _signed_check(_failed_check(conclusion="success"), secret)
    ignored = gh.process_check_event(client, event="check_run", delivery_id="delivery-00000004",
                                     body=success_raw, signature=success_sig, secret=secret,
                                     file="pricing.py", edits=SAFE_EDIT, allowed_paths=["pricing.py"], out_dir=out)
    assert ignored["status"] == "IGNORED" and "does not require remediation" in ignored["reason"]
    push_raw, push_sig = _signed_check(dict(ref="refs/heads/main"), secret)
    ignored = gh.process_check_event(client, event="push", delivery_id="delivery-00000005",
                                     body=push_raw, signature=push_sig, secret=secret,
                                     file="pricing.py", edits=SAFE_EDIT, allowed_paths=["pricing.py"], out_dir=out)
    assert ignored["status"] == "IGNORED" and ignored["reason"] == "unsupported event"
    assert not fake.requests
    with pytest.raises(gh.GitHubConfigError, match="missing repository.full_name"):
        gh.process_check_event(client, event="check_run", delivery_id="delivery-00000006",
                               body=b'{"action":"completed","check_run":{"status":"completed","conclusion":"failure","head_sha":"' + BASE_COMMIT.encode() + b'"}}',
                               signature="sha256=" + hmac.new(secret.encode(), b'{"action":"completed","check_run":{"status":"completed","conclusion":"failure","head_sha":"' + BASE_COMMIT.encode() + b'"}}', hashlib.sha256).hexdigest(),
                               secret=secret, file="pricing.py", edits=SAFE_EDIT, allowed_paths=["pricing.py"], out_dir=out)


def test_check_event_commit_mismatch_rejects_before_source_read_or_writes(fake, tmp_path):
    secret = "webhook-test-secret-0123456789"
    raw, sig = _signed_check(_failed_check(head_sha="9" * 40), secret)
    client = gh.GitHubClient(OWNER, REPO, token=TOKEN, api_url=fake.url)
    out = tmp_path / "out"
    p = gh.process_check_event(client, event="check_run", delivery_id="delivery-00000007", body=raw,
                               signature=sig, secret=secret, file="pricing.py", edits=SAFE_EDIT,
                               allowed_paths=["pricing.py"], base_branch="main", out_dir=out)
    assert p["status"] == "REJECTED" and p["verification"]["head_matches_trigger"] is False
    assert p["source_repo_changed"] is False and fake.pulls == []
    assert fake.requests and all(r["method"] == "GET" for r in fake.requests)
    assert not any("/git/trees" in r["path"] or "/git/blobs" in r["path"] for r in fake.requests)


def test_cli_check_event_verifies_signature_and_writes_proposal(fake, tmp_path, monkeypatch):
    secret = "webhook-test-secret-0123456789"
    raw, sig = _signed_check(_failed_check(), secret)
    payload = tmp_path / "event.json"
    payload.write_bytes(raw)
    cand = tmp_path / "candidate.json"
    cand.write_text(json.dumps(dict(file="pricing.py", edits=SAFE_EDIT, rationale="ci repair")))
    out = tmp_path / "out"
    monkeypatch.setenv(gh.TOKEN_ENV, TOKEN)
    monkeypatch.setenv(gh.WEBHOOK_SECRET_ENV, secret)
    rc = gh.main(["check-event", "--event", "check_run", "--delivery", "delivery-00000008",
                  "--signature", sig, "--payload", str(payload), "--candidate", str(cand),
                  "--allowed", "pricing.py", "--base-branch", "main", "--api-url", fake.url,
                  "--out-dir", str(out)])
    assert rc == 0
    files = list(out.glob("proposal-check-*.json"))
    assert len(files) == 1
    proposal = json.loads(files[0].read_text())
    assert proposal["status"] == "AWAITING_APPROVAL" and proposal["trigger"]["delivery_id"] == "delivery-00000008"
    assert TOKEN not in files[0].read_text() and secret not in files[0].read_text()
