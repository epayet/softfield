---
id: f298-04-away-one-line-per-card
milestone: f298-after-the-queue-page-i-want
difficulty: 4
depends_on: [f298-02-history-page]
files:
  - factory_dashboard/queries.py
  - factory_dashboard/templates/_partials/away.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_overview.py
area: factory
---

## Goal
The Overview's While you were away shows one line per card instead of one row per ticket, says on that line what went wrong, and links to the History.

## Context
- The picture to build: `.softfield/cards/f298-mockup/history.html` (Proposed, "Overview · While you were away").
- Read `.softfield/cards/f298-after-the-queue-page-i-want.md`, D6.
- The data: `away` and `away_every` in `factory_dashboard/queries.py` (`Away`, `AwayTicket`); the panel: `factory_dashboard/templates/_partials/away.html`, swapped in place by `away_partial` in `factory_dashboard/overview.py`.
- A ticket's card is its `tickets.milestone_id`; a bug's line is "Bugs".

## Done when
- Each card with a ticket merged in the stretch has one line: its key and title, its project's plate when several projects show, "N merged" (with "first try" when every one was), the ticket that needed more said in words ("f123-02: qwen ran out of time twice, Sonnet finished it"; an escalation names the lead), its first start to last finish and its Claude cost.
- Lines run newest card first; the head counts line stays as it is; ticket goals no longer show here.
- Below the lines, "The whole night, step by step, in the History ›" opens `/history` on the same stretch.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 6095
gate_failures: ['ruff', 'stopped']
tokens: 13235443
```
