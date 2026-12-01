# Milestone F328: Count the blocked tickets in away() from their list, not a second query

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-01.

## Notes
Simpler: in `factory_dashboard/queries.py`, `away()` counts the blocked tickets in one query and lists them in another; take the count as `len(blocked_ids)` and drop the counting query, about 5 lines. From F316's review.
