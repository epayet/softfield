# Milestone F441: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F179 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: `_usd` in `runner/report.py` and `usd` in `factory_dashboard/app.py` are the same function; keep one that both use, about 3 lines less. From F179's review.
- Simpler: remove the "clog" part of the floor's document, which no page draws: _clog in factory_dashboard/line.py and clog in factory_dashboard/queries.py, with their tests, about 120 lines and some work saved at every 5-second refresh. From F199's review.
