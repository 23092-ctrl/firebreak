# Firebreak V3 video chapters

These chapters match `submission/FIREBREAK_FINAL_WALKTHROUGH_V3.mp4` (216.32 s, recorded 2026-12-31). Each chapter is at least 10 seconds long and the first starts at 0:00.

- 0:00 Problem: one model patch, 25 green current requests, 25 silent 409 outages
- 0:19 Architecture: three separate agent roles across six verified OSS targets
- 0:43 Real diagnosis, repair, and hash-bound patch evidence
- 1:04 Adversarial review: rejected and retried rounds on tomli hex escape
- 1:23 Deterministic G1–G8 verification and the Patch Gate
- 1:46 Human approval boundary and hash verification
- 2:06 Live judge interface, limits, and quota guidance
- 2:28 Quota failure handling and the archived successful run
- 2:55 New live run with real fallbacks, stopped at AWAIT_APPROVAL

## Notes

- The V3 video shows the six-target `/agentic` view and the live `/live` page with an archived historical run (`df2c0b485061`) plus a fresh live run (`924f4c67c889`).
- V2 (151.72 s) is preserved unchanged and shows the earlier four-target view.
- Narration is synthetic; the browser capture is real headless Chromium driven by Playwright.
