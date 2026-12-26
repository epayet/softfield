# Milestone F339: The dashboard shows the runner's stored plan and orders no ticket itself

> **State:** done · **Area:** factory · **Origin:** review · **From:** F279 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-25. Base: git tag `f339-simpler-once-every-factory-has-a-start`. Report: [`.softfield/reviews/f339-simpler-once-every-factory-has-a.md`](../reviews/f339-simpler-once-every-factory-has-a.md).
> Planted by the owner on 2026-12-02.

## Notes
Simpler: once every factory has a stored plan, drop the pre-plan branch of `factory_dashboard/templates/_partials/queue.html` and the queue, queued_jobs, lane and next context `factory_dashboard/overview.py` builds for it, so the dashboard never orders tickets itself (about 80 lines). From F279's review.

## Expected outcome
The dashboard shows only the order the runner stored (`queue_plan`, F279 D1): the Overview's Queue panel, the floor's crates and a card page's ticket list all read it, and the dashboard's own copy of the runner's order (`queries.run_order`) is gone. Nothing changes on screen while a plan is stored, which is always once the runner has made one round.

## Done when
- the Overview's Queue panel has one branch, the stored plan; with none stored it says the same words as `/queue` (`queue.NO_PLAN`)
- the floor's crates and a card page's ready tickets come in the stored plan's order, with its "waits" words
- `queries.run_order`, `queries.in_run_order`, `overview.queued_jobs`, `overview.fast_lane` and what only they fed are deleted, with their tests
- the set-aside bug-23, bug-24, bug-42 and bug-47, which fix the deleted code, are removed

## Decisions
- **D1. "Every factory has a stored plan" already holds.** The runner stores a plan at each pick and on an idle round (F279 D1), so a factory lacks one only before its runner's first round. That case shows `queue.NO_PLAN` ("The runner hasn't worked out a plan yet: it does at its next pick."), as `/queue` does: nothing to wait for.
- **D2. Builds on** `metrics.latest_queue_plan` and `factory_dashboard.queue.build` (F279 D6, D7). **Makes removable** (ADR 52 item 5), each removed in this card: the panel's pre-plan branch (`queue.html` lines 21–70); in `overview.py` the `queue`, `queue_counts`, `lane`, `next`, `passed`, `paused`, `queued_jobs` and `lead_holds` context keys and what builds them, `fast_lane`, `_held`, `queued_jobs`, `QueuedJob`, and `_ProjectLive`'s `lane`, `rest` and `jobs_queued` (f339-01); `queries.run_order` and `queries.in_run_order` (f339-02).
- **D3. What still asked the old order reads the plan** (f339-01): the top bar's "Idle: nothing to do" (`app.py`) and the live part's `all_done` count a project as having work when the stored plan has a line of its project, instead of calling `overview.queue`/`queued_jobs`. `overview.queue` itself stays if other callers use it.
- **D4. Stays:** `CANCELLING` and `open_changes` (the planning desk and threads use them, `factory_dashboard/coming.py`, `factory_dashboard/planning.py`, `factory_dashboard/thread.py`); `/queue`; the runner's own `runner.tasks.run_order` and `dispatch.plan`.
- **D5. The floor and the card page** (f339-02): the floor keeps today's crates (ready tickets and due reviews, the same kinds and markup), only their order and "waits" words come from the plan's lines (`project` + `subject`). A card page orders its ready tickets by their place in the plan and says "waits for …" from the plan's `waits`. A ticket in `ready/` that the plan doesn't list yet (approved since the last round) goes after the listed ones, by ticket number.
- **D6. No mock-up:** with a plan stored, which this factory always has, no page changes; the only new words are `/queue`'s own for a factory with no plan.
