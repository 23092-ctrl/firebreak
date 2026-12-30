# Final competitive assessment

**Assessment date:** 2026-12-30  
**Deadline:** 2026-12-31 20:45 IST (15:15 UTC)  
**Submission:** Firebreak — a proof-before-approval verification gate for AI-written patches.

## Executive assessment

| Measure | Estimate |
|---|---:|
| Current workspace submission strength | **~78 / 100** |
| Honest range | **75–80** |
| Expected with GitHub Pages enabled and checked | **~81 / 100** (79–83) |
| Realistic ceiling if Render is deployed and a genuine current UI walkthrough is uploaded | **~84–87** |
| Confidence | Medium; based on rubric mapping, not judge feedback |

This is an internal, non-official estimate. It should not be presented to judges as a score. The public artifact record is strong, but the submission is not yet award-ready because the public Pages URL returns 404, no live Render URL exists, and no video clearly demonstrates the newly added `/agentic` selector. The current workspace also adds uncommitted hardening and browser tests. The preserved fallback video is usable and honest but predates parts of the final UI.

## Rubric mapping

| Criterion | Weight | Estimated score | Rationale |
|---|---:|---:|---|
| Technical architecture and engineering depth | 35% | **27 / 35** | Typed role-separated workflow, read-only snapshots, allowlisted patch identity, Docker-backed pytest gates, human-approval boundary, deterministic evidence receipts, trace hash chains, and a tested FastAPI judge portal with offline static export. Depth is limited to a compact benchmark suite and one shared model runtime, not production-scale multi-tenant infrastructure. |
| Innovation and originality | 25% | **19.5 / 25** | The core idea is sharp: AI may propose patches, but it does not self-approve just because tests pass. The immutable `AWAIT_APPROVAL` gate and evidence verifier that deliberately contradicts over-strong claims are distinctive. Novelty is reduced by a crowded AI-code-review and agentic-repair field; this is a focused verification control rather than a new foundation model or general agent platform. |
| Real-world utility and scalability | 25% | **18 / 25** | Directly relevant to teams adopting coding agents safely. Runs locally or as a read-only judge server, supports multiple repositories, and can be wired into GitHub Actions. Not yet validated with production teams, real pull requests, or enterprise controls; no live hosted instance at assessment time. |
| Execution and demo clarity | 15% | **13.5 / 15** | Reproducible tests (214 current tests; 200 on public `main`), public CI, 11 claim checks, 27 trace chains, real-browser interaction tests, and an explainable UI. The fallback video covers the core gate but does not clearly show the new four-target `/agentic` selector; the static mirror is not yet publicly reachable via Pages. |

**Weighted total:** 27 + 19.5 + 18 + 13.5 = **78 / 100**.

## Strongest evidence to show judges

1. **One real defect, three separate role calls** — diagnosis, repair, and review handoffs over a read-only snapshot; patch digest matched; 7/7 targeted and 297/297 full-suite Docker tests; final state `AWAIT_APPROVAL`, `approved=false`, zero source changes.
2. **Four-target breadth** — 4/4 verified targets across 3 repositories, 12 role invocations, 1,834 passing full-suite tests in aggregate, still zero approvals or source repository changes.
3. **Claims that can fail verification** — 11 allowlisted claims, with 3 explicitly `CONTRADICTED` rather than hidden. This is a stronger integrity signal than a dashboard of only green checks.
4. **Read-only judge design** — write methods return 405, deployment guidance isolates the read-only Judge Portal from the privileged local console, and the API is checked for host-path leakage.
5. **Traceability** — 27 traces, 48 model calls, 27/27 valid hash chains, plus static-export tests and public CI on commit `5bee2e8` (before the local uncommitted sprint changes).

## Main weaknesses and likely judge questions

| Weakness | Honest answer | Mitigation before submission |
|---|---|---|
| Live URLs missing | Public `https://23092-ctrl.github.io/firebreak/` is 404 and Render is not deployed. | Enable GitHub Pages; deploy `firebreak-judge` on Render and run the smoke script. |
| Static mirror is not live | `gh-pages` contains exported files, but Pages is disabled. | Enable Pages from `gh-pages` branch in repository settings. |
| Video does not show final `/agentic` UI | Existing video is 120.16 s H.264/AAC fallback, recorded before the selector work. | Upload it only with accurate description, or record a genuine short current walkthrough if feasible. Never label a synthetic cut as live capture. |
| One model, not consensus | Roles are separate calls with separate prompts and typed handoffs, using `opencode/big-pickle`. | Describe as role separation and independent review stage, not multi-model consensus. |
| No human approval or upstream merge | Gate demonstrates the control; no human approved and no source repo changed. | Frame as proof of enforced stop, not proof of deployment readiness. |
| Judge recomputes from preserved files | No live LLM inference during historical review; static mirror uses export-time recomputation. | Say "recomputed from preserved artifacts" explicitly. |
| Uncommitted local sprint changes | Public GitHub `main` and CI results cover commit `5bee2e8`; local improvements are not yet public. | Commit and push, then rerun CI and redeploy. |

## Readiness distinctions

- **Submission can be filed:** yes, with the existing public repo, public CI evidence, static mirror branch, preserved fallback video, and clear limitations.
- **Submission is fully polished:** no — pending Pages enablement, Render deployment, video fit, and publishing the uncommitted local changes.
- **Award-ready under strongest interpretation of the rubric:** closer with a live judge URL, verified smoke test, crisp short demo focused on the approval boundary, and an explicit evidence map.

## Recommendation

1. Publish the local changes (commit + push) and let public CI pass on the committed revision.
2. Enable GitHub Pages on `gh-pages` and verify the static URL.
3. Deploy the isolated read-only Judge Portal to Render; set `FIREBREAK_JUDGE_ALLOWED_HOSTS` to the assigned hostname and run `deployment/RENDER_POST_DEPLOYMENT_SMOKE_TEST.sh`.
4. Upload the fallback video with a description that honestly notes what it covers, or record a genuine current walkthrough including `/agentic`.
5. Submit Devpost only after the URLs are live and the video is public or unlisted as required.
