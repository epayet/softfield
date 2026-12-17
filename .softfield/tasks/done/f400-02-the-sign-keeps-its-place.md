---
id: f400-02-the-sign-keeps-its-place
milestone: f400-pausingthe-runner-on-desktop-stops-showing
difficulty: 3
depends_on: []
files:
  - factory_dashboard/templates/base.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_app.py
area: factory
---

## Goal
Pressing the top bar's ⏸ or ▶ changes the words only: the sign stays where it was, disabled, until the next poll's bar replaces it, so nothing in the bar moves.

## Context
- `factory_dashboard/templates/base.html`: the `htmx:beforeRequest` listener for `#factory-status button[data-asked]`. Today it sets the words' `textContent` (which also wipes the phone's `.jobline` and `.on` spans inside them) and removes the button (`setTimeout(() => button.remove())`).
- Change it to: set `disabled` and `aria-disabled="true"` on the button instead of removing it (after the request has left, as the remove waits today), and replace only the words' first text node, keeping their child spans. The failure listeners on the button and the `htmx:oobBeforeSwap` guard (f28-01 D1) stay as they are.
- `factory_dashboard/static/dashboard.css`: `.factory-status .sign`. Add a `:disabled` rule that dims it (lower opacity, default cursor) with the existing tokens; no status colour.
- Card: `.softfield/cards/f400-pausingthe-runner-on-desktop-stops-showing.md`, D2 and D3.
- Tests to change and follow: `test_pause_in_the_top_bar_shows_pausing_at_once_and_posts_a_pause` and `test_pause_survives_a_stale_live_poll` in `tests/factory_dashboard/test_app.py` assert `.sign` is gone after the tap; they now assert it is there and disabled.

## Done when
- After pressing ⏸, the words say "Pausing after …" at once with the dashed edge, and `#factory-status .sign` is still in the page, disabled, at the same x position and width as before the tap (compare its bounding box before and after).
- A stale poll still offering Pause is kept out, as today, and the sign stays disabled; the next fresh bar brings an enabled ▶.
- A failed post still says "Didn't reach the factory: try again".
- On a 390 px wide page with the dot tapped, the `.jobline` and `.on` lines are still in the words after pressing ⏸.
- Pressing ▶ while paused behaves the same way (words "Resuming…", sign kept and disabled).
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1573
gate_failures: []
tokens: 2428497
```
