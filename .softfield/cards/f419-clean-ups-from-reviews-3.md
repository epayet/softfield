# Milestone F419: Clean-ups from reviews

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-24.

## Notes
- Simpler: in `tests/factory_dashboard/test_overview.py`, one helper that returns the away panel's card lines as text replaces the same lines copied into five tests, about 15 lines less. From F298's review.
- Simpler: the check that a folder holds the factory's own code is written four times (factory_dashboard/card.py, sheet.py and reports.py, and runner/planner_job.py); keep one function and call it from the others, about 12 lines less. From F342's review.
