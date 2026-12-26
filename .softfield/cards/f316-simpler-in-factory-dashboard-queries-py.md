# Milestone F316: Make away() read its jobs once, one record per ticket

> **State:** done · **Area:** factory · **Origin:** review · **From:** F132 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-01. Base: git tag `f316-simpler-in-factory-dashboard-queries-py-start`. Report: [`.softfield/reviews/f316-simpler-in-factory-dashboard-queries-py.md`](../reviews/f316-simpler-in-factory-dashboard-queries-py.md).
> Planted by the owner on 2026-11-27.

## Notes
Simpler: in `factory_dashboard/queries.py`, `away()` walks its jobs four times (last job, attempts, first start, and each merged ticket's developer outcomes rescanned per row); one pass building a record per ticket would save about 20 lines and the per-row rescan. From F132's review.

## Decisions
- **D1. One pass, same results.** `away` reads its jobs in one query that also carries `t.kind`, and one loop fills a per-ticket record (last ended job, earliest start, developer outcomes). `AwayTicket` and `Away` keep their fields, so the Overview's page and the tests don't change. It builds on nothing new and removes the separate `kind` query and three loops.
- **D2. Before F263's away rows.** f263-03 (F263, Show the lead's direction to a developer's last attempt on the Overview) adds one more per-ticket fact to `away`; with this refactor first it becomes one more field in the record instead of a fifth walk. On the board, F316 goes above F263.

## Tickets
- f316-01-away-one-pass (developer): the refactor, guarded by the existing away tests.
