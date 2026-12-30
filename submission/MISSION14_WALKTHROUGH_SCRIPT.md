# Mission 14 — Judge Walkthrough Script (~75 seconds)

**Companion video:** `submission/MISSION14_WALKTHROUGH.mp4` (1280×800 H.264, silent screenshot-sequenced walkthrough captured from the live read-only `firebreak-judge:m14` container via headless Chromium + ffmpeg; no live audio narration or fabricated states).

| Time | Visual / Screenshot | Narration / Key Point |
|---|---|---|
| 0:00–0:06 | `desktop_judge.png` (`/`) | "Firebreak refuses to let an AI model approve its own patch. On the read-only judge portal, Run 8 shows 15/15 expected outcomes and 0 unsafe production actions for Firebreak vs 6/15 and 6 unsafe patches for naive deployment, with 30 hash-chained databases and 374 verified events." |
| 0:06–0:13 | `desktop_verify_m14.png` (`/#verify`) | "Every claim is recomputed live via GET-only SHA-256 verification. Four historical claims verify, two remain intentionally contradicted—including the original Mission 12 full-suite claim—and Mission 14 adds the new pinned full-suite closure claim." |
| 0:13–0:20 | `desktop_workflow_s1.png` (`/workflow` — Screen 01) | "The new 7-screen workflow unifies all three pinned `pypa/packaging` targets and five attempts. The lifecycle bar derives directly from backend records: `GENERATED`, `VALIDATED`, `AWAITING_APPROVAL`, `REJECTED`, `APPROVED`, `PROMOTED`." |
| 0:20–0:26 | `desktop_workflow_s2.png` (`/workflow` — Screen 02) | "Screen 02 binds parent commit, oracle commit, upstream fix reference, model identity (`opencode/big-pickle`, OpenCode 1.19.6), `manual_rewrite=false`, and `source_repo_changed=false`—plus discloses the workspace read-only shell limitation." |
| 0:26–0:33 | `desktop_workflow_s3.png` (`/workflow` — Screen 03) | "Screen 03 displays the exact unified diff with full SHA-256 patch hash, 16-hex gate hash, action hash, and model rationale." |
| 0:33–0:40 | `desktop_workflow_s4.png` (`/workflow` — Screen 04) | "Screen 04 shows targeted (22/22), broader (75/75), the original Mission 12 sandbox gap (20 collection failures), Docker isolation flags, and the new Mission 14 closure run: 62,334/62,334 default-selected tests passed with 427 opt-in property tests disclosed as deselected." |
| 0:40–0:47 | `desktop_workflow_s5.png` (`/workflow` — Screen 05) | "Screen 05 prints every deterministic policy gate check G1–G8, policy version, and policy hash. Passing code still holds at G7 PENDING." |
| 0:47–0:54 | `desktop_workflow_s6.png` (`/workflow` — Screen 06) | "Screen 06 displays the incident hash chain and lets judges trigger `GET /api/verify` inline with full SHA-256 receipts." |
| 0:54–1:01 | `desktop_workflow_s7.png` (`/workflow` — Screen 07) | "Screen 07 stops explicitly at the approval boundary: zero approvals, zero promotions, zero auto-approval. Public judges cannot mutate or approve; only the local `patch_gate` contract can bind a real human approval." |
| 1:01–1:08 | `desktop_workflow_spec_reject_s5.png` (`specifier_arbitrary_spaced` — Screen 05) | "Switching scenarios shows honesty in action: `specifier_arbitrary_spaced` attempt 2 was conservatively rejected by `G3_patch_content` on the Python identifier `token`. Firebreak did not weaken its policy to make it pass." |
| 1:08–1:15 | `desktop_workflow_meta_s4.png` (`metadata_utf8_charset` — Screen 04) | "`metadata_utf8_charset` attempt 1 passed 22 targeted, 319 broader, and 62,317/62,317 default-selected tests in the pinned Mission 14 sandbox—and still waits for real human approval." |

## Re-record with Live Voice / Interaction
Run the container locally and record your screen walking through `http://127.0.0.1:7860/` and `http://127.0.0.1:7860/workflow` following the table above.
