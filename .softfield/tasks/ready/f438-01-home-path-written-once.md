---
id: f438-01-home-path-written-once
milestone: f438-clean-ups-from-reviews-8
area: factory
agent: lead
difficulty: 1
refactor: true
depends_on: []
files:
  - runner/config.py
  - runner/memory.py
  - runner/requests.py
  - runner/setup.py
  - factory_dashboard/projects_page.py
  - tests/factory_dashboard/test_projects.py
tests:
  - tests/runner/test_setup.py
  - tests/factory_dashboard/test_projects.py
  - tests/runner/test_requests.py
  - tests/runner/test_memory.py
---

### Goal
One function writes a path in the home folder as `~/…`, and every caller uses it.

### Context
D1 in `.softfield/cards/f438-clean-ups-from-reviews-8.md`.
- `def home_path` moves from `runner/requests.py` to `runner/config.py`, near `def projects_root`. `def _where` in `runner/memory.py` has the same body and goes; its three callers use `config.home_path`.
- `def _projects_default` in `runner/setup.py` (f204-17, merged after this ticket was written) ends with the same rule, except that it writes the home folder itself as `~`, not `~/.`: `config.home_path` does that too, and `_projects_default` calls it.
- It can't stay in `runner/requests.py`: that module imports `runner/memory.py`.
- `factory_dashboard/projects_page.py` and `tests/factory_dashboard/test_projects.py` import it from `runner/requests.py`: both follow the move. Leave no alias behind.
- `_where` in `factory_dashboard/line.py` is another thing (where an agent runs): leave it.

### Done when
- the `~/…` rule is written once in `runner/`, in `runner/config.py`
- the words of a kept memory line, a saved file, a new project's result and the Projects page are as before
- existing tests keep their assertions; only the import changes
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
