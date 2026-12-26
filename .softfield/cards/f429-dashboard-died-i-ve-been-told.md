# Milestone F429: Restart the dashboard after a reinstall, on uv.lock's versions

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f429-dashboard-died-i-ve-been-told-start`. Report: [`.softfield/reviews/f429-dashboard-died-i-ve-been-told.md`](../reviews/f429-dashboard-died-i-ve-been-told.md).
> Planted by the owner on 2026-12-24.

## Notes
dashboard died, i've been told to plant this: When a merge changes Softfield's dependencies, the runner reinstalls but the dashboard's main process keeps the old uvicorn in memory, and the next reload kills every page (24 December, after f204-07). After a reinstall, the runner should restart the dashboard's service when it is installed, and a failed restart must never stop the runner. The reinstall should also use the versions in uv.lock, not the newest ones.

## Expected outcome
A merge that touches Softfield's dependency files no longer kills the dashboard. The tool is reinstalled with the versions the tests ran on, and the dashboard's service restarts by itself: its pages are away for a few seconds.

## Done when
- the reinstall uses the versions in `uv.lock` (f429-01)
- after a reinstall that worked, the dashboard's service restarts, when it is installed and running (f429-01)
- no failure of the export, the reinstall or the restart stops the runner; each is one line in its log (f429-01)
- all gates pass

## What I found (2026-12-24)
- **The trigger:** f204-07 (commit 31e455de, 11:25 UTC) added four packaging lines to `pyproject.toml`. No dependency changed, and `uv.lock` wasn't touched. `update_live` in `runner/loop.py` reinstalls on any change to either file.
- **Why versions moved anyway:** `_reinstall` runs `uv tool install -e <live> --reinstall`. `pyproject.toml` gives minimums (`uvicorn[standard]>=0.30`), and nothing in the command points at `uv.lock` (0.54.0), so uv is free to take newer releases.
- **Why the pages die:** `serve` in `factory_dashboard/app.py` runs uvicorn with `reload=True`. Its main process stays up for as long as the service does and starts a fresh child at each reload, so an old parent starts a child that imports the new uvicorn.
- **Not confirmed:** the service's log and the installed versions can't be read from a planning job. The cause above is the note's, and the code agrees with it.
- **A second gap:** `_reinstall` doesn't catch `OSError`, so a missing `uv` would stop the runner. The ticket covers it.
- **uv's options** ([install](https://docs.astral.sh/uv/reference/cli/#uv-tool-install), [export](https://docs.astral.sh/uv/reference/cli/#uv-export)): the install has no `--locked` or `--frozen`, but takes `--constraints`; `uv export --frozen` writes the lock's versions to a file. Not tried by hand yet.
- **Near it, not a repeat:** F385, Does the dashboard still need uvicorn's reload?, is about removing the reload. If it ever goes, the restart made here is what it would use.

## Decisions
- **D1.** The versions come from `uv.lock` through `uv export --frozen` and `uv tool install --constraints`. If the export fails, nothing is installed: the old environment stays whole.
- **D2.** The restart is `systemctl --user try-restart softfield-dashboard`, only when the unit's file exists. `try-restart` leaves a service the owner stopped as it is. A dashboard run by hand in a terminal isn't touched.
- **D3.** The restart comes only after a reinstall that worked.
- **D4.** Any change to `pyproject.toml` or `uv.lock` still triggers both. Ruled out: comparing only the dependency lines. It is more code to save a few seconds, a few times a year.
- **D5.** No failure stops the runner: each is a line in its log, as a failed reinstall is today.
- **Builds on** `_reinstall` in `runner/loop.py` and `UNITS` in `runner/setup.py`. It adds one function and no setting, and makes nothing removable beyond the second copy of the systemd folder's path.

## Tickets
- f429-01-reinstall-from-the-lock-and-restart (lead, as `runner/` is protected): D1–D5
