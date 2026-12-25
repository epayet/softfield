# Milestone F330: Fix tickets that only change tests are always marked tests-only

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-25. Base: git tag `f330-when-a-pre-review-finding-only-start`. Report: [`.softfield/reviews/f330-when-a-pre-review-finding-only.md`](../reviews/f330-when-a-pre-review-finding-only.md).
> Planted by the owner on 2026-12-01.

## Notes
When a pre-review finding only touches files under tests/, its fix ticket should be marked tests-only whatever kind Copilot gave it, so it goes to Qwen instead of bouncing to an Opus escalation (f317-03).

## What happened (f317-03)
Copilot's pre-review of F317, Simpler tests: factory_dashboard/test_app.py, found that f317-02 left route functions in `tests/factory_dashboard/test_app.py`. It gave the finding the kind `code`, so `fix_ticket` (`runner/review_job.py`) wrote `f317-03-fix-test-app-uses-open` with `files:` only tests but no `tests_only: true`. Pre-flight (`runner/tasks.py`, `TESTS_ONLY`) refuses exactly that shape, so the ticket escalated with 0 attempts. The ticket at fault, f317-02, was itself `tests_only`.

## Decisions
- **D1: the files decide, not the kind.** `fix_ticket` marks a fix `tests_only` when every path in the `files:` it writes is under `tests/`, as well as when the kind is `test`. That is the same test pre-flight runs, so a fix ticket can no longer fail pre-flight on `TESTS_ONLY`. It covers the fallback too: a finding whose file isn't in the repo takes the ticket at fault's files, and when those are only tests (f317-02's were) the fix is `tests_only` as well.
- **D2: the wording follows the kind.** A `test` kind keeps today's Context and Done when ("the code is right, its tests weak"). A `code` kind made `tests_only` by D1 gets a neutral line instead: "It changes only tests: they pass on main's code, before and after." Its Done when keeps "what each finding describes no longer holds" and drops "fail without the change", which can't hold for a change to tests alone.
- **D3: the name.** `-tests` is added to the id for a `tests_only` fix whichever way it got there (F171, Duplicated tickets on the board, D4).
- **Builds on** `fix_ticket` and pre-flight's `TESTS_ONLY` rule; adds no setting or mechanism, so nothing becomes removable.
