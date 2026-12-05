---
id: f349-01-the-data-folder-facts
milestone: f349-the-projects-page-should-show-each
difficulty: 3
depends_on: [f346-01-the-app-names-its-database]
agent: lead
area: factory
files:
  - runner/look.py
tests:
  - tests/runner/test_look.py
---

## Goal
`runner/look.py` describes a project's app data folder in one value, `app_data(repo)`, that both `look sql --app` and the Projects page use, and can list the read database's tables with their row counts.

## Context
- Decisions D1 and D2 in `.softfield/cards/f349-the-projects-page-should-show-each.md`. The rules it keeps are items 2 and 3 of `.softfield/adr/56-jobs-can-look-at-a-projects-app-database.md` and F346's D1 to D3 in `.softfield/cards/f346-softfield-look-sql-app-refused-to.md`.
- Today's `app_database`, `_file_itself`, `_open_in_place`, `_copied` and `app_sql` in `runner/look.py`, with F346's code search in the "several databases" branch, are what `app_data` and `app_tables` build on. Follow the existing `--app` tests in `tests/runner/test_look.py` and their fixtures.
- The real case: travel-companion's data folder holds `stampu.sqlite3` (live, WAL mode, the app holding it open) and `tabi.sqlite3` (left over from a rename), and `[run]` has no `db`.

## Done when
- `app_data(repo)` returns an `AppData` with `folder`, `files` (name, size in bytes, last written; links and non-database files left out), `read`, `why`, `left_over` and `problem`, as D1 says, for: `[run] db` set; one file; several with the code naming one; several with none or both named; no file; no folder; no stack. It opens no database.
- `app_database` and `look sql --app` print and refuse exactly as they do after F346: their existing tests pass unchanged.
- `app_tables(repo)` gives each table's name and row count, leaving out `sqlite_%` tables, reading in place or from a temporary copy as `app_sql` does; with a writer holding a WAL database open, no new file appears in the data folder. When `read` is None it raises `LookError(problem)`.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
