# Milestone F315: Copilot's pre-review never starts under softfield run

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-01. Base: git tag `f315-the-copilot-pre-reviews-don-t-start`. Report: [`.softfield/reviews/f315-the-copilot-pre-reviews-don-t.md`](../reviews/f315-the-copilot-pre-reviews-don-t.md).
> Planted by the owner on 2026-11-27.

## Notes
the copilot pre reviews don't seem to be firing when it should: '[07:23:46] ⏸ [runner] the review of f300-the-factory-project-page-shouldn-t waits for Claude · resumes Mon 16:00 (in 80 h 36)' and in theory pre-review should check according to the queue page (dry run?): 'Next: Copilot's pre-review of F300 (softfield)'

## What happened (2026-11-30)
- Claude's week read 100% from 27 Nov 02:52 (a refusal at 02:52, resets Mon 30 Nov 16:00), so the review of F300, The factory project page shouldn't…, parked at 07:23:46, and a pre-review was due (`pre_review_pick`: Claude at its real limit, F300 first in `due_reviews`). The queue page said so: `factory_plan` asks `pre_review_next` when no line goes.
- The runner never asked. Its pre-review step is in `work_queue` (`runner/loop.py`, "ADR 51: nothing else can start…") and runs only when `reviews and not once and take_tickets and not lane_only`. `softfield run` turns every project through `project_round`, whose three passes call `work_queue` with `lane_only=True, once=True`, `take_tickets=False`, or `once=True`: none of them meets that test. Only a single project's `runner run` (not `--once`) could reach it, and the factory no longer runs that way.
- No pre-review job has ever run (`jobs` holds no `pre-review` row). The tests cover `pre_review_pick` and `_pre_review_turn`, but none turns `project_round`.

## Expected outcome
When no project has anything it can start and Claude is at its real limit, `softfield run` runs Copilot's pre-review of the milestone the queue page names, in the owner's project order, as the page says it will.

**Done when:** with Claude's week at 100% and a finished milestone waiting for its review, the runner's next round starts Copilot's pre-review of that milestone, the one "Next:" on the queue page names; while any project has a lane ticket, a queued job or a ticket that can start, no pre-review starts.

**How to test it:** next time Claude's week runs out with a review parked, the console shows "… pre-review" with Copilot's name within a round, a `pre-review` job appears on the card's page, and "Next:" on `/queue` moves on to whatever follows.

## Decisions
- **D1 The round's last pass.** `project_round` gains a fourth step, after both ticket passes find nothing: for each session in the owner's order, `_pre_review_turn(s)` from `runner/review_job.py`, skipping a project the owner paused, its own pause, its archive (`project_pause`, `project_archived`) or its setup (`setting_up`); the first that runs one returns `(False, True)`. While the factory's pause holds, none (the round already returns before the ticket passes). This is the order `factory_plan` shows: a pre-review only when no line of any project goes.
- **D2 One place, not two.** The pre-review branch inside `work_queue` goes: `runner run` for a single project calls the same step from its own idle path (where it was, but through one helper used by both), so the conditions live once. The helper is `_pre_review_round(sessions) -> bool` in `runner/loop.py`; `work_queue`'s idle path calls it with `[s]`.
- **D3 Pinned by a test of the round.** A test in `tests/runner/test_loop.py` turns `project_round` with nothing runnable and `pre_review_pick` stubbed to name a milestone, and asserts the pre-review ran once; with a ticket that can start, it asserts the ticket ran and no pre-review did.
- **Builds on / removable:** builds on `_pre_review_turn` and `pre_review_pick` (ADR 51) as they are; adds no table, setting or page. It removes the `not once and take_tickets and not lane_only` test in `work_queue`, which made the step unreachable from `softfield run`.

## Tickets
| # | id | who | depends on | what |
|---|----|-----|-----------|------|
| 01 | f315-01-pre-review-in-the-round | lead | – | D1–D3 |
