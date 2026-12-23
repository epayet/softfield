# Milestone F413: Clean-ups from reviews

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-22.

## Notes
- Simpler: in `factory_dashboard/sheet.py`, `_milestone_spend` asks the database a second time whether developer jobs exist, but its first query already returns a developer row, at $0, whenever they do; drop that query, its branch and `seen_roles` (about 12 lines). From F398's review.
- Simpler: in `tests/factory_dashboard/test_app.py`, the menu's ten pages are written out four times (`TABS`, `TEN` and two tests' lists); keep one list of paths and names and build the others from it, about 25 lines less. From F412's review.
