# Milestone F346: look sql --app finds the app's database from the app's own code

> **State:** done · **Area:** factory · **Origin:** review · **From:** M22 · **Edited:** no
> **Status: done.** Signed off by the owner on 2027-01-02. Base: git tag `f346-softfield-look-sql-app-refused-to-start`. Report: [`.softfield/reviews/f346-softfield-look-sql-app-refused-to.md`](../reviews/f346-softfield-look-sql-app-refused-to.md).
> Planted by the owner on 2026-12-03.

## Notes
`softfield look sql --app` refused to run because an old tabi.sqlite3 sits beside stampu.sqlite3; it should read the database the app's settings name instead of asking the project to repeat it. From M22's review.

## Goal
In travel-companion, `softfield look sql --app "SELECT name FROM sqlite_master"` prints Stampu's tables from `stampu.sqlite3`, with no `db` under `[run]`, while `tabi.sqlite3` is still in the data folder.

## Decisions
- **D1. The app's own code names its database.** When the data folder holds several database files (`APP_ENDINGS` in `runner/look.py`) and `[run] db` is unset, `app_database` looks for each file's name in the project's tracked files at `main` (the commit the stack runs, ADR 46), with `git grep -F -l` from the project's repo. It looks in the code and config only, not in `*.md`, `.softfield/`, `docs/`, `.gitignore` or `.dockerignore`, because a card or a README may still mention the old name. The one file whose name appears there is the app's database. None or more than one named: the refusal stays as it is, with the names found in the code added. Nothing is guessed, so ADR 56 item 2's "never a guess" still holds. Telling which stack the app uses (Django settings, an env file, Compose) isn't needed: any of them names the file in a tracked file.
- **D2. The order:** `[run] db` if set (unchanged), then the only database file in the folder (unchanged), then D1, then the refusal. `[run] db` stays as the override for an app that builds the name at run time.
- **D3. Say what was left out.** When D1 picked a file, the look's output ends with one line in brackets, like the lines that say what was cut: `(read stampu.sqlite3, named in config/settings.py; also in the data folder: tabi.sqlite3)`. A planner then knows the old file exists without being misled by it.
- **D4. Built on and removable:** it builds on `app_database` in `runner/look.py` and `Git.run` in `runner/gitops.py`. Nothing becomes removable: `[run] db` is still needed when the code builds the name at run time.

## Tickets
- `f346-01-the-app-names-its-database` (lead: `runner/` is protected): D1 to D3, test-first.

## Before and after
No page changes: this is a command's output only.
