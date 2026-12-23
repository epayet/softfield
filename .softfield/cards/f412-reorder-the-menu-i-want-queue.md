# Milestone F412: The menu in your order: Queue, History, Projects, Memory, Reports first

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-23. Base: git tag `f412-reorder-the-menu-i-want-queue-start`. Report: [`.softfield/reviews/f412-reorder-the-menu-i-want-queue.md`](../reviews/f412-reorder-the-menu-i-want-queue.md).
> Planted by the owner on 2026-12-22.

## Notes
reorder the menu. i want queue, history, projects, memory, reports, jobs, runs, agents, bench

## Expected outcome
After Overview, Planning and Board, the menu reads Queue, History, Projects, Memory, Reports, Jobs, Runs, Agents, Bench, Tickets, in the row on a computer and in More on a phone.

Picture: `.softfield/cards/f412-mockup/menu-order.html` (Today against Proposed, with a width slider).

**Done when:** f412-01 is merged. To test: on a computer at full width, read the row after the striped seam; narrow the window, and pages leave from Tickets backwards into More, with nothing cut. On a phone, tap More: the same ten in the same order.

## Decisions
- **D1. The owner's order, Tickets last.** The note names nine of the ten pages after Board; Tickets is the one left out. It stays, last, so the nine read exactly as asked. This replaces the order of F194 (The menu: Overview, Planning, Board in fixed places) D2, F279 D14, F59 D4 and F180 D7. Queue, Agents and Bench keep their places.
- **D2. Widths and steps follow the pages.** Each page keeps the width it has today, under its new index. By F281 (Every page in one row on a wide screen) D4's formula, 362 + 14 + the pages shown + 130 + 32 px, the steps become 650, 740, 850, 950, 1050, 1120, 1200, 1300 and 1350 px. No new mechanism: one list in `base.html`, the same CSS steps.

## Before and after
- `/`
- `/history`

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | menu-order | D | 2 | – | D1, D2 |

## Found while planning (2026-12-22)
- The order is one list, `more_pages` in `factory_dashboard/templates/base.html` (line 328), drawn twice: the row and More's plate.
- `factory_dashboard/static/dashboard.css` (lines 220-287) sets widths and breakpoints by index, not by page, so a reorder of the list alone would give History Projects' slot and Memory Jobs' 76 px one.
- Needed widths by step: 624, 734, 844, 944, 1044, 1120, 1196, 1292; all ten without More, 1348.
- Apart from the menu, the plain Tickets list is linked from nowhere: other links to `/tickets` carry a milestone filter. Dropping it from the menu would leave the page unreachable.
- Tests that hold the order: `tests/factory_dashboard/test_app.py` (`TABS`, `SEVEN` and the menu's tests) and `tests/factory_dashboard/test_memory.py` (Memory last, index 10).
