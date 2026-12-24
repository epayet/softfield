# Milestone F428: Clean-ups from reviews

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-24.

## Notes
- Simpler: in factory_dashboard/planning.py, archived() and set_aside() each read and build the whole archived list to keep their part of it; build it once and split it in two, about 15 lines less and half the work on every Planning refresh. From F324's review.
