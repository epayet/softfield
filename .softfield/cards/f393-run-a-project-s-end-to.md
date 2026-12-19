# Milestone F393: Every merge runs the project's end-to-end tests, not only the review

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-19. Base: git tag `f393-run-a-project-s-end-to-start`. Report: [`.softfield/reviews/f393-run-a-project-s-end-to.md`](../reviews/f393-run-a-project-s-end-to.md).
> Planted by the owner on 2026-12-14.

## Notes
Run a project's end-to-end tests before a lead ticket merges (or in check-all when they're quick), so a ticket that breaks one is caught on its own branch instead of stopping the milestone's review later.

## Plan (2026-12-15, planning room)
- **Why, from the code:** `runner/milestone.py` `review_milestone` runs `run_e2e` (`runner/loop.py`) once per round, before the review; `runner/checks.py` `check_all`, which every merge waits for, never runs it. video-game-guide's M11 review stopped on it on 2026-12-14 (desk item 713, three and a half hours), after ten merges of which only four were lead tickets.
- **The rule is [ADR 63](../adr/63-check-all-runs-the-end-to-end-tests.md):** check-all runs the end-to-end tests, so every merge does.

## Decisions
- **D1: an `e2e` check in `check_all`, last,** named `e2e`, calling the same function the review calls (one rule, one place). Where that function lives is the ticket's choice, as long as `runner/checks.py` and `runner/milestone.py` both call it and no import cycle appears; the review's tests patch `milestone.run_e2e`, so it stays reachable there.
- **D2: no folders, no run:** with `[checks] e2e` empty the check passes with the "none" output (`NO_E2E`), so Softfield's own check-all is unchanged.
- **D3: after F373:** f393-01 waits for f373-01-e2e-command-from-project, so the check runs the project's own command from its first day.
- **D4: the docs follow:** `docs/workflow.md` lists `e2e` among the gates and the review's trigger says the tests already ran at every merge; `runner/gates.py` `is_test_file`'s docstring stops saying "e2e runs on staging, not here".
- **Builds on:** `check_all`, `run_e2e`, `[checks] e2e`, F106 D5's red-main handling (by check name). **Makes removable:** nothing; the review's run stays as the last net (ADR 63 item 5).

## Tickets
| Ticket | Who | Waits for |
|---|---|---|
| f393-01-check-all-runs-e2e | lead (`runner/**` is protected) | f373-01-e2e-command-from-project |
