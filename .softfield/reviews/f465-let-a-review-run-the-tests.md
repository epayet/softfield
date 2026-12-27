# Review: F465, A review runs the tests in parallel, as every other check does

- **Status:** reviewed on 2026-12-27, round 1; one nit about a comment, nothing to fix. Ready for your sign-off.

## Sign-off sheet

### In short
A review is now told to run the tests on the project's 16 workers, and this one saw the whole suite finish in 2 minutes.
It matches the plan; there was no mock-up, as no page changes.

### 1. What changed
- A review's instructions now give the test command with `-n 16`, as `check-all` and the gates run it. A review can see the whole suite finish in one command.
- When Claude takes over a ticket that failed, its instructions give that ticket's tests on the workers too.
- The older ticket asking for the same thing, bug-06, is gone from the queue.
- To your question on the card: the tests aren't slow again. They already ran in parallel everywhere else; only the command written in these instructions was left out.

### 2. How to test it yourself
1. Nothing needs a check by hand: this review was the first real use, and its instructions carried the new command.
2. If you want to see it hold, read "How the work went" in the next few reviews: none should mention a test run stopped at 10 minutes.

### 3. Done when, as of now
- **Met:** on Softfield, the test command in a review's instructions runs on 16 workers. This review was given `uv run pytest -q -p no:cacheprovider -n 16 tests/runner tests/factory_dashboard`: 6,786 tests passed in 1 min 59 s.
- **Met:** a project with no workers set gets the same command as before (tests).
- **Met:** `bug-06-review-suite-fits-one-call` has left the queue. Its name is still a line in the board's order file, where it orders nothing; the runner drops it the next time it rewrites the list.

### 6. What next
- **Factory:**
  - Stop asking for the same fix again and again:
    > Before a review writes its ideas, show it the bug tickets already waiting, so it names the waiting one and asks me to move it up instead of suggesting the same fix again: F301, F331, F425 and F453 each suggested the parallel test command while bug-06, which asked for it, sat in the queue.

### 7. Left for later
- The comments on `test_workers` (`runner/config.py` and `runner/templates/project.toml`) say it is for the full suite, but a ticket's own tests use it too. It's wording only, for whoever next edits those lines.

### 8. How the work went
- One lead ticket, by Sonnet at the first attempt, in under 3 minutes for $0.16; the planning reply before it cost $0.92.
- The fix was one line, and reviews had reported the problem since F144. It sat in bug-06 far down the queue until you planted this card. The idea under 6 is meant to bring the next one like it up sooner.

<!-- runner report -->
<!-- /runner report -->
