---
id: f204-12-softfield-update
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 4
depends_on: [f204-11-init-says-claude-asks-for-a-folder]
files:
  - runner/self_update.py
  - runner/cli.py
  - runner/loop.py
  - README.md
  - tests/runner/conftest.py
  - tests/runner/test_self_update.py
  - tests/runner/test_cli.py
tests:
  - tests/runner/test_self_update.py
  - tests/runner/test_cli.py
---

### Goal
Someone who installed Softfield from GitHub is told in the terminal when a newer one is out, and `softfield update` moves to it.

### Context
Read D11 and "Fifth replan of 2026-12-24" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`.
- `_version` in `runner/cli.py` reads the installed commit from the package's own install record, direct_url.json (`vcs_info.commit_id`). Its `url`, and `vcs_info.requested_revision` when there is one, say what to compare with. One function reads that record, for both.
- The newest commit is what `git ls-remote <url> <revision, else HEAD>` answers: git is there already, and there is no API or account. It must never prompt for a password.
- `check_update` in `runner/claude_update.py` is the worked example for "once a UTC day, for the whole machine, and never stops the work"; `runner/loop.py` calls it at each pick. `_no_claude_update` in `tests/runner/conftest.py` keeps the tests off the network: do the same here.
- `softfield dashboard update` in `runner/cli.py` does this for the author's checkout (`update_live`, `softfield_repo` in `runner/loop.py`). `softfield update` takes it over, and the old form goes.
- A running runner restarts by itself between two jobs when the installed `runner/` changes (`_runner_code` in `runner/loop.py`). Nobody has tried it on an installed copy, nor the dashboard's own reload.

### Done when
- on an install from GitHub that is behind, a bare `softfield` says after its version line that a newer Softfield is out and to run `softfield update`
- `softfield run` says the same line in the console, at most once a UTC day for the whole machine
- up to date, offline, a slow answer (5 seconds at most) or an unreadable record: nothing is said and nothing fails
- a checkout or a local folder install never asks the network
- `softfield --version` never asks the network: its output is unchanged
- `softfield update` on an install from GitHub runs `uv tool upgrade softfield` and says the commit it left and the one it is on, or that it was the newest already; a failure shows uv's words and exits 1
- after a move, it says to restart `softfield run` and `softfield dashboard` if they are open, and gives the `systemctl` line only when the services are installed
- `softfield update` on the author's checkout does what `softfield dashboard update` did; `softfield dashboard update` is gone from the command, the guide and the README
- `softfield update` on any other install says it can't tell where to update from, and exits 1
- the bare `softfield` guide lists `softfield update`
- README, "Update and uninstall": how you hear of a new version, `softfield update`, and that asking GitHub sends nothing about you or your projects
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
