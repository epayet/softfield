# Milestone F468: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F446 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: `_words` in `test_card.py` and `test_reports.py` and `_text` in `test_planning.py` (all in `tests/factory_dashboard/`) are `row_text` of `test_overview.py` under other names; keep one in `tests/factory_dashboard/conftest.py`, about 10 lines less. From F446's review.
- Simpler: in `tests/factory_dashboard/`, 68 places build the same test client by hand with the same three lines and two imports, so moving one function meant editing dozens of them; let them all call `_client` in `tests/factory_dashboard/conftest.py`, which does exactly that, about 200 lines less. From F447's review.
