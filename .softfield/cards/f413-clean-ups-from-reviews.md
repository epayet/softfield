# Milestone F413: Three clean-ups: one spend query, one menu list, one finish for Claude jobs

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F398 · **Edited:** no
> Planted by the owner on 2026-12-22.

## Notes
- Simpler: in `factory_dashboard/sheet.py`, `_milestone_spend` asks the database a second time whether developer jobs exist, but its first query already returns a developer row, at $0, whenever they do; drop that query, its branch and `seen_roles` (about 12 lines). From F398's review.
- Simpler: in `tests/factory_dashboard/test_app.py`, the menu's ten pages are written out four times (`TABS`, `TEN` and two tests' lists); keep one list of paths and names and build the others from it, about 25 lines less. From F412's review.
- Simpler: a finished Claude job is written to the database by three near-identical blocks (`call_claude` in `runner/session.py`, `_read_only_review` in `runner/review_job.py`, `fresh_reading` in `runner/waits.py`), each followed by the new-model check; make them one function, about 25 lines less. From F407's review.

## Expected outcome
The same factory, with about 60 fewer lines: nothing changes on a page, in the database or in a notification. A new page in the menu is added to one list in the tests, and a finished Claude job is written in one place.

## Done when
- `_milestone_spend` asks the database once, and a card's spend reads as before, developers at $0 included
- `tests/factory_dashboard/test_app.py` writes the menu's ten pages once, and every test there still runs and passes
- one function writes a finished Claude job and checks for a new model, and the three callers use it; each job row holds the values it held before
- all gates pass

## What I found (2026-12-23)
- **Spend:** `_milestone_spend` (`factory_dashboard/sheet.py`) groups the milestone's jobs by role, so a developer job always gives a `developer` row; its sum is NULL without dollars, read as 0. The second query's branch can never run. `test_spend_developer_with_jobs_no_dollars` guards it.
- **Menu:** the ten are written a fifth time, in the cases of `test_the_fourth_slot_names_a_sub_menu_page_and_lights_it`: all ten light their own path under their own name.
- **Finished jobs, the differences between the three blocks:** only `call_claude` passes `log_path`; `_read_only_review` passes no `tokens_cached`; its token helpers add reasoning tokens, which Claude's usage never has (`_usage` in `runner/claude.py`), so they give the same numbers for the other two.
- **Ruled out:** folding in `_finish_attempt` (`runner/session.py`), a developer's attempt. It writes other fields (context, edit streak, gates), and as zeros on a Claude job they would change what is stored.
- **A gap seen on the way, not in this plan:** `_finish_attempt` never stores cached tokens, so all 49 `last-attempt` jobs on Sonnet have none in the database. Their dollars are stored.

## Decisions
- **D1.** `_milestone_spend` keeps its first query only; the second, its branch and `seen_roles` go.
- **D2.** One list of (path, name) pairs, `SUB_MENU`, beside `TABS` in the test file; `TABS`, `TEN`, the two tests' lists and the ten cases of the fourth-slot test are built from it. It stays written by hand, never read from the app, so the tests still pin the menu's order and names.
- **D3.** `finish_claude_job` in `runner/session.py`, beside `tell_new_model`: it writes the row, then checks for a new model, and does nothing without a job row. Callers pass what differs: outcome, note, cached tokens, log path.
- **Builds on** `metrics.finish_job`, `_record` and `tell_new_model`. It makes the three blocks removable, and f413-03 removes them.

## Tickets
- f413-01-spend-asks-once (developer): D1.
- f413-02-menu-pages-listed-once (developer, tests only): D2.
- f413-03-one-finish-for-claude-jobs (lead, `runner/` is protected): D3.
