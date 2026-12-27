# Milestone F466: Clean-ups from reviews: a merge's last steps, one merge search, table tests

> **State:** idea · **Origin:** review · **From:** F453 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: `_merge` in `runner/developer_job.py`, and `_settle_lead_task` and `_finish_branch` in `runner/lead_job.py`, each record the ticket, rate it and delete its branch after `merge_ticket`; let `merge_ticket` do all three, about 6 lines less. From F453's review.
- Simpler: `_plan_commit` in `runner/milestone.py`, and `_ticket_files` and `_merged_since` in `runner/review_job.py`, each build the same search for the merges of a list of tickets; make it one function, about 4 lines less. From F453's review.
- Simpler: in `tests/factory_dashboard/test_milestones.py`, about eight tests cut the table into rows and cells by hand where `_row_cells` already does it; use it, or one small helper for the order of the keys, everywhere, about 40 lines less. From F428's review.
