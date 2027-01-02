---
id: f480-02-no-guess-of-a-replys-time
milestone: f480-the-planning-timing-slider-when-lead
area: factory
difficulty: 3
depends_on: []
files:
  - factory_dashboard/coming.py
  - factory_dashboard/planning.py
  - factory_dashboard/planning_page.py
  - factory_dashboard/thread.py
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_planning_page.py
  - tests/factory_dashboard/test_thread_since.py
---

### Goal
The Planning page and a card's conversation say where a reply stands and how long the lead has been writing it, and never guess how long is left.

### Context
Read D1 and D2 in `.softfield/cards/f480-the-planning-timing-slider-when-lead.md`. The Proposed half of `.softfield/cards/f480-mockup/working-now.html` shows the words; its new frame and tag are f480-03's, not this ticket's.
- In `factory_dashboard/coming.py`, `reply_line` and `_next_reply` write the words, and `_typical` gives the average they guess from. Take the guess out of both, then remove what nothing uses any more: `_typical`, `_about`, `_TYPICAL`, `_MINUTE`, and `done` and `typical` on `Place`. `elapsed` stays: the tile reads it.
- `_next_reply` then has no use for its connection and project: drop them there and in its three callers (`factory_dashboard/planning.py`, `factory_dashboard/planning_page.py`, `factory_dashboard/thread.py`).
- If f33-02 has already moved `_typical` to `factory_dashboard/overview.py` as `typical_job`, drop only its import here: the Overview uses it.
- In `factory_dashboard/planning_page.py`, `factory_now` gives the tile `all`, the time for the whole line: it goes, with its words in `factory_dashboard/templates/planning.html`.
- In the same template, the bar and the line under it (`writing-bar`, `writing-elapsed`) go, with their rules in `factory_dashboard/static/dashboard.css`.
- Existing tests that expect the minutes change to the new words. Search the three test files for "about", "any minute now" and "min left".

### Done when
- being written: "the lead is writing this reply · 2 min in", and "the lead is looking at the blocked ticket · 2 min in", on the desk and on the conversation
- in line: "next, after F84's reply", "next, after f1-04-live", "3rd in line"; not placed: "waiting for the lead · after F84's reply"
- the tile says "Then 2 replies in line." and "Your next reply: after f1-04-live."
- a reply held for Claude's limit still says until when
- a desk row being written has no bar and no "usual length"
- a new test: with earlier replies to average and one being written, neither `/planning`'s tile and desk nor the conversation says "about N min", "any minute now" or "left"
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 990
gate_failures: ['all-tests']
tokens: 10518
```
