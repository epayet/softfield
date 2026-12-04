---
id: f340-01-one-route-for-the-pause-tests
milestone: f340-simpler-in-tests-factory-dashboard-test
difficulty: 2
depends_on: []
area: factory
tests_only: true
files:
  - tests/factory_dashboard/test_app.py
tests:
  - tests/factory_dashboard/test_app.py
---

### Goal
The three pause and resume tests in `tests/factory_dashboard/test_app.py` share one helper that opens the page with a scripted `/live` and records `/requests`, instead of each writing its own `route`, about 40 lines fewer.

### Context
- `.softfield/cards/f340-simpler-in-tests-factory-dashboard-test.md`, "What the code says" and Decisions D1–D4: the helpers' names, signatures and behaviour.
- The three tests: `test_pause_in_the_top_bar_shows_pausing_at_once_and_posts_a_pause`, `test_pause_survives_a_stale_live_poll` and `test_resume_survives_a_stale_live_poll`. Each has a `def route`, a `page.route(f"{ORIGIN}/**", route)`, a `page.goto(ORIGIN + "/tickets")` and a `for _ in range(50)` loop waiting for `posted`.
- The first test aborts every `/live` (`_open_with_bars(page, client, [])`); the two others pass `[stale_fragment, fresh_fragment]`.
- `test_refused_post_shows_error_and_restores_button` and `_open_on_version_poll` keep their own routes (D1's note in "What the code says").
- No assertion changes; `page.clock.install()` stays before the page opens.

### Done when
- `_open_with_bars` and `_posted_kinds` are in `test_app.py`, and the three tests hold no `route` function and no wait loop of their own
- the three tests assert the same things as before
- the listed `tests:` pass with the same number of tests as before
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 916
gate_failures: []
tokens: 930534
```
