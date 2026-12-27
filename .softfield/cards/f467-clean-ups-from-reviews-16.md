# Milestone F467: Clean-ups from reviews: Milestones order, theme colours, top bar status

> **State:** idea · **Origin:** review · **From:** F428 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: `milestone_rows` in `factory_dashboard/milestones.py` sorts the keys into three lists, then goes through every row once per list to group them again; give each row its group in one sort key, about 15 lines less. From F428's review.
- Simpler: in `tests/factory_dashboard`, about seven tests still work out a theme colour by hand in the browser (in `test_reports.py`, `test_thread.py`, `test_thread_since.py`, `test_thread_proposals.py`, `test_sheet.py` and `test_base.py`); let them call `token_colour` from `conftest.py`, about 15 lines less. From F433's review.
- Simpler: `_status` in `tests/factory_dashboard/test_app.py` and in `tests/factory_dashboard/test_overview.py` read the top bar with the same 27 lines, but for one check only the first makes; keep the stricter one in `tests/factory_dashboard/conftest.py`, about 27 lines less. From F446's review.
