# F340: Pause and resume tests share one route helper

- **Status:** done, signed off by the owner on 2026-12-08.

**Status:** review done, round 1: no blocking or should-fix findings; ready for sign-off.

### 1. What changed
- Nothing you will see on the dashboard: this is a test-only tidy-up.
- The three pause and resume tests in `tests/factory_dashboard/test_app.py` now share one route helper and one wait for the post, about 40 lines of copied code fewer.

### 2. How to test it yourself
1. Nothing to try on a device: the dashboard's pause and resume buttons behave as before.
2. If you want to, run `uv run pytest -q tests/factory_dashboard/test_app.py -k "pause or resume"`: all pass (37 tests in the review's run).

### 3. Done when, as of now
- **Met:** one local helper `_open_with_bars` replaces the three `route` functions, and `_posted_kinds` replaces the three wait loops (D1, D2).
- **Met:** both stay in `test_app.py`, not the conftest (D3); the refused-post test keeps its own route.
- **Met:** no assertion changed, and `page.clock.install()` is back before the page opens (D4, after the fix ticket f340-02).

### 8. How the work went
- The local model did both tickets in one attempt each. Its first pass moved the clock install after the page opened, against D4; the checkpoint caught it and f340-02 put it back, so a decision written as "stays where it is" still needs the checkpoint to hold it.

<!-- runner report -->
<!-- /runner report -->
