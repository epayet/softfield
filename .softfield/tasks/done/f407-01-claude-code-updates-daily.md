---
id: f407-01-claude-code-updates-daily
milestone: f407-there-s-a-new-model-for
difficulty: 4
depends_on: []
agent: lead
files:
  - runner/claude_update.py
  - runner/config.py
  - runner/loop.py
  - tests/runner/conftest.py
  - tests/runner/test_claude_update.py
  - tests/runner/test_config.py
  - tests/fixtures/softfield-machine.toml
  - docs/workflow.md
tests:
  - tests/runner/test_claude_update.py
  - tests/runner/test_config.py
---

### Goal
The runner updates Claude Code once a day by itself, quietly, and asks the owner only when updates have stopped working (F407 D1–D3).

### Context
- A new module, `runner/claude_update.py`, with one function the queue calls at each pick, beside `check_backup(s)` in `work_queue` (`runner/loop.py`). The pattern for a housekeeping check that can't fail a run is `check_backup` in `runner/session.py`.
- The command is `claude update`, run with `claude_env` (`runner/claude.py`), no stdin and a 5-minute limit. It prints "Claude Code is up to date (<version>)", or a line ending in "to version <new version>" (https://code.claude.com/docs/en/setup). It follows the owner's release channel: set none. The new version is used by the next `claude` process.
- Once per UTC day for the whole machine, since several projects' runs share the metrics database: claim the day with `metrics.once` (name `claude-update:<date>`) before running, and record one that worked as `claude-updated:<date>`. No new table.
- The desk item follows `_login_expired` and `_login_asked` in `runner/session.py`: one for the machine, whichever project opened it. Kind `claude-update`, subject `claude`, no command; its text says in plain words that Claude Code hasn't been able to update itself for three days, with the last error, cut short. Add its words to `OWNER_WAITS` in `runner/loop.py`.
- The setting is `update` under `[claude]` in the machine's file, default true, read in `runner/config.py` as `five_hour_reserve` is.
- No test may ever run the real command: add an autouse fixture in `tests/runner/conftest.py`, as `_no_probe` does for the probe.
- Say it in one bullet of "Headless Claude invocation" in `docs/workflow.md`.
- Test-first: write the failing tests before the code.

### Done when
- the first pick of a UTC day runs the update once; later picks that day, in this project or another on the same database, don't
- an update that worked, or found nothing new, is one console line with the command's own last line, and opens no item, note or notification
- a failure (non-zero exit, time limit, no `claude` command, a database error) is a console line, and the pick goes on
- a failure with no worked update in the last three days opens one item, with one notification, and not a second while it is open; a failure the day after one that worked opens none
- an update that works resolves the open item, in whichever project it was opened
- with `update = false`, the command never runs
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
