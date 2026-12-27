# Milestone F467: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F428 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: `milestone_rows` in `factory_dashboard/milestones.py` sorts the keys into three lists, then goes through every row once per list to group them again; give each row its group in one sort key, about 15 lines less. From F428's review.
