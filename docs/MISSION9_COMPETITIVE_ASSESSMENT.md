# Firebreak — Mission 9 Competitive Assessment

**Date:** 2026-12-26
**Scope:** honest differentiation and competitive judgment after Mission 9; no head-to-head competitor testing was performed.
**Bottom line:** Firebreak has a defensible **narrow safety-and-evidence wedge**, not a new category and not demonstrated market superiority. It is not yet a proven Zyrelyx competitor.

---

## 1. Is Firebreak a genuine Zyrelyx competitor?

**Not on current evidence.** It is a real, inspectable entrant with a complete local loop, but:

- no independent validation or external tester has run it;
- no production deployment or public URL exists;
- no live GitHub event or pull request has been exercised;
- no multi-file OSS repository remediation has been demonstrated;
- no benchmark of current Mission 9 source exists;
- no head-to-head comparison with other entrants or commercial products exists;
- no demo video or submitted package has been delivered.

Calling it a likely category winner would be unsupported. Calling it a credible local prototype with unusually disciplined safety evidence is supported.

---

## 2. Differentiation from ordinary AI-agent wrappers

Most AI-agent wrappers add a model, prompts, tool calls, and a chat/deploy interface. Firebreak's meaningful distinction is **the set of controls around model output**, not the model itself:

1. **Deterministic evidence checks** reject diagnoses that contradict observed facts before action selection.
2. **Same-candidate counterfactual** lets the same archived/live candidate be compared under direct deployment versus guarded deployment.
3. **Shadow replay with invariants** checks proposed changes against failing and healthy traffic in disposable copies, including backward compatibility in the local benchmark.
4. **Exact-candidate proof binding** ties shadow proof, policy gate, and approval to a canonical candidate hash; modifying the candidate invalidates the prior proof.
5. **Authority boundaries outside the model** enforce ownership, patch constraints, attempt limits, and human approval for code changes.
6. **Signed GitHub check-event intake** verifies exact raw payloads, rejects replays through a delivery store, and binds the event to an exact commit before proposal preparation.
7. **Recovery and audit evidence** require post-promotion confirmation and maintain a hash-chained local incident log.

These controls are meaningfully more explicit than a typical wrapper. However, they are **engineering discipline and composition**, not a wholly new mechanism. Guarded deployment, approvals, replay, policy gates, and audit trails are all known in the broader incident-response and change-management market.

**Fair claim:** Firebreak is a narrow demonstration that a weak local model can be wrapped in evidence-bound, policy-gated, approval-gated remediation controls. It is not “just a wrapper” in its control depth, but it is not a fundamentally new class of system either.

---

## 3. Comparison landscape

No live product comparison was run. Public vendor descriptions indicate that adjacent products claim combinations of diagnosis, remediation generation, approvals, governance, and recovery confirmation (for example Datadog Bits Remediation, PagerDuty Paige, Resolve AI, Cleric). Those are vendor claims, not independent test results, and must not be presented as proof of what competitors lack.

Firebreak's potential niche relative to larger platforms:

- **Strength:** small, local, inspectable control chain with explicit counterfactual evidence and deliberate failure/escalation behavior.
- **Strength:** exact-candidate safety story and tamper-evident local audit trail.
- **Weakness:** narrow synthetic environment, tiny local model, local-only deployment, no enterprise integrations, no live GitHub validation, no independent review.
- **Weakness:** single-file repository fixture limits; no demonstrated broad repository or multi-service production capability.

---

## 4. Where the product is genuinely strong

| Area | Defensible statement | Limit |
|---|---|---|
| Evidence discipline | Tests, audits, hashes, and limitations are unusually explicit for a prototype | Self-run; no independent review |
| Safety gating | Approval, ownership, stale-head, replay, and exact-candidate bindings are enforced and regression-tested | Fake GitHub API only; local storage/trusted host |
| Failure honesty | Safe escalation is treated as success; invalid diagnoses are rejected rather than forced | Small model plus deterministic scaffolding carries much of the load |
| Counterfactual demonstration | Same-candidate guard versus naive deployment makes the control value visible | Local testbed and archived/live case limitations |
| Reproducibility | 121-test suite and 12-scenario adversarial harness exist and pass on the author's host | No external execution yet |

---

## 5. What would make it a stronger competitor

1. **One independent validation** of the external package by someone other than the author.
2. **One authorized live GitHub check-event trial** on a disposable repository, with a recorded proposal stopping at approval.
3. **Generic multi-file repository support** and a predeclared evaluation on at least two real OSS repositories, with identical candidates evaluated in naive/rules/Firebreak arms.
4. **A complete browser auth story** (token flow or session design) or an explicit product restriction to trusted localhost use.
5. **A current-source benchmark or explicit product narrative** that does not rely on pre-Mission-9 numbers.
6. **A concise recorded demo** showing the real approval stop, signed event intake, and rejection/escalation paths.

These improve credibility more than adding more model providers or broad autonomous features.

---

## 6. Honest competitive verdict

- **Category novelty:** low to moderate. The individual mechanisms are known; the composition and evidence discipline are the differentiator.
- **Technical credibility:** solid for a narrow local prototype; not production-grade.
- **External validation:** absent.
- **Current competitive rank estimate:** credible local entrant; no evidence of category leadership.
- **Recommended positioning language:** “a narrow, inspectable remediation-control prototype with signed event intake and evidence-bound approval gates,” never “autonomous production SRE” or “first/only” anything.

---

## 7. Final six questions

1. **Genuine Zyrelyx competitor?** Not yet demonstrated; plausible local entrant, no competitive proof.
2. **Different from ordinary AI wrappers?** Yes in control composition and evidence discipline; no in fundamental mechanism novelty.
3. **Independent evidence?** None yet. Everything is self-run.
4. **Production blockers?** No live GitHub validation, no independent audit, single-file OSS limitation, trusted Docker/host, missing TLS/multi-tenancy/auth browser flow, no current-source benchmark.
5. **What would a skeptical judge criticize?** Synthetic local evidence, self-testing, pre-Mission-9 benchmark, single-file repo constraint, incomplete auth/deployment architecture, weak local model.
6. **Single highest-impact next action?** Obtain one authorized, independent/real-world validation (live disposable GitHub check event plus one real OSS multi-file test), or explicitly narrow the product claim to local single-file fixture remediation.
