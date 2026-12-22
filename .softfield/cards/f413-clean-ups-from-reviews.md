# Milestone F413: Clean-ups from reviews

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-22.

## Notes
- Simpler: in `factory_dashboard/sheet.py`, `_milestone_spend` asks the database a second time whether developer jobs exist, but its first query already returns a developer row, at $0, whenever they do; drop that query, its branch and `seen_roles` (about 12 lines). From F398's review.
