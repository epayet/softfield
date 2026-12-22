# Review: F399 Tests that fail on a busy machine: keep subprocess off the fake clock

- **Status:** done, signed off by the owner on 2026-12-22.

**Status:** round 1 done, ready for sign-off.

### 1. What changed
- `check-all` no longer fails because the machine is busy: the two review-parking tests read exactly 12:00 again, however slow the machine is.
- How it won't happen again: one rule for every test, in `tests/conftest.py`, keeps Python's own `subprocess` on the real sleep, so no fake clock (old, new or copied) can be moved by a slow child program.
- One fake clock instead of two: `test_milestone.py`'s copy now builds on the shared one.

### 2. How to test it yourself
1. On the desktop, start something heavy (a local-model run, or a build) so the machine is busy.
2. Press Check all on the dashboard (or wait for the next run's gates).
3. Check that it passes, and that the two parking tests in `test_milestone.py` aren't among any failures.

### 3. Done when, as of now
- **Met:** the two tests' clock is fully fake: Python's `subprocess` can no longer move it, and no assertion was loosened (both still check exactly "12:00").
- **Met:** "how to make that not happen again": the fix sits in one rule that every test gets automatically, and a new test (`test_subprocess_keeps_the_real_sleep`) fails if that rule is ever removed.
- **Your check:** a `check-all` on a busy machine passes.

### 5. Decisions made along the way
- **The review dropped a type cast in the new `clock` fixture.** Annotating its parameter does the same job with one import fewer. *The review.*

### 6. What next
- **Factory:**
  > A milestone with one tests-only ticket and a clean pre-review shouldn't wait days for Claude's weekly limit before its review: let it go ahead to sign-off with a lighter check.
  > Simpler: in `tests/runner/conftest.py`, `fake_clock` fills a `slept` list that nothing reads; drop it and its append (2 lines).

### 8. How the work went
- The plan found the real cause in the code (a copied fixture that missed F38's fix) rather than loosening the time checks, so the local model fixed it in one attempt with no failed gates.

### 9. What clogged the factory line
- The review waited about 93 hours (18 Dec 00:20 to 21 Dec 21:25) for Claude's usage limit after the code was done. Fix: the Factory plant under 6, a lighter path for small tests-only milestones.

<!-- runner report -->
<!-- /runner report -->
