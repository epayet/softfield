# Milestone F413: Three clean-ups: one spend query, one menu list, one finish for Claude jobs

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-22.

## Notes
- Simpler: in `factory_dashboard/sheet.py`, `_milestone_spend` asks the database a second time whether developer jobs exist, but its first query already returns a developer row, at $0, whenever they do; drop that query, its branch and `seen_roles` (about 12 lines). From F398's review.
- Simpler: in `tests/factory_dashboard/test_app.py`, the menu's ten pages are written out four times (`TABS`, `TEN` and two tests' lists); keep one list of paths and names and build the others from it, about 25 lines less. From F412's review.
- Simpler: a finished Claude job is written to the database by three near-identical blocks (`call_claude` in `runner/session.py`, `_read_only_review` in `runner/review_job.py`, `fresh_reading` in `runner/waits.py`), each followed by the new-model check; make them one function, about 25 lines less. From F407's review.
