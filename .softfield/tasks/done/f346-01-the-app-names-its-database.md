---
id: f346-01-the-app-names-its-database
milestone: f346-softfield-look-sql-app-refused-to
difficulty: 2
depends_on: []
agent: lead
area: factory
files:
  - runner/look.py
tests:
  - tests/runner/test_look.py
---

## Goal
When a project's data folder holds several database files and `[run] db` is unset, `softfield look sql --app` reads the one that the app's own code at `main` names, instead of refusing.

## Context
- Decisions D1 to D3 in `.softfield/cards/f346-softfield-look-sql-app-refused-to.md`. The rule it refines is item 2 of `.softfield/adr/56-jobs-can-look-at-a-projects-app-database.md`. Leave the ADR as it is.
- The change goes in `app_database` (the "several databases" branch) and `app_sql` in `runner/look.py`. Run git through `Git(repo).run(..., check=False)` from `runner/gitops.py`: `git grep` exits 1 when nothing matches, and a repo without `main` is the same as nothing named.
- Look only in code and config, with pathspecs that leave out `*.md`, `.softfield`, `docs`, `.gitignore` and `.dockerignore` files.
- The existing tests for `--app` are in `tests/runner/test_look.py`, around `test_a_project_without_a_stack_has_no_app_database`. Follow their fixtures. The project repo in the new tests needs a `main` branch with a commit.
- The real case: travel-companion's data folder holds `stampu.sqlite3` (live) and `tabi.sqlite3` (left over from a rename), and `[run]` has no `db`.

## Done when
- With `stampu.sqlite3` and `tabi.sqlite3` in the data folder and a tracked `config/settings.py` at `main` naming `stampu.sqlite3`, `--app` reads `stampu.sqlite3`, even when a tracked `README.md`, a `.softfield/` file or `.gitignore` names `tabi.sqlite3`.
- In that case the output ends with one line in brackets: the file it read, where the code names it, and the other database files it passed over (D3). A look on a folder with one file, or with `[run] db` set, prints exactly what it prints today.
- If the code names neither file, or names both, the command still refuses with the "several databases" line, and that line adds the names found in the code, if any. It still exits non-zero.
- A name found only in a commit that isn't on `main` (an uncommitted file or another branch) doesn't count.
- `[run] db` still wins over the code.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
