# Milestone F309: Planning and review jobs can read a project's app database, read-only

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-03. Base: git tag `f309-softfield-look-sql-can-read-a-start`. Report: [`.softfield/reviews/f309-softfield-look-sql-can-read-a.md`](../reviews/f309-softfield-look-sql-can-read-a.md).
> Planted by the owner on 2026-11-26.

## Notes
softfield look sql can read a project's app database too, read-only, for planner and review jobs (Stampu's stampu.sqlite3 in the data folder the Projects page's Run uses), so the lead looks at the real data before guessing. First use: M14 on travel-companion, why an ask's ideas have no photos

## Expected outcome
A planner or review job on a project that runs from the Projects page can run `softfield look sql --app "<one SELECT>"` and read that app's own database, read-only. First use: M14's planner reads Stampu's asks and ideas for the Lille ask.

## Done when
- `softfield look sql --app "SELECT name FROM sqlite_master"` run in travel-companion's repo lists Stampu's tables from `~/.local/share/softfield/data/travel-companion/`.
- A write, an `ATTACH` or a changing `PRAGMA` is refused, as on the metrics database.
- The planner's and the review's one line about `look` mention `--app`.

## Decisions
- **D1. The command** (ADR 56 item 1): `--app` on `look sql`, not a new form, so the allowed prefix `softfield look` (`look.COMMAND`) already covers it and no job's tool list changes. Builds on `look.sql` and its authorizer `_reads_only` in `runner/look.py`: the same function takes the app file instead of the metrics database. Makes nothing removable.
- **D2. Which file** (ADR 56 item 2): `stacks.stack_for(repo)` gives the data folder (`Stack.data`); the database is `[run] db` when set, else the only file there ending `.sqlite3`, `.sqlite` or `.db`. `config.Run` gains `db: str = ""`, read by `config.project_run`, a bare file name only (no `/`, no `..`). No stack, no file, or several: a `LookError` naming the folder and what was found. Softfield itself has no stack: `--app` there says to use `look sql` alone.
- **D3. Read-only, even the folder** (ADR 56 item 3): open with `factory_dashboard.queries.connect` (`mode=ro`); if SQLite can't open it so (`unable to open`, a read-only `-shm`), copy the file and its `-wal` into a `tempfile.TemporaryDirectory()` (a job's temp folder is already the runner's own, `runner/procs.py`), read the copy, and let the folder go with the `with`, a failure included. Never `immutable=1`: the app may be writing.
- **D4. The prompts** (ADR 28 item 5 stands): `_LOOK` in `runner/planner.py` and the review's paragraph in `runner/prompts.py` each gain half a line, "and the project's app database with `--app`". Nothing else in a prompt.

## Tickets
- f309-01-look-at-the-app-database (lead): D1 to D4, one ticket.

## Before and after
No page changes: no mock-up and no list.
