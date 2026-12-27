# Milestone F466: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F453 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: `_merge` in `runner/developer_job.py`, and `_settle_lead_task` and `_finish_branch` in `runner/lead_job.py`, each record the ticket, rate it and delete its branch after `merge_ticket`; let `merge_ticket` do all three, about 6 lines less. From F453's review.
