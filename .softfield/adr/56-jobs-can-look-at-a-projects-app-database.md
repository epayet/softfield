# ADR 56: Planning and review jobs can look at a project's app database

- **Status:** Accepted (by the owner, 2026-11-28)
- **Date:** 2026-11-26
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 28](28-lead-jobs-can-look.md) item 1 (what `look sql` reads). Items 2 to 5 stand: the same jobs, on demand, writing nothing.
- **Evidence:** M14 on travel-companion (2026-11-25/26): the owner asked why a Lille ask's ideas had no photos. The planner guessed wrong twice, then drafted JSON pages in Stampu only to read its own data, because no job can open `~/.local/share/softfield/data/travel-companion/stampu.sqlite3`.

## Decisions
1. **`softfield look sql --app "<one SELECT>"`** reads the app database of the project the job runs in, with the same read-only open and the same SQLite authorizer as the metrics database: a write, an `ATTACH` or a changing `PRAGMA` is refused by SQLite itself. Same row and cell caps.
2. **Which file:** the one SQLite file directly in the project's data folder (`~/.local/share/softfield/data/<project>/`, the folder the Projects page's Run gives the app). `[run] db = "<name>"` in the project's `.softfield/project.toml` names it when there are several. None, several, or no `[run]`: one plain line saying so, never a guess.
3. **Never a write, even to the folder:** if SQLite can't open the live file read-only (its write-ahead log's files not writable by this user), the look copies the database and its `-wal` into the factory's temp folder, reads the copy and deletes it, a failure included.
4. **Every project that runs from the Projects page**, with nothing to switch on. What a job reads goes to Claude like the rest of its work.

## Alternatives turned down
- **JSON pages in each app** (M14's first draft): code in every project, a new address on the home network, and it only shows what someone thought to put in it.
- **`look app <address>`, a GET on the running app:** needs the app up, and only sees its pages.
- **A switch per project:** one more setting for the owner to remember; asked as a question on F309.

## Consequences
- A planner or a review can say what an app really stored (an ask, its ideas, their photo searches) before proposing a fix.
- Planning and review jobs see everything an app keeps, other people's details included (Stampu's notes about people, wardrobe-teller's preferences).
- The app's schema is read with `PRAGMA table_list` / `table_info`, as on the metrics database.
