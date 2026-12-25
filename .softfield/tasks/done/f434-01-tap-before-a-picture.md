---
id: f434-01-tap-before-a-picture
milestone: f434-let-a-card-s-before-and
agent: lead
difficulty: 5
depends_on: []
files:
  - runner/shots.py
tests:
  - tests/runner/test_shots.py
---

### Goal
A page listed under `## Before and after` can name taps to make first, and the runner makes them before taking its pictures.

### Context
Read D1 to D5 and "What I found" in `.softfield/cards/f434-let-a-card-s-before-and.md`, and the amendment of 2026-12-25 in `.softfield/adr/40-pictures-at-sign-off-in-every-project.md`. Then `runner/shots.py`: `pages`, `_wanted`, `_browse` (its `draw`), `_kept_before`, `_take`. `runner/**` is protected: tests first. The browser tests to follow are `test_real_pictures_and_a_page_that_tries_everything` and `test_a_500_is_recorded_by_the_browser` in `tests/runner/test_shots.py`.

The joints, which f434-02 and f434-03 use:
- `pages` still returns strings. A bullet with taps gives the normal form `/planning, tap "Build", then "Fast lane"`; `pages` in the card's shots.json (`LIST_FILE`) holds the same strings.
- A new function, steps, takes one of those strings and returns the address and the list of taps (empty for a plain address). It imports nothing heavy: the dashboard calls it.
- A before whose tap wasn't found is `taken` with a `reason`; an after is `failed` with one. Both reasons name the words in quotes.

A trap: match a control on its text as written in the page, not as drawn, since the stylesheet upper-cases some of it.

### Done when
- `- /planning` in backticks followed by `, tap "Build", then "Fast lane"` is read as that address with two taps, in order; an address followed by any other words is the plain address, as today
- the same address listed plain and with taps gives two entries, each with its own pictures
- a picture is taken after the taps: a switch tapped on is on, and a closed fold tapped is open, at both widths
- the words match a visible control's text or accessible name, ignoring case and spacing; with no exact match, the first visible control whose text starts with them; a hidden control and a link are never tapped
- a before with no such control is `taken`, pictured without that tap or the ones after it, with its reason, and the reason is still there after a second round
- an after with no such control is `failed`, its reason naming the words
- a tap that takes the browser to another path is `failed`, with a reason saying so
- a tapped button that POSTs, by a form or a script, sends nothing to the app, and one that reaches for another host doesn't get there
- a changed tap starts the card's pictures again, as a changed address does
- a card listing only plain addresses gets the same files and the same list as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
