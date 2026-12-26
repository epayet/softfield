# Milestone F349: Projects page shows each app's database: size, tables, and files left over

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F309 · **Edited:** no
> Planted by the owner on 2026-12-03.

## Notes
The Projects page should show each app's data folder (its database, size and tables, and any database file left over) and say when `[run] db` needs to name one. From F309's review.

## Expected outcome
Each app plate on the Projects page has a Data row under its App row: the database file a lead's `look sql --app` reads, its size and why that file, and a mark when other database files sit beside it. Opened, it shows the folder, each database file with its size and last write, and the read file's tables with their row counts. When a look would refuse (several files and nothing names one), the row says so and offers a plant that asks the lead to fix it.

## Done when
- travel-companion's plate shows `stampu.sqlite3`, its size, "named in config/settings.py" (or wherever its code names it) and "+1 left over"; opened, `tabi.sqlite3` shows as left over and not read, and Stampu's tables list with their rows.
- A plate whose app has one database shows it as "the only database"; one whose folder is missing or empty says "No database yet".
- With two database files and none named, the row has the warn edge, says a look can't tell which file is the app's, and has "Plant and ask the lead to name it".
- Opening the page reads no database; only opening a Data row does, read-only, and nothing new appears in the app's data folder.

## How to test
1. Open Projects: travel-companion's Data line names `stampu.sqlite3` with "+1 left over".
2. Tap it: the two files and Stampu's tables show within a second.
3. coaster-ranker and wardrobe-teller show their own line (one database, or none yet).

## Decisions
- **D1. One answer for the page and the look.** `runner/look.py` gains `app_data(repo) -> AppData`: `folder`, `files` (each database file directly in it, `APP_ENDINGS`, not links: name, size in bytes, last written), `read` (the file a look reads, or None), `why` (`"[run] db"`, `"the only database"`, or `"named in <path>"` from F346's code search), `left_over` (the other database files) and `problem` (the refusal text, or ""). `app_database` becomes `app_data(repo)` plus raising `LookError(problem)` when `read` is None, so its messages and F346's bracketed line come from the same facts. Builds on `app_database` and F346's search; makes removable `app_database`'s own folder listing, which the ticket replaces. Only stats and `git grep`: no database is opened.
- **D2. Tables are read when the row is opened, not with the page.** `look.app_tables(repo) -> list[tuple[str, int]]`: each table in `sqlite_master` (not `sqlite_%`) and its `count(*)`, through `app_sql`'s read path (in place, else a temporary copy; never a file in the app's folder, ADR 56 item 3). A new route `GET /projects/{name}/data` in `factory_dashboard/stacks_routes.py` returns the opened part as a partial; the `<details>` fetches it with htmx on its first open (`hx-trigger="toggle once"`). So five plates cost five folder listings, and a copy happens only when the owner asks. A refused or failing read shows its one line in place of the tables.
- **D3. On the page.** A new `_partials/data_row.html` under the app row, only for a project with a stack (`card.app`); `AppRow` gains `data: AppData | None`, filled in `row_of`. Sizes in KB or MB with one decimal, times as the page's ("3 Dec 10:12"). Styles join the Projects page's rules in `dashboard.css` with its tokens: the bay, corner tick, drums and stripe use the ink, rules and hazard stripe only; `--warn` appears only on the "needs naming" row.
- **D4. The fix is a plant, like a crashed app's.** When `problem` is set, "Plant and ask the lead to name it" posts a `plant` request on that project (the `plant_value` shape used by `fix_text`), its text naming the files, their sizes and last writes and the refusal, asking the lead to set `db` under `[run]` or to move the left-over file into `backups/` with the owner's word. The page itself never moves or deletes a file: that's the owner's data.
- **D5. Left-over files are shown, not judged.** A file that isn't read is "Left over · not read", with its size and last write. No button: whether to keep it is the owner's call, and a plant from the Plant box does it.

## Tickets
- `f349-01-the-data-folder-facts` (lead: `runner/` is protected): D1 and D2's `app_tables`, test-first; waits for F346's `f346-01-the-app-names-its-database`.
- `f349-02-the-data-row` (developer): D2's route, D3 to D5, the picture in the mock-up.

## Mock-up
`.softfield/cards/f349-mockup/data-folder.html` (Today / Proposed; four states: one database, a left-over file opened, needs naming, none yet).

## Before and after
- `/projects`
