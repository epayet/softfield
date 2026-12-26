# Milestone F441: Clean-ups from reviews: dollar format, unused clog numbers, the runner's round

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F179 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: `_usd` in `runner/report.py` and `usd` in `factory_dashboard/app.py` are the same function; keep one that both use, about 3 lines less. From F179's review.
- Simpler: remove the "clog" part of the floor's document, which no page draws: _clog in factory_dashboard/line.py and clog in factory_dashboard/queries.py, with their tests, about 120 lines and some work saved at every 5-second refresh. From F199's review.
- Simpler: in `runner/loop.py`, `project_round` repeats the same "give each project a turn, stop at the first that ran" loop for the setups, the fast lane, the starred replies, the queued jobs and the tickets: merge them into one helper, about 10 lines fewer. From F277's review.

## Expected outcome
Dollars are written by one function everywhere, the floor no longer works out numbers no page shows, and the runner's round goes through the projects with one loop instead of six. The pages and the order of the work stay the same. One text changes: a week that lost money reads "-$31.48" in the weekly report's brief to the lead, where it read "$-31.48".

## Done when
- one function writes dollars for the dashboard's pages, a milestone's report and the weekly report's brief, and a loss reads "-$31.48" in all three (f441-01)
- the floor's document has no "clog" part, the code only it used is gone, and every page shows what it showed (f441-02)
- the round's passes (setups, fast lane, starred replies, queued jobs, tickets) go through one loop, in the same order as before (f441-03)
- all gates pass

## What I found (2026-12-26)
- **Dollars:** `_usd` in `runner/report.py` and `usd` in `factory_dashboard/app.py` are the same line. `_dollars` in `runner/prompts.py` is a third version with no case for a loss: the weekly report's brief says "Savings: $-31.48 net". `factory_dashboard/sheet.py` writes the format out by hand twice, for sums that are never negative.
- **Where the one goes:** not in `factory_dashboard/app.py`, since importing it loads FastAPI, which the runner does only for the dashboard command and `softfield look`. `factory_dashboard/queries.py` already holds `signed`, and both `runner/report.py` and `runner/prompts.py` import from it.
- **Not copies:** `runner/console.py`, `runner/planner.py` and `factory_dashboard/tickets.py` write small costs with no thousands comma; they stay.
- **Clog:** `live_line` in `factory_dashboard/line.py` is the only caller of `_clog`, and nothing reads the document's `clog`: no template, no script, no other module. `clog` in `factory_dashboard/queries.py` is called by `_clog` and tests only. With it go `Idle`, `Clog`, `Span`, `LIVE`, `_until`, `_union`, `_overlap`, `_without` and `_minutes`: about 170 lines of code and 160 of tests.
- **Same word, still in use:** the strip's `clog` status in `glance`, the `--clog` colour and the `clogged` classes draw the floor's wait. `_time` in `factory_dashboard/queries.py` sits in the same section and is used by `away` and by `factory_dashboard/reports.py`.
- **A stale note:** `.softfield/developer.md` tells developers to copy `with_clog` in `tests/factory_dashboard/test_overview.py`, which is no longer there.
- **The round:** `project_round` in `runner/loop.py` has the loop six times (setups, lane, starred, queued, tickets, tickets that fill the gap). The Run this now loop asks again before each turn who was named, so it isn't a copy. `tests/runner/test_loop.py` already pins the order, the pause, the restart and the gap.
- **Near it in the queue:** f417-01 (F417, Clean-ups from reviews) renames the arguments `project_round` passes; bug-67 changes what a turn does after a resume. Either order works, as the loop hands the arguments on untouched.

## Decisions
- **D1.** `usd(dollars)` moves to `factory_dashboard/queries.py`, beside `signed`. `factory_dashboard/app.py` (its filter), `factory_dashboard/reports.py`, `factory_dashboard/sheet.py`, `runner/report.py` and `runner/prompts.py` import it from there; `_usd` and `_dollars` go.
- **D2.** The `clog` key, `_clog`, `queries.clog` and what only they use are removed, with their tests. The wait's `clog` status, colour and classes stay.
- **D3.** `project_round` lists its passes in order, each the sessions it asks and the arguments of their turn, and one loop runs them, stopping at the first turn that restarts or ran. Run this now before them and the pre-review after them stay as they are.
- **Builds on** what is there; no new module, setting or page. The copies go in the same tickets.

## Tickets
- f441-01-dollars-written-one-way (lead, as `runner/` is protected): D1, and the stale note
- f441-02-remove-the-clog-numbers (developer, refactor): D2
- f441-03-one-loop-for-the-rounds-passes (lead, refactor): D3
