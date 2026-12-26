# Milestone F328: Count the blocked tickets in away() from their list, not a second query

> **State:** done · **Area:** factory · **Origin:** review · **From:** F316 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-02. Base: git tag `f328-simpler-in-factory-dashboard-queries-py-2-start`. Report: [`.softfield/reviews/f328-simpler-in-factory-dashboard-queries-py-2.md`](../reviews/f328-simpler-in-factory-dashboard-queries-py-2.md).
> Planted by the owner on 2026-12-01.

## Notes
Simpler: in `factory_dashboard/queries.py`, `away()` counts the blocked tickets in one query and lists them in another; take the count as `len(blocked_ids)` and drop the counting query, about 5 lines. From F316's review.

## Plan
One developer ticket, `f328-01-blocked-count-from-the-list`: `away()` passes `blocked=len(blocked_ids)` and drops the `SELECT COUNT(*)` on blocked tickets.

## Decisions
- **D1:** the `Away.blocked` field stays. The template `_partials/away.html` and `away_every()` read it; dropping it would touch both for no gain. Nothing new is built, nothing becomes removable beyond the one query.
- No mock-up: nothing on screen changes.
