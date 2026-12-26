# Milestone F417: Two clean-ups: one name for the part of the line, queue tests use their helper

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F414 · **Edited:** no
> Planted by the owner on 2026-12-23.

## Notes
- Simpler: in `runner/loop.py`, `work_queue` takes three switches for which part of the line to run (`take_tickets`, `lane_only`, `starred_only`); make them one argument that names the part, about 10 lines less. From F414's review.
- Simpler: in `factory_dashboard/thread.py`, `since_review` returns early with the "Nothing since the review" sentence that `_since_stands` already gives for no lines; drop the early return and let it fall through, about 7 lines less. From F405's review.
- Simpler: in `tests/factory_dashboard/test_queue.py`, make `test_done_and_dismissed_requests_never_show` and `test_cross_project_requests_show_their_own_project_names` send their requests with the file's own `_asked` helper instead of opening the database by hand, and drop the page and plan set-up neither uses; about 20 lines. From F411's review.

## Expected outcome
The same factory with about 30 fewer lines: the runner picks work in the same order and no page changes. The runner's code names the part of the line a turn runs in one word, and two tests of the queue page use the helper their neighbours use.

## Done when
- `work_queue` takes one `part` argument in place of its three switches, and every round runs what it ran before
- the two tests in `tests/factory_dashboard/test_queue.py` send their requests with `_asked`, and still check the same rows
- all gates pass

## What I found (2026-12-24)
- **The second note is already done.** F406's review (commit 2b01b906, 2026-12-23) removed the early return from `since_review` in `factory_dashboard/thread.py`; with no lines it now falls through to `_since_stands`. No ticket.
- **The switches:** only `project_round` in `runner/loop.py` sets them, in four combinations: none, `lane_only`, `take_tickets=False`, and `take_tickets=False` with `starred_only`. `runner run` and the two calls in `runner/milestone.py` use the defaults.
- **One test uses a fifth combination,** `lane_only` with `take_tickets=False` (`test_a_lane_cards_checkpoint_runs_in_the_rounds_lane_pass`), which the runner never does. f417-01 says how to change it.
- **Two ready tickets name the old switches,** bug-67 and f234-01; f417-01 rewords them.
- **The queue tests:** `pending` orders by the request's id, so two `_asked` calls keep the order they were sent in, though both start at the same minute.
- **Ruled out:** folding `run_now` into `part`. It names one row whatever the order, and changes how the turn waits and answers the request.

## Decisions
- **D1.** `part` is one of `"all"` (the default), `"lane"`, `"starred"` or `"queued"`, a `Literal` in `runner/loop.py`. `once`, `fill_gap` and `run_now` stay separate: they say how a turn runs.
- **D2.** The two tests keep their names and assertions; only how they send their requests changes.
- **Builds on** `project_round`'s passes (F235 D1, F414 D1) and the `_asked` helper. It makes the three switches removable, and f417-01 removes them.

## Tickets
- f417-01-one-name-for-the-part-of-the-line (lead, `runner/` is protected): D1.
- f417-02-queue-tests-send-with-the-helper (developer, tests only): D2.
