# Milestone F419: Clean-ups from reviews

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-24.

## Notes
- Simpler: in `tests/factory_dashboard/test_overview.py`, one helper that returns the away panel's card lines as text replaces the same lines copied into five tests, about 15 lines less. From F298's review.
