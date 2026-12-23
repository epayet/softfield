---
id: f298-10-newest-first-inside-a-card
milestone: f298-after-the-queue-page-i-want
difficulty: 3
depends_on: []
files:
  - factory_dashboard/templates/history.html
  - factory_dashboard/history.py
tests:
  - tests/factory_dashboard/test_history.py
area: factory
---

## Goal
The whole History page reads newest first: scrolling down always goes back in time, inside a card as between cards.

## Context
- Read D9 and D11 in `.softfield/cards/f298-after-the-queue-page-i-want.md`. The picture is the Proposed side of `.softfield/cards/f298-mockup/newest-first.html`; its folds, paces and keys are the next two tickets, not this one.
- `factory_dashboard/templates/history.html` loops over `ch.blocks` and `block.jobs`, both oldest first. `Chapter` and `Block` in `factory_dashboard/history.py` rely on that order (`first_start`, the plate on a ticket's oldest block), so keep it there and reverse in the template only.
- The start plate (`<div class="start">`) is drawn above a block's jobs. The pick happened before the first job, so it now goes below them all.
- The page's script sorts the jobs by `data-t`. Once the page is wholly newest first, the play order is the page's jobs reversed: the sort and `data-t` go.
- `Block.heading` ("F123's review") repeats the job line under it: it goes, with its `<span class="t-name">`.
- In `tests/factory_dashboard/test_history.py`, `plates` finds a plate by the block's name and stops at the first job; it needs another way now that own blocks have no name and the plate comes last.

## Done when
- In a card with several tickets, the ticket that ran last is on top, and each ticket's jobs run from its last to its first; a test reads the job ids of the whole page and finds them in exactly the reverse of the order they started.
- A ticket keeps its name and goal on top of its jobs, and its start plate comes under its oldest job.
- A review, a checkpoint and a planner reply show their job line and their plate with no heading above; `Block.heading` is gone.
- Play still goes from the oldest job to the newest across midnight, and ◀ ▶ step the same way; `data-t` is gone from the page.
- A card's head still reads its span from start to end ("23:08 → 00:46").
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 377
gate_failures: ['stopped', 'task-tests']
tokens: 5352
```
