# Milestone F366: A ticket marked as a refactor skips the "tests fail on main" check

> **State:** done · **Area:** factory · **Origin:** review · **From:** M34 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-15. Base: git tag `f366-let-a-ticket-the-planner-marks-start`. Report: [`.softfield/reviews/f366-let-a-ticket-the-planner-marks.md`](../reviews/f366-let-a-ticket-the-planner-marks.md).
> Planted by the owner on 2026-12-08.

## Notes
Let a ticket the planner marks as a refactor skip the "tests fail on main" check, because a move that keeps the page as it was can never fail on main, and M34's ticket was escalated only for that. From M34's review.

### From F369: The requirement for changes always need a test should be… (merged by the lead on 2026-12-08)
The requirement for changes always need a test should be relaxed a bit sometimes. In refractor only tickets, the tests should not change actually thus is a sign of trust that the code behaviour does not change. 
Also for static websites like video game guide, it may not need tests at all when it's simple and it doesn't have visual tests

## What happened (m34-01)
m34-01-busy-leaves-trip-notes (travel-companion, M34, Simpler: stampu/views.py) moved a rule from `reply_turn` into `_busy` and, as its ticket asked, added a test for a trip reply that loses the race. The test passes on main's code, as a move's tests must, so `tests-fail-on-main` failed Qwen twice and Sonnet once; Opus then landed it ($0.96 in all, four hours). The review's M34-F1 kept the test: "no fix needed".

## Expected outcome
A ticket the planner marks `refactor: true` merges on its tests passing before and after the move, its existing assertions untouched, without an escalation. On a project that lists its content paths (a static site's data, styles, images), a ticket changing only those writes no test. Every other ticket's tests must still fail on main.

## Done when
- `refactor: true` in a ticket's frontmatter is read; anything but true or false fails to parse
- `tests-fail-on-main` passes a refactor ticket and says why; a ticket without the field is gated as today
- pre-flight refuses a refactor ticket none of whose `tests:` exist on main
- `content = [...]` in a project's `[checks]` is read; none by default
- a ticket with `tests: []` parses; pre-flight refuses it unless every path in `files:` matches a content glob
- `task-tests` passes a no-tests ticket whose branch changed only content paths, and fails one that changed anything else
- task-format, task-writing, rules.md items 6–7 and docs/workflow.md say what both kinds of ticket are and how their tests behave

## Decisions
ADR 61 (Proposed), A refactor keeps its tests, and a static site's content needs none, holds them: items 1–9. The plan waits for it.
- **D1: the field is `refactor: true`,** on `Task` beside `tests_only`, parsed the same way (`runner/tasks.py`).
- **D2: the refactor skip sits in `gate_tests_fail_on_main`,** after the `tests_only` branch, with the message "a refactor: its tests pass on main's code, as they should".
- **D3: pre-flight's new problems are constants beside `TESTS_ONLY`:** "a `refactor` ticket names at least one `tests:` file that exists on main (ADR 61 item 4)" and "a ticket with no `tests:` changes only the project's content paths (ADR 61 item 7)".
- **D4: `content` is a field of `Checks`** (`runner/config.py`), a tuple of globs, matched with `matches_any` (`runner/gates.py`) as protected paths are. `tests:` may be empty in `parse_task`; pre-flight, not parsing, judges it.
- **D5: the no-tests check sits in `gate_task_tests`:** with no `tests:`, it passes when every changed file is a content path or in `ALWAYS_ALLOWED`, and names the others when not.
- **D6: video-game-guide's `content` line** is added by its lead at its next plan, once f366-02 is on main; this card changes no other project.
- **Builds on** the `tests_only` field and skip and the `[checks]` table; adds one ticket field and one project setting, so nothing becomes removable.
- **No mock-up:** nothing on a page changes.

## Tickets
- f366-01-refactor-tickets-skip-fail-on-main (lead): the refactor field, its skip, its pre-flight rule and its instructions.
- f366-02-content-needs-no-tests (lead): the `content` setting, empty `tests:`, its pre-flight rule, the `task-tests` check and its instructions. After 01: the same files.
