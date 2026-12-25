---
id: f429-01-reinstall-from-the-lock-and-restart
milestone: f429-dashboard-died-i-ve-been-told
difficulty: 3
depends_on: []
files:
  - runner/loop.py
  - runner/setup.py
  - runner/cli.py
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_setup.py
agent: lead
area: factory
---

### Goal
When a merge changes Softfield's dependency files, the reinstall takes the versions in `uv.lock`, then restarts the dashboard's service, and no failure of either stops the runner.

### Context
- Read D1–D5 of `.softfield/cards/f429-dashboard-died-i-ve-been-told.md`.
- `update_live` in `runner/loop.py` calls `_reinstall`, which runs `uv tool install -e <home> --reinstall`. `softfield dashboard update` in `runner/cli.py` goes through `update_live` too.
- `uv tool install` has no `--locked` or `--frozen` option (https://docs.astral.sh/uv/reference/cli/#uv-tool-install). `--constraints <file>` pins versions from a requirements-style file, and `uv export --frozen --no-dev --no-emit-project --no-hashes -o <file>` writes one from the lock without touching it (https://docs.astral.sh/uv/reference/cli/#uv-export).
- The units: `UNITS` and `install_units` in `runner/setup.py`; `_machine_command` in `runner/cli.py` holds the folder they go in.
- `run_bounded` in `runner/procs.py` raises `OSError` when the command isn't on PATH, and today `_reinstall` doesn't catch it. `Skipped` is not a failure: let it through.
- `test_live_reinstalls_only_when_a_merge_changes_its_dependencies` in `tests/runner/test_loop.py` is the example to follow.
- **No test may run the real `uv` or `systemctl`, or look in the real home folder: this machine has the service installed.**

### Done when
- after a merge that changes `pyproject.toml` or `uv.lock`, the install is constrained to the versions exported from the new `uv.lock`, without the dev group; the exported file is in a temporary folder, removed after, and nothing is written in `live`
- when the export fails, nothing is installed and the console says so with the time, as a failed reinstall does today
- after a reinstall that worked, `systemctl --user try-restart softfield-dashboard` runs, once, when the unit's file is in the user's systemd folder; with no such file, `systemctl` isn't called
- after a reinstall that failed, the dashboard isn't restarted
- a restart that exits non-zero, times out, or finds no `systemctl`, and a missing `uv`, each print one line with the time; `update_live` still returns True
- a merge that changes neither file runs none of these commands
- the systemd folder is named in one place, used by `softfield service` and by the restart
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
