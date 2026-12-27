# Milestone F467: Clean-ups from reviews: Milestones order, theme colours, top bar status

> **State:** ready · **Origin:** review · **From:** F428 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: `milestone_rows` in `factory_dashboard/milestones.py` sorts the keys into three lists, then goes through every row once per list to group them again; give each row its group in one sort key, about 15 lines less. From F428's review.
- Simpler: in `tests/factory_dashboard`, about seven tests still work out a theme colour by hand in the browser (in `test_reports.py`, `test_thread.py`, `test_thread_since.py`, `test_thread_proposals.py`, `test_sheet.py` and `test_base.py`); let them call `token_colour` from `conftest.py`, about 15 lines less. From F433's review.
- Simpler: `_status` in `tests/factory_dashboard/test_app.py` and in `tests/factory_dashboard/test_overview.py` read the top bar with the same 27 lines, but for one check only the first makes; keep the stricter one in `tests/factory_dashboard/conftest.py`, about 27 lines less. From F446's review.

## Expected outcome
The same behaviour from less code: the Milestones page's rows are grouped and ordered in one step, the tests ask for a theme colour one way, and they read the top bar's status one way. Nothing changes on a page.

## Done when
- `milestone_rows` in `factory_dashboard/milestones.py` gives each row its group in one sort key, and sorts once (f467-01)
- the tests of `tests/factory_dashboard` listed in f467-02 get a theme colour from `token_colour`, and the three helpers that copied it are gone (f467-02)
- `_status` is written once, in `tests/factory_dashboard/conftest.py`, with the check of the sign's mark (f467-03)
- all gates pass

## What I found (2026-12-27)
- **Milestones:** the three groups are status `done`, else a job on record, else not started. The three sort functions already start with 0, 1 and 2, so one function can hold them. No test covers a milestone that says "in progress" and has no job, which is listed among the not started; f467-01 adds one.
- **Theme colours:** the review counted about seven tests; there are eight places in the files it names. Three more copies are in files it doesn't name: `good_colour` in `test_meters.py`, one test in `test_planning.py`, and `_token` in `test_proposal.py`, word for word `token_colour`, which that file already imports.
- **Two places stay:** `LOOK` in `test_queue.py` and `dropped_looks` in `conftest.py` compare colours inside a longer script; splitting them saves no lines.
- **The top bar:** the two `_status` differ by one assertion, that the sign shows ⏸ or ▶ as its name says. The template draws only those two signs, so the Overview's tests can take the stricter one. `test_base.py` and `test_overview_page.py` import it from the two test files.
- **Near it in the queue, any order works:** f440-08 and f296-06 change `milestones.py`, not the order inside a group; f466-03 changes the Milestones tests.

## Decisions
- **D1.** One inner function in `milestone_rows` returns a row's group number, then its place in the group; one `sorted` uses it. The queries, the rows and the arguments stay.
- **D2.** `token_colour` stays as it is, and the eleven places call it. A test whose script measures more returns the drawn colours and compares them in Python.
- **D3.** `_status`, `PAUSE_SIGN` and `SIGNS` move from `test_app.py` to the conftest unchanged; the copy in `test_overview.py` goes.
- **Builds on** `token_colour` and the conftest; no new module, setting or page. The copies go in the same tickets.

## Tickets
- f467-01-milestones-one-sort-key (developer, refactor): D1
- f467-02-theme-colours-read-one-way (developer, tests only): D2
- f467-03-top-bar-status-read-once (developer, tests only): D3
