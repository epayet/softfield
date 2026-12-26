---
id: f311-04-no-split-once-started
milestone: f311-i-can-t-really-comment-on
difficulty: 3
depends_on: []
files:
  - factory_dashboard/merges.py
  - factory_dashboard/thread.py
  - factory_dashboard/templates/thread.html
  - factory_dashboard/templates/proposal.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_thread.py
area: factory
---

## Goal
Once work has started on the card that was kept, its merges offer no "Not a repeat: split it back" button, and two or more of them fold into one line, so the review isn't pushed down the page.

## Context
- The picture to build: `.softfield/cards/f311-mockup/merges-fold.html` (Proposed).
- Read `.softfield/cards/f311-i-can-t-really-comment-on.md`, D7 and D8.
- `factory_dashboard/templates/thread.html`: the `split_back` macro draws the button or the dashed pill. It is called with the merged card's key and the kept card's key, once per "Merged here" line in `#card` and once per `.merged-on-card`.
- `factory_dashboard/thread.py` passes `splitting` and `on_main` to it; pass the started cards the same way.
- `factory_dashboard/board.py` has `STARTED`, the ticket states that mean work began. Use it, don't write the list again.
- One short key can have two `milestones` rows, one of them with `state` "removed" (F65 has): leave removed rows out. A set-aside ticket ("later") doesn't count as started.
- The fold to follow: `details.part` with its `.fold` summary and `.gist` in `#review`, in `factory_dashboard/templates/thread.html` and `factory_dashboard/static/dashboard.css`.
- Tests to follow: the section "split a merge back out" in `tests/factory_dashboard/test_thread.py` (`_merged_away` sets up F107 merged into F95).

## Done when
- A kept card counts as started when one of its tickets is in a `STARTED` state, or its milestone's `status` is "done". Its tickets all "ready" or "later", or no tickets: not started.
- Started: no split button on the kept card's page, nor in the `.merged-on-card` of that kept card on the merged-away card's page. The links stay.
- Not started: both pages are as they are today, button included.
- A card merged into two cards keeps the button for the one that hasn't started, and only that one.
- A split already asked for still shows "Splitting back at the runner's next pick" on both pages, started or not.
- Started, with two or more merges: they are in one closed fold, "Merged here" with "6 cards" (the count) beside it; opened, it lists each card's link, title and date. The fold is open when a split in it is waiting.
- Started, with one merge: its line shows as today, without the button and with no fold.
- On a phone (390 px) and a wide screen, with six merges on a started card, the closed fold takes one line (a browser test measures its height, under 60 px), and `layout_problems` finds nothing.
- `factory_dashboard/templates/proposal.html`'s merged line reads "Done: the lead merged them. Not a repeat? Split it back from either card's page, until work starts on the kept card."
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1601
gate_failures: []
tokens: 19196
```
