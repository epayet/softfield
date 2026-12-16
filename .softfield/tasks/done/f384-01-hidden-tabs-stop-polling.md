---
id: f384-01-hidden-tabs-stop-polling
milestone: f384-lead-suggestion-background-dashboard-tabs-keep
agent: lead
difficulty: 4
depends_on: [f265-02-live-parts-catch-up, f265-08-logs-box-keeps-up, f265-09-logs-box-scroll-holds-nothing]
files:
  - factory_dashboard/templates/base.html
  - factory_dashboard/static/notify.js
  - factory_dashboard/templates/app_logs.html
  - factory_dashboard/templates/_partials/app_row.html
  - factory_dashboard/templates/_partials/request.html
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_coming.py
---

### Goal
A dashboard tab the owner isn't looking at stops its live parts, keeping only one `/live` look every 30 s for notifications when they are allowed, and catches up at once when it comes back.

### Context
Read the Notes, Done when and D1–D5 in `.softfield/cards/f384-lead-suggestion-background-dashboard-tabs-keep.md`.
- `window.liveIdle`, the version reload (`loadNewVersion` and the `visibilitychange` fetch of `/version`), `#live-poll` and F265's `live-resume` are in `factory_dashboard/templates/base.html`. Notifications are `factory_dashboard/static/notify.js` (`compare`, `FRESH`, `notifyOn`).
- An app's Logs box (`factory_dashboard/templates/_partials/app_row.html`) no longer asks `liveIdle()` since f265-08: its trigger checks only that the box is open and the selection, so a change to `liveIdle()` doesn't stop its polls.
- Measure first: in a browser test, make a page hidden (`Object.defineProperty(document, "hidden", {get: () => true})` and the same for `visibilityState`, then dispatch `visibilitychange` on `document`) and count the requests it makes in 60 s on `/`, `/planning`, a thread (`/planning/<card>`) and `/board`. Write the counts in the card doc's Notes, then again after the change.
- Test first: these fail on main before changing anything:
  1. a hidden `/planning` page makes no request to `/live` or `/planning` in 15 s with notifications not allowed;
  2. with notifications allowed (the existing notification tests in `tests/factory_dashboard/test_app.py` show how), a hidden page fetches `/live` and a new Needs-you item notifies, with no other live request;
  3. a page made visible again polls at once (`live-resume`) and its top bar shows the new state;
  4. a hidden page still reloads on a new version unless something would be lost (keep `test_a_hidden_page_loads_the_new_version_unless_something_would_be_lost` passing).
- Use a short interval in the tests the way the existing tests shorten the polls; don't wait 30 s of real time per test.
- Keep the `liveIdle` tests in `tests/factory_dashboard/test_coming.py` and `test_every_page_has_the_notify_bar_and_polls_live_whether_or_not_allowed` and `test_the_top_bar_refreshes_on_any_page_without_notifications` passing; change an assertion only where it pinned an exact trigger string, and say which in the commit.

### Done when
- `liveIdle()` is false while the page is hidden; the version reload asks `nothingToLose()` instead
- `#live-poll`, a request's "Asked" line, All lines and an app's Logs box make no request while the page is hidden; `#live-poll` and the "Asked" line also poll on `live-resume`
- `notify.js` fetches `/live` every 30 s only while the page is hidden and notifications are allowed, and runs `compare` on its `#live-facts`; `FRESH` is 5 minutes
- the card doc's Notes hold the request counts before and after
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
