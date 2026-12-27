# Milestone F419: Clean-ups from reviews

> **State:** done · **Area:** factory · **Origin:** review · **From:** F298 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-27. Base: git tag `f419-clean-ups-from-reviews-3-start`. Report: [`.softfield/reviews/f419-clean-ups-from-reviews-3.md`](../reviews/f419-clean-ups-from-reviews-3.md).
> Planted by the owner on 2026-12-24.

## Notes
- Simpler: in `tests/factory_dashboard/test_overview.py`, one helper that returns the away panel's card lines as text replaces the same lines copied into five tests, about 15 lines less. From F298's review.
- Simpler: the check that a folder holds the factory's own code is written four times (factory_dashboard/card.py, sheet.py and reports.py, and runner/planner_job.py); keep one function and call it from the others, about 12 lines less. From F342's review.
- Simpler: in `tests/factory_dashboard/test_sheet.py`, nine tests write the same five lines to make a folder that holds the factory's code; move them into one `_factory_repo(tmp_path)` helper and save about 30 lines. From F377's review.

## Expected outcome
The same pages and the same tests with about 55 fewer lines. Whether a folder holds the factory's own code is decided in one place, and two long test files say their set-up once.

## Done when
- the five tests of the away panel's card lines in `tests/factory_dashboard/test_overview.py` read them through one helper, and check the same words (f419-01)
- only `factorys_own` in `runner/config.py` checks for the factory's code; the card page, the review sheet and the reports call it (f419-02)
- the nine tests in `tests/factory_dashboard/test_sheet.py` make the factory's folder with `_factory_repo(tmp_path)` (f419-03)
- all gates pass

## What I found (2026-12-24)
- **Away panel:** the five copies are in `test_the_away_panel_follows_since_and_links_each_merged_ticket`, `test_finished_shows_time_when_same_day`, `test_no_merged_by_shows_no_name_no_label_but_finished_and_took`, `test_away_card_shows_first_try_when_all_were_first_try` and `test_away_card_line_has_timespan_and_cost`. Each expects exactly one line. `row_text` in the same file already strips a row's tags.
- **The factory check:** the same two files are looked for in `_is_factory` (`factory_dashboard/card.py`), `_factory_project` (`factory_dashboard/sheet.py`), `factory_repo` (`factory_dashboard/reports.py`) and `factorys_own` (`runner/planner_job.py`). `sheet.py` also asks `is_dir()`, which the two file checks already imply.
- **Imports:** `runner/planner_job.py` imports `factory_dashboard/reports.py` at its top, so `reports.py` can only import it inside a function, as it already does for `REPORT_ITEM` (line 443). `card.py` and `sheet.py` can import it at the top: nothing `planner_job.py` imports reaches them, and `factory_dashboard/board.py` already does.
- **What guards it:** `test_factory_idea_uses_factory_project_when_it_has_the_code` (sheet), the `_pictured(…, factory=True)` test in `tests/factory_dashboard/test_app.py` (card) and the page tests in `tests/factory_dashboard/test_reports.py` (reports).
- **Sheet tests:** all nine copies make `tmp_path / "factory_repo"` with the same two files.
- **Repeat:** the first note of F421, Clean-ups from reviews, is this card's second note. F421's two other notes (the gates list, `project.toml`'s reader) are its own, so the cards aren't merged.

## Decisions
- **D1.** `factorys_own` stays in `runner/planner_job.py` and the dashboard calls it. Ruled out: moving it to a module both sides import freely, which changes protected files and needs a lead ticket to save one import inside a function.
  - **Changed by F303's review (2026-12-26):** `factorys_own` is in `runner/config.py` now. The import inside a function would have blocked f419-02 at once (ADR 55), so `reports.py` imports it at the top like the others.
- **D2.** `_factory_project` and `factory_repo` stay two functions: one returns a project's name with a fallback, the other its folder or None. Only the check is shared.
- **D3.** The two test clean-ups are `tests_only`: no test loses or weakens an assertion.
- **Builds on** `factorys_own` (F164 D2) and `row_text`. It makes `_is_factory` removable, and f419-02 removes it.

## Tickets
- f419-01-away-tests-read-card-lines-once (developer, tests only)
- f419-02-one-check-for-the-factorys-code (developer, refactor): D1, D2
- f419-03-sheet-tests-make-the-factory-once (developer, tests only)
