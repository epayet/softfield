# Review: F309, planning and review jobs can read a project's app database, read-only

- **Status:** done, signed off by the owner on 2026-12-03.

**Status:** round 1 passed, with nothing to fix in Softfield. One line of travel-companion's config is waiting for your answer (section 4). Then it's ready for your sign-off.

### 1. What changed
- A planner or a review working on a project that runs from the Projects page can now read that app's own database, read-only (`look sql --app`). For example, M14's planner can read Stampu's asks and ideas instead of guessing.
- The rules are the same as for the factory's database: a write, an `ATTACH` or a changing `PRAGMA` is refused, and so is a link out of the data folder. Nothing is ever made in the app's folder: when that would be needed, the look reads a temporary copy and deletes it afterwards.
- When the folder holds no database, or several, the job gets one plain line saying what it found. A project can name its database with `db` under `[run]`.

### 2. How to test it yourself
1. Answer section 4, so travel-companion's `[run]` names `stampu.sqlite3`.
2. With Stampu running from the Projects page, plant a question on a travel-companion card, such as "how many asks does Stampu hold, and which have no ideas?".
3. The lead's reply quotes real rows, and its job shows `softfield look sql --app …` among its steps.
4. Afterwards, `~/.local/share/softfield/data/travel-companion/` holds the same files as before: no new `-shm` and no copy.

### 3. Done when, as of now
- **Not yet:** run in travel-companion, `look sql --app` gives "several databases … name one with [run] db" instead of Stampu's tables. The folder holds `stampu.sqlite3` and `tabi.sqlite3`, which was left over from the rename. The fix is the line in section 4. The tests do cover the case the line adds: a database in WAL mode with a writer holding it open, as Stampu's is.
- **Met:** a write, an `ATTACH`, a changing `PRAGMA` and a second statement are all refused, as they are on the metrics database (tested on a live WAL database and on a copy).
- **Met:** the planner's line about `look` and the review's paragraph both mention `--app`.
- **Your check:** steps 2 to 4 above, on the real Stampu.

### 4. Decisions waiting for you
- **Which of travel-companion's databases is the app's?** Its data folder holds `stampu.sqlite3` (the live one) and `tabi.sqlite3`, left over from the rename. A look refuses to guess between them. I recommend adding `db = "stampu.sqlite3"` under `[run]` in travel-companion's `.softfield/project.toml`. This review can't commit in that repo, and a change left uncommitted would stop its runner. The other way is to move `tabi.sqlite3` and its `-wal` and `-shm` into `backups/`. That moves your data, so I won't do it without you saying so.

### 5. Decisions made along the way
- **Links in the data folder are refused, not followed** (the database, its `-wal`, `-shm` and `-journal`). The app writes that folder, so a link there could point at any of your files, and whatever a look reads goes to Claude. *The lead on f309-01.*
- **A WAL database missing its `-wal` or `-shm` is read from a copy too,** not only one SQLite can't open. Opened where it is, SQLite would make the `-shm` in the app's folder, which ADR 56 item 3 rules out. *The lead on f309-01.*
- **A crash's leftover rollback journal is an error, not a copy.** A copy without the journal would show a half-made write as if it were real data. *The lead on f309-01.*

### 6. What next
- **Factory:**
  > From a Softfield session, I want `look sql --app travel-companion` to read another project's app database by name, so I can ask about Stampu's data without starting a job in its repo.
  > The Projects page should show each app's data folder (its database, size and tables, and any database file left over) and say when `[run] db` needs to name one.

### 7. Left for later
- The link check runs just before SQLite opens the file, so a link the app made in between would still be followed. Only the app itself could do that, and Python's SQLite doesn't offer a "don't follow links" open. Not worth a run.

### 8. How the work went
- The lead built the whole card in one attempt in under 7 minutes, with thorough tests: a live writer in WAL mode, links, a `-shm` it can't read, and copies cleaned up even after a refused query.
- The plan checked the real file's name but not what else was next to it. A leftover database there makes the first real use fail. Lesson: when a card names a real folder, the plan lists that folder's contents.

<!-- runner report -->
<!-- runner report -->
