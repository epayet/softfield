# Milestone F317: Simpler: tests/factory_dashboard/test_app.py repeats the…

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-11-28.

## Notes
Simpler: tests/factory_dashboard/test_app.py repeats the same eight-line `route` function in 47 Playwright tests; one shared `serve(page, client)` fixture in its conftest would save about 350 lines. From F291's review.
