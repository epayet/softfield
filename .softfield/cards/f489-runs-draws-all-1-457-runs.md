# Milestone F489: Runs and Tickets show the 200 latest, with a link to the rest

> **State:** ready · **Origin:** review · **From:** F440 · **Edited:** no
> Planted by the owner on 2027-01-02.

## Expected outcome
Runs and Tickets open on their 200 latest rows, as Jobs does. One line under each list says how many there are and links to all of them. On Tickets, pressing "set aside" on the plate opens the set-aside tickets at the foot of the page.

## Done when
- Runs lists at most 200 runs, and the line under the list says "the 200 latest of 1,483 · show all ›"
- Tickets lists at most 200 tickets with the same line, and its State and Card filters still search every ticket
- "show all" lists every row, on Runs, Tickets and Jobs, and keeps the filters chosen
- pressing "set aside" on the Tickets plate opens the fold and brings it into view, on a phone too

## Decisions
- **D1, one limit and one line.** `LATEST = 200` in `factory_dashboard/queries.py` takes the place of `SHOWN` in `factory_dashboard/jobs.py`. The line is one macro, `latest_line(shown, total, href)`, in `factory_dashboard/templates/_partials/latest_line.html`. It builds on the line Jobs draws today, which the first ticket removes. It draws nothing when every row is listed.
- **D2, `rows=all` lists everything.** `all=1` already means something else on Runs and Jobs (with the runs that did nothing, with the checks that Claude is back), so the two stay apart and can be used together. With `all=1` alone a page still lists 200.
- **D3, the database cuts the list,** with a count beside it, as `def list_jobs` does today. Filters apply before the cut, so they search every row.
- **D4, a plate's count can be a link.** In `page_plate`, a number may carry an address as its third value; a pair draws as it does today. Only "set aside" uses it.
- **D5, the address opens the fold.** `/tickets#later` opens the set-aside fold, from the plate or from a link elsewhere. The fold stays closed on a plain `/tickets`.
- **D6, no pages of 200.** "Show all" draws the whole list, as Archived on Planning and the Milestones page do. Going back 200 at a time would be a new mechanism for a list that is rarely read to its end.

## Tickets
| Ticket | What | Who |
|---|---|---|
| f489-01-one-line-for-the-rest | the shared limit and line, first on Jobs, which gets its link | developer |
| f489-02-runs-latest-200 | Runs lists 200, with the line | developer |
| f489-03-tickets-latest-200 | Tickets lists 200, with the line | developer |
| f489-04-set-aside-opens-its-fold | the plate's count opens the fold | developer |

## Facts found
Read on 2027-01-02.
- **Still needed:** `def list_runs` in `factory_dashboard/runs.py` and `def list_tickets` in `factory_dashboard/tickets.py` have no limit. `git log` shows nothing on either since F440's review.
- **Sizes:** 1,483 runs with work, every project together, of 4,176; 1,418 tickets in softfield alone; 4,634 jobs without the checks.
- **Jobs has no link to its rest** today: it says "the 200 latest of 4,634" and stops there.
- **What 200 covers:** runs back to 25 Dec, softfield's tickets back to 26 Dec, jobs back to 28 Dec.
- **Tickets puts those never worked on last,** so the 132 ready ones are all past row 200. State: ready lists them, and the Queue page shows them in order.
- **The plate:** a link to a closed `<details>` scrolls to it and leaves it closed, so opening it takes a few lines of script. Pressing the same link twice fires no `hashchange`, so the press itself has to open the fold.
- **No size risk:** the modules are far from 2,000 lines, and `tests/factory_dashboard/test_tickets.py` has 1,714 of 4,000.
- **Ruled out:** a time measurement as the reason. The reason is the length of the page; nothing here was timed.

## Before and after
- `/runs`
- `/jobs`
- `/tickets`
- `/tickets#later`

## Notes
Runs draws all 1,457 runs and Tickets about 1,500 tickets on one page: show the 200 latest, like Jobs, with a link to the rest, and make "set aside" on the Tickets plate open its fold.
