---
id: f309-01-look-at-the-app-database
milestone: f309-softfield-look-sql-can-read-a
difficulty: 4
depends_on: []
agent: lead
area: factory
files:
  - runner/look.py
  - runner/cli.py
  - runner/config.py
  - runner/planner.py
  - runner/prompts.py
tests:
  - tests/runner/test_look.py
---

## Goal
`softfield look sql --app "<one SELECT>"` reads the app database of the project the command runs in, read-only, for planner and review jobs (ADR 56).

## Context
- Decisions D1 to D4 in `.softfield/cards/f309-softfield-look-sql-can-read-a.md`; the rule is `.softfield/adr/56-jobs-can-look-at-a-projects-app-database.md`, amending `.softfield/adr/28-lead-jobs-can-look.md`.
- Build on `sql` and `_reads_only` in `runner/look.py`; the command is parsed and run in `runner/cli.py` (the `look` subparser and its `args.what == "sql"` branch).
- The data folder is `Stack.data` from `stack_for` in `runner/stacks.py`; `[run]` is read by `project_run` in `runner/config.py` (add `db`, D2).
- The prompt lines: `_LOOK` in `runner/planner.py` and the review's `softfield look sql` paragraph in `runner/prompts.py` (D4).
- The real file to prove it on: `~/.local/share/softfield/data/travel-companion/stampu.sqlite3`, written by Stampu's container while it runs. Its files may belong to the container's user: that is why D3 has a copy to fall back on.

## Done when
- In a project with `[run]` and one `.sqlite3` file in its data folder, `--app` prints that database's rows, with the same caps and the same refusals (a write, an `ATTACH`, a changing `PRAGMA`) as the metrics database.
- `[run] db = "x.sqlite3"` picks that file among several; a `db` with `/` or `..` is a config error.
- No `[run]`, no database file, several without `db`, or Softfield itself: one plain line naming the folder and what was found, exit non-zero, nothing made in the folder.
- A database SQLite can't open read-only is read from a temporary copy (file and `-wal`), and the copy is gone afterwards, a refused query included.
- `_LOOK` and the review paragraph mention `--app` in half a line each.
- Tested on a database in WAL mode with a writer holding it open, as Stampu's is.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
