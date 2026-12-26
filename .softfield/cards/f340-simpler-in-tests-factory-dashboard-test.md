# Milestone F340: Pause and resume tests share one route helper

> **State:** done · **Area:** factory · **Origin:** review · **From:** F317 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-08. Base: git tag `f340-simpler-in-tests-factory-dashboard-test-start`. Report: [`.softfield/reviews/f340-simpler-in-tests-factory-dashboard-test.md`](../reviews/f340-simpler-in-tests-factory-dashboard-test.md).
> Planted by the owner on 2026-12-02.

## Notes
Simpler: in tests/factory_dashboard/test_app.py the three pause and resume tests (around lines 2676–2880) each write the same route that records `/requests` and swaps a stale and a fresh `/live`; one shared helper would save about 40 lines. From F317's review.

## What the code says (2026-12-03)
- `tests/factory_dashboard/test_app.py`: `test_pause_in_the_top_bar_shows_pausing_at_once_and_posts_a_pause` (line 2672), `test_pause_survives_a_stale_live_poll` (2737) and `test_resume_survives_a_stale_live_poll` (2797) each write the same 13-line `route` (static from disk, `/requests` recorded and forwarded with `ASK`, the rest by `client.get`) and the same 5-line wait for the post. They differ only in `/live`: the first aborts it, the other two answer a stale bar first and a fresh one after.
- F317 left these copies on purpose (f317-02: "a copy stays when its route answers some path its own way"), so this card finishes that job for the three alike.
- `test_refused_post_shows_error_and_restores_button` (2859) answers `/requests` with 500 and `/live` from the app: a different shape, it keeps its own route. `_open_on_version_poll` (1046) counts loads: it stays too.

## Decisions
- **D1: one local helper in `test_app.py`,** `_open_with_bars(page, client, bars: list[str]) -> list[str]`: opens `/tickets`; `/static/` from disk; `/live` aborted when `bars` is empty, else answered with `bars[0]` first, `bars[1]` next, and the last one from then on; `/requests` recorded and forwarded with `ASK`; the rest by `client.get`. It returns the list of posted bodies, which fills as the page posts. Builds on: the three copies. Makes removable: the three `route` functions (f340-01).
- **D2: `_posted_kinds(page, posted) -> list[list[str]]`** beside it: the wait of up to 5 s for a post, then `parse_qs(body)["kind"]` of each. Replaces the three copies of that loop.
- **D3: not in the conftest.** Only these three tests use it; `open_page` stays as it is. Its catch-all route can't be overridden after its `page.goto`, so wrapping it would mean a new parameter in a shared helper for three callers.
- **D4: no assertion changes,** and `page.clock.install()` stays before the page opens, where it is now.
