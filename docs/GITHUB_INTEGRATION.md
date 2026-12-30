# Restricted GitHub integration

**Implementation:** `firebreak/github_integration.py`  
**Tests:** `tests/test_github_integration.py` (9 tests against a local fake GitHub REST server, including Mission 9 signed check-event, replay, and commit-binding tests)  
**Status:** implemented and tested offline; **live GitHub read/publication untested** because no authorized token or disposable repository was available.

## Mission 9 signed check-event intake

Mission 9 added a restricted `check_run` event path. It requires `FIREBREAK_GITHUB_WEBHOOK_SECRET` (16–256 characters) and verifies the `X-Hub-Signature-256: sha256=<hex>` HMAC-SHA256 over the **exact raw request body**. `X-GitHub-Event`, `X-GitHub-Delivery`, repository owner/name, and a 40-character head SHA are validated. Only a completed `check_run` whose conclusion is `failure`, `timed_out`, `action_required`, or `startup_failure` is accepted for processing; other events return `IGNORED`.

Delivery replay is rejected using a SQLite store at `<out_dir>/webhooks/deliveries.db`: a duplicate delivery ID conflicts with HTTP-style status `409` before further GitHub reads or writes. The signed event is bound to its exact `head_sha`; `prepare` rejects a stale head before tree/blob reads, and the event trigger is included in the proposal hash and audit. The CLI `check-event` subcommand verifies a payload file, prepares a proposal, and never publishes or merges.

This path is tested only against a local fake API and locally signed payloads. No real GitHub webhook delivery, token, or disposable repository was available. Do not claim live webhook validation.

## What it does

This is a deliberately narrow, approval-gated path for proposing a source change to one allowlisted Python file at an exact GitHub commit. It is not an autonomous GitHub repair bot and cannot merge.

1. **Scoped identity and transport.** `GitHubClient` reads `FIREBREAK_GITHUB_TOKEN` only from the environment. The API base defaults to `https://api.github.com`; plain HTTP is allowed only for loopback test servers. Embedded credentials, query strings, fragments, and redirects are refused. Requests use `X-GitHub-Api-Version: 2022-11-28`, bounded response sizes, and no token in URLs.
2. **Read-only source retrieval.** `prepare` reads repository metadata, the selected branch head, the commit tree, and one allowlisted regular file through the GitHub Git Data API. It requires a non-truncated tree, a regular file mode (`100644`/`100755`), a bounded source size, UTF-8 decoding, and a matching local Git blob SHA (`blob <len>\\0<bytes>`). The base commit, tree SHA, blob SHA, file mode, and source are recorded.
3. **Deterministic candidate gate.** The operator supplies explicit `old`/`new` edits, an allowlisted `.py` path, and a rationale. The same structural path, patch-size, and forbidden-construct checks as the local repository workflow run before any patched text is compiled. Non-applicable, no-op, and syntax-error edits are rejected without remote writes.
4. **Proposal and audit.** A passing candidate becomes a local JSON proposal with `status: AWAITING_APPROVAL`, a SHA-256 `proposal_hash` binding repository/base identity, file mode, edits, patch text, patch hash, branch name, and structural results. The proposal and audit are persisted in a hash-chained SQLite incident store. `verification.tests_executed` is `false`: only structural checks and Python compilation are verified.
5. **Explicit human approval.** Publication requires a separate `approval_record` containing `approved: true`, the exact full `proposal_hash`, and an operator name, plus an `AWAITING_APPROVAL` audit state with a valid chain. Editing the proposal or reusing an approval for another proposal fails. The CLI additionally prints the patch and requires the operator to type `APPROVE <16-hex-prefix>`.
6. **Draft-only publication.** Publication rechecks that the base branch head and the base blob/tree identities are unchanged, reconstructs the patch from the approved edits, compares its hashes with the proposal, then creates one blob, one tree, one commit, one new `firebreak/<patchhash>-<id>` branch, and one **draft** pull request. It never modifies the base branch, merges, force-pushes, or updates an existing branch. The audit records approval, branch creation, PR opening, or failure.
7. **Failure handling and rollback.** A definite 4xx failure after the new branch was created triggers deletion of only that newly created branch. Uncertain/network failures are reported as `UNCERTAIN_REQUIRES_REVIEW` with `branch_created: true` rather than claiming rollback succeeded. A stale base is rejected before writes.

## CLI

```bash
# Read-only prepare (requires FIREBREAK_GITHUB_TOKEN and network access)
.venv/bin/python -m firebreak.github_integration prepare \
  --repo OWNER/DISPOSABLE-REPO \
  --candidate /tmp/candidate.json \
  --allowed path/to/file.py \
  --base-branch main \
  --out-dir /tmp/firebreak-gh-test

# Signed check_run event (requires FIREBREAK_GITHUB_WEBHOOK_SECRET; exact raw body)
.venv/bin/python -m firebreak.github_integration check-event \
  --event check_run \
  --delivery DELIVERY_ID \
  --signature 'sha256=HMAC_HEX' \
  --payload /path/to/raw-body.json \
  --candidate /tmp/candidate.json \
  --allowed path/to/file.py \
  --out-dir /tmp/firebreak-gh-test

# Human review, then publication as a draft PR (interactive confirmation)
.venv/bin/python -m firebreak.github_integration publish \
  --proposal /tmp/firebreak-gh-test/proposal-....json \
  --operator "Your Name"
```

Candidate JSON shape:

```json
{
  "source": "operator-supplied or model-id",
  "file": "pricing.py",
  "rationale": "Why this edit is proposed",
  "edits": [{"old": "exact existing text", "new": "replacement text"}]
}
```

`--allowed` is repeatable and must include the candidate file. See `docs/EXTERNAL_TEST_GUIDE.md` for an authorized disposable-repository procedure.

## Test evidence and limits

`tests/test_github_integration.py` (9 passed) runs a local loopback fake GitHub API and verifies:

- signed failed `check_run` prepares once and replay of the same delivery is rejected; bad signatures/bodies/events are rejected or ignored; a commit mismatch rejects before source reads or writes;
- the `check-event` CLI verifies and prepares a proposal;
- prepare is read-only, the exact approval is bound to the proposal hash, publication creates only a draft PR, no merge/base update occurs, tokens are redacted, the audit chain verifies, and replayed publication is rejected;
- structural and non-applicable edits are rejected without remote writes;
- a stale base is rejected before writes;
- a PR-creation failure rolls back only the newly created branch;
- tampered blobs, redirect responses, plain HTTP to non-loopback hosts, and missing/invalid tokens are rejected safely.

Honest limits:

- **No live GitHub test was performed.** The fake server validates request/response logic and safety properties, not GitHub account permissions, branch-protection rules, webhook delivery, or API quirks.
- Webhook secrets and tokens are high-value credentials; use a dedicated fine-grained token limited to a disposable repository, a random webhook secret, and rotate/revoke both after testing. A compromised operator machine or credential can still act within its granted scope.
- The integration checks source hashes and compilation, not repository tests, lint, security review, or CI results. The draft PR must still pass CI and human review.
- Approval is a local JSON record and interactive confirmation, not a cryptographic signature or GitHub reviewer approval.
- The local audit store and proposal files are trusted local state; anyone with write access to them is inside the trust boundary.
- GitHub availability/rate-limit or server-5xx failures during publication may require manual cleanup and review.
