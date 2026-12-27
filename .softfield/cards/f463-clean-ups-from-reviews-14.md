# Milestone F463: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F419 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: in `tests/factory_dashboard/test_overview.py`, `row_text` and `_words` are the same function, and about ten tests strip a page's tags by hand with the same line; keep `row_text` and call it everywhere, about 4 lines less and one way to read a page's words. From F419's review.
