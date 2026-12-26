# Milestone F431: Clean-ups from reviews: Overview counts and the two review prompts

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F89 · **Edited:** no
> Planted by the owner on 2026-12-25.

## Notes
- Simpler: in `factory_dashboard/overview.py`, `_agent_allowances` counts Copilot's runs with two near-identical queries and `RAN_SINCE` is never used; keep one query and one wording, about 10 lines less. From F89's review.
- Simpler: in `runner/prompts.py`, the stand-in checkpoint's and the pre-review's prompts each spell out the two kinds of fix and the answer's JSON; keep that text once and use it in both, about 12 lines fewer. From F330's review.
- Simpler: replace `queue` and `Queued` in `factory_dashboard/overview.py` with a count of ready tickets: since F339 only "N tickets waiting and the runner is idle" reads them, so the dashboard still sorts a list nobody sees; about 80 lines less, plus their tests. From F339's review.

## Expected outcome
The Overview's code asks each question once: one query counts Copilot's runs, and one count of ready tickets stands in for a sorted list nobody sees. The stand-in checkpoint and the pre-review get their "kind of fix" instructions from one text. Every page and every prompt says what it says today.

## Done when
- `_agent_allowances` counts Copilot's runs with one query, and `RAN_SINCE` is gone (f431-01)
- `Queued` and `queue` are gone from `factory_dashboard/overview.py`, and "N tickets waiting and the runner is idle" still shows the same number (f431-01)
- the two kinds of fix and the answer's JSON are written once in `runner/prompts.py`, and both prompts still carry them (f431-02)
- all gates pass

## What I found (2026-12-25)
- **The two Copilot queries aren't the same:** with a reading, the first counts the jobs *started* after it, a running one included; with no reading, the second counts only the jobs that have *ended*. A plain merge would change the count while Copilot's first job runs. `test_copilots_month_says_ran_since_with_stale_reading` and `test_copilots_month_says_ran_since_with_no_reading` cover an ended job only.
- **`RAN_SINCE`** is read nowhere, and always says "times"; the line in use says "1 time" too.
- **Who reads `queue`:** `_project_live` and `live_bar`, both only to hand it to `needs_you`, which takes its length and a milestone `_drain` ignores. The Overview's Queue panel, the Queue page and the floor read the runner's stored plan. `factory_dashboard/queue.py` has its own `queue` (the page's route) and `runner/dispatch.py` its own `Queued`: neither is concerned.
- **What the count must keep:** `queue` leaves out a ticket with a running job. That shows after a crash mid-job, when the idle line and the stopped-heartbeat line appear together. No test covers a *ready* ticket with a running job: the fixture's `f1-04-live` is in state `running`.
- **Tests that go with `queue`:** the five in `tests/factory_dashboard/test_overview.py` that read `waits()` (its order and its reasons). The order and the reasons the pages show come from the stored plan and have their own tests.
- **The two prompts differ in three places:** "merged" or "done" ticket, "the merged ticket" or "the card or ticket" for the line the code breaks, and the pre-review's sentence on where a `ticket` id comes from. No test reads the pre-review's prompt.
- **Not touched:** the checkpoint's shadow prompt has a JSON of its own; F432, Clean-ups from reviews, removes the shadow job.

## Decisions
- **D1.** One query keeps both rules: started after the reading, or, with no reading, ended. `RAN_SINCE` goes and the line in use stays.
- **D2.** `ready_count(conn, project)` in `factory_dashboard/overview.py` is one SQL count: tickets in state `ready` with no running job. `needs_you` takes that number as `waiting: int`. `_drain` loses its unused argument.
- **D3.** One private function in `runner/prompts.py` writes the shared text, taking the words that differ. Both prompts stay module constants filled with `.format`, and keep their words; only line breaks may move.
- **Builds on** what is there. It makes `Queued`, `queue`, `RAN_SINCE` and the second copy of the text removable, and the same tickets remove them.

## Tickets
- f431-01-overview-counts-once (developer, refactor): D1, D2. Two notes in one ticket, as both change `factory_dashboard/overview.py`.
- f431-02-kinds-of-fix-written-once (lead, refactor, as `runner/` is protected): D3
