---
id: f451-02-claudes-week-read-one-way
milestone: f451-clean-ups-from-reviews-12
area: factory
difficulty: 3
refactor: true
depends_on: []
files:
  - factory_dashboard/overview.py
  - tests/factory_dashboard/test_overview.py
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_planning.py
---

### Goal
`claude_pace` and `claude_room` get Claude's windows from one shared function, which asks the runner's own, instead of `claude_pace` building the week by hand.

### Context
D2 in `.softfield/cards/f451-clean-ups-from-reviews-12.md`. The code is `def claude_pace` and `def claude_room` in `factory_dashboard/overview.py`; the runner's function is `def _claude_windows_from` in `runner/waits.py` (read it, don't change it).
- One private function beside them reads the project's config and state (`def _runner_state`), the latest readings and the refusals, and returns the config, the state and Claude's windows.
- `claude_pace` and `claude_room` keep their names, arguments and answers; their callers don't change.
- **A project with no config still has a pace.** `_claude_windows_from` needs a config, so without one the shared function gives the windows the reserve `1 - WEEK_MARK` and rests them with `_rested`, as `claude_pace` does today. `claude_room` still answers None without a config.
- `def copilot_pace` has windows of its own: leave it.
- In `tests/factory_dashboard/test_overview.py`, `def allowance_client_with` writes a project's settings; its `roles` text is added to the end of project.toml, so `"\n[claude]\nreserve = 0.0\n"` sets the week's reserve. `def pace_client` is a project with no config.

### Done when
- `factory_dashboard/overview.py` reads Claude's readings and refusals for the pace and the room in one function, and `claude_pace` no longer sets a reserve or a rest itself
- a new test: with the week's reserve at 0 and a reset in 4 days 16 hours, the week's post is at 48%; with no config it stays at 33%
- a new test: a refusal of Claude's week an hour ago, resting until its reset, gives no pace, with a config and without one
- both new tests pass on main's code too, and existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
