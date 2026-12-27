# Milestone F468: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F446 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: `_words` in `test_card.py` and `test_reports.py` and `_text` in `test_planning.py` (all in `tests/factory_dashboard/`) are `row_text` of `test_overview.py` under other names; keep one in `tests/factory_dashboard/conftest.py`, about 10 lines less. From F446's review.
