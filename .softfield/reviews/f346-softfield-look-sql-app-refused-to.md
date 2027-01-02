# Review: F346, look sql --app finds the app's database from the app's own code

- **Status:** reviewed on 2027-01-02, waits for the owner's sign-off.

## Sign-off sheet

### In short
When an app's data folder holds several databases, a planner or a review now reads the one the app's code names, instead of being refused.
It matches its plan; it had no mock-up.

### 1. What changed
- With Stampu's `stampu.sqlite3` and the old `tabi.sqlite3` side by side, `softfield look sql --app` reads `stampu.sqlite3` with no setting, because only that name is in the code on main. Notes, `docs/` and ignore files don't count.
- The answer then ends with one line saying which file was read, where the code names it, and which files were passed over.
- If the code names none of the files, or more than one, it still refuses, and says which names it found.
- A `db` line under `[run]` still wins, so nothing changes for a project that has one. Travel companion has had one since M14.

### 2. How to test it yourself
1. In Travel companion's `.softfield/project.toml`, put a `#` before the `db = "stampu.sqlite3"` line. Then, in that folder, run `softfield look sql --app "SELECT name FROM sqlite_master"`: it lists Stampu's tables, and the last line says it read `stampu.sqlite3` and that `tabi.sqlite3` is also there.
2. Take the `#` out again and run the same command: the same tables, without that last line.

### 3. Done when, as of now
- **Your check:** in Travel companion, with no `db` line, the command prints Stampu's tables while `tabi.sqlite3` is still in the data folder. The review couldn't run it there. It did check that both files are in the folder, that seven code and test files name `stampu.sqlite3`, and that none names `tabi.sqlite3`.
- **Met:** the same case on a made-up project with the same two files, also when its README, cards, docs and ignore files name the old one (tests).
- **Met:** the command still refuses when the code names neither file or both, and a name that isn't on main doesn't count (tests).
- **Met:** a `[run] db` line wins over the code, and a folder with one database prints what it did before (tests).

### 5. Decisions made along the way
- **Only a whole file name counts.** The plan's plain text search would have taken `myapp.db` in the code for `app.db`, and read the wrong file. *The lead, in f346-01-the-app-names-its-database.*
- **The last line lists three files at most, then counts the rest.** In Travel companion seven files name the database, so it ends "and 4 more". *The lead, in f346-01-the-app-names-its-database.*

### 8. How the work went
- One ticket, done by Sonnet at the first attempt in under 4 minutes. The review changed no code. It corrected the guide for a project's stack, which still said `db` is needed whenever there are several databases, and added a test with as many files naming the database as Travel companion has.

<!-- runner report -->
<!-- /runner report -->
