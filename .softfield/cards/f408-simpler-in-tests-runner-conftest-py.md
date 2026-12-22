# Milestone F408: Drop the unused slept list from the fake_clock test fixture

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-22.

## Notes
Simpler: in `tests/runner/conftest.py`, `fake_clock` fills a `slept` list that nothing reads; drop it and its append (2 lines). From F399's review.
