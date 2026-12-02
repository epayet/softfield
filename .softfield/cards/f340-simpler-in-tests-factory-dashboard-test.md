# Milestone F340: Simpler: in tests/factory_dashboard/test_app.py the three…

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-02.

## Notes
Simpler: in tests/factory_dashboard/test_app.py the three pause and resume tests (around lines 2676–2880) each write the same route that records `/requests` and swaps a stale and a fresh `/live`; one shared helper would save about 40 lines. From F317's review.
